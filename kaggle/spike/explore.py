"""T-129 : analyses exploratoires du journal, non déclarées d'avance.

Écrites après les résultats, pour lire les mesures déclarées (``analyze.py``,
``docs/essais/essai_llm_T129.md`` §7) ; elles n'entrent dans aucune règle de décision et ne
portent pas d'intervalle. Chiffres illustratifs (RV-20) : monde non calé (J90).

1. contrôle : valeurs ponctuelles des mesures 1 à 5 et 7 (niveaux seulement), recalculées sans
   le code d'``analyze.py``, à partir des champs du journal écrits par ``spike.py``, et comparées
   à ``metrics.json`` ;
2. position du choix dans la liste montrée (tête, milieu, dernière), par domaine et condition ;
3. choix par option, par domaine et condition, statu quo marqué ;
4. accord avec le témoin selon le choix du témoin ;
5. bras libre : options de référence dont la structure est reprise ; niveaux accordés comparés
   aux niveaux demandés, par besoin ; situations d'allocation dont les options présentées ont
   des projections identiques ;
6. raisons qui invoquent l'état en cours ou la position dans la liste, repérées par mots
   (indicateur grossier, distinct du classement à l'aveugle de la mesure 10).

Usage ::

    python explore.py <out>

Lit ``journal.jsonl`` et ``metrics.json`` ; écrit ``explore.md``.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

Row = dict[str, Any]
DOMAINS = ("time_use", "demand", "care", "allocation", "enrollment")
CONDITIONS = ("A", "B", "R")
LEVELS = {"sub": 0, "norm": 1, "asp": 2}
# Mots qui renvoient à l'état ou à la décision en cours (repérage grossier, en minuscules).
CURRENT_STATE = re.compile(
    r"\b(actuel\w*|en cours|maintenir|maintien\w*|continuer|statu quo|conserver|garder|déjà)\b"
)
# Mots qui renverraient à la position dans la liste.
POSITION = re.compile(r"\b(position|premi[eè]re|en t[eê]te|ordre|liste|derni[eè]re)\b")
TOLERANCE = 1e-9


def load(path: Path) -> list[Row]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def choice(row: Row) -> str | None:
    return row["parsed"]["choix"] if row["valid"] else None


def share(k: int, n: int) -> str:
    return f"{100 * k / n:.0f} % ({k}/{n})" if n else "—"


def situation(row: Row) -> dict[str, Any]:
    content = row["messages"][1]["content"]
    start = content.index("Situation (JSON")
    parsed: dict[str, Any] = json.loads(content[start:].split("\n", 2)[1])
    return parsed


def triples(rows: list[Row]) -> dict[tuple[str, str], dict[str, Row]]:
    by: dict[tuple[str, str], dict[str, Row]] = defaultdict(dict)
    for r in rows:
        by[(r["id"], r["rephrasing"])][r["condition"]] = r
    return by


# --- 1. contrôle


def point_values(rows: list[Row]) -> dict[str, float]:
    """Valeurs ponctuelles, calculées sans reprendre le code de ``analyze.py``."""
    k: Counter[str] = Counter()
    n: Counter[str] = Counter()
    for r in rows:
        n["valid_first_try"] += 1
        k["valid_first_try"] += int(r["valid"])
    for t in triples(rows).values():
        a = choice(t["A"]) if "A" in t else None
        b = choice(t["B"]) if "B" in t else None
        rr = choice(t["R"]) if "R" in t else None
        if a is not None:
            n["agreement_with_witness"] += 1
            k["agreement_with_witness"] += int(a == t["A"]["witness"]["label"])
        if a is not None and b is not None:
            n["instability_A_B"] += 1
            k["instability_A_B"] += int(a != b)
        if a is None or rr is None:
            continue
        n["change_A_R"] += 1
        k["change_A_R"] += int(a != rr)
        sq = set(t["A"]["status_quo"])
        if not sq:
            continue
        for name, hit in (
            ("first_position_A", a == t["A"]["options_shown"][0]),
            ("first_position_R", rr == t["R"]["options_shown"][0]),
            ("status_quo_A", a in sq),
            ("status_quo_R", rr in sq),
        ):
            n[name] += 1
            k[name] += int(hit)
    return {name: k[name] / n[name] for name in n}


def control(reference: list[Row], metrics: Row) -> list[str]:
    lines = ["## 1. Contrôle des valeurs ponctuelles déclarées", ""]
    gaps = 0
    checked = 0
    for domain in (*DOMAINS, "(tous)"):
        rows = reference if domain == "(tous)" else [r for r in reference if r["domain"] == domain]
        mine = point_values(rows)
        theirs = metrics["reference"][domain]["all"]["measures"]
        for name, value in mine.items():
            checked += 1
            if abs(value - theirs[name]["value"]) > TOLERANCE:
                gaps += 1
                other = theirs[name]["value"]
                lines.append(f"- écart : {domain}, {name} : {value:.4f} contre {other:.4f}")
    lines.append(f"{checked} valeurs recalculées, {gaps} écart(s) avec `metrics.json`.")
    return lines


# --- 2. position du choix


def position_table(reference: list[Row]) -> list[str]:
    lines = [
        "## 2. Position du choix dans la liste montrée (appels valides)",
        "",
        "| Domaine | Options montrées (moy.) | Cond. | Tête | Milieu | Dernière |",
        "|---|---|---|---|---|---|",
    ]
    for domain in DOMAINS:
        rows = [r for r in reference if r["domain"] == domain and r["valid"]]
        size = sum(len(r["options_shown"]) for r in rows) / len(rows)
        for cond in CONDITIONS:
            sub = [r for r in rows if r["condition"] == cond]
            head = sum(choice(r) == r["options_shown"][0] for r in sub)
            last = sum(choice(r) == r["options_shown"][-1] for r in sub)
            lines.append(
                f"| {domain} | {size:.1f} | {cond} | {share(head, len(sub))} | "
                f"{share(len(sub) - head - last, len(sub))} | {share(last, len(sub))} |"
            )
    return lines


# --- 3. choix par option


def choice_table(reference: list[Row]) -> list[str]:
    lines = [
        "## 3. Choix par option (appels valides ; * : option de statu quo de l'appel)",
        "",
        "| Domaine | Cond. | Choix |",
        "|---|---|---|",
    ]
    for domain in DOMAINS:
        for cond in CONDITIONS:
            counts: Counter[str] = Counter()
            for r in reference:
                if r["domain"] == domain and r["condition"] == cond and r["valid"]:
                    c = choice(r)
                    counts[f"{c}{'*' if c in r['status_quo'] else ''}"] += 1
            text = ", ".join(f"`{label}` {n}" for label, n in counts.most_common())
            lines.append(f"| {domain} | {cond} | {text} |")
    return lines


# --- 4. accord selon le choix du témoin


def agreement_by_witness(reference: list[Row]) -> list[str]:
    lines = [
        "## 4. Accord avec le témoin (condition A) selon le choix du témoin",
        "",
        "| Domaine | Choix du témoin | Accord | Choix du modèle quand il s'écarte |",
        "|---|---|---|---|",
    ]
    for domain in DOMAINS:
        by: dict[str, list[Row]] = defaultdict(list)
        for r in reference:
            if r["domain"] == domain and r["condition"] == "A" and r["valid"]:
                by[r["witness"]["label"]].append(r)
        for label, rows in sorted(by.items(), key=lambda kv: -len(kv[1])):
            agree = sum(choice(r) == label for r in rows)
            other = Counter(str(choice(r)) for r in rows if choice(r) != label)
            text = ", ".join(f"`{c}` {n}" for c, n in other.most_common()) or "—"
            lines.append(f"| {domain} | `{label}` | {share(agree, len(rows))} | {text} |")
    return lines


# --- 5. bras libre


def free_arm(free: list[Row]) -> list[str]:
    options: Counter[str] = Counter()
    direction: dict[str, Counter[str]] = {"food": Counter(), "other": Counter()}
    for r in free:
        if not r["valid"]:
            continue
        s = situation(r)
        key = json.dumps(r["parsed"]["action"]["structure"], sort_keys=True)
        ids = [
            o["option_id"]
            for o in s["outlooks"]
            if json.dumps(o["structure"], sort_keys=True) == key
        ]
        options[" = ".join(ids) if ids else "(aucune)"] += 1
        asked = {q["demand"]["person_id"]: q["action"] for q in s["view"]["requests"]}
        for g in r["parsed"]["action"]["granted"]:
            for need in ("food", "other"):
                gap = LEVELS[g[need]] - LEVELS[asked[g["member"]][need]]
                side = "en dessous" if gap < 0 else "au-dessus" if gap > 0 else "égal"
                direction[need][side] += 1
    same, total_situations = identical_outlooks(free)
    lines = [
        "## 5. Bras libre",
        "",
        f"Situations d'allocation où toutes les options présentées ont les mêmes projections, "
        f"mois par mois : {share(same, total_situations)}.",
        "",
        "Option(s) de référence présentée(s) dont la structure est reprise : "
        + ", ".join(f"`{o}` {n}" for o, n in options.most_common())
        + ".",
        "",
        "| Besoin | Accordé en dessous du demandé | Égal | Au-dessus |",
        "|---|---|---|---|",
    ]
    for need, c in direction.items():
        total = sum(c.values())
        lines.append(
            f"| {need} | {share(c['en dessous'], total)} | {share(c['égal'], total)} | "
            f"{share(c['au-dessus'], total)} |"
        )
    return lines


def identical_outlooks(rows: list[Row]) -> tuple[int, int]:
    """Situations (une par identifiant) dont les projections ne départagent aucune option."""
    seen: dict[str, bool] = {}
    for r in rows:
        if r["id"] in seen:
            continue
        months = [json.dumps(o["months"], sort_keys=True) for o in situation(r)["outlooks"]]
        seen[r["id"]] = len(set(months)) == 1
    return sum(seen.values()), len(seen)


# --- 6. raisons qui invoquent l'état en cours


def current_state(reference: list[Row]) -> list[str]:
    lines = [
        "## 6. Raisons qui invoquent l'état en cours, repérées par mots",
        "",
        f"Motif : `{CURRENT_STATE.pattern}`, sur la raison en minuscules. Repérage grossier : il "
        "compte aussi des emplois sans rapport avec le statu quo.",
        "",
        "| Domaine | Cond. | Choix = statu quo | Choix ≠ statu quo |",
        "|---|---|---|---|",
    ]
    for domain in DOMAINS:
        for cond in ("A", "R"):
            hit = {True: [0, 0], False: [0, 0]}
            for r in reference:
                if (r["domain"], r["condition"]) != (domain, cond):
                    continue
                if not r["valid"] or not r["status_quo"]:
                    continue
                is_sq = choice(r) in r["status_quo"]
                hit[is_sq][1] += 1
                hit[is_sq][0] += int(bool(CURRENT_STATE.search(r["parsed"]["raison"].lower())))
            lines.append(f"| {domain} | {cond} | {share(*hit[True])} | {share(*hit[False])} |")
    words: Counter[str] = Counter()
    for r in reference:
        if r["valid"]:
            words.update(m.group(0) for m in POSITION.finditer(r["parsed"]["raison"].lower()))
    contexts = Counter(
        r["parsed"]["raison"].lower()[m.end() : m.end() + 9]
        for r in reference
        if r["valid"]
        for m in POSITION.finditer(r["parsed"]["raison"].lower())
    )
    lines += [
        "",
        f"Mots de position (motif `{POSITION.pattern}`), dans les {len(reference)} raisons : "
        + (", ".join(f"« {w} » {n}" for w, n in words.most_common()) or "aucun")
        + " ; mots qui les suivent : "
        + (", ".join(f"« {c.strip()} » {n}" for c, n in contexts.most_common(3)) or "—")
        + ".",
    ]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    rows = load(args.out / "journal.jsonl")
    metrics = json.loads((args.out / "metrics.json").read_text(encoding="utf-8"))
    reference = [r for r in rows if r["arm"] == "reference" and r["condition"] in CONDITIONS]
    free = [r for r in rows if r["arm"] == "free"]
    parts = [
        [
            "Essai T-129 : analyses exploratoires, non déclarées d'avance, écrites après les "
            "résultats.",
            "Elles n'entrent dans aucune règle de décision. Monde non calé (J90) : chiffres "
            "illustratifs (RV-20).",
        ],
        control(reference, metrics),
        position_table(reference),
        choice_table(reference),
        agreement_by_witness(reference),
        free_arm(free),
        current_state(reference),
    ]
    text = "\n\n".join("\n".join(p) for p in parts) + "\n"
    (args.out / "explore.md").write_bytes(text.encode("utf-8"))
    sys.stdout.buffer.write(text.encode("utf-8"))


if __name__ == "__main__":
    main()
