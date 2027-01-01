"""Critères de sortie de la phase 2 (feuille de route v3, section 5 ; J100).

Pour chaque graine et chaque régime : un run de ``LLMMind`` sur le LLM simulé, enregistré par
l'interface Python, puis rejoué par la commande ``run --mind llm --journal replay --source``,
sans serveur. La configuration passe par ``run_config(mind=llm)``, comme pour la commande
``record`` (T-130), sur une copie de ``config/`` en bras A de M2 (``choice_set: reference`` ;
J99 (2)), avec ``LLMMind`` pour les six membres, comme à la porte (J100), quelle que soit la
désignation de la configuration (le père seul en phase 3, les six depuis T-135 ; J112 (2)).

Critères :

1. le run de 240 mois est complet (``completed``, invariants vérifiés à chaque pas) ;
2. le rejeu se termine sans erreur et redonne toutes les tables au bit près (hors ``run_id``),
   avec la même empreinte de configuration et les mêmes comptes de délibérations ;
3. des sorties invalides donnent des reprises puis des replis sur le témoin, et chaque repli
   est journalisé : deux appels (essais 1 et 2) dans ``llm_calls``, deux erreurs dans la trace,
   la trace du témoin imbriquée, un plan adopté.

Le LLM simulé répond d'après le schéma de chaque requête : une option tirée de sa graine, et
une réponse qui n'est pas du JSON pour une graine sur sept. Le taux de repli qui en résulte
(environ 1/49 des délibérations avec appel) tient au LLM simulé, non à un modèle.

Usage ::

    python scripts/check_phase2.py <résultats> [--seeds 1000-1004]
        [--regimes monthly on_trigger] [--config config]

Écrit ``<résultats>/phase2_check.json``. Code de sortie : 0 si les trois critères tiennent
pour chaque run, 1 sinon.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import yaml

from family_abm.core.types import DeliberationRegime, MindKind
from family_abm.inference.journal import LLMRequest
from family_abm.inference.mock import ScriptedLLM
from family_abm.model.runner import Record, run_config, run_one

# Comportement du LLM simulé de la porte, et non paramètres du modèle.
INVALID_EVERY = 7  # une graine sur sept : réponse qui n'est pas du JSON
INVALID_ANSWER = "Je ne sais pas."
REASON = "Raison simulée."
FALLBACK_FAULTS = ["not_json", "not_json"]
RETRY_FAULTS = ["not_json", None]
ROOT = Path(__file__).resolve().parents[1]


def answer(request: LLMRequest) -> str:
    """Réponse du LLM simulé : invalide pour une graine sur sept, sinon une option par clé."""
    if request.seed % INVALID_EVERY == 0:
        return INVALID_ANSWER
    if request.response_schema is None:
        raise ValueError("requête sans schéma de sortie")
    keys = list(json.loads(request.response_schema)["properties"].items())
    content: dict[str, str] = {keys[0][0]: REASON}
    for rank, (key, schema) in enumerate(keys[1:]):
        options = schema["enum"]
        content[key] = options[(request.seed + rank) % len(options)]
    return json.dumps(content, ensure_ascii=False)


FREE_CHOICE_SET, REFERENCE_CHOICE_SET = "choice_set: free", "choice_set: reference"
# la désignation, une liste en style flux sur une ligne : « llm_members: [father, mother] »
LLM_MEMBERS_LINE = re.compile(r"^( *)llm_members: \[[^\]\n]*\]", re.MULTILINE)


def arm_a_config(source: Path, into: Path) -> Path:
    """Copie de ``source`` en bras A de M2, avec ``LLMMind`` pour tous les membres (J100).

    Raises
    ------
    ValueError
        Ligne ``choice_set: free`` ou ligne ``llm_members: [...]`` absente ou en double ;
        désignation copiée qui n'est pas celle des membres.
    """
    config = into / "config"
    if config.exists():
        shutil.rmtree(config)
    shutil.copytree(source, config)
    household = config / "household.yaml"
    text = household.read_bytes().decode()
    members = [member["key"] for member in yaml.safe_load(text)["stylized"]["members"]]
    if text.count(FREE_CHOICE_SET) != 1:
        raise ValueError(f"{household} : {FREE_CHOICE_SET} attendu une fois")
    text = text.replace(FREE_CHOICE_SET, REFERENCE_CHOICE_SET)
    # la désignation de la configuration (le père seul en phase 3, les six depuis T-135)
    designation = f"llm_members: [{', '.join(members)}]"
    text, found = LLM_MEMBERS_LINE.subn(lambda line: line[1] + designation, text)
    if found != 1:
        raise ValueError(f"{household} : llm_members: [...] attendu une fois, trouvé {found}")
    if yaml.safe_load(text)["stylized"]["llm_members"] != members:
        raise ValueError(f"{household} : désignation copiée autre que {members}")
    household.write_bytes(text.encode())
    return config


def differing_tables(first: Path, second: Path) -> list[str]:
    """Tables de ``first`` absentes de ``second`` ou différentes, hors ``run_id``."""
    differing = []
    for path in sorted(first.glob("*.parquet")):
        other = second / path.name
        if not other.is_file():
            differing.append(path.stem)
            continue
        a = pq.read_table(path).drop_columns(["run_id"])
        b = pq.read_table(other).drop_columns(["run_id"])
        if not a.equals(b):
            differing.append(path.stem)
    extra = {p.name for p in second.glob("*.parquet")} - {p.name for p in first.glob("*.parquet")}
    return differing + sorted(Path(name).stem for name in extra)


def audit(run: Path) -> dict[str, Any]:
    """Reprises et replis d'un run, lus dans ``mind_traces``, ``llm_calls`` et ``plans``."""
    traces = pq.read_table(run / "mind_traces.parquet").to_pylist()
    calls = pq.read_table(run / "llm_calls.parquet").to_pylist()
    plans = pq.read_table(run / "plans.parquet").to_pylist()
    attempts: dict[tuple[Any, ...], list[int]] = {}
    for call in calls:
        key = (call["step"], call["person_id"], call["domain"], call["member"])
        attempts.setdefault(key, []).append(call["attempt"])
    adopted = {(p["step"], p["person_id"], p["domain"], p["member"]) for p in plans}
    reasons: Counter[str] = Counter()
    retried = journaled = incomplete = two_levels = 0
    for trace in traces:
        reasons[trace["reason"]] += 1
        detail = json.loads(trace["detail"])
        key = (trace["step"], trace["person_id"], trace["domain"], trace["member"])
        if trace["reason"] == "llm_choice" and detail["faults"] == RETRY_FAULTS:
            retried += 1
        if trace["reason"] == "rule_fallback":
            complete = (
                detail["faults"] == FALLBACK_FAULTS
                and attempts.get(key) == [1, 2]
                and detail["fallback"] is not None
                and key in adopted
            )
            journaled += complete
            incomplete += not complete
            two_levels += len(set(detail["status_quo"])) > 1
    with_call = reasons["llm_choice"] + reasons["rule_fallback"]
    return {
        "traces": len(traces),
        "reasons": dict(reasons),
        "llm_calls": len(calls),
        "retried_then_valid": retried,
        "fallbacks_journaled": journaled,
        "fallbacks_incomplete": incomplete,
        "fallbacks_on_two_level_status_quo": two_levels,
        "fallback_rate_with_call": reasons["rule_fallback"] / with_call if with_call else None,
    }


