"""Runs de ``LLMMind`` sur le LLM simulé, enregistrés puis rejoués (critères de sortie de la
phase 2 ; ODD v2 SM13, SM18 ; J93, J99 ; T-121).

Critères d'acceptation :
- un run de 240 mois avec le LLM simulé est complet ; sa table ``llm_calls`` est écrite pour
  tous les foyers, et ``run.json`` porte le modèle, sa révision, le mode du journal et le run
  source ;
- un run enregistré puis rejoué donne les mêmes tables, au bit près, sans serveur, par
  l'interface Python et par la commande ``run --mind llm --journal replay --source`` ;
- une sortie invalide déclenche une reprise ; deux sorties invalides, le repli sur le témoin,
  journalisé dans la trace et dans ``llm_calls`` ; ``run.json`` compte les raisons des traces ;
- un rejeu d'une autre configuration, graine ou d'un autre esprit, d'un ``run.json`` sans
  identifiant ou d'une table ``llm_calls`` à deux appels de même empreinte et rang est refusé
  avant tout run ; une réponse enregistrée non lue fait échouer le dernier pas ; un journal ne
  vaut que pour un run ;
- ``LLMMind`` est refusé hors du bras A de M2, et avec une hypothèse active (J99 (2)) ;
- les traces sont dans l'ordre des requêtes, quel que soit l'ordre des réponses, y compris
  dans un pas qui échoue (J96 ⚑ (c)) ;
- T-135 : les six délibèrent avec ``LLMMind`` ; une liste d'une option ne donne pas d'appel,
  et le bébé n'en fait aucun avant le pas 24 ; le run ne dépend ni de la borne de concurrence
  ni de l'ordre des réponses (J101 ⚑ (e), J112).

Le LLM simulé répond d'après le schéma de chaque requête : une option tirée de sa graine, et
une réponse qui n'est pas du JSON pour une graine sur sept, d'où des reprises et des replis.
Les critères de sortie portent sur un run de 240 mois (tests ``slow``) ; la commande et les
refus, sur un run de 24 mois. Comme à la porte de la phase 2 (J100), les six membres ont
``LLMMind`` (``household.stylized.llm_members``) ; la désignation d'un seul membre (phase 3,
J101 (1)) est testée dans ``test_llm_record.py``.
"""

import asyncio
import json
import shutil
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm.__main__ import main
from family_abm.config.loader import (
    HYPOTHESES_FILE,
    INFRASTRUCTURE_FILE,
    load_config,
    load_infrastructure,
)
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import ConfigError, InferenceError, JournalError
from family_abm.core.types import DecisionDomain, MindKind
from family_abm.inference.client import bounded
from family_abm.inference.journal import CallSink, Journal, LLMCall, LLMRequest, LLMResponse
from family_abm.inference.mock import ScriptedLLM
from family_abm.io.parquet import RUN_JSON, RUNS_DIR
from family_abm.minds.llm_mind import LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION
from family_abm.minds.traces import MindTrace
from family_abm.model.deliberation import DeliberationRequest, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.model.llm_calls import read_calls
from family_abm.model.runner import Record, Replay, RunSummary, run_config, run_many, run_one
from family_abm.model.traces import StepTraces
from family_abm.protocol.plans import Plan

TABLES = (
    "ledger",
    "events",
    "mind_traces",
    "plans",
    "llm_calls",
    "nta_person_steps",
    "nta_age_profile",
    "nta_transfer_matrix",
)
ARM_A = {"household.allocation.choice_set": "reference"}
ALL_MEMBERS = [member.key for member in load_config(CONFIG_DIR).household.stylized.members]
PHASE_2 = {**ARM_A, "household.stylized.llm_members": ALL_MEMBERS}  # les six, comme J100
BABY = f"h0000-p{ALL_MEMBERS.index('baby')}"
# un an au départ, 13 mois au pas 0 (vieillissement, étape 0.1 de v1.0 §3), 3 ans au pas 23 :
# aux ancres provisoires de K, K̃ > 1 à partir du pas 24 (J112 (4))
FIRST_STEP_BABY_MAY_CALL = 24
REFERENCE_BOUND = load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE).max_concurrency
INVALID_EVERY = 7  # une graine sur sept donne une réponse qui n'est pas du JSON


