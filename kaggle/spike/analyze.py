"""T-129 : mesures de l'essai, calculées à partir du journal (J91).

Mesures déclarées d'avance (``docs/essais/essai_llm_T129.md``, §7), par domaine et sur
l'ensemble des domaines. Chaque part porte ses effectifs (k/n) et un intervalle à 95 % par
bootstrap des situations : tirage avec remise des situations dans chaque domaine, toutes les
réponses d'une situation tirée comptant ensemble ; graine et nombre de tirages ci-dessous.

1. validité au premier essai ;
2. instabilité : choix différent entre A et B (même ordre, autres graines) ;
3. changement à l'ordre renversé (A contre R, autres graines) et effet d'ordre, différence des
   deux sur les mêmes appels (A, B et R valides) ;
4. part du choix en tête de liste, en A et en R, et contraste A − R ;
5. part de statu quo retenu, en A et en R, et contraste A − R : effet de position sur l'option
   de statu quo ; l'attrait du statu quo n'est pas identifié. Pour 4 et 5, appels A et R
   valides et appariés, situations avec statu quo ; part du témoin sur les mêmes appels ; les
   deux bases de J88 ⚑ (a), « toujours le statu quo » et tirage uniforme dans la liste, et une
   base de lecture, « toujours la tête de liste » ;
6. sensibilité à la reformulation : désaccord moyen entre R1, R2 et R3 (condition A) − instabilité
   A/B, par situation ;
7. accord avec le témoin (condition A), descriptif : il ne sert ni à choisir le cadre de la liste
   ni à retoucher un prompt (J88 ⚑ (a)) ;
8. coût : jetons, débit par lot, durée d'un appel isolé, et leur extrapolation à un run ;
9. bras libre : validité, structures retenues ;
10. échantillon de relecture : écarts et accords avec le témoin, en situations distinctes,
    à l'aveugle (``a_relire.jsonl``, sans la nature écart ou accord ni le choix du témoin, qui
    sont dans ``a_relire_cles.jsonl``).

Usage ::

    python analyze.py <out> [--deliberations data/deliberations_T129.json]

Lit ``journal.jsonl`` et ``run.json`` ; écrit ``metrics.json``, ``metrics.md``,
``a_relire.jsonl`` et ``a_relire_cles.jsonl``.
"""

import argparse
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
from typing import Any

BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_SEED = 129
REVIEW_SEED = 129
REVIEW_SIZE = {"écart": 10, "accord": 5}  # par domaine, condition A
REVIEW_FIELDS = ("categorie", "fait_faux_ou_absent", "invoque_ordre_ou_statu_quo")
REPHRASINGS = ("R1", "R2", "R3")
ALL = "(tous)"

Row = dict[str, Any]
Sample = list[tuple[str, float]]  # (situation, valeur)


# --- estimation


def estimate(sample: Sample, strata: dict[str, str], label: str, ci: bool = True) -> Row:
    """Moyenne des valeurs, effectifs, et intervalle à 95 % par bootstrap des situations,
    tirées avec remise dans chaque domaine (``strata``)."""
    if not sample:
        return {"value": None, "k": None, "n": 0, "situations": 0, "ci95": None}
    values = [v for _, v in sample]
    totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for sid, v in sample:
        totals[sid][0] += v
        totals[sid][1] += 1
    binary = all(v in (0.0, 1.0) for v in values)
    result: Row = {
        "value": statistics.fmean(values),
        "k": int(sum(values)) if binary else None,
        "n": len(values),
        "situations": len(totals),
        "ci95": None,
    }
    if not ci:
        return result
    groups: dict[str, list[list[float]]] = defaultdict(list)
    for sid, pair in totals.items():
        groups[strata[sid]].append(pair)
    rng = random.Random(f"{BOOTSTRAP_SEED}|{label}")
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        drawn = count = 0.0
        for group in groups.values():
            for _ in group:
                s, n = group[rng.randrange(len(group))]
                drawn += s
                count += n
        draws.append(drawn / count)
    cuts = statistics.quantiles(draws, n=40, method="inclusive")
    result["ci95"] = [cuts[0], cuts[-1]]
    return result


