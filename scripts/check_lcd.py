"""Signe du LCD par âge, en moyenne annuelle : critère de la porte de la phase 1 (J73 (2) ; J90).

Lit les runs écrits par ``python -m family_abm run --seeds … --out <résultats>`` et rejoue
chacun en mémoire (même configuration, même graine : même trajectoire, règle dure 8) pour
relever le statut d'activité de chaque membre à chaque pas, que les tables de sortie ne portent
pas (``person_steps`` est sans producteur, J35, J83 ⚑). Le Ledger rejoué doit compter autant
d'écritures que la table ``ledger`` du run ; sinon le run est en erreur.

Règle (J73 (2)) : pour chaque membre et chaque année simulée complète (12 pas), le LCD annuel
moyen (``LCD = Cf + Cg − Yl``, SM14, table ``nta_person_steps``) est > 0 si le membre a moins de
15 ans, et < 0 s'il a de 25 à 59 ans et est ``employed`` à chacun des 12 pas de l'année ; âge
révolu au premier pas de l'année ; statut relevé en fin de pas, la variante en début de pas
étant rapportée à part. Aucune contrainte ailleurs (jeune adulte, retraite).

La porte de la phase 1 a été franchie le 2026-12-24 avec un écart déclaré sur le second volet
(J90) ; ce script le mesure de nouveau après le calage (T-131).

Usage ::

    python -m family_abm run --seeds 1000-1099 --regime monthly --out <résultats>
    python scripts/check_lcd.py <résultats> [--regime monthly] [--workers 10]

Écrit ``<résultats>/lcd_check.json``. Code de sortie : 0 sans écart, 1 avec écart, 2 si un run
manque, a échoué ou ne se rejoue pas à l'identique.
"""

import argparse
import json
import math
import os
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

# Critère de porte (J73 (2)), et non paramètres du modèle.
MONTHS = 12
YOUNG_BELOW = 15
ADULT_AGES = (25, 59)

type StepKey = tuple[int, str]  # (pas, personne)


@dataclass(frozen=True, slots=True)
class RunRef:
    """Un run de ``<résultats>/runs/``, tel que son ``run.json`` le décrit."""

    folder: Path
    seed: int
    regime: str
    scenario: str
    horizon_months: int
    status: str
    ledger_rows: int | None  # None : table ledger non écrite


@dataclass(frozen=True, slots=True)
class PersonYear:
    """LCD annuel moyen d'un membre sur une année simulée complète."""

    person_id: str
    year: int
    age: int  # âge révolu au premier pas de l'année
    lcd: float  # moyenne mensuelle sur les 12 pas, FCFA
    employed_end: bool  # employed en fin de chacun des 12 pas
    employed_start: bool  # employed en début de chacun des 12 pas


@dataclass(frozen=True, slots=True)
class Gap:
    """Une année-personne contraire au critère."""

    seed: int
    person_id: str
    year: int
    age: int
    rule: str
    lcd: float


@dataclass(frozen=True, slots=True)
class RunCheck:
    """Résultat du contrôle d'un run."""

    seed: int
    error: str | None = None
    years: tuple[PersonYear, ...] = ()
    gaps: tuple[Gap, ...] = ()
    gaps_at_start: tuple[Gap, ...] = ()


def load_runs(results: Path, regime: str | None) -> list[RunRef]:
    """Runs de ``results/runs/*/run.json``, du régime demandé s'il l'est, par régime et graine."""
    refs = []
    for path in (results / "runs").glob("*/run.json"):
        meta = json.loads(path.read_text(encoding="utf-8"))
        if regime is not None and meta["regime"] != regime:
            continue
        refs.append(
            RunRef(
                folder=path.parent,
                seed=meta["seed"],
                regime=meta["regime"],
                scenario=meta["scenario_id"],
                horizon_months=meta["horizon_months"],
                status=meta["status"],
                ledger_rows=meta["tables"].get("ledger"),
            )
        )
    return sorted(refs, key=lambda ref: (ref.regime, ref.seed))


