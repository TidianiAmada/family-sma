"""Mesures et critères de sortie de la phase 3 (feuille de route v3, section 5 ; ODD v2 SM18,
bloc E, *Mesures de fonctionnement* ; J102).

Lit un run de ``LLMMind`` enregistré sur le serveur (``run --mind llm --journal record``) et,
s'il a été repris, les runs coupés qui le précèdent dans sa chaîne de reprise (sorties des
sessions précédentes, avec l'``environment.json`` et le ``session.json`` du noyau Kaggle). Ne
relance rien, sauf le rejeu de contrôle.

Critères de sortie (feuille de route, phase 3) :

1. le run de la phase est complet : ``completed``, 240 pas (``--horizon``), ``LLMMind`` au
   père seul, enregistré par la commande ``record`` sur un serveur ;
2. les mesures sont enregistrées : délibérations avec appel, taux de sorties valides au premier
   essai, taux de repli, durée du run et requêtes par seconde, avec des comptes concordants
   entre ``run.json`` et ``llm_calls`` et la chaîne de reprise retrouvée entière.

Contrôle de la règle dure 8, hors des critères de la feuille de route mais bloquant : le run se
rejoue par la commande, sans serveur, et redonne ses tables au bit près.

Arrêts (question à l'auteur, ``CLAUDE.md``) : taux de repli au-delà de 1 % des délibérations
avec appel ; rejeu différent, en échec ou non fait (``--no-replay``, diagnostic seulement) d'un
run complet. Alertes : repli au-delà de 1 % dans un domaine, réponse inachevée, code modifié,
commit inconnu ou différent d'une session à l'autre ou au rejeu, chaîne incomplète, appels
d'une session illisibles, sources discordantes.

Usage ::

    python scripts/check_phase3.py <run> <résultats> [--sessions <répertoire> ...]
        [--horizon 240] [--no-replay]

``<run>`` : ``runs/run_id=<ULID>`` du dernier run de la chaîne ; ``--sessions`` : répertoires
où chercher les runs coupés. Écrit ``<résultats>/phase3_measures.json``. Code de sortie : 0 si
les critères tiennent sans arrêt ; 3 si un arrêt est demandé (les critères se lisent dans le
rapport) ; 1 si un critère est en écart, sans arrêt ; 2 pour une entrée absente, illisible, non
conforme ou d'un autre esprit.

``scripts/check_phase4.py`` et ``scripts/phase4_reading.py`` réutilisent ses fonctions (chaîne
de reprise, taux, rejeu, lecture des tables) : une modification demande de relancer aussi leurs
tests.
"""

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import yaml

from family_abm.core.errors import OutputError
from family_abm.inference.journal import FINISH_STOP
from family_abm.io.parquet import (
    RESOLVED_CONFIG,
    RUN_DIR_PREFIX,
    RUN_JSON,
    read_journal,
    read_run_json,
    run_id_of,
)
from family_abm.minds.llm_mind import LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION

ROOT = Path(__file__).resolve().parents[1]
HORIZON = 240  # mois du run de la phase 3 (feuille de route, phase 3)
FALLBACK_ALERT = 0.01  # seuil du taux de repli (CLAUDE.md ; ODD v2 SM18, bloc E)
PHASE3_MEMBERS = ["father"]  # le père seul sur LLMMind (phase 3 ; J101 (1))
PERCENTILE = 0.95
LLM_REASONS = (LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION)
MEASURES_FILE = "phase3_measures.json"
ENVIRONMENT_FILE = "environment.json"  # écrit par le noyau Kaggle, à côté de runs/
SESSION_FILE = "session.json"  # idem, à la fin de la session
OK, CRITERIA_FAILED, INPUT_ERROR, STOP_ASKED = 0, 1, 2, 3  # codes de sortie


class InputError(Exception):
    """Entrée absente, illisible, ou run d'un autre esprit : le script s'arrête (code 2)."""


# --- lecture


def read_meta(run: Path) -> dict[str, Any] | None:
    """``run.json`` d'un run ; None s'il n'y en a pas (arrêt brutal)."""
    if not (run / RUN_JSON).exists():
        return None
    try:
        return read_run_json(run)
    except OutputError as error:
        raise InputError(str(error)) from error