def mean_of(sample: Sample) -> float | None:
    return statistics.fmean([v for _, v in sample]) if sample else None


# --- bras de référence


def _choice(row: Row | None) -> str | None:
    return row["parsed"]["choix"] if row is not None and row["valid"] else None


def _triples(rows: Iterable[Row]) -> dict[tuple[str, str], dict[str, Row]]:
    by: dict[tuple[str, str], dict[str, Row]] = defaultdict(dict)
    for row in rows:
        by[(row["id"], row["rephrasing"])][row["condition"]] = row
    return by


def reference_samples(rows: list[Row]) -> tuple[dict[str, Sample], dict[str, dict[str, Sample]]]:
    """Valeurs par appel (ou par paire d'appels) de chaque mesure, et celles des deux bases."""
    s: dict[str, Sample] = defaultdict(list)
    bases: dict[str, dict[str, Sample]] = {
        name: defaultdict(list) for name in ("always_status_quo", "uniform", "always_first")
    }
    for row in rows:
        s["valid_first_try"].append((row["id"], float(row["valid"])))
    for (sid, _), t in _triples(rows).items():
        a, b, r = (_choice(t.get(c)) for c in ("A", "B", "R"))
        if a is not None:
            s["agreement_with_witness"].append((sid, float(a == t["A"]["witness"]["label"])))
        if a is not None and b is not None:
            s["instability_A_B"].append((sid, float(a != b)))
        if a is None or r is None:
            continue
        s["change_A_R"].append((sid, float(a != r)))
        if b is not None:
            s["order_effect"].append((sid, float(a != r) - float(a != b)))
        shown_a, shown_r = t["A"]["options_shown"], t["R"]["options_shown"]
        status_quo = set(t["A"]["status_quo"])
        if not status_quo:
            continue
        first_a, first_r = float(a == shown_a[0]), float(r == shown_r[0])
        sq_a, sq_r = float(a in status_quo), float(r in status_quo)
        for name, value in (
            ("first_position_A", first_a),
            ("first_position_R", first_r),
            ("first_position_A_minus_R", first_a - first_r),
            ("status_quo_A", sq_a),
            ("status_quo_R", sq_r),
            ("status_quo_A_minus_R", sq_a - sq_r),
            ("witness_status_quo", float(t["A"]["witness"]["label"] in status_quo)),
        ):
            s[name].append((sid, value))
        # « toujours le statu quo » : une option de statu quo, tirée au hasard s'il y en a deux
        base_a = float(shown_a[0] in status_quo) / len(status_quo)
        base_r = float(shown_r[0] in status_quo) / len(status_quo)
        size = len(shown_a)
        # « toujours la tête de liste » : base de lecture, hors J88 ⚑ (a)
        head_a, head_r = float(shown_a[0] in status_quo), float(shown_r[0] in status_quo)
        for name, always, uniform, first in (
            ("first_position_A", base_a, 1 / size, 1.0),
            ("first_position_R", base_r, 1 / size, 1.0),
            ("first_position_A_minus_R", base_a - base_r, 0.0, 0.0),
            ("status_quo_A", 1.0, len(status_quo) / size, head_a),
            ("status_quo_R", 1.0, len(status_quo) / size, head_r),
            ("status_quo_A_minus_R", 0.0, 0.0, head_a - head_r),
        ):
            bases["always_status_quo"][name].append((sid, always))
            bases["uniform"][name].append((sid, uniform))
            bases["always_first"][name].append((sid, first))
    s.update(rephrasing_samples(rows))
    return s, bases


