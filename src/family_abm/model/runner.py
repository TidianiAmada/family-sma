"""Pilote d'un run et d'une série de graines : modèle, tables de sortie et ``run.json``
(04 §1, §2.1 ; ODD v2 §4.1 ; T-118, J83).

Le pilote construit le modèle avec ses observateurs et fait les pas un à un. Après chaque pas,
il ajoute les écritures du Ledger et les événements du pas à leurs tables, et il vide toutes
les tables en un groupe de lignes Parquet à chaque année simulée (04 §1). En fin de run, il
clôt les tables NTA et écrit ``run.json`` : les métadonnées de 04 §2.1, la provenance du code
(dont ``git_dirty``), l'esprit et le régime de délibération, les durées, les lignes écrites par
table, et le compte des consultations par domaine (délibérations, plans appliqués sans
délibération, déclencheurs détectés par type).

Issue d'un run (J34) : ``run.json`` est toujours écrit. Une violation d'invariant arrête le
run, rapporté ``failed``, et la série continue. Toute autre erreur, interruption comprise, est
consignée de même, puis relevée : c'est un défaut du code, de la configuration ou des sorties,
non une issue du modèle. Une erreur à la fermeture des tables est consignée sous
``failure.collector_error`` et relevée après l'écriture de ``run.json``. Les tables d'un run en
échec gardent ce qui a été collecté, pas fautif compris ; ses profils NTA portent sur les pas
faits (filtrer sur ``runs.status`` dans les analyses).

Seul ``model/`` pilote le modèle ; ``io/`` écrit et ne dépend que du noyau (contrat C14).
"""

import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any, TypedDict

import yaml

from family_abm.config.loader import config_hash, is_illustrative, load_config
from family_abm.config.schemas import CollectSettings, SimulationConfig
from family_abm.core.errors import ConfigError, InvariantViolation
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    DecisionDomain,
    DeliberationRegime,
    HouseholdId,
    MindKind,
    RunId,
    household_of,
    make_household_id,
    make_run_id,
)
from family_abm.io.parquet import Row, RunWriter, run_dir, to_json
from family_abm.model.events import ModelEvent
from family_abm.model.family_model import FamilyModel, RunStatus
from family_abm.model.nta_tables import NTATables
from family_abm.model.traces import StepTraces, tables_observer
from family_abm.world.accounts import OPENING_STEP
from family_abm.world.ledger import LedgerEntry
from family_abm.world.triggers import Consultation

BASELINE = "baseline"
"""Seul scénario : la configuration telle quelle. Les scénarios de l'ODD v1.0 (SM2) n'ont pas
encore de ticket dans la feuille de route v3 (J83 ⚑)."""

PACKAGE = "family-abm"
GIT_TIMEOUT_S = 10
NTA_TABLES = ("nta_person_steps", "nta_age_profile", "nta_transfer_matrix")
TRACE_TABLES = ("mind_traces", "plans")
UNPRODUCED = ("person_steps", "household_steps")
"""Tables d'état de 04 sans producteur : leurs colonnes sont celles de l'ancien état (J35), et
aucun ticket de la feuille de route v3 ne les produit encore (J83 ⚑)."""


class RunFailure(TypedDict):
    """``failure`` de ``run.json`` (J34) : l'erreur qui a arrêté le run et, pour une violation
    d'invariant, son identifiant, son foyer et son détail ; l'erreur de fermeture des tables."""

    type: str | None
    message: str | None
    inv_id: str | None
    step: int | None
    household_id: str | None
    detail: str | None
    collector_error: str | None


class DomainSummary(TypedDict):
    """Compte d'un domaine dans ``run.json`` (J83)."""

    consultations: int
    deliberations: int
    plan_applications: int
    triggers: dict[str, int]


# --- compte des consultations (SM6.3 ; J81, J83)


@dataclass(slots=True)
class DomainCount:
    """Consultations d'un domaine : délibérations, et déclencheurs détectés par type."""

    consultations: int = 0
    deliberations: int = 0
    triggers: Counter[str] = field(default_factory=Counter)

    @property
    def plan_applications(self) -> int:
        """Consultations sans délibération : le plan en vigueur s'applique."""
        return self.consultations - self.deliberations


