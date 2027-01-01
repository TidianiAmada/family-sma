"""Mesures et critères de la phase 4 (feuille de route v3, sections 5 et 9 ; ODD v2 SM18,
bloc E, *Mesures de la phase 4* ; J111 ⚑ (m), (n) ; J113).

Mode ``first`` : le premier run de T-139, les six membres sur ``LLMMind`` sous « chef
arbitre », sans négociation, enregistré sur le serveur (``run --mind llm --journal record``),
et les runs coupés qui le précèdent dans sa chaîne de reprise. Ne relance rien, sauf le rejeu
de contrôle.

- *Conditions du run* (déclarées, J113) : ``completed`` à l'horizon attendu, graine 42, régime
  ``monthly``, bras A de M2, ``LLMMind`` aux six membres, commande ``record`` (réglages
  d'infrastructure dans ``run.json``), borne de concurrence de 8, aucune hypothèse active. Le
  commit, l'échantillonnage et la collecte sont recopiés dans le rapport, pour comparaison.
- *Mesures* : celles du bloc E de la phase 3 (``scripts/check_phase3.py``), en tout, par
  domaine et par délibérant, avec les raisons de fin et le plus long contexte par domaine ;
  débit de chaque session et appels en vol en moyenne ; taille des
  lots d'appels et latence par taille ; relevés du journal du serveur (``vllm.log``) ; part
  des délibérations d'allocation dont toutes les options présentées ont la même projection
  (J111 (n)).
- *Critères de sortie calculables dès ce run* (J111 (m)) : (1) invariants I1 à I7 vérifiés à
  chaque pas ; (2) marges de ``nta_transfer_matrix`` égales, par personne et par année, aux
  transferts intra-ménage de ``nta_person_steps``, à la tolérance de I3 à I5 cumulée sur
  l'année. (2) est vrai par construction de la mesure NTA : il vérifie l'agrégation annuelle
  et l'écriture des tables ; (1) n'en rapproche du Ledger que le net par personne (I3, I5).

Contrôle de la règle dure 8, bloquant : le run se rejoue par la commande, sans serveur, et
redonne ses tables au bit près.

Arrêts (question à l'auteur) : taux de repli au-delà de 1 % des délibérations avec appel, en
tout ; rejeu différent, en échec ou non fait d'un run complet ; run en échec ; (2) en écart,
défaut de mesure à lever avant les runs des règles. Alertes : celles de la phase 3, et un taux
de repli au-delà de 1 % pour un délibérant, des réponses inachevées dans un domaine, des
hypothèses actives, un run non illustratif, un journal du serveur absent, sans relevé au
format attendu ou sans relevé occupé, une charge de session inconnue, aucune marge comparée.

Le mode des runs des trois règles (critères (0), (3), (4), (6)) s'ajoutera avec T-136, T-137
et T-149, avant tout run des règles.

Usage ::

    python scripts/check_phase4.py first <run> <résultats> [--sessions <répertoire> ...]
        [--horizon 240] [--no-replay]

Écrit ``<résultats>/phase4_first_measures.json``. Code de sortie : 0 si les critères tiennent
sans arrêt ; 3 si un arrêt est demandé ; 1 si un critère est en écart, sans arrêt ; 2 pour une
entrée absente, illisible, non conforme ou d'un autre esprit.
"""

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

HERE = str(Path(__file__).resolve().parent)  # check_phase3, son voisin
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import check_phase3 as phase3  # noqa: E402

from family_abm.core.errors import OutputError  # noqa: E402
from family_abm.core.types import MONTHS_PER_YEAR  # noqa: E402
from family_abm.inference.journal import FINISH_STOP  # noqa: E402
from family_abm.io.parquet import RESOLVED_CONFIG, run_id_of  # noqa: E402
from family_abm.nta.invariants import RELATIVE_TOLERANCE  # noqa: E402