def rephrasing_samples(rows: list[Row]) -> dict[str, Sample]:
    """Par situation : désaccord moyen entre les trois reformulations (condition A), et ce
    désaccord moins l'instabilité A/B moyenne de la situation."""
    by: dict[str, dict[str, tuple[str | None, str | None]]] = defaultdict(dict)
    for (sid, rephrasing), t in _triples(rows).items():
        by[sid][rephrasing] = (_choice(t.get("A")), _choice(t.get("B")))
    out: dict[str, Sample] = defaultdict(list)
    for sid, pairs in by.items():
        chosen = [pairs[r][0] for r in REPHRASINGS if r in pairs]
        if len(chosen) < len(REPHRASINGS) or None in chosen:
            continue
        disagreement = statistics.fmean(float(x != y) for x, y in combinations(chosen, 2))
        out["rephrasing_disagreement"].append((sid, disagreement))
        unstable = [float(a != b) for a, b in pairs.values() if a is not None and b is not None]
        if unstable:
            gap = disagreement - statistics.fmean(unstable)
            out["rephrasing_minus_instability"].append((sid, gap))
    return out


def reference_metrics(rows: list[Row], strata: dict[str, str], label: str, ci: bool) -> Row:
    samples, bases = reference_samples(rows)
    valid_a = [r for r in rows if r["condition"] == "A" and r["valid"]]
    return {
        "situations": len({r["id"] for r in rows}),
        "calls": len(rows),
        "invalid_reasons": dict(Counter(r["error"] for r in rows if not r["valid"])),
        "finish_reasons": dict(Counter(r["finish_reason"] for r in rows)),
        "measures": {
            name: estimate(sample, strata, f"{label}|{name}", ci)
            for name, sample in sorted(samples.items())
        },
        "bases": {
            base: {name: mean_of(sample) for name, sample in sorted(by_name.items())}
            for base, by_name in bases.items()
        },
        "choices_A": dict(Counter(r["parsed"]["choix"] for r in valid_a)),
        "witness_choices": dict(
            Counter(r["witness"]["label"] for r in rows if r["condition"] == "A")
        ),
        "prompt_tokens_mean": statistics.fmean(r["prompt_tokens"] for r in rows) if rows else None,
        "prompt_tokens_max": max((r["prompt_tokens"] for r in rows), default=None),
        "completion_tokens_mean": statistics.fmean(r["completion_tokens"] for r in rows)
        if rows
        else None,
    }


# --- bras libre


def _situation(row: Row) -> dict[str, Any]:
    content = row["messages"][1]["content"]
    start = content.index("Situation (JSON")
    line = content[start:].split("\n", 2)[1]
    situation: dict[str, Any] = json.loads(line)
    return situation


def free_metrics(rows: list[Row], strata: dict[str, str], label: str, ci: bool) -> Row:
    structures: Counter[str] = Counter()
    reference_like: Sample = []
    witness_like: Sample = []
    granted_as_asked: Sample = []
    for r in rows:
        if not r["valid"]:
            continue
        situation = _situation(r)
        references = {
            o["option_id"]: json.dumps(o["structure"], sort_keys=True)
            for o in situation["outlooks"]
        }
        asked = {
            q["demand"]["person_id"]: (q["action"]["food"], q["action"]["other"])
            for q in situation["view"]["requests"]
        }
        action = r["parsed"]["action"]
        key = json.dumps(action["structure"], sort_keys=True)
        structures[key] += 1
        reference_like.append((r["id"], float(key in references.values())))
        witness_like.append((r["id"], float(references.get(r["witness"]["label"]) == key)))
        as_asked = all((g["food"], g["other"]) == asked.get(g["member"]) for g in action["granted"])
        granted_as_asked.append((r["id"], float(as_asked)))
    samples = {
        "valid_first_try": [(r["id"], float(r["valid"])) for r in rows],
        "structure_is_a_reference": reference_like,
        "structure_is_the_witness_s": witness_like,
        "granted_as_asked": granted_as_asked,
    }
    return {
        "calls": len(rows),
        "invalid_reasons": dict(Counter(r["error"] for r in rows if not r["valid"])),
        "finish_reasons": dict(Counter(r["finish_reason"] for r in rows)),
        "measures": {
            name: estimate(sample, strata, f"{label}|{name}", ci)
            for name, sample in samples.items()
        },
        "structures": dict(structures.most_common(10)),
        "prompt_tokens_mean": statistics.fmean(r["prompt_tokens"] for r in rows) if rows else None,
        "completion_tokens_mean": statistics.fmean(r["completion_tokens"] for r in rows)
        if rows
        else None,
    }


