"""T-129 : tire l'échantillon de situations de l'essai hors moteur (J91).

Lit la table ``mind_traces`` d'un run lancé avec ``output.collect.situations: true`` et
``decisions: all`` (T-127), garde les délibérations où le monde présente au moins deux options
et dont le délibérant a au moins 6 ans (proposition D6 : le témoin pour les moins de 6 ans), puis
tire au plus ``--per-domain`` situations par domaine, sans remise, avec un générateur dont la
graine est déclarée dans le protocole. Chaque ligne porte la situation remise (JSON canonique,
``minds/situation_json.py``) et la décision du témoin.

Usage (venv du dépôt) ::

    python kaggle/spike/prepare.py <run>/mind_traces.parquet kaggle/spike/data/situations_T129.jsonl
"""

import argparse
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

DOMAINS = ("time_use", "demand", "care", "allocation", "enrollment")
MIN_OPTIONS = 2


def eligible(situation: dict[str, Any], min_age: float) -> bool:
    """Délibération retenue par l'essai : au moins deux options présentées, délibérant d'au
    moins ``min_age`` ans."""
    return (
        len(situation["presented"]["options"]) >= MIN_OPTIONS
        and situation["percept"]["age_years"] >= min_age
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("traces", type=Path, help="mind_traces.parquet d'un run avec situations")
    parser.add_argument("out", type=Path, help="fichier JSONL de sortie")
    parser.add_argument("--per-domain", type=int, default=30)
    parser.add_argument("--seed", type=int, default=129)
    parser.add_argument("--min-age", type=float, default=6.0)
    args = parser.parse_args()

    rows = pq.read_table(args.traces).to_pylist()
    pool: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if not row["situation"]:
            raise SystemExit("situation vide : lancer le run avec output.collect.situations: true")
        situation = json.loads(row["situation"])
        if not eligible(situation, args.min_age):
            continue
        pool[row["domain"]].append({**row, "parsed": situation})

    rng = random.Random(args.seed)
    lines = []
    for domain in DOMAINS:
        candidates = sorted(
            pool[domain], key=lambda r: (r["step"], r["person_id"], r["member"] or "")
        )
        chosen = rng.sample(candidates, min(args.per_domain, len(candidates)))
        for row in sorted(chosen, key=lambda r: (r["step"], r["person_id"], r["member"] or "")):
            situation = row["parsed"]
            key = f"{domain}-{row['step']:03d}-{row['person_id']}-{row['member'] or 'self'}"
            lines.append(
                {
                    "id": key,
                    "run_id": row["run_id"],
                    "step": row["step"],
                    "domain": domain,
                    "decider": row["person_id"],
                    "member": row["member"],
                    "options": situation["presented"]["options"],
                    "status_quo": situation["presented"]["status_quo"],
                    "free_structure": bool(situation.get("free_structure", False)),
                    "witness": {"label": row["label"], "reason": row["reason"]},
                    "situation": row["situation"],
                    "sha256": hashlib.sha256(row["situation"].encode("utf-8")).hexdigest(),
                }
            )
        print(f"{domain} : {len(chosen)} tirées sur {len(candidates)}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n" for line in lines)
    args.out.write_bytes(text.encode("utf-8"))
    print(f"{len(lines)} situations : {args.out}")


if __name__ == "__main__":
    main()