def check(config_dir: Path, out: Path, seed: int, regime: DeliberationRegime) -> dict[str, Any]:
    """Enregistre puis rejoue un run, et rend ce qu'en disent les trois critères."""
    label = f"{seed}-{regime.value}"
    config = run_config(
        config_dir, seed=seed, regime=regime, out=out / "recorded" / label, mind=MindKind.LLM
    )
    start = time.perf_counter()
    recorded = run_one(
        config, Path(config.output.dir), mind=MindKind.LLM, journal=Record(ScriptedLLM(rule=answer))
    )
    recorded_s = time.perf_counter() - start
    replay_out = out / "replayed" / label
    command = [
        sys.executable,
        "-m",
        "family_abm",
        "run",
        "--mind",
        "llm",
        "--journal",
        "replay",
        "--source",
        str(recorded.run_dir),
        "--out",
        str(replay_out),
    ]
    start = time.perf_counter()
    utf8 = os.environ | {"PYTHONIOENCODING": "utf-8"}  # la console Windows n'est pas en UTF-8
    done = subprocess.run(
        command, cwd=ROOT, env=utf8, capture_output=True, text=True, encoding="utf-8"
    )
    replayed_s = time.perf_counter() - start
    runs = sorted((replay_out / "runs").iterdir()) if (replay_out / "runs").is_dir() else []
    meta = json.loads((recorded.run_dir / "run.json").read_text(encoding="utf-8"))
    result: dict[str, Any] = {
        "seed": seed,
        "regime": regime.value,
        "recorded_run": str(recorded.run_dir),
        "recorded": {
            "status": recorded.status,
            "n_steps": recorded.n_steps,
            "duration_s": round(recorded_s, 1),
        },
        "replay_exit": done.returncode,
        "replay_duration_s": round(replayed_s, 1),
    }
    if done.returncode != 0 or len(runs) != 1:
        result |= {"replay_error": done.stderr[-2000:], "criteria": [False, False, False]}
        return result
    (replayed,) = runs
    replayed_meta = json.loads((replayed / "run.json").read_text(encoding="utf-8"))
    differing = differing_tables(recorded.run_dir, replayed)
    found = audit(recorded.run_dir)
    result |= {
        "replayed_run": str(replayed),
        "replayed": {"status": replayed_meta["status"], "n_steps": replayed_meta["n_steps"]},
        "tables": len(list(recorded.run_dir.glob("*.parquet"))),
        "differing_tables": differing,
        "same_config_hash": meta["config_hash"] == replayed_meta["config_hash"],
        "same_deliberation_counts": meta["deliberation"] == replayed_meta["deliberation"],
        "source_run_id": replayed_meta["inference"]["source_run_id"],
        "audit": found,
    }
    result["criteria"] = [
        recorded.status == "completed" and recorded.n_steps == config.horizon_months,
        replayed_meta["status"] == "completed"
        and not differing
        and result["same_config_hash"]
        and result["same_deliberation_counts"]
        and result["source_run_id"] == recorded.run_id,
        found["retried_then_valid"] > 0
        and found["fallbacks_journaled"] > 0
        and found["fallbacks_incomplete"] == 0,
    ]
    return result


def _seeds(text: str) -> range:
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path, help="répertoire des résultats de la vérification")
    parser.add_argument("--seeds", type=_seeds, default=_seeds("1000-1004"))
    parser.add_argument(
        "--regimes",
        nargs="+",
        default=["monthly", "on_trigger"],
        choices=[regime.value for regime in DeliberationRegime],
    )
    parser.add_argument("--config", type=Path, default=ROOT / "config")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    config_dir = arm_a_config(args.config, args.out)
    results = []
    for regime in (DeliberationRegime(value) for value in args.regimes):
        for seed in args.seeds:
            result = check(config_dir, args.out, seed, regime)
            results.append(result)
            print(f"{seed} {regime.value} : critères {result['criteria']}", flush=True)
    report = {"runs": results, "all_criteria": all(all(r["criteria"]) for r in results)}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    (args.out / "phase2_check.json").write_bytes(text.encode())
    print(f"critères de sortie de la phase 2 : {'verts' if report['all_criteria'] else 'en écart'}")
    return 0 if report["all_criteria"] else 1


if __name__ == "__main__":
    sys.exit(main())