class DeliberationCounter:
    """Compte, par domaine, les consultations de chaque pas reçues à la collecte."""

    def __init__(self) -> None:
        self._domains: dict[DecisionDomain, DomainCount] = {}

    def add(self, consultations: Iterable[Consultation]) -> None:
        for consultation in consultations:
            count = self._domains.setdefault(consultation.domain, DomainCount())
            count.consultations += 1
            count.deliberations += consultation.deliberated
            count.triggers.update(kind.value for kind in consultation.triggers)

    def summary(self) -> dict[str, DomainSummary]:
        """Compte de chaque domaine consulté, dans l'ordre de ``DecisionDomain`` ; types de
        déclencheurs par ordre alphabétique."""
        return {
            domain.value: {
                "consultations": count.consultations,
                "deliberations": count.deliberations,
                "plan_applications": count.plan_applications,
                "triggers": dict(sorted(count.triggers.items())),
            }
            for domain in DecisionDomain
            if (count := self._domains.get(domain)) is not None
        }


# --- lignes des tables du Ledger et des événements (04 §2.4, §2.7)


def ledger_row(run_id: RunId, entry: LedgerEntry) -> Row:
    """Une ligne de ``ledger`` : montant converti en ``float``."""
    return {
        "run_id": run_id,
        "entry_id": entry.entry_id,
        "step": entry.step,
        "household_id": entry.household_id,
        "src_kind": entry.src.kind.value,
        "src_owner": entry.src.owner,
        "dst_kind": entry.dst.kind.value,
        "dst_owner": entry.dst.owner,
        "amount": float(entry.amount),
        "category": entry.category.value,
        "need": None if entry.need is None else entry.need.value,
        "beneficiary": entry.beneficiary,
        "initiator": entry.initiator,
        "ref": entry.ref,
    }


def event_row(run_id: RunId, event: ModelEvent) -> Row:
    """Une ligne de ``events`` : le détail de l'événement en JSON."""
    return {
        "run_id": run_id,
        "step": event.step,
        "household_id": event.household_id,
        "person_id": event.person_id,
        "type": event.type,
        "origin": event.origin,
        "payload": to_json(dict(event.detail), where=f"events, pas {event.step}, {event.type}"),
    }


# --- configuration d'un run


def check_scenario(scenario: str) -> None:
    """Lève ``ConfigError`` pour un autre scénario que ``baseline`` (J83 ⚑)."""
    if scenario != BASELINE:
        raise ConfigError(f"scénario inconnu : {scenario!r} (seul {BASELINE!r} existe, J83)")


def output_tables(collect: CollectSettings) -> tuple[str, ...]:
    """Tables écrites selon ``output.collect`` : ``events`` toujours ; ``ledger`` ;
    ``mind_traces`` et ``plans`` sauf si ``decisions`` vaut ``none`` ; les tables NTA. Lève
    ``ConfigError`` si une table sans producteur est demandée, ou les situations sans la table
    qui les porte (J86)."""
    asked = [name for name in UNPRODUCED if getattr(collect, name)]
    if asked:
        raise ConfigError(f"output.collect : {', '.join(asked)} sans producteur (J35, J83)")
    if collect.situations and collect.decisions == "none":
        raise ConfigError("output.collect : situations sans mind_traces (decisions: none) (J86)")
    tables = ["events"]
    if collect.ledger:
        tables.append("ledger")
    if collect.decisions != "none":
        tables.extend(TRACE_TABLES)
    if collect.nta:
        tables.extend(NTA_TABLES)
    return tuple(tables)