def _optional_json(path: Path) -> Any:
    """Fichier JSON du noyau (environnement, session) ; None s'il manque, son erreur s'il ne se
    lit pas : il renseigne les mesures sans les arrêter."""
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"illisible": f"{path} ({error})"}


def read_table(run: Path, name: str, columns: list[str] | None = None) -> list[dict[str, Any]]:
    path = run / f"{name}.parquet"
    try:
        rows: list[dict[str, Any]] = pq.read_table(path, columns=columns).to_pylist()
    except (OSError, ValueError) as error:  # ArrowInvalid est une ValueError
        raise InputError(f"{path} : table absente ou illisible ({error})") from error
    return rows


def find_run(run_id: str, search: Sequence[Path]) -> Path | None:
    """Le répertoire ``run_id=<run_id>`` sous les répertoires ``search`` ; None s'il n'y est
    pas. Deux copies du même run sont une erreur d'entrée."""
    name = RUN_DIR_PREFIX + run_id
    found = sorted({p.resolve() for root in search for p in root.rglob(name) if p.is_dir()})
    if len(found) > 1:
        raise InputError(f"run {run_id} trouvé plusieurs fois : {[str(p) for p in found]}")
    return found[0] if found else None


# --- chaîne de reprise


def _session(run_id: str, directory: Path | None, end: int | None) -> dict[str, Any]:
    """Une session de la chaîne, avant lecture de son ``run.json``."""
    root = None if directory is None else directory.parent.parent
    return {
        "run_id": run_id,
        "run_dir": None if directory is None else str(directory),
        "status": None,
        "failure": None,
        "duration_s": None,
        "first": None,  # pas relus avant le premier appel au serveur
        "end": end,  # pas achevés
        "journal_steps": None if directory is None else _journal_steps(directory),
        "server_calls": None,
        "calls_error": None,  # motif, si les appels de la session ne se lisent pas
        "calls_per_second": None,
        "commit": None,
        "environment": None if root is None else _optional_json(root / ENVIRONMENT_FILE),
        "session": None if root is None else _optional_json(root / SESSION_FILE),
        "problem": None,
    }


def _journal_steps(run: Path) -> int | None:
    try:
        return read_journal(run)[0]
    except OutputError:
        return None


def _server_calls(run: Path, first: int) -> int:
    """Appels envoyés au serveur pendant une session : ceux de sa propre table ``llm_calls``
    à partir du pas ``first``, pas en échec compris (les pas antérieurs sont relus). Lève
    ``InputError`` si la table manque ou ne se lit pas."""
    steps = read_table(run, "llm_calls", ["step"])
    return sum(1 for row in steps if row["step"] >= first)


def _read_session(directory: Path | None, entry: dict[str, Any]) -> dict[str, Any] | None:
    """``run.json`` d'un run de la chaîne ; None, avec son motif dans ``entry``, s'il est
    introuvable, absent ou illisible."""
    if directory is None:
        entry["problem"] = "run introuvable"
        return None
    try:
        found = read_meta(directory)
    except InputError as error:
        entry["problem"] = str(error)
        return None
    if found is None:
        entry["problem"] = "pas de run.json (arrêt brutal)"
    return found


def sessions(
    run: Path, meta: dict[str, Any], search: Sequence[Path]
) -> tuple[list[dict[str, Any]], bool]:
    """Runs de la chaîne de reprise, du premier au dernier, et vrai si elle est retrouvée
    entière, chaque run avec son ``run.json``. Un run introuvable, sans ``run.json`` ou au
    ``run.json`` illisible arrête la remontée, avec son motif (``problem``)."""
    chain: list[dict[str, Any]] = []
    seen: set[str] = set()
    directory: Path | None = run
    run_id, end = meta["run_id"], meta["n_steps"]
    found: dict[str, Any] | None = meta
    while True:
        if run_id in seen:
            raise InputError(f"cycle dans la chaîne de reprise : {run_id}")
        seen.add(run_id)
        entry = _session(run_id, directory, end)
        chain.append(entry)
        if directory != run:
            found = _read_session(directory, entry)
        if found is None or directory is None:
            chain.reverse()
            return chain, False
        resumed = (found.get("inference") or {}).get("resumed_from")
        failure = found.get("failure")
        first = 0 if resumed is None else resumed["steps"]
        environment = entry["environment"] if isinstance(entry["environment"], dict) else {}
        entry |= {
            "status": found["status"],
            "failure": failure.get("type") if isinstance(failure, dict) else None,
            "duration_s": found["duration_s"],
            "first": first,
            "commit": found.get("git_commit") or environment.get("code_commit"),
        }
        try:
            entry["server_calls"] = _server_calls(directory, first)
        except InputError as error:
            entry["calls_error"] = str(error)
        if entry["server_calls"] is not None and found["duration_s"]:
            entry["calls_per_second"] = entry["server_calls"] / found["duration_s"]
        if resumed is None:
            chain.reverse()
            return chain, True
        run_id, end = resumed["run_id"], resumed["steps"]
        directory = find_run(run_id, search)