# --- coût


def cost(run: Row, reference: list[Row], deliberations: Row | None) -> Row:
    """Durée par appel en lot (durée du lot / appels) et isolé, jetons par appel, par domaine ;
    puis, pour chaque run de ``deliberations``, avec N_d ses délibérations retenues du domaine d :
    borne basse Σ N_d × durée en lot, borne haute Σ N_d × durée isolée, jetons Σ N_d × jetons."""
    batch = {
        b["batch"].split("/")[0]: b["wall_s"] / b["calls"]
        for b in run["batches"]
        if b["batch"].endswith("/reference") and b["calls"]
    }
    isolated: dict[str, list[float]] = defaultdict(list)
    for call in run["latency_one_by_one_s"].get("calls", []):
        isolated[call["domain"]].append(call["wall_s"])
    per_domain: dict[str, Row] = {}
    for domain in sorted({r["domain"] for r in reference}):
        rows = [r for r in reference if r["domain"] == domain]
        per_domain[domain] = {
            "s_per_call_batch": batch.get(domain),
            "s_per_call_isolated": statistics.fmean(isolated[domain]) if isolated[domain] else None,
            "tokens_per_call": statistics.fmean(
                r["prompt_tokens"] + r["completion_tokens"] for r in rows
            ),
        }
    runs = []
    for source in (deliberations or {}).get("runs", []):
        counts = source["eligible"]

        def total(key: str, counts: dict[str, int] = counts) -> float | None:
            terms: list[tuple[int, float | None]] = [
                (counts[d], per_domain.get(d, {}).get(key)) for d in counts
            ]
            if any(v is None for _, v in terms):
                return None
            return float(sum(n * v for n, v in terms if v is not None))

        low, high = total("s_per_call_batch"), total("s_per_call_isolated")
        runs.append(
            {
                **{k: source[k] for k in ("run_id", "seed", "regime", "horizon_months")},
                "calls": sum(counts.values()),
                "hours_low": None if low is None else low / 3600,
                "hours_high": None if high is None else high / 3600,
                "tokens": total("tokens_per_call"),
            }
        )
    return {"per_domain": per_domain, "runs": runs}


# --- relecture


def review_sample(reference: list[Row], domains: list[str]) -> tuple[list[Row], list[Row]]:
    """Par domaine, en condition A, des écarts puis des accords avec le témoin, une réponse par
    situation et chaque situation une fois, tirés avec une graine déclarée ; mélangés, et rendus
    en deux parts : l'échantillon à classer à l'aveugle (champs de classement vides) et ses clés
    (nature écart ou accord, choix du témoin)."""
    drawn: list[tuple[str, Row]] = []
    for domain in domains:
        valid_a = [
            r for r in reference if r["domain"] == domain and r["condition"] == "A" and r["valid"]
        ]
        taken: set[str] = set()
        for kind, size in REVIEW_SIZE.items():
            by_situation: dict[str, list[Row]] = defaultdict(list)
            for r in valid_a:
                agrees = r["parsed"]["choix"] == r["witness"]["label"]
                if agrees == (kind == "accord") and r["id"] not in taken:
                    by_situation[r["id"]].append(r)
            rng = random.Random(f"{REVIEW_SEED}|{domain}|{kind}")
            for sid in rng.sample(sorted(by_situation), min(size, len(by_situation))):
                drawn.append((kind, rng.choice(by_situation[sid])))
                taken.add(sid)
    random.Random(f"{REVIEW_SEED}|ordre").shuffle(drawn)
    blind, keys = [], []
    for number, (kind, r) in enumerate(drawn, start=1):
        fields = ("id", "domain", "rephrasing", "options_shown", "status_quo")
        blind.append(
            {"n": number}
            | {k: r[k] for k in fields}
            | {"choix": r["parsed"]["choix"], "raison": r["parsed"]["raison"]}
            | dict.fromkeys(REVIEW_FIELDS, None)
        )
        keys.append({"n": number, "id": r["id"], "kind": kind, "witness": r["witness"]})
    return blind, keys