def run_config(
    config_dir: Path | str,
    *,
    scenario: str = BASELINE,
    seed: int | None = None,
    regime: DeliberationRegime | None = None,
    horizon_months: int | None = None,
    out: Path | str | None = None,
) -> SimulationConfig:
    """Configuration d'un run, vérifiée avant tout run.

    Parameters
    ----------
    config_dir
        Répertoire ``config/``.
    scenario
        Scénario ; seul ``baseline`` existe (J83 ⚑).
    seed, regime, horizon_months
        Surcharges de ``seed``, ``deliberation.regime`` et ``horizon_months`` ; None garde la
        valeur de la configuration.
    out
        Surcharge de ``output.dir``, le répertoire des résultats, hors de l'empreinte.

    Returns
    -------
    SimulationConfig
        La configuration résolue, recopiée dans ``config.resolved.yaml``.

    Raises
    ------
    ConfigError
        Scénario inconnu, configuration invalide, ou table sans producteur demandée.

    Référence : ``specs/04`` §1 ; ODD v2 §4.1 ; J83.
    """
    check_scenario(scenario)
    overrides: dict[str, object] = {}
    if seed is not None:
        overrides["seed"] = seed
    if regime is not None:
        overrides["deliberation.regime"] = regime.value
    if horizon_months is not None:
        overrides["horizon_months"] = horizon_months
    if out is not None:
        overrides["output.dir"] = Path(out).as_posix()
    config = load_config(config_dir, overrides)
    output_tables(config.output.collect)
    return config


def with_seed(config: SimulationConfig, seed: int) -> SimulationConfig:
    """``config`` avec la graine ``seed``, sans relire la configuration : la graine est hors de
    l'empreinte, et sa seule contrainte est d'être positive ou nulle (``ConfigError`` sinon)."""
    if seed < 0:
        raise ConfigError(f"graine négative : {seed}")
    return config.model_copy(update={"seed": seed})


# --- provenance du code


def _git(*args: str) -> str | None:
    """Sortie de ``git`` dans le dépôt du code ; None sans git ni dépôt."""
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


@dataclass(frozen=True, slots=True)
class CodeVersion:
    """Provenance du code d'un run : version du paquet, commit git, et ``git_dirty`` vrai si des
    fichiers suivis sont modifiés sans être commités (J83). Calculée une fois par série."""

    engine_version: str | None
    git_commit: str | None
    git_dirty: bool | None

    @classmethod
    def current(cls) -> "CodeVersion":
        commit = _git("rev-parse", "HEAD") or None
        status = None if commit is None else _git("status", "--porcelain", "--untracked-files=no")
        return cls(_engine_version(), commit, None if status is None else bool(status))


def _engine_version() -> str | None:
    try:
        return metadata.version(PACKAGE)
    except metadata.PackageNotFoundError:
        return None


# --- un run


@dataclass(frozen=True, slots=True)
class RunSummary:
    """Ce que rend le pilote d'un run, et ce que ``run.json`` en garde.

    ``duration_s`` couvre la construction du modèle, les écritures d'ouverture et les pas, hors
    fermeture des tables ; ``step_duration_s`` la divise par le nombre de pas complets.
    """

    run_id: RunId
    seed: int
    regime: DeliberationRegime
    status: RunStatus
    failure: RunFailure | None
    duration_s: float
    n_steps: int
    n_households: int | None
    run_dir: Path
    deliberation: Mapping[str, DomainSummary]

    @property
    def step_duration_s(self) -> float | None:
        """Durée du run par pas complet ; None si aucun pas n'a été fait."""
        return self.duration_s / self.n_steps if self.n_steps else None