# --- mesures


def deliberations(meta: dict[str, Any]) -> tuple[Counter[str], dict[str, Counter[str]]]:
    """Raisons des délibérations de ``LLMMind`` dans le compte de ``run.json``, en tout et par
    domaine ; celles du témoin n'y entrent pas."""
    total: Counter[str] = Counter()
    by_domain: dict[str, Counter[str]] = {}
    for domain, summary in meta["deliberation"].items():
        reasons = Counter({r: summary["reasons"].get(r, 0) for r in LLM_REASONS})
        if sum(reasons.values()):
            by_domain[domain] = reasons
            total.update(reasons)
    return total, by_domain


def rates(reasons: Counter[str], attempts: Counter[int], retries: int) -> dict[str, Any]:
    """Délibérations avec appel, sorties valides au premier essai, reprises et replis, à partir
    des raisons (``run.json``) et des essais (``llm_calls``) d'un même ensemble de
    délibérations, ``retries`` reprises au plus après une sortie invalide (SM18). Une
    délibération a un second essai si et seulement si son premier est invalide ; un repli a
    épuisé ses reprises. ``consistent`` : un premier essai par délibération avec appel, au moins
    autant de derniers essais que de replis, aucun essai au-delà du dernier."""
    total = sum(reasons.values())
    with_call = reasons[LLM_CHOICE] + reasons[RULE_FALLBACK]
    fallbacks, second = reasons[RULE_FALLBACK], attempts[2]
    consistent = (
        attempts[1] == with_call
        and attempts[retries + 1] >= fallbacks
        and set(attempts) <= set(range(1, retries + 2))
    )
    return {
        "deliberations": total,
        "single_option": reasons[SINGLE_OPTION],
        "with_call": with_call,
        "first_attempt_valid": with_call - second,
        "retried_then_valid": second - fallbacks,
        "fallbacks": fallbacks,
        "first_attempt_valid_rate": (with_call - second) / with_call if with_call else None,
        "fallback_rate": fallbacks / with_call if with_call else None,
        "fallback_rate_all": fallbacks / total if total else None,
        "consistent": consistent,
    }


def distribution(values: Sequence[float]) -> dict[str, float | None]:
    """Moyenne, médiane, 95ᵉ centile (rang le plus proche), maximum et somme."""
    if not values:
        return {"mean": None, "median": None, "p95": None, "max": None, "sum": None}
    ordered = sorted(values)
    rank = math.ceil(PERCENTILE * len(ordered)) - 1
    return {
        "mean": statistics.fmean(ordered),
        "median": statistics.median(ordered),
        "p95": ordered[rank],
        "max": ordered[-1],
        "sum": math.fsum(ordered),
    }


def trace_counts(run: Path) -> dict[str, Any] | None:
    """Erreurs de lecture par type (essais 1 et 2) et replis sur un statu quo à deux niveaux,
    dans les traces de ``LLMMind`` ; None si les traces ne sont pas collectées."""
    if not (run / "mind_traces.parquet").is_file():
        return None
    faults: Counter[str] = Counter()
    two_levels = seen = 0
    for trace in read_table(run, "mind_traces", ["reason", "detail"]):
        if trace["reason"] not in (LLM_CHOICE, RULE_FALLBACK):
            continue
        seen += 1
        detail = json.loads(trace["detail"])
        faults.update(fault for fault in detail["faults"] if fault is not None)
        if trace["reason"] == RULE_FALLBACK:
            two_levels += len(set(detail["status_quo"])) > 1
    if not seen:
        return None
    return {"faults": dict(sorted(faults.items())), "fallbacks_on_two_level_status_quo": two_levels}