InputError = phase3.InputError
HORIZON = phase3.HORIZON
# conditions du premier run, déclarées avant lui (J113 ; ODD v2 SM18, bloc E, phase 4)
FIRST_RUN = {"seed": 42, "regime": "monthly", "choice_set": "reference", "max_concurrency": 8}
FALLBACK_ALERT = phase3.FALLBACK_ALERT
MEASURES_FILE = "phase4_first_measures.json"
SERVER_LOG = "vllm.log"  # journal du serveur, exporté par le noyau Kaggle à côté de runs/
# ligne de statistiques de vLLM 0.8.5 (moteur V0, metrics.py), environ toutes les 5 s
STATS = re.compile(
    r"Avg prompt throughput: (?P<prompt>[\d.]+) tokens/s, "
    r"Avg generation throughput: (?P<generation>[\d.]+) tokens/s, "
    r"Running: (?P<running>\d+) reqs, Swapped: (?P<swapped>\d+) reqs, "
    r"Pending: (?P<pending>\d+) reqs, GPU KV cache usage: (?P<kv>[\d.]+)%"
)
OK, CRITERIA_FAILED, INPUT_ERROR, STOP_ASKED = (
    phase3.OK,
    phase3.CRITERIA_FAILED,
    phase3.INPUT_ERROR,
    phase3.STOP_ASKED,
)


def read_table(run: Path, name: str, columns: list[str] | None = None) -> list[dict[str, Any]]:
    return phase3.read_table(run, name, columns)


# --- par délibérant


def by_deliberant(
    traces: list[dict[str, Any]], calls: list[dict[str, Any]], retries: int
) -> dict[str, Any]:
    """Mesures du bloc E par délibérant (``person_id``) : raisons lues dans ``mind_traces``,
    essais dans ``llm_calls`` ; ``run.json`` ne compte que par domaine."""
    reasons: dict[str, Counter[str]] = defaultdict(Counter)
    for trace in traces:
        if trace["mind"] == "llm":
            reasons[trace["person_id"]][trace["reason"]] += 1
    attempts: dict[str, Counter[int]] = defaultdict(Counter)
    for call in calls:
        attempts[call["person_id"]][call["attempt"]] += 1
    people = sorted(set(reasons) | set(attempts))
    return {person: phase3.rates(reasons[person], attempts[person], retries) for person in people}