def run_one(
    config: SimulationConfig,
    results_dir: Path,
    *,
    scenario: str = BASELINE,
    mind: MindKind = MindKind.RULE,
    run_id: RunId | None = None,
    code: CodeVersion | None = None,
) -> RunSummary:
    """Exécute un run et écrit ses sorties sous ``results_dir/runs/run_id=<ULID>`` (04 §1).

    Parameters
    ----------
    config
        Configuration résolue (``run_config``).
    results_dir
        Répertoire des résultats.
    scenario
        Scénario, recopié dans ``run.json`` ; seul ``baseline`` existe (J83 ⚑).
    mind
        Esprit des membres ; seul le témoin avant la phase 2.
    run_id
        Identifiant ULID ; un nouveau par défaut.
    code
        Provenance du code ; calculée par défaut.

    Returns
    -------
    RunSummary
        Issue, durées et compte des consultations ; ``failed`` sur une violation d'invariant.

    Raises
    ------
    ConfigError
        Scénario inconnu, esprit autre que le témoin, ou table sans producteur demandée.
    OutputError
        Répertoire de run déjà utilisé.
    BaseException
        Toute autre erreur du run ou de la fermeture des tables, interruption comprise,
        relevée après l'écriture de ``run.json`` (J34).

    Référence : ``specs/04`` §1, §2.1 ; ODD v2 §4.1, SM6.3 ; J34, J83.
    """
    check_scenario(scenario)
    if mind is not MindKind.RULE:
        raise ConfigError(f"esprit {mind.value!r} non disponible avant la phase 2")
    tables = output_tables(config.output.collect)
    run_id = make_run_id() if run_id is None else run_id
    created_at = datetime.now(UTC).isoformat(timespec="seconds")
    code = CodeVersion.current() if code is None else code
    writer = RunWriter(run_dir(results_dir, run_id), tables)
    counter = DeliberationCounter()
    nta = NTATables(writer, run_id) if config.output.collect.nta else None
    start = time.perf_counter()
    model, error = _execute(config, writer, run_id, counter, nta)
    duration = time.perf_counter() - start
    closing = _close(nta, writer)
    failure = _failure(error, None if model is None else model.step_index, closing)
    summary = RunSummary(
        run_id=run_id,
        seed=config.seed,
        regime=config.deliberation.regime,
        status="completed" if failure is None else "failed",
        failure=failure,
        duration_s=duration,
        n_steps=0 if model is None else model.step_index,
        n_households=None if model is None else len(model.households),
        run_dir=writer.run_dir,
        deliberation=counter.summary(),
    )
    writer.write_run_json(
        _run_json(summary, config, writer, model, scenario, mind, code, created_at)
    )
    if error is not None and not isinstance(error, InvariantViolation):
        raise error
    if closing is not None:
        raise closing
    return summary


def _execute(
    config: SimulationConfig,
    writer: RunWriter,
    run_id: RunId,
    counter: DeliberationCounter,
    nta: NTATables | None,
) -> tuple[FamilyModel | None, BaseException | None]:
    """Configuration résolue, construction du modèle et pas du run. Rend le modèle (None s'il
    n'a pas été construit) et l'erreur qui a arrêté le run, que ``run_one`` consigne puis
    relève s'il le faut, après ``run.json``."""
    model: FamilyModel | None = None
    try:
        writer.write_config(yaml.safe_dump(config.model_dump(mode="json"), allow_unicode=True))
        on_traces = _traces_observer(writer, run_id, config, counter)
        model = FamilyModel(config, run_id=run_id, on_traces=on_traces, on_measure=nta)
        try:
            _steps(model, writer)
        finally:
            model.close()  # boucle d'événements du run (J96)
    except BaseException as error:  # interruption comprise : run.json d'abord (J34)
        return model, error
    return model, None


def _close(nta: NTATables | None, writer: RunWriter) -> BaseException | None:
    """Profils NTA puis fermeture des tables ; rend l'erreur, qui n'empêche pas ``run.json``
    (J34). Les tables prennent leur nom définitif même si leur dernier bloc échoue."""
    try:
        try:
            if nta is not None:
                nta.finish()
        finally:
            writer.close()
    except BaseException as error:  # interruption comprise : run.json d'abord (J34)
        return error
    return None


def _failure(
    error: BaseException | None, step: int | None, closing: BaseException | None
) -> RunFailure | None:
    """``failure`` de ``run.json`` (J34) ; None si le run est complet. ``step`` est le pas en
    cours à l'erreur ; celui de l'invariant pour une violation."""
    if error is None and closing is None:
        return None
    failure: RunFailure = {
        "type": None,
        "message": None,
        "inv_id": None,
        "step": None,
        "household_id": None,
        "detail": None,
        "collector_error": None if closing is None else f"{type(closing).__name__}: {closing}",
    }
    if isinstance(error, InvariantViolation):
        failure |= {
            "inv_id": error.inv_id,
            "household_id": error.household_id,
            "detail": error.detail,
        }
        step = error.step
    if error is not None:
        failure |= {"type": type(error).__name__, "message": str(error), "step": step}
    return failure