def _sum_known(values: Sequence[Any], whole: bool) -> float | None:
    """Somme d'une valeur de toute la chaîne ; None si la chaîne ou une valeur manque."""
    if not whole or any(value is None for value in values):
        return None
    return math.fsum(values)


def measures(
    meta: dict[str, Any],
    calls: list[dict[str, Any]],
    chain: list[dict[str, Any]],
    whole: bool,
    traces: dict[str, Any] | None,
    retries: int,
) -> dict[str, Any]:
    """Mesures de fonctionnement du run (SM18, bloc E)."""
    reasons, reasons_by_domain = deliberations(meta)
    attempts: Counter[int] = Counter(call["attempt"] for call in calls)
    by_domain_attempts: dict[str, Counter[int]] = {}
    for call in calls:
        by_domain_attempts.setdefault(call["domain"], Counter())[call["attempt"]] += 1
    duration = _sum_known([entry["duration_s"] for entry in chain], whole)
    server_calls = _sum_known([entry["server_calls"] for entry in chain], whole)
    sessions_s = [
        entry["session"].get("total_s") if isinstance(entry["session"], dict) else None
        for entry in chain
    ]
    finish = Counter(call["finish_reason"] for call in calls)
    tokens = [call["prompt_tokens"] + call["completion_tokens"] for call in calls]
    return {
        **rates(reasons, attempts, retries),
        "by_domain": {
            domain: rates(counted, by_domain_attempts.get(domain, Counter()), retries)
            for domain, counted in reasons_by_domain.items()
        },
        "traces": traces,
        "calls": len(calls),
        "calls_per_step": len(calls) / meta["n_steps"] if meta["n_steps"] else None,
        "server_calls": None if server_calls is None else int(server_calls),
        "duration_s": duration,
        "calls_per_second": server_calls / duration if server_calls and duration else None,
        "sessions": len(chain),
        "sessions_s": _sum_known(sessions_s, whole),
        "latency_s": distribution([call["latency_s"] for call in calls]),
        "prompt_tokens": distribution([float(call["prompt_tokens"]) for call in calls]),
        "completion_tokens": distribution([float(call["completion_tokens"]) for call in calls]),
        "context_tokens_max": max(tokens) if tokens else None,
        "finish_reasons": dict(sorted(finish.items())),
    }


# --- critères, arrêts et alertes


def criteria(
    meta: dict[str, Any], members: list[str], found: dict[str, Any], whole: bool, horizon: int
) -> dict[str, bool]:
    """Les deux critères de sortie de la phase 3 (feuille de route ; SM18, bloc E)."""
    inference = meta.get("inference") or {}
    complete = (
        meta["status"] == "completed"
        and meta["n_steps"] == horizon
        and meta["horizon_months"] == horizon
        and inference.get("journal") == "record"
        and inference.get("infrastructure") is not None
        and members == PHASE3_MEMBERS
    )
    keys = ("first_attempt_valid_rate", "fallback_rate", "duration_s", "calls_per_second")
    recorded = whole and found["consistent"] and all(found[key] is not None for key in keys)
    return {"complete": complete, "measures_recorded": recorded}


def warnings(
    meta: dict[str, Any],
    members: list[str],
    found: dict[str, Any],
    chain: list[dict[str, Any]],
    expected_members: list[str] | None = PHASE3_MEMBERS,
) -> tuple[list[str], list[str]]:
    """Arrêts (question à l'auteur) et alertes, sans effet sur les critères.
    ``expected_members`` : désignation attendue, dont l'écart donne une alerte (None : aucune)."""
    stops: list[str] = []
    alerts: list[str] = []
    rate = found["fallback_rate"]
    if rate is not None and rate > FALLBACK_ALERT:
        share = f"{found['fallbacks']} sur {found['with_call']}"
        stops.append(f"taux de repli {rate:.2%} ({share}) au-delà de {FALLBACK_ALERT:.0%}")
    for domain, counted in found["by_domain"].items():
        if counted["fallback_rate"] is not None and counted["fallback_rate"] > FALLBACK_ALERT:
            alerts.append(f"{domain} : taux de repli {counted['fallback_rate']:.2%}")
    if set(found["finish_reasons"]) - {FINISH_STOP}:
        alerts.append(f"réponses inachevées : {found['finish_reasons']}")
    if meta.get("git_dirty"):
        alerts.append("code modifié au moment du run (git_dirty)")
    commits = {entry["commit"] for entry in chain}
    if None in commits:
        alerts.append("commit du code inconnu pour une session")
    if len(commits - {None}) > 1:
        alerts.append(f"commits différents d'une session à l'autre : {sorted(commits - {None})}")
    if expected_members is not None and members != expected_members:
        alerts.append(f"LLMMind donné à {members}, et non à {expected_members}")
    if (meta.get("inference") or {}).get("infrastructure") is None:
        alerts.append("run hors de la commande record : pas de réglages d'infrastructure")
    for entry in chain:
        if entry["problem"] is not None:
            alerts.append(f"chaîne de reprise incomplète, {entry['run_id']} : {entry['problem']}")
        if entry["calls_error"] is not None:
            alerts.append(f"appels inconnus pour {entry['run_id']} : {entry['calls_error']}")
    if not found["consistent"]:
        alerts.append("comptes de run.json et de llm_calls discordants")
    return stops, alerts