# --- rendu


def fmt(e: Row | None, contrast: bool = False) -> str:
    if e is None or e["value"] is None:
        return "—"
    v, ci = 100 * e["value"], e["ci95"]
    if contrast:
        text = f"{v:+.0f} pts"
        if ci:
            text += f" [{100 * ci[0]:+.0f} ; {100 * ci[1]:+.0f}]"
        return f"{text} (n = {e['n']})"
    text = f"{v:.0f} %"
    if ci:
        text += f" [{100 * ci[0]:.0f} ; {100 * ci[1]:.0f}]"
    count = f"{e['k']}/{e['n']}" if e["k"] is not None else f"n = {e['n']}"
    return f"{text} ({count})"


def pts(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.0f}"


def render(metrics: Row, run: Row) -> str:
    ref = metrics["reference"]
    lines = [
        "Essai T-129 hors moteur, sur un monde non calé (J90) : chiffres illustratifs (RV-20).",
        "",
        "## Validité et stabilité (bras de référence ; IC à 95 % par bootstrap des situations)",
        "",
        "| Domaine | Appels | Valides | Instabilité A/B | Changement A/R | Effet d'ordre |"
        " Reformulation − instabilité |",
        "|---|---|---|---|---|---|---|",
    ]
    for domain, entry in ref.items():
        m = entry["all"]["measures"]
        lines.append(
            f"| {domain} | {entry['all']['calls']} | {fmt(m.get('valid_first_try'))}"
            f" | {fmt(m.get('instability_A_B'))} | {fmt(m.get('change_A_R'))}"
            f" | {fmt(m.get('order_effect'), True)}"
            f" | {fmt(m.get('rephrasing_minus_instability'), True)} |"
        )
    lines += [
        "",
        "## Position et statu quo (A et R appariés, situations avec statu quo)",
        "",
        "Bases, en points : « toujours le statu quo » / tirage uniforme (J88 ⚑ (a))"
        " / « toujours la tête de liste » (base de lecture).",
        "",
        "| Domaine | Tête A − R | bases | Statu quo A − R | bases | Tête A | Tête R"
        " | Statu quo A | Statu quo R | Statu quo, témoin |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for domain, entry in ref.items():
        m, b = entry["all"]["measures"], entry["all"]["bases"]

        def base(name: str, b: Row = b) -> str:
            values = (b[k].get(name) for k in ("always_status_quo", "uniform", "always_first"))
            return " / ".join(pts(v) for v in values)

        lines.append(
            f"| {domain} | {fmt(m.get('first_position_A_minus_R'), True)}"
            f" | {base('first_position_A_minus_R')}"
            f" | {fmt(m.get('status_quo_A_minus_R'), True)} | {base('status_quo_A_minus_R')}"
            f" | {fmt(m.get('first_position_A'))} | {fmt(m.get('first_position_R'))}"
            f" | {fmt(m.get('status_quo_A'))} | {fmt(m.get('status_quo_R'))}"
            f" | {fmt(m.get('witness_status_quo'))} |"
        )
    lines += [
        "",
        "## Descriptif",
        "",
        "| Domaine | Accord avec le témoin (A) | Jetons du prompt moy./max"
        " | Jetons de réponse moy. |",
        "|---|---|---|---|",
    ]
    for domain, entry in ref.items():
        a = entry["all"]
        lines.append(
            f"| {domain} | {fmt(a['measures'].get('agreement_with_witness'))}"
            f" | {a['prompt_tokens_mean']:.0f} / {a['prompt_tokens_max']}"
            f" | {a['completion_tokens_mean']:.0f} |"
        )
    if metrics["free"]:
        f = metrics["free"]["all"]["measures"]
        lines += [
            "",
            f"Bras libre : {metrics['free']['all']['calls']} appels ; valides"
            f" {fmt(f['valid_first_try'])} ; structure de référence"
            f" {fmt(f['structure_is_a_reference'])} ; celle du témoin"
            f" {fmt(f['structure_is_the_witness_s'])} ; niveaux accordés = demandés"
            f" {fmt(f['granted_as_asked'])}.",
        ]
    lines += ["", "## Coût", "", "| Lot | Appels | Durée (s) | Requêtes/s |", "|---|---|---|---|"]
    for b in run["batches"]:
        rate = "—" if b["requests_per_s"] is None else f"{b['requests_per_s']:.2f}"
        lines.append(f"| {b['batch']} | {b['calls']} | {b['wall_s']:.1f} | {rate} |")
    c = metrics["cost"]
    lines += [
        "",
        "| Domaine | s/appel en lot | s/appel isolé | Jetons/appel |",
        "|---|---|---|---|",
    ]
    for domain, d in c["per_domain"].items():
        batch = "—" if d["s_per_call_batch"] is None else f"{d['s_per_call_batch']:.3f}"
        alone = "—" if d["s_per_call_isolated"] is None else f"{d['s_per_call_isolated']:.2f}"
        lines.append(f"| {domain} | {batch} | {alone} | {d['tokens_per_call']:.0f} |")
    if c["runs"]:
        lines += [
            "",
            "Extrapolation à un run (formule du protocole, §7, mesure 8) :",
            "",
            "| Run | Régime | Appels | Heures, borne basse | Heures, borne haute | Jetons |",
            "|---|---|---|---|---|---|",
        ]
        for r in c["runs"]:
            low = "—" if r["hours_low"] is None else f"{r['hours_low']:.2f}"
            high = "—" if r["hours_high"] is None else f"{r['hours_high']:.2f}"
            tokens = "—" if r["tokens"] is None else f"{r['tokens']:.0f}"
            lines.append(
                f"| {r['run_id']} | {r['regime']} | {r['calls']} | {low} | {high} | {tokens} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Mesures de l'essai T-129 (J91).")
    parser.add_argument("out", type=Path, help="dossier de sortie de spike.py")
    parser.add_argument("--deliberations", type=Path, default=None)
    args = parser.parse_args()
    out = args.out
    rows = [
        json.loads(line)
        for line in (out / "journal.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    deliberations = (
        json.loads(args.deliberations.read_text(encoding="utf-8")) if args.deliberations else None
    )
    strata = {r["id"]: r["domain"] for r in rows}
    reference = [r for r in rows if r["arm"] == "reference" and r["condition"] != "L"]
    free = [r for r in rows if r["arm"] == "free"]
    domains = sorted({r["domain"] for r in reference})
    metrics: Row = {
        "run": {k: run[k] for k in run if k != "prompts_sha256"},
        "bootstrap": {"draws": BOOTSTRAP_DRAWS, "seed": BOOTSTRAP_SEED, "level": 0.95},
        "reference": {},
        "free": {},
    }
    for domain in [*domains, ALL]:
        rows_d = [r for r in reference if domain in (ALL, r["domain"])]
        entry = {"all": reference_metrics(rows_d, strata, domain, ci=True)}
        for rephrasing in REPHRASINGS:
            subset = [r for r in rows_d if r["rephrasing"] == rephrasing]
            entry[rephrasing] = reference_metrics(
                subset, strata, f"{domain}|{rephrasing}", ci=False
            )
        metrics["reference"][domain] = entry
    if free:
        metrics["free"] = {"all": free_metrics(free, strata, "free", ci=True)}
        for rephrasing in REPHRASINGS:
            subset = [r for r in free if r["rephrasing"] == rephrasing]
            metrics["free"][rephrasing] = free_metrics(
                subset, strata, f"free|{rephrasing}", ci=False
            )
    metrics["cost"] = cost(run, reference, deliberations)
    (out / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    text = render(metrics, run)
    (out / "metrics.md").write_text(text, encoding="utf-8", newline="\n")
    blind, keys = review_sample(reference, domains)
    for name, rows_out in (("a_relire.jsonl", blind), ("a_relire_cles.jsonl", keys)):
        (out / name).write_text(
            "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in rows_out),
            encoding="utf-8",
            newline="\n",
        )
    sys.stdout.buffer.write(text.encode("utf-8"))


if __name__ == "__main__":
    main()