def replay(ref: RunRef, config_dir: str) -> tuple[int, dict[StepKey, tuple[bool, bool]]]:
    """Rejoue le run en mémoire : nombre d'écritures du Ledger et, pour chaque pas et chaque
    membre, s'il est ``employed`` au début et à la fin du pas."""
    from family_abm.core.types import DeliberationRegime, Status
    from family_abm.model.family_model import FamilyModel
    from family_abm.model.runner import run_config

    config = run_config(
        config_dir,
        scenario=ref.scenario,
        seed=ref.seed,
        regime=DeliberationRegime(ref.regime),
        horizon_months=ref.horizon_months,
    )
    employed: dict[StepKey, tuple[bool, bool]] = {}
    with FamilyModel(config) as model:  # boucle d'événements fermée à la sortie (J96)
        for step in range(ref.horizon_months):
            members = [p for household in model.households for p in household.members]
            before = {p.person_id: p.econ.status is Status.EMPLOYED for p in members}
            model.step()
            for person in members:
                after = person.econ.status is Status.EMPLOYED
                employed[(step, person.person_id)] = (before[person.person_id], after)
    return len(model.ledger.all_entries()), employed


def person_years(
    nta_rows: Iterable[Mapping[str, Any]], employed: Mapping[StepKey, tuple[bool, bool]]
) -> list[PersonYear]:
    """LCD annuel moyen, âge révolu au premier pas et statut de chaque année-personne complète.

    ``nta_rows`` : lignes de ``nta_person_steps`` (``step``, ``person_id``, ``age_years``,
    ``lcd``). Une année sans ses 12 pas (fin d'horizon) est ignorée. Un pas mesuré sans statut
    relevé est une erreur (``KeyError``).
    """
    lcd: dict[tuple[str, int], list[float]] = {}
    age: dict[tuple[str, int], int] = {}
    end: dict[tuple[str, int], bool] = {}
    start: dict[tuple[str, int], bool] = {}
    for row in nta_rows:
        step, person = int(row["step"]), str(row["person_id"])
        key = (person, step // MONTHS)
        was, now = employed[(step, person)]
        lcd.setdefault(key, []).append(float(row["lcd"]))
        end[key] = end.get(key, True) and now
        start[key] = start.get(key, True) and was
        if step % MONTHS == 0:
            age[key] = math.floor(float(row["age_years"]))
    years = []
    for key in sorted(lcd):
        values = lcd[key]
        if len(values) == MONTHS and key in age:
            mean = sum(values) / MONTHS
            years.append(PersonYear(key[0], key[1], age[key], mean, end[key], start[key]))
    return years


def gaps(seed: int, years: Iterable[PersonYear], *, at_start: bool = False) -> list[Gap]:
    """Années-personnes contraires au critère J73 (2) ; ``at_start`` : statut en début de pas."""
    low, high = ADULT_AGES
    found = []
    for py in years:
        if py.age < YOUNG_BELOW and not py.lcd > 0:
            found.append(Gap(seed, py.person_id, py.year, py.age, f"< {YOUNG_BELOW} ans", py.lcd))
        working = py.employed_start if at_start else py.employed_end
        if low <= py.age <= high and working and not py.lcd < 0:
            rule = f"{low}-{high} ans, employed"
            found.append(Gap(seed, py.person_id, py.year, py.age, rule, py.lcd))
    return found


def check_run(job: tuple[RunRef, str]) -> RunCheck:
    """Contrôle d'un run (dans un processus de travail)."""
    ref, config_dir = job
    if ref.status != "completed":
        return RunCheck(ref.seed, error=f"run {ref.status}")
    if ref.ledger_rows is None:
        return RunCheck(ref.seed, error="table ledger absente : rejeu invérifiable")
    rows, employed = replay(ref, config_dir)
    if rows != ref.ledger_rows:
        return RunCheck(
            ref.seed, error=f"Ledger rejoué : {rows} écritures, table : {ref.ledger_rows}"
        )
    columns = ["step", "person_id", "age_years", "lcd"]
    table = pq.read_table(ref.folder / "nta_person_steps.parquet", columns=columns)
    years = tuple(person_years(table.to_pylist(), employed))
    return RunCheck(
        ref.seed,
        years=years,
        gaps=tuple(gaps(ref.seed, years)),
        gaps_at_start=tuple(gaps(ref.seed, years, at_start=True)),
    )


def _bound(values: Iterable[float], pick: Any) -> float | None:
    found = list(values)
    return pick(found) if found else None


def summarize(regime: str, checks: Sequence[RunCheck]) -> dict[str, Any]:
    """Synthèse d'un régime : années-personnes contrôlées, bornes du LCD, écarts."""
    low, high = ADULT_AGES
    done = [check for check in checks if check.error is None]
    years = [py for check in done for py in check.years]
    young = [py.lcd for py in years if py.age < YOUNG_BELOW]
    workers = [py.lcd for py in years if low <= py.age <= high and py.employed_end]
    found = [gap for check in done for gap in check.gaps]
    persons = sorted({gap.person_id for gap in found})
    return {
        "regime": regime,
        "runs": len(checks),
        "errors": {check.seed: check.error for check in checks if check.error is not None},
        "young_person_years": len(young),
        "young_lcd_min": _bound(young, min),
        "worker_person_years": len(workers),
        "worker_lcd_max": _bound(workers, max),
        "worker_person_years_at_start": sum(
            low <= py.age <= high and py.employed_start for py in years
        ),
        "gaps_at_start": sum(len(check.gaps_at_start) for check in done),
        "gap_count": len(found),
        "seeds_with_gaps": sorted({gap.seed for gap in found}),
        "gaps_by_person": dict(Counter(gap.person_id for gap in found)),
        "seeds_by_person": {
            person: len({gap.seed for gap in found if gap.person_id == person})
            for person in persons
        },
        "gaps": [asdict(gap) for gap in found],
    }


def _report(s: Mapping[str, Any]) -> None:
    low, high = ADULT_AGES
    print(f"{s['regime']} : {s['runs']} runs, {len(s['errors'])} en erreur")
    for seed, error in s["errors"].items():
        print(f"  graine {seed} : {error}")
    print(
        f"  < {YOUNG_BELOW} ans : {s['young_person_years']} années-personnes,"
        f" LCD annuel min {s['young_lcd_min']}"
    )
    print(
        f"  {low}-{high} ans employed (fin de pas) : {s['worker_person_years']} années-personnes,"
        f" LCD annuel max {s['worker_lcd_max']}"
    )
    print(
        f"  variante début de pas : {s['worker_person_years_at_start']} années-personnes,"
        f" {s['gaps_at_start']} écarts"
    )
    print(f"  écarts : {s['gap_count']} ; graines touchées : {len(s['seeds_with_gaps'])}")
    print(f"  par membre : {s['gaps_by_person']} ; graines par membre : {s['seeds_by_person']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Signe du LCD par âge (J73 (2) ; J90).")
    parser.add_argument("results", type=Path, help="répertoire --out des runs")
    parser.add_argument("--regime", help="régime à contrôler (défaut : tous ceux présents)")
    parser.add_argument("--config", default="config", help="répertoire config/ des runs")
    parser.add_argument("--workers", type=int, default=min(10, os.cpu_count() or 1))
    args = parser.parse_args(argv)
    refs = load_runs(args.results, args.regime)
    if not refs:
        print(f"aucun run dans {args.results / 'runs'}", file=sys.stderr)
        return 2
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        checks = list(pool.map(check_run, [(ref, args.config) for ref in refs]))
    summaries = []
    for regime in sorted({ref.regime for ref in refs}):
        mine = [check for check, ref in zip(checks, refs, strict=True) if ref.regime == regime]
        summaries.append(summarize(regime, mine))
        _report(summaries[-1])
    target = args.results / "lcd_check.json"
    target.write_bytes(json.dumps(summaries, indent=1, ensure_ascii=False).encode("utf-8"))
    print(f"détail : {target}")
    if any(s["errors"] for s in summaries):
        return 2
    return int(any(s["gap_count"] for s in summaries))


if __name__ == "__main__":
    sys.exit(main())