def measure(run: Path, search: Sequence[Path], horizon: int = HORIZON) -> dict[str, Any]:
    """Mesures du run ``run`` et de sa chaîne de reprise, critères, arrêts et alertes, sans le
    rejeu. Lève ``InputError`` pour une entrée absente, illisible, non conforme (champ absent
    ou d'un autre type) ou d'un autre esprit."""
    try:
        return _measure(run, search, horizon)
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise InputError(
            f"{run} : run.json, configuration ou traces non conformes ({error!r})"
        ) from error


def _measure(run: Path, search: Sequence[Path], horizon: int) -> dict[str, Any]:
    meta = read_meta(run)
    if meta is None:
        raise InputError(f"{run} : pas de {RUN_JSON}")
    if meta.get("mind") != "llm":
        raise InputError(f"{run} : run de l'esprit {meta.get('mind')!r}, et non de LLMMind")
    try:
        run_id_of(run)
        resolved = yaml.safe_load((run / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    except (OutputError, OSError, yaml.YAMLError) as error:
        raise InputError(f"{run} : {error}") from error
    members = resolved["household"]["stylized"].get("llm_members")
    if members is None:
        raise InputError(f"{run} : household.stylized.llm_members absent (run antérieur à T-130)")
    calls = read_table(run, "llm_calls")
    chain, whole = sessions(run, meta, search)
    found = measures(meta, calls, chain, whole, trace_counts(run), resolved["inference"]["retries"])
    stops, alerts = warnings(meta, members, found, chain)
    inference = meta.get("inference") or {}
    sampling = ("temperature", "top_p", "top_k", "max_tokens", "thinking", "retries")
    return {
        "run": {
            "run_dir": str(run),
            "run_id": meta["run_id"],
            "status": meta["status"],
            "failure": meta.get("failure"),
            "n_steps": meta["n_steps"],
            "horizon_months": meta["horizon_months"],
            "seed": meta["seed"],
            "regime": meta["regime"],
            "illustrative": meta.get("illustrative"),
            "config_hash": meta["config_hash"],
            "git_commit": meta.get("git_commit"),
            "git_dirty": meta.get("git_dirty"),
            "model": inference.get("model"),
            "revision": inference.get("revision"),
            "journal": inference.get("journal"),
            "sampling": {key: resolved["inference"].get(key) for key in sampling},
            "llm_members": members,
            "choice_set": resolved["household"]["allocation"]["choice_set"],
            "infrastructure": inference.get("infrastructure"),
            "active_hypotheses_hash": inference.get("active_hypotheses_hash"),
        },
        "sessions": chain,
        "chain_complete": whole,
        "measures": found,
        "criteria": criteria(meta, members, found, whole, horizon),
        "stops": stops,
        "alerts": alerts,
    }


# --- rejeu de contrôle (règle dure 8)


def differing_tables(first: Path, second: Path) -> list[str]:
    """Tables de ``first`` absentes de ``second`` ou différentes, hors ``run_id`` (même
    comparaison que ``scripts/check_phase2.py``)."""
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


def replay(run: Path, out: Path) -> dict[str, Any]:
    """Rejoue ``run`` par la commande, sans serveur, et compare les tables, l'empreinte de la
    configuration, le compte des délibérations et le run source."""
    command = [sys.executable, "-m", "family_abm", "run", "--mind", "llm", "--journal", "replay"]
    command += ["--source", str(run), "--out", str(out)]
    utf8 = os.environ | {"PYTHONIOENCODING": "utf-8"}  # la console Windows n'est pas en UTF-8
    start = time.perf_counter()
    done = subprocess.run(
        command,
        cwd=ROOT,
        env=utf8,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    result: dict[str, Any] = {"exit": done.returncode, "duration_s": time.perf_counter() - start}
    runs = sorted((out / "runs").iterdir()) if (out / "runs").is_dir() else []
    if done.returncode != 0 or len(runs) != 1:
        return result | {"error": done.stderr[-2000:], "identical": False}
    source, replayed = read_run_json(run), read_run_json(runs[0])
    differing = differing_tables(run, runs[0])
    same = {
        "config_hash": source["config_hash"] == replayed["config_hash"],
        "deliberation": source["deliberation"] == replayed["deliberation"],
        "source_run_id": replayed["inference"]["source_run_id"] == source["run_id"],
    }
    return result | {
        "replayed_run": str(runs[0]),
        "differing_tables": differing,
        "same": same,
        "code_commit": replayed.get("git_commit"),
        "code_dirty": replayed.get("git_dirty"),
        "identical": replayed["status"] == "completed" and not differing and all(same.values()),
    }


def replay_warnings(report: dict[str, Any]) -> None:
    """Arrêt si le rejeu d'un run complet diffère, échoue ou n'est pas fait (``--no-replay``) ;
    alertes s'il tourne sur un autre commit que le run ou sur un code modifié, ou si le run,
    incomplet, ne se rejoue pas."""
    done = report["replay"]
    if done is None:
        if report["run"]["status"] == "completed":
            report["stops"].append("rejeu de contrôle non fait (règle dure 8)")
        else:
            report["alerts"].append("rejeu de contrôle non fait : run incomplet")
        return
    if not done["identical"]:
        report["stops"].append("rejeu différent ou en échec (règle dure 8)")
    commits = {entry["commit"] for entry in report["sessions"]} - {None}
    if done.get("code_commit") is not None and commits and done["code_commit"] not in commits:
        report["alerts"].append("rejeu sur un autre commit que celui du run")
    if done.get("code_dirty"):
        report["alerts"].append("rejeu sur un code modifié (git_dirty)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", type=Path, help="runs/run_id=<ULID> du dernier run de la chaîne")
    parser.add_argument("out", type=Path, help="répertoire des résultats de la mesure")
    parser.add_argument("--sessions", type=Path, nargs="*", default=[], help="runs coupés")
    parser.add_argument("--horizon", type=int, default=HORIZON, help="pas attendus")
    parser.add_argument(
        "--no-replay", action="store_true", help="sans le rejeu (diagnostic : arrêt)"
    )
    args = parser.parse_args(argv)
    run, out = args.run.resolve(), args.out.resolve()  # le rejeu part d'un autre répertoire
    replayed_dir = out / "replayed"
    if not args.no_replay and replayed_dir.exists():
        print(f"{replayed_dir} existe déjà : autre répertoire de résultats", file=sys.stderr)
        return INPUT_ERROR
    search = [run.parent, *(path.resolve() for path in args.sessions)]
    try:
        report = measure(run, search, args.horizon)
    except InputError as error:
        print(f"entrée refusée : {error}", file=sys.stderr)
        return INPUT_ERROR
    out.mkdir(parents=True, exist_ok=True)
    completed = report["run"]["status"] == "completed"
    report["replay"] = None if args.no_replay or not completed else replay(run, replayed_dir)
    replay_warnings(report)
    text = json.dumps(report, ensure_ascii=False, indent=1)
    (out / MEASURES_FILE).write_bytes(text.encode())
    for alert in report["alerts"]:
        print(f"alerte : {alert}")
    for stop in report["stops"]:
        print(f"arrêt, question à l'auteur : {stop}")
    green = all(report["criteria"].values())
    print(f"critères de sortie de la phase 3 : {'verts' if green else 'en écart'}")
    if report["stops"]:
        return STOP_ASKED
    return OK if green else CRITERIA_FAILED


if __name__ == "__main__":
    sys.exit(main())
