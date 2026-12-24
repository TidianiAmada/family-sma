"""T-129 : délibérations par domaine d'un run, et celles qu'un modèle de langage recevrait (J91).

Compte, dans la table ``mind_traces`` de chaque run, les délibérations par domaine, et parmi
elles celles que l'essai retient (``prepare.eligible`` : au moins deux options présentées,
délibérant d'au moins 6 ans). Ces comptes entrent dans la formule, déclarée d'avance, qui
extrapole le coût d'un run (protocole ``docs/essais/essai_llm_T129.md``, §7, mesure 8).

Usage (venv du dépôt) ::

    python kaggle/spike/count.py <run> [<run> ...] \\
        --out kaggle/spike/data/deliberations_T129.json
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from prepare import DOMAINS, MIN_OPTIONS, eligible

RUN_KEYS = ("run_id", "seed", "regime", "horizon_months", "git_commit", "git_dirty", "mind")


def count(run: Path, min_age: float) -> dict[str, object]:
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    rows = pq.read_table(run / "mind_traces.parquet", columns=["domain", "situation"]).to_pylist()
    if any(not row["situation"] for row in rows):
        raise SystemExit(f"situation vide dans {run} : output.collect.situations: true")
    total = Counter(row["domain"] for row in rows)
    kept = Counter(row["domain"] for row in rows if eligible(json.loads(row["situation"]), min_age))
    return {
        **{key: meta[key] for key in RUN_KEYS},
        "deliberations": {d: total[d] for d in DOMAINS},
        "eligible": {d: kept[d] for d in DOMAINS},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("runs", type=Path, nargs="+", help="dossiers runs/run_id=...")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--min-age", type=float, default=6.0)
    args = parser.parse_args()
    result = {
        "filters": {"min_options": MIN_OPTIONS, "min_age": args.min_age},
        "runs": [count(run, args.min_age) for run in args.runs],
    }
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    args.out.write_bytes(text.encode("utf-8"))
    print(text)


if __name__ == "__main__":
    main()
