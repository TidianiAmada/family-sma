"""Commande ``python -m family_abm`` (règle dure 13 ; T-118, J83).

``run`` exécute un run, ou un run par graine d'une plage (``--seeds 1000-1099``), et écrit ses
sorties sous ``output.dir`` ou ``--out`` : tables Parquet, ``config.resolved.yaml`` et
``run.json`` (04 §1–2.1). La console rapporte, pour chaque run, son issue, sa durée et le
compte des consultations par domaine, déclencheurs par type compris, puis le total de la série
et ses délibérations par foyer et par mois.

Codes de sortie : 0 si tous les runs sont complets ; 1 si un run est arrêté par une violation
d'invariant (``failed``), ou si une autre erreur arrête la série, après le ``run.json`` du run
fautif (J34) ; 2 pour une commande ou une configuration invalide (``argparse``), avant tout run.

Exemples ::

    python -m family_abm run --scenario baseline --seed 42 --mind rule
    python -m family_abm run --seeds 1000-1099 --regime on_trigger --out experiments/results
"""

import argparse
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from family_abm.core.errors import ConfigError
from family_abm.core.types import DeliberationRegime, MindKind
from family_abm.model.runner import (
    BASELINE,
    DomainSummary,
    RunSummary,
    run_config,
    run_many,
    with_seed,
)

COUNTS = ("consultations", "deliberations", "plan_applications")


def _count(text: str, *, least: int, what: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{what} invalide : {text!r}") from None
    if value < least:
        raise argparse.ArgumentTypeError(f"{what} invalide : {text!r} (au moins {least})")
    return value


def _seed(text: str) -> int:
    return _count(text, least=0, what="graine")


def _horizon(text: str) -> int:
    return _count(text, least=1, what="horizon en mois")


def _seeds(text: str) -> range:
    """Plage de graines ``début-fin``, bornes comprises."""
    first, separator, last = text.partition("-")
    if not separator:
        raise argparse.ArgumentTypeError(f"plage début-fin attendue : {text!r}")
    start, end = _seed(first), _seed(last)
    if end < start:
        raise argparse.ArgumentTypeError(f"plage de graines vide : {text!r}")
    return range(start, end + 1)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m family_abm")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="exécuter un run, ou un run par graine")
    run.add_argument("--config", type=Path, default=Path("config"), help="répertoire config/")
    run.add_argument("--scenario", default=BASELINE, help="scénario (seul baseline existe)")
    seeds = run.add_mutually_exclusive_group()
    seeds.add_argument("--seed", type=_seed, help="graine (défaut : celle de la configuration)")
    seeds.add_argument("--seeds", type=_seeds, help="plage de graines incluse, début-fin")
    run.add_argument(
        "--mind",
        dest="mind_kind",
        choices=[kind.value for kind in MindKind],
        default=MindKind.RULE.value,
        help="esprit des membres (llm : phase 2)",
    )
    run.add_argument(
        "--regime",
        choices=[regime.value for regime in DeliberationRegime],
        help="régime de délibération (défaut : deliberation.regime de la configuration)",
    )
    run.add_argument("--horizon", type=_horizon, help="horizon en mois (défaut : configuration)")
    run.add_argument("--out", type=Path, help="répertoire des résultats (défaut : output.dir)")
    return parser


def _domain_line(domain: str, count: Mapping[str, int], triggers: Mapping[str, int]) -> str:
    found = ", ".join(f"{kind} {n}" for kind, n in sorted(triggers.items())) or "aucun"
    return (
        f"  {domain} : {count['consultations']} consultations,"
        f" {count['deliberations']} délibérations,"
        f" {count['plan_applications']} plans appliqués ; déclencheurs : {found}"
    )


def _report(summary: RunSummary) -> None:
    """Issue, durée et compte des consultations d'un run, sur la console."""
    step = summary.step_duration_s
    pace = "" if step is None else f", {step:.4f} s par pas"
    print(
        f"run {summary.run_id} graine {summary.seed} ({summary.regime.value}) :"
        f" {summary.status}, {summary.n_steps} pas en {summary.duration_s:.1f} s{pace}"
    )
    failure = summary.failure
    if failure is not None:
        where = "à la construction" if failure["step"] is None else f"au pas {failure['step']}"
        print(f"  échec {where} : {failure['type']} : {failure['message']}")
        if failure["collector_error"] is not None:
            print(f"  erreur à la fermeture des tables : {failure['collector_error']}")
    for domain, count in summary.deliberation.items():
        print(_domain_line(domain, _counts(count), count["triggers"]))


def _counts(count: DomainSummary) -> dict[str, int]:
    return {
        "consultations": count["consultations"],
        "deliberations": count["deliberations"],
        "plan_applications": count["plan_applications"],
    }


def _report_series(summaries: Sequence[RunSummary]) -> None:
    """Total de la série : runs en échec, durée, consultations et déclencheurs par domaine,
    délibérations par foyer et par mois."""
    failed = sum(summary.status == "failed" for summary in summaries)
    duration = sum(summary.duration_s for summary in summaries)
    print(f"série : {len(summaries)} runs, {failed} en échec, {duration:.1f} s")
    totals: dict[str, Counter[str]] = {}
    triggers: dict[str, Counter[str]] = {}
    for summary in summaries:
        for domain, count in summary.deliberation.items():
            totals.setdefault(domain, Counter()).update(_counts(count))
            triggers.setdefault(domain, Counter()).update(count["triggers"])
    for domain, total in totals.items():
        print(_domain_line(domain, total, triggers[domain]))
    months = sum(summary.n_steps * (summary.n_households or 0) for summary in summaries)
    deliberations = sum(total["deliberations"] for total in totals.values())
    if months:
        print(f"  délibérations par foyer et par mois : {deliberations / months:.2f}")


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    mind = MindKind(args.mind_kind)
    if mind is not MindKind.RULE:
        parser.error(f"esprit {mind.value} non disponible avant la phase 2")
    regime = None if args.regime is None else DeliberationRegime(args.regime)
    try:
        config = run_config(
            args.config,
            scenario=args.scenario,
            seed=args.seed,
            regime=regime,
            horizon_months=args.horizon,
            out=args.out,
        )
        configs = [config] if args.seeds is None else [with_seed(config, s) for s in args.seeds]
    except ConfigError as error:
        parser.error(str(error))
    results = Path(config.output.dir)
    summaries = run_many(configs, results, scenario=args.scenario, mind=mind, on_run=_report)
    if len(summaries) > 1:
        _report_series(summaries)
    return int(any(summary.status == "failed" for summary in summaries))


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée de ``python -m family_abm`` ; rend le code de sortie (voir le module)."""
    parser = _parser()
    args = parser.parse_args(argv)
    return _run(args, parser)


if __name__ == "__main__":
    sys.exit(main())