def _traces_observer(
    writer: RunWriter, run_id: RunId, config: SimulationConfig, counter: DeliberationCounter
) -> Callable[[StepTraces], None]:
    """Compte toutes les consultations ; écrit les traces et les plans des foyers retenus par
    ``output.collect.decisions`` : tous (``all``), les ``decisions_sample_households``
    premiers (``sample``), aucun (``none``). Les premiers foyers sont ceux des indices 0 à
    n − 1 : le modèle nomme ses foyers par ``make_household_id`` dans l'ordre de la cohorte."""
    collect = config.output.collect
    write = tables_observer(writer, run_id)
    kept: frozenset[HouseholdId] | None = None
    if collect.decisions == "sample":
        kept = frozenset(map(make_household_id, range(collect.decisions_sample_households)))

    def observe(collected: StepTraces) -> None:
        counter.add(collected.consultations)
        if collect.decisions == "none":
            return
        if kept is not None:
            collected = _sample(collected, kept)
        write(collected)

    return observe


def _sample(collected: StepTraces, kept: frozenset[HouseholdId]) -> StepTraces:
    """Traces et plans des foyers ``kept`` (D-24)."""
    return replace(
        collected,
        traces=tuple(t for t in collected.traces if household_of(t.person_id) in kept),
        plans=tuple(p for p in collected.plans if p.household_id in kept),
    )


def _steps(model: FamilyModel, writer: RunWriter) -> None:
    """Les pas du run, après les écritures d'ouverture (pas −1) ; après chaque pas, même en
    échec, ses écritures et ses événements."""
    _write_ledger(model, writer, OPENING_STEP)
    written_events = 0
    for _ in range(model.config.horizon_months):
        step = model.step_index
        try:
            model.step()
        finally:
            _write_ledger(model, writer, step)
            writer.table("events").extend(
                event_row(model.run_id, e) for e in model.events[written_events:]
            )
            written_events = len(model.events)
        if model.step_index % MONTHS_PER_YEAR == 0:
            writer.flush()


def _write_ledger(model: FamilyModel, writer: RunWriter, step: int) -> None:
    if "ledger" in writer:
        writer.table("ledger").extend(
            ledger_row(model.run_id, e) for e in model.ledger.entries(step)
        )


def _run_json(
    summary: RunSummary,
    config: SimulationConfig,
    writer: RunWriter,
    model: FamilyModel | None,
    scenario: str,
    mind: MindKind,
    code: CodeVersion,
    created_at: str,
) -> dict[str, Any]:
    """Métadonnées de 04 §2.1, puis ``git_dirty``, l'esprit, le régime, les durées, les lignes
    par table et le compte des consultations (J83)."""
    return {
        "run_id": summary.run_id,
        "created_at": created_at,
        "engine_version": code.engine_version,
        "git_commit": code.git_commit,
        "git_dirty": code.git_dirty,
        "config_hash": config_hash(config),
        "model_version": config.model.version,
        "scenario_id": scenario,
        "experiment_id": None,
        "factor_values": {},
        "seed": summary.seed,
        "n_households": summary.n_households,
        "horizon_months": config.horizon_months,
        "data_source": config.data.source,
        "illustrative": is_illustrative(config),
        "mind": mind.value,
        "regime": summary.regime.value,
        "status": summary.status,
        "failure": summary.failure,
        "duration_s": summary.duration_s,
        "n_steps": summary.n_steps,
        "step_duration_s": summary.step_duration_s,
        "invariant_checks": None if model is None else model.invariants.checks_passed,
        "tables": {name: table.rows_written for name, table in writer.tables.items()},
        "deliberation": summary.deliberation,
    }


# --- une série de graines


def run_many(
    configs: Sequence[SimulationConfig],
    results_dir: Path,
    *,
    scenario: str = BASELINE,
    mind: MindKind = MindKind.RULE,
    on_run: Callable[[RunSummary], None] | None = None,
) -> list[RunSummary]:
    """Un run par configuration, dans l'ordre, avec la même provenance du code.

    Un run arrêté par une violation d'invariant n'arrête pas la série ; toute autre erreur
    l'arrête, après le ``run.json`` du run fautif (J34). ``on_run`` reçoit chaque issue.

    Référence : ``specs/04`` §1 ; J34, J83.
    """
    code = CodeVersion.current()
    summaries: list[RunSummary] = []
    for config in configs:
        summary = run_one(config, results_dir, scenario=scenario, mind=mind, code=code)
        summaries.append(summary)
        if on_run is not None:
            on_run(summary)
    return summaries