def completions_by_domain(calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Par domaine, tous essais compris : raisons de fin (une autre que ``stop`` signale une
    réponse inachevée) et plus long contexte (jetons du prompt et de la réponse)."""
    finish: dict[str, Counter[str]] = defaultdict(Counter)
    longest: dict[str, int] = {}
    for call in calls:
        domain = call["domain"]
        finish[domain][call["finish_reason"]] += 1
        tokens = call["prompt_tokens"] + call["completion_tokens"]
        longest[domain] = max(longest.get(domain, 0), tokens)
    return {
        domain: {
            "finish_reasons": dict(sorted(finish[domain].items())),
            "context_tokens_max": longest[domain],
        }
        for domain in sorted(finish)
    }


# --- débit et concurrence


def session_load(run: Path | None, first: int | None, duration: float | None) -> dict[str, Any]:
    """Appels d'une session envoyés au serveur (pas ``first`` et suivants) : leur nombre, la
    somme de leurs durées et les appels en vol en moyenne (somme des durées / durée du run).
    C'est une identité exacte pour les appels écrits, chacun commençant et finissant dans le
    run ; dans une session coupée, les appels en vol à l'interruption manquent à
    ``llm_calls``, et la moyenne n'est qu'une borne inférieure. La durée d'une session reprise
    compte aussi la relecture des mois déjà faits. Inconnus si la session, son premier pas ou
    sa durée manquent."""
    if run is None or first is None:
        return {"calls": None, "latency_sum_s": None, "mean_in_flight": None}
    latencies = [
        row["latency_s"]
        for row in read_table(run, "llm_calls", ["step", "latency_s"])
        if row["step"] >= first
    ]
    total = math.fsum(latencies)
    mean = total / duration if duration else None
    return {"calls": len(latencies), "latency_sum_s": total, "mean_in_flight": mean}


def batches(calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Lots d'appels : premiers essais d'un même pas et d'un même domaine, une sous-phase par
    domaine (§3.2). Distribution des tailles, et latence des premiers essais par taille et par
    domaine, à titre descriptif : la taille est confondue avec le domaine et la longueur du
    prompt."""
    first = [call for call in calls if call["attempt"] == 1]
    sizes = Counter((call["step"], call["domain"]) for call in first)
    by_size: dict[int, list[float]] = defaultdict(list)
    by_domain: dict[str, list[float]] = defaultdict(list)
    for call in first:
        by_size[sizes[call["step"], call["domain"]]].append(call["latency_s"])
        by_domain[call["domain"]].append(call["latency_s"])
    return {
        "sizes": {str(size): count for size, count in sorted(Counter(sizes.values()).items())},
        "latency_by_size": {
            str(size): phase3.distribution(values) for size, values in sorted(by_size.items())
        },
        "latency_by_domain": {
            domain: phase3.distribution(values) for domain, values in sorted(by_domain.items())
        },
    }


def server_log(root: Path | None) -> dict[str, Any] | None:
    """Relevés du journal du serveur d'une session (``vllm.log`` à côté de ``runs/``) : le
    nombre de relevés au format de vLLM 0.8.5 (moteur V0), occupés ou non ; sur ceux où le
    serveur a au moins une requête en cours ou en attente, leur nombre, la distribution des
    requêtes en cours et en attente, des débits en jetons et de l'occupation du cache, et le
    nombre de relevés avec une attente. None si le journal manque."""
    if root is None or not (root / SERVER_LOG).is_file():
        return None
    text = (root / SERVER_LOG).read_text(encoding="utf-8", errors="replace")
    readings = [
        {key: float(value) for key, value in match.groupdict().items()}
        for match in STATS.finditer(text)
    ]
    busy = [reading for reading in readings if reading["running"] + reading["pending"] > 0]
    fields = ("running", "pending", "prompt", "generation", "kv")
    return {
        "readings": len(readings),
        "busy_readings": len(busy),
        "with_pending": sum(1 for reading in busy if reading["pending"] > 0),
        **{field: phase3.distribution([reading[field] for reading in busy]) for field in fields},
    }


def throughput(chain: list[dict[str, Any]], calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Débit et concurrence de bout en bout (SM18, bloc E, phase 4), sans horodatage des
    appels : par session, appels en vol en moyenne et relevés du serveur ; sur le run, lots
    d'appels et latence par taille de lot."""
    per_session = []
    for entry in chain:
        directory = None if entry["run_dir"] is None else Path(entry["run_dir"])
        problem = None
        try:
            load = session_load(directory, entry["first"], entry["duration_s"])
        except InputError as error:
            load, problem = session_load(None, None, None), str(error)
        root = None if directory is None else directory.parent.parent
        per_session.append(
            {"run_id": entry["run_id"], **load, "load_error": problem, "server": server_log(root)}
        )
    return {"sessions": per_session, "batches": batches(calls)}


# --- options de même projection (J111 (n))


def situation_in_messages(messages: str, where: str = "") -> dict[str, Any]:
    """La situation montrée : la seule ligne des messages de l'utilisateur qui se lise comme un
    objet JSON portant un domaine (le message de reprise d'un second essai n'en porte pas).
    ``where`` situe l'appel dans le message d'erreur."""
    users = [m["content"] for m in json.loads(messages) if m["role"] == "user"]
    found = []
    for line in "\n".join(users).splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and "domain" in value:
            found.append(value)
    if len(found) != 1:
        raise InputError(f"situation montrée introuvable ou en double ({len(found)}) {where}")
    return found[0]


def same_projection(calls: list[dict[str, Any]], with_call: int | None) -> dict[str, Any]:
    """Délibérations d'allocation avec appel, lues sur leur premier essai : combien ont toutes
    leurs options présentées sous une seule projection (k = 1), et le tableau croisé des
    projections distinctes (k) et des options présentées (m). ``with_call`` : délibérations
    d'allocation avec appel selon ``run.json`` ; ``consistent`` si les deux comptes sont
    égaux. Lève ``InputError`` si les options des projections ne sont pas celles présentées."""
    crossed: Counter[tuple[int, int]] = Counter()
    for call in calls:
        if call["domain"] != "allocation" or call["attempt"] != 1:
            continue
        where = f"(pas {call['step']}, {call['person_id']}, allocation)"
        situation = situation_in_messages(call["messages"], where)
        presented = situation["presented"]["options"]
        grouped = [
            option for projection in situation["projections"] for option in projection["options"]
        ]
        if sorted(grouped) != sorted(presented):
            raise InputError(f"projections et options présentées discordantes {where}")
        crossed[len(situation["projections"]), len(presented)] += 1
    total = sum(crossed.values())
    return {
        "deliberations": total,
        "single_projection": sum(count for (k, _), count in crossed.items() if k == 1),
        "projections_by_presented": {
            f"{k}x{m}": count for (k, m), count in sorted(crossed.items())
        },
        "consistent": with_call is not None and total == with_call,
    }


# --- critères (1) et (2) de J111 (m)


def invariants_each_step(meta: dict[str, Any], resolved: dict[str, Any]) -> bool:
    """(1) : le run est complet (une violation l'aurait terminé en échec, règle dure 5) et ses
    invariants ont été vérifiés à chaque pas (au moins un contrôle réussi par pas)."""
    checks = resolved["checks"]
    return (
        meta["status"] == "completed"
        and checks["invariants"] is True
        and checks["invariant_run_sample_rate"] == 1.0
        and (meta.get("invariant_checks") or 0) >= meta["n_steps"] > 0
    )


def transfer_margins(run: Path) -> dict[str, Any]:
    """(2) : marges de ``nta_transfer_matrix`` et sommes annuelles des transferts intra-ménage
    de ``nta_person_steps``, par foyer, personne et année (pas // 12) ; la tolérance est celle
    de I3 à I5 (ε relatif × somme des montants des écritures du foyer au pas), sommée sur les
    pas de l'année. Montants en FCFA. ``holds`` : aucun écart au-delà ; ``tightest`` : le cas
    de moindre marge (écart moins tolérance le plus grand) ; ``compared`` : marges comparées,
    nulle si la matrice et les transferts sont vides."""
    given: dict[tuple[str, int, str], float] = defaultdict(float)
    received: dict[tuple[str, int, str], float] = defaultdict(float)
    for row in read_table(run, "nta_transfer_matrix"):
        given[row["household_id"], row["year"], row["src_person"]] += row["amount"]
        received[row["household_id"], row["year"], row["dst_person"]] += row["amount"]
    out: dict[tuple[str, int, str], float] = defaultdict(float)
    into: dict[tuple[str, int, str], float] = defaultdict(float)
    for row in read_table(
        run,
        "nta_person_steps",
        ["household_id", "step", "person_id", "tau_in_intra", "tau_out_intra"],
    ):
        key = (row["household_id"], row["step"] // MONTHS_PER_YEAR, row["person_id"])
        out[key] += row["tau_out_intra"]
        into[key] += row["tau_in_intra"]
    flows: dict[tuple[str, int], float] = defaultdict(float)
    for row in read_table(run, "ledger", ["household_id", "step", "amount"]):
        flows[row["household_id"], row["step"] // MONTHS_PER_YEAR] += row["amount"]
    relative = float(RELATIVE_TOLERANCE)
    worst: dict[str, Any] | None = None
    gaps = compared = 0
    for side, matrix, steps in (("out", given, out), ("in", received, into)):
        for key in sorted(set(matrix) | set(steps)):
            compared += 1
            gap = abs(matrix.get(key, 0.0) - steps.get(key, 0.0))
            allowed = relative * flows.get(key[:2], 0.0)
            if gap > allowed:
                gaps += 1
            if worst is None or gap - allowed > worst["gap"] - worst["allowed"]:
                worst = {
                    "side": side,
                    "household_id": key[0],
                    "year": key[1],
                    "person_id": key[2],
                    "gap": gap,
                    "allowed": allowed,
                }
    return {"holds": gaps == 0, "compared": compared, "gaps": gaps, "tightest": worst}


# --- conditions, arrêts et alertes


def run_conditions(meta: dict[str, Any], resolved: dict[str, Any], horizon: int) -> dict[str, bool]:
    """Conditions déclarées du premier run, une par une. Le commit, les réglages
    d'échantillonnage et la collecte sont recopiés dans le rapport, à comparer à la
    déclaration ; un code modifié au moment du run donne une alerte."""
    inference = meta.get("inference") or {}
    infrastructure = inference.get("infrastructure") or {}
    stylized = resolved["household"]["stylized"]
    keys = [member["key"] for member in stylized["members"]]
    return {
        "completed": meta["status"] == "completed"
        and meta["n_steps"] == horizon
        and meta["horizon_months"] == horizon,
        "recorded": inference.get("journal") == "record"
        and inference.get("infrastructure") is not None,
        "six_members": sorted(stylized.get("llm_members") or []) == sorted(keys),
        "seed": meta["seed"] == FIRST_RUN["seed"],
        "regime": meta["regime"] == FIRST_RUN["regime"],
        "arm_a": resolved["household"]["allocation"]["choice_set"] == FIRST_RUN["choice_set"],
        "bound": infrastructure.get("max_concurrency") == FIRST_RUN["max_concurrency"],
        "no_hypotheses": not inference.get("active_hypotheses"),
    }


def warnings(
    meta: dict[str, Any],
    found: dict[str, Any],
    chain: list[dict[str, Any]],
    margins: dict[str, Any],
) -> tuple[list[str], list[str]]:
    """Arrêts et alertes : ceux de la phase 3 (hors désignation du père seul), et ceux de la
    phase 4."""
    # la désignation des six est une condition du run (six_members), non une alerte
    stops, alerts = phase3.warnings(meta, [], found, chain, expected_members=None)
    if meta["status"] == "failed":
        stops.append(f"run en échec, cause à examiner : {meta.get('failure')}")
    if not margins["holds"]:
        stops.append(f"marges de la matrice des transferts en écart ({margins['gaps']})")
    if not margins["compared"]:
        alerts.append("critère (2) sans marge à comparer : matrice et transferts vides")
    for person, counted in found["by_deliberant"].items():
        rate = counted["fallback_rate"]
        if rate is not None and rate > FALLBACK_ALERT:
            share = f"{counted['fallbacks']} sur {counted['with_call']}"
            alerts.append(f"{person} : taux de repli {rate:.2%} ({share})")
        if not counted["consistent"]:
            alerts.append(f"{person} : traces et llm_calls discordants")
    for domain, counted in found["completions_by_domain"].items():
        if set(counted["finish_reasons"]) - {FINISH_STOP}:
            alerts.append(f"{domain} : réponses inachevées {counted['finish_reasons']}")
    inference = meta.get("inference") or {}
    if inference.get("active_hypotheses"):
        alerts.append(f"hypothèses actives : {inference['active_hypotheses']}")
    if meta.get("illustrative") is not True:
        alerts.append("run non marqué illustratif (RV-20)")
    for session in found["throughput"]["sessions"]:
        alerts.extend(_session_alerts(session))
    if not found["same_projection"]["consistent"]:
        alerts.append("allocations avec appel : llm_calls et run.json discordants")
    return stops, alerts


def _session_alerts(session: dict[str, Any]) -> list[str]:
    name, server = session["run_id"], session["server"]
    alerts = []
    if session["load_error"] is not None:
        alerts.append(f"charge inconnue pour {name} : {session['load_error']}")
    if server is None:
        alerts.append(f"journal du serveur absent pour {name}")
    elif not server["readings"]:
        alerts.append(f"journal du serveur sans relevé au format de vLLM 0.8.5 V0 pour {name}")
    elif not server["busy_readings"]:
        alerts.append(f"journal du serveur sans relevé occupé pour {name}")
    return alerts


def measure(run: Path, search: Sequence[Path], horizon: int = HORIZON) -> dict[str, Any]:
    """Mesures du premier run et de sa chaîne de reprise, conditions, critères, arrêts et
    alertes, sans le rejeu. Lève ``InputError`` pour une entrée absente, illisible, non
    conforme ou d'un autre esprit."""
    try:
        return _measure(run, search, horizon)
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise InputError(
            f"{run} : run.json, configuration ou tables non conformes ({error!r})"
        ) from error


def _measure(run: Path, search: Sequence[Path], horizon: int) -> dict[str, Any]:
    meta = phase3.read_meta(run)
    if meta is None:
        raise InputError(f"{run} : pas de run.json")
    if meta.get("mind") != "llm":
        raise InputError(f"{run} : run de l'esprit {meta.get('mind')!r}, et non de LLMMind")
    try:
        run_id_of(run)
        resolved = yaml.safe_load((run / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    except (OutputError, OSError, yaml.YAMLError) as error:
        raise InputError(f"{run} : {error}") from error
    retries = resolved["inference"]["retries"]
    calls = read_table(run, "llm_calls")
    traces = read_table(run, "mind_traces", ["person_id", "mind", "reason"])
    chain, whole = phase3.sessions(run, meta, search)
    found = phase3.measures(meta, calls, chain, whole, phase3.trace_counts(run), retries)
    found["by_deliberant"] = by_deliberant(traces, calls, retries)
    found["completions_by_domain"] = completions_by_domain(calls)
    found["throughput"] = throughput(chain, calls)
    allocation = found["by_domain"].get("allocation")
    found["same_projection"] = same_projection(
        calls, None if allocation is None else allocation["with_call"]
    )
    margins = transfer_margins(run)
    conditions = run_conditions(meta, resolved, horizon)
    keys = ("first_attempt_valid_rate", "fallback_rate", "duration_s", "calls_per_second")
    recorded = (
        whole
        and found["consistent"]
        and all(found[key] is not None for key in keys)
        and all(counted["consistent"] for counted in found["by_deliberant"].values())
        and found["same_projection"]["consistent"]
    )
    stops, alerts = warnings(meta, found, chain, margins)
    return {
        "run": run_block(run, meta, resolved),
        "sessions": chain,
        "chain_complete": whole,
        "measures": found,
        "transfer_margins": margins,
        "conditions": conditions,
        "criteria": {
            "first_run": all(conditions.values()),
            "measures_recorded": recorded,
            "invariants_each_step": invariants_each_step(meta, resolved),
            "transfer_margins": margins["holds"],
        },
        "stops": stops,
        "alerts": alerts,
    }


def run_block(run: Path, meta: dict[str, Any], resolved: dict[str, Any]) -> dict[str, Any]:
    """Ce que le rapport recopie du run, pour comparer à la déclaration ce que les conditions
    ne vérifient pas (commit, échantillonnage, collecte)."""
    inference = meta.get("inference") or {}
    sampling = ("temperature", "top_p", "top_k", "max_tokens", "thinking", "retries")
    return {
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
        "llm_members": resolved["household"]["stylized"].get("llm_members"),
        "choice_set": resolved["household"]["allocation"]["choice_set"],
        "collect": resolved["output"]["collect"],
        "infrastructure": inference.get("infrastructure"),
        "active_hypotheses_hash": inference.get("active_hypotheses_hash"),
        "invariant_checks": meta.get("invariant_checks"),
    }


def first(args: argparse.Namespace) -> int:
    """Mode ``first`` : mesure, rejeu de contrôle, rapport et code de sortie."""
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
    report["replay"] = None if args.no_replay or not completed else phase3.replay(run, replayed_dir)
    phase3.replay_warnings(report)
    (out / MEASURES_FILE).write_bytes(json.dumps(report, ensure_ascii=False, indent=1).encode())
    for alert in report["alerts"]:
        print(f"alerte : {alert}")
    for stop in report["stops"]:
        print(f"arrêt, question à l'auteur : {stop}")
    green = all(report["criteria"].values())
    print(f"premier run de la phase 4 : critères {'verts' if green else 'en écart'}")
    if report["stops"]:
        return STOP_ASKED
    return OK if green else CRITERIA_FAILED


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modes = parser.add_subparsers(dest="mode", required=True)
    one = modes.add_parser("first", help="premier run de T-139 : six esprits, « chef arbitre »")
    one.add_argument("run", type=Path, help="runs/run_id=<ULID> du dernier run de la chaîne")
    one.add_argument("out", type=Path, help="répertoire des résultats de la mesure")
    one.add_argument("--sessions", type=Path, nargs="*", default=[], help="runs coupés")
    one.add_argument("--horizon", type=int, default=HORIZON, help="pas attendus")
    one.add_argument("--no-replay", action="store_true", help="sans le rejeu (diagnostic : arrêt)")
    args = parser.parse_args(argv)
    return first(args)


if __name__ == "__main__":
    sys.exit(main())