def _answer(request: LLMRequest) -> str:
    if request.seed % INVALID_EVERY == 0:
        return "Je ne sais pas."
    assert request.response_schema is not None
    keys = list(json.loads(request.response_schema)["properties"].items())
    content: dict[str, Any] = {keys[0][0]: "Raison simulée."}
    for rank, (key, schema) in enumerate(keys[1:]):
        options = schema["enum"]
        content[key] = options[(request.seed + rank) % len(options)]
    return json.dumps(content, ensure_ascii=False)


def _llm() -> ScriptedLLM:
    return ScriptedLLM(rule=_answer)


def _meta(run: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    return loaded


def _assert_same_tables(first: Path, second: Path, *, compare_latency: bool = True) -> None:
    """Tables égales hors ``run_id`` ; sans ``compare_latency``, hors durées des appels,
    mesurées à chaque appel enregistré."""
    for name in TABLES:
        dropped = ["run_id"]
        if name == "llm_calls" and not compare_latency:
            dropped.append("latency_s")
        a = pq.read_table(first / f"{name}.parquet").drop_columns(dropped)
        b = pq.read_table(second / f"{name}.parquet").drop_columns(dropped)
        assert a.num_rows > 0, name
        assert a.equals(b), name


@pytest.fixture(scope="module")
def config() -> SimulationConfig:
    return load_config(CONFIG_DIR, PHASE_2)


@pytest.fixture(scope="module")
def recorded(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 240 mois enregistré sur le LLM simulé."""
    out = tmp_path_factory.mktemp("recorded")
    return run_one(config, out, mind=MindKind.LLM, journal=Record(_llm()))


@pytest.fixture(scope="module")
def short(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 24 mois enregistré sur le LLM simulé."""
    out = tmp_path_factory.mktemp("short")
    two_years = config.model_copy(update={"horizon_months": 24})
    return run_one(two_years, out, mind=MindKind.LLM, journal=Record(_llm()))


@pytest.fixture(scope="module")
def tiny(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 3 mois enregistré sur le LLM simulé, source des rejeux altérés."""
    out = tmp_path_factory.mktemp("tiny")
    three = config.model_copy(update={"horizon_months": 3})
    return run_one(three, out, mind=MindKind.LLM, journal=Record(_llm()))


def _altered(source: RunSummary, into: Path, extra_rank: int) -> Path:
    """Copie du run ``source`` dont la table ``llm_calls`` a une ligne de plus : la dernière,
    au rang ``extra_rank`` plus le sien."""
    copy = into / "source"
    shutil.copytree(source.run_dir, copy)
    path = copy / "llm_calls.parquet"
    table = pq.read_table(path)
    last = table.slice(table.num_rows - 1)
    index = last.schema.get_field_index("rank")
    rank = last.column(index)[0].as_py() + extra_rank
    last = last.set_column(index, "rank", pa.array([rank], last.schema.field(index).type))
    pq.write_table(pa.concat_tables([table, last]), path)
    return copy


# --- run enregistré


@pytest.mark.slow
def test_a_240_month_run_with_the_simulated_llm_completes(
    config: SimulationConfig, recorded: RunSummary
) -> None:
    assert config.horizon_months == 240
    assert (recorded.status, recorded.n_steps) == ("completed", 240)
    meta = _meta(recorded.run_dir)
    assert meta["mind"] == "llm"
    assert meta["inference"] == {
        "model": config.inference.model,
        "revision": config.inference.revision,
        "journal": "record",
        "llm_members": list(ALL_MEMBERS),  # les six, comme à la porte de la phase 2 (J100)
        "source_run_id": None,
        "resumed_from": None,
        "infrastructure": None,  # hors de la commande record (J101 (8))
        "active_hypotheses": None,
        "active_hypotheses_hash": None,
    }
    assert meta["tables"]["llm_calls"] > 0


@pytest.mark.slow
def test_every_deliberation_has_one_trace_and_its_reason_is_counted(
    recorded: RunSummary,
) -> None:
    """J76, J99 : une trace par délibération ; ``run.json`` compte les raisons, tous foyers."""
    reasons: set[str] = set()
    for count in _meta(recorded.run_dir)["deliberation"].values():
        assert sum(count["reasons"].values()) == count["deliberations"]
        reasons |= set(count["reasons"])
    assert reasons == {LLM_CHOICE, SINGLE_OPTION, RULE_FALLBACK}


@pytest.mark.slow
def test_an_invalid_output_is_retried_then_falls_back_and_is_journaled(
    recorded: RunSummary,
) -> None:
    traces = pq.read_table(recorded.run_dir / "mind_traces.parquet").to_pylist()
    calls = read_calls(recorded.run_dir)
    by_deliberation: dict[tuple[int, str, str, str], list[LLMCall]] = {}
    for call in calls:
        c = call.context
        by_deliberation.setdefault((c.step, c.person_id, c.domain.value, c.member), []).append(call)
    retried = fallen = 0
    for row in traces:
        key = (row["step"], row["person_id"], row["domain"], row["member"])
        detail = json.loads(row["detail"])
        attempts = [call.context.attempt for call in by_deliberation.get(key, [])]
        assert row["mind"] == "llm"
        if row["reason"] == SINGLE_OPTION:
            assert attempts == []
        elif row["reason"] == RULE_FALLBACK:
            fallen += 1
            assert attempts == [1, 2]
            assert detail["faults"] == ["not_json", "not_json"]
            assert detail["fallback"]["reason"] in {"threshold", "fallback"}
        else:
            assert attempts == list(range(1, len(detail["faults"]) + 1))
            retried += detail["faults"] == ["not_json", None]
    assert retried > 0
    assert fallen > 0


# --- rejeu


@pytest.mark.slow
def test_the_recorded_run_replays_bit_identically(
    config: SimulationConfig, recorded: RunSummary, tmp_path: Path
) -> None:
    replayed = run_one(config, tmp_path, mind=MindKind.LLM, journal=Replay(recorded.run_dir))
    assert (replayed.status, replayed.n_steps) == ("completed", 240)
    _assert_same_tables(recorded.run_dir, replayed.run_dir)
    meta = _meta(replayed.run_dir)
    assert meta["inference"]["journal"] == "replay"
    assert meta["inference"]["source_run_id"] == recorded.run_id
    assert meta["deliberation"] == _meta(recorded.run_dir)["deliberation"]


# --- esprits des six membres (T-135)


@pytest.mark.slow
def test_a_member_calls_the_llm_only_when_more_than_one_option_is_presented(
    recorded: RunSummary,
) -> None:
    """T-135, J111 (3) : les six délibèrent avec ``LLMMind`` ; une liste d'une option est
    retenue sans appel, et le bébé, à K = 1, n'appelle le modèle de langage qu'une fois K̃
    au-dessus de 1."""
    traces = pq.read_table(recorded.run_dir / "mind_traces.parquet").to_pylist()
    calls = read_calls(recorded.run_dir)
    everyone = {f"h0000-p{index}" for index in range(len(ALL_MEMBERS))}
    assert {row["person_id"] for row in traces} == everyone
    assert {call.context.person_id for call in calls} == everyone
    for row in traces:
        presented = json.loads(row["detail"])["presented"]
        assert (row["reason"] == SINGLE_OPTION) == (len(presented) == 1)
    early = [
        row for row in traces if row["person_id"] == BABY and row["step"] < FIRST_STEP_BABY_MAY_CALL
    ]
    assert early
    assert {row["reason"] for row in early} == {SINGLE_OPTION}
    baby = [call.context.step for call in calls if call.context.person_id == BABY]
    assert min(baby) >= FIRST_STEP_BABY_MAY_CALL


def test_the_command_replays_a_recorded_run(short: RunSummary, tmp_path: Path) -> None:
    """Règle dure 13 : sans réseau ni GPU, la configuration et la graine du run source."""
    args = ["run", "--mind", "llm", "--journal", "replay", "--source", str(short.run_dir)]
    assert main([*args, "--out", str(tmp_path)]) == 0
    (replayed,) = (tmp_path / RUNS_DIR).iterdir()
    _assert_same_tables(short.run_dir, replayed)
    assert _meta(replayed)["inference"]["source_run_id"] == short.run_id


@pytest.mark.parametrize(
    ("update", "differing"),
    [({"seed": 43}, "seed"), ({"horizon_months": 23}, "config_hash")],
)
def test_a_replay_of_another_run_is_refused_before_any_run(
    config: SimulationConfig,
    short: RunSummary,
    tmp_path: Path,
    update: dict[str, Any],
    differing: str,
) -> None:
    other = config.model_copy(update={"horizon_months": 24, **update})
    with pytest.raises(ConfigError, match=differing):
        run_one(other, tmp_path, mind=MindKind.LLM, journal=Replay(short.run_dir))
    assert not (tmp_path / RUNS_DIR).exists()


def test_a_replay_of_a_witness_run_is_refused(config: SimulationConfig, tmp_path: Path) -> None:
    witness = run_one(config.model_copy(update={"horizon_months": 2}), tmp_path / "rule")
    short = config.model_copy(update={"horizon_months": 2})
    with pytest.raises(ConfigError, match="mind"):
        run_one(short, tmp_path / "llm", mind=MindKind.LLM, journal=Replay(witness.run_dir))


def test_an_unread_answer_fails_the_replay_at_the_end_of_the_last_step(
    config: SimulationConfig,
) -> None:
    """Le journal est fermé à la fin du dernier pas : une réponse de trop y est une erreur."""
    short = config.model_copy(update={"horizon_months": 3})
    calls = _calls_of(short, 3)
    extra = replace(calls[-1], rank=calls[-1].rank + 1)

    def replaying(sink: CallSink) -> Journal:
        return Journal.replaying((*calls, extra), sink)

    with FamilyModel(short, mind=MindKind.LLM, journal=replaying) as model:
        model.step()
        model.step()
        with pytest.raises(JournalError, match="pas 2, fermeture du journal.*non lue"):
            model.step()
        assert model.step_index == 2  # le dernier pas a échoué


def test_an_unread_answer_fails_the_last_step_of_the_run(
    config: SimulationConfig, tiny: RunSummary, tmp_path: Path
) -> None:
    """``run.json`` situe l'échec au dernier pas de l'horizon, qui existe (J34)."""
    source = _altered(tiny, tmp_path, extra_rank=1)
    three = config.model_copy(update={"horizon_months": 3})
    with pytest.raises(JournalError, match="non lue"):
        run_one(three, tmp_path / "out", mind=MindKind.LLM, journal=Replay(source))
    (run,) = (tmp_path / "out" / RUNS_DIR).iterdir()
    meta = _meta(run)
    assert (meta["status"], meta["n_steps"]) == ("failed", 2)
    assert (meta["failure"]["type"], meta["failure"]["step"]) == ("JournalError", 2)


def test_a_replay_with_two_answers_of_one_rank_is_refused_before_any_run(
    config: SimulationConfig, tiny: RunSummary, tmp_path: Path
) -> None:
    source = _altered(tiny, tmp_path, extra_rank=0)
    three = config.model_copy(update={"horizon_months": 3})
    with pytest.raises(ConfigError, match="même empreinte et rang"):
        run_one(three, tmp_path / "out", mind=MindKind.LLM, journal=Replay(source))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("content", "message"),
    [("[]", "objet JSON attendu"), ('{"mind": "llm"}', "run_id absent")],
    ids=["list", "no_run_id"],
)
def test_a_replay_of_a_run_json_without_run_id_is_refused(
    config: SimulationConfig, tiny: RunSummary, tmp_path: Path, content: str, message: str
) -> None:
    source = tmp_path / "source"
    shutil.copytree(tiny.run_dir, source)
    (source / RUN_JSON).write_text(content, encoding="utf-8")
    three = config.model_copy(update={"horizon_months": 3})
    with pytest.raises(ConfigError, match=message):
        run_one(three, tmp_path / "out", mind=MindKind.LLM, journal=Replay(source))


def test_a_journal_is_refused_for_a_series(
    config: SimulationConfig, tiny: RunSummary, tmp_path: Path
) -> None:
    """Un journal ne vaut que pour un run : en rejeu, la 2e graine n'a pas de source."""
    three = config.model_copy(update={"horizon_months": 3})
    series = [three, three.model_copy(update={"seed": three.seed + 1})]
    for journal in (Replay(tiny.run_dir), Record(_llm())):
        with pytest.raises(ConfigError, match="un seul run"):
            run_many(series, tmp_path, mind=MindKind.LLM, journal=journal)
    assert not (tmp_path / RUNS_DIR).exists()


def _calls_of(config: SimulationConfig, steps: int) -> list[LLMCall]:
    """Appels d'un run de ``steps`` mois de ``LLMMind`` sur le LLM simulé."""
    calls: list[LLMCall] = []

    def observe(step_calls: tuple[LLMCall, ...]) -> None:
        calls.extend(step_calls)

    with FamilyModel(
        config,
        mind=MindKind.LLM,
        journal=lambda sink: Journal.recording(_llm(), sink),
        on_calls=observe,
    ) as model:
        for _ in range(steps):
            model.step()
    return calls


def test_llm_calls_are_written_even_without_decision_tables(
    tmp_path: Path,
) -> None:
    config = load_config(
        CONFIG_DIR, {**PHASE_2, "output.collect.decisions": "none", "horizon_months": 3}
    )
    run = run_one(config, tmp_path, mind=MindKind.LLM, journal=Record(_llm()))
    tables = _meta(run.run_dir)["tables"]
    assert "mind_traces" not in tables
    assert tables["llm_calls"] > 0
    replayed = run_one(config, tmp_path, mind=MindKind.LLM, journal=Replay(run.run_dir))
    assert replayed.status == "completed"


# --- refus


def test_llm_mind_is_refused_outside_arm_a(tmp_path: Path) -> None:
    """J99 (2) : la configuration de référence, en bras B, est refusée avant tout run."""
    reference = load_config(CONFIG_DIR)
    assert reference.household.allocation.choice_set == "free"
    with pytest.raises(ConfigError, match="bras A"):
        run_one(reference, tmp_path, mind=MindKind.LLM, journal=Record(_llm()))
    assert not (tmp_path / RUNS_DIR).exists()
    with pytest.raises(ConfigError, match="bras A"):
        run_config(CONFIG_DIR, mind=MindKind.LLM)
    with pytest.raises(ConfigError, match="bras A"):
        FamilyModel(reference, mind=MindKind.LLM, journal=lambda s: Journal.recording(_llm(), s))


def test_mind_and_journal_must_agree(config: SimulationConfig, tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="aucun journal"):
        FamilyModel(config, journal=lambda sink: Journal.recording(_llm(), sink))
    with pytest.raises(ConfigError, match="un journal"):
        FamilyModel(config, mind=MindKind.LLM)
    with pytest.raises(ConfigError, match="un journal"):
        run_one(config, tmp_path, mind=MindKind.LLM)
    with pytest.raises(ConfigError, match="aucun journal"):
        run_one(config, tmp_path, journal=Record(_llm()))


def test_an_active_hypothesis_is_refused_with_llm_mind(tmp_path: Path) -> None:
    """J98 ⚑ (f) : aucune hypothèse n'est encore injectée dans les prompts."""
    config_dir = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config_dir)
    path = config_dir / HYPOTHESES_FILE
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    first = content["hypotheses"][0]
    first["citation"] |= {"check": "verified", "location": "p. 99"}
    first["status"] = "active"
    path.write_text(yaml.safe_dump(content, allow_unicode=True, sort_keys=False), "utf-8")
    household = config_dir / "household.yaml"
    run_config(config_dir)  # le témoin ne lit pas les hypothèses
    text = household.read_text(encoding="utf-8")
    assert text.count("choice_set: free") == 1
    household.write_text(text.replace("choice_set: free", "choice_set: reference"), "utf-8")
    with pytest.raises(ConfigError, match=f"hypothèses actives {first['id']}"):
        run_config(config_dir, mind=MindKind.LLM)


@pytest.mark.parametrize(
    "args",
    [
        ("--mind", "llm"),
        ("--mind", "llm", "--journal", "record"),
        ("--mind", "llm", "--journal", "replay"),
        ("--mind", "rule", "--journal", "replay"),
        ("--source", "runs"),
    ],
    ids=str,
)
def test_an_invalid_llm_command_exits_through_argparse(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    with pytest.raises(SystemExit) as exit_:
        main(["run", "--out", str(tmp_path), *args])
    assert exit_.value.code == 2
    assert not (tmp_path / RUNS_DIR).exists()


@pytest.mark.parametrize(
    "fixed", [("--seed", "0"), ("--regime", "on_trigger"), ("--config", "config")], ids=str
)
def test_a_replay_keeps_the_configuration_of_its_source(
    short: RunSummary, tmp_path: Path, fixed: tuple[str, ...]
) -> None:
    args = ["run", "--mind", "llm", "--journal", "replay", "--source", str(short.run_dir)]
    with pytest.raises(SystemExit) as exit_:
        main([*args, "--out", str(tmp_path), *fixed])
    assert exit_.value.code == 2


# --- ordre des traces


def test_traces_follow_the_order_of_requests_whatever_the_order_of_answers(
    config: SimulationConfig,
) -> None:
    """J96 ⚑ (c) : le serveur répond d'autant plus tard que la graine est petite."""
    order: list[tuple[str, DecisionDomain, str]] = []
    traces: list[MindTrace] = []
    llm = _llm()

    async def late(request: LLMRequest) -> LLMResponse:
        for _ in range(5 - request.seed % 5):
            await asyncio.sleep(0)
        return await llm(request)

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        order.extend(request.key for request in requests)
        return await resolve_together(requests)

    short = config.model_copy(update={"horizon_months": 3})
    with FamilyModel(
        short,
        mind=MindKind.LLM,
        journal=lambda sink: Journal.recording(late, sink),
        resolver=resolver,
        on_traces=lambda collected: traces.extend(collected.traces),
    ) as model:
        for _ in range(3):
            model.step()
    assert [(t.person_id, t.domain, t.member) for t in traces] == order


class _LateServer:
    """LLM simulé qui répond d'autant plus tard que le reste de la graine modulo 5 est petit ;
    il compte les appels en cours et note les graines au départ et à la réponse."""

    def __init__(self) -> None:
        self._llm = _llm()
        self.flying = self.peak = 0
        self.started: list[int] = []
        self.answered: list[int] = []

    async def __call__(self, request: LLMRequest) -> LLMResponse:
        self.flying += 1
        self.peak = max(self.peak, self.flying)
        self.started.append(request.seed)
        try:
            for _ in range(5 - request.seed % 5):
                await asyncio.sleep(0)
            return await self._llm(request)
        finally:
            self.flying -= 1
            self.answered.append(request.seed)


def _record_late(
    config: SimulationConfig, out: Path, limit: int | None
) -> tuple[RunSummary, _LateServer]:
    """Run de 3 mois enregistré sur ``_LateServer``, au plus ``limit`` appels à la fois."""
    server = _LateServer()
    backend = server if limit is None else bounded(server, limit)
    three = config.model_copy(update={"horizon_months": 3})
    return run_one(three, out, mind=MindKind.LLM, journal=Record(backend)), server


@pytest.fixture(scope="module")
def natural_peak(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> int:
    """Appels simultanés au plus, sans borne : la concurrence propre au foyer."""
    _, server = _record_late(config, tmp_path_factory.mktemp("unbounded"), None)
    return server.peak


@pytest.mark.parametrize("limit", [1, 2, REFERENCE_BOUND])
def test_the_run_depends_neither_on_the_concurrency_bound_nor_on_the_order_of_answers(
    config: SimulationConfig, tiny: RunSummary, tmp_path: Path, natural_peak: int, limit: int
) -> None:
    """J101 ⚑ (e), T-135 : les six délibèrent ensemble, ceux dont la liste a plus d'une option
    appellent le serveur, au plus ``limit`` à la fois (la borne de
    ``config/infrastructure.yaml`` comprise), et les réponses arrivent dans le désordre ; le
    run est celui d'un serveur qui répond aussitôt, durées des appels exceptées."""
    # au plus une délibération par membre concerné et par sous-phase (J112 (5))
    assert 1 < natural_peak <= len(ALL_MEMBERS)
    run, server = _record_late(config, tmp_path, limit)
    assert server.peak == min(limit, natural_peak)
    if limit > 1:
        assert server.answered != server.started
    _assert_same_tables(tiny.run_dir, run.run_dir, compare_latency=False)


def test_traces_of_a_failed_step_follow_the_order_of_requests(config: SimulationConfig) -> None:
    """J96 ⚑ (c) : une délibération du pas 1 échoue (serveur en panne) ; les autres finissent
    dans le désordre, et leurs traces, collectées malgré l'échec, suivent l'ordre des
    requêtes."""
    order: list[tuple[str, DecisionDomain, str]] = []
    traces: list[MindTrace] = []
    llm = _llm()
    armed = failed = False

    async def flaky(request: LLMRequest) -> LLMResponse:
        nonlocal failed
        for _ in range(5 - request.seed % 5):
            await asyncio.sleep(0)
        if armed and not failed:
            failed = True
            raise InferenceError("serveur injoignable")
        return await llm(request)

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        nonlocal armed
        armed = requests[0].situation.percept.step == 1
        if armed:
            order.extend(request.key for request in requests)
        return await resolve_together(requests)

    def observe(collected: StepTraces) -> None:
        if collected.step == 1:
            traces.extend(collected.traces)

    with FamilyModel(
        config,
        mind=MindKind.LLM,
        journal=lambda sink: Journal.recording(flaky, sink),
        resolver=resolver,
        on_traces=observe,
    ) as model:
        model.step()
        with pytest.raises(InferenceError, match="serveur injoignable"):
            model.step()
    keys = [(t.person_id, t.domain, t.member) for t in traces]
    assert len(keys) == len(order) - 1
    assert keys == [key for key in order if key in set(keys)]
