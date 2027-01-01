"""Enregistrement d'un run de ``LLMMind`` : esprit par membre, journal par pas, reprise d'un run
coupé, commande ``run --mind llm --journal record`` (ODD v2 SM13, SM18 ; J101 ; T-130).

Critères d'acceptation :
- ``LLMMind`` ne va qu'aux membres que ``household.stylized.llm_members`` désigne, que
  ``run.json`` nomme ; les autres, et tous dans un run du témoin, ont le témoin ; un run du
  témoin ne dépend pas de la désignation, et le premier pas d'un membre non désigné est celui
  du run du témoin ; une désignation inconnue, en double ou vide est refusée (J101 (1)) ;
  la configuration de référence désigne les six, et le bébé, à K = 1, n'appelle pas le modèle
  de langage sur 12 mois (T-135, J112) ; les tests de la reprise tournent avec les six ;
- en ``record``, chaque pas achevé écrit ses appels dans le journal du run, même sans appel ;
  un pas en échec n'en écrit pas (J101 (7)) ;
- un run coupé se reprend depuis ses pas achevés : les mêmes tables au bit près qu'un run
  d'une traite, hors la durée des appels faits après la reprise (``latency_s``, mesurée à
  chaque appel), sans redemander au serveur les réponses déjà enregistrées ; ``run.json`` porte
  le run coupé et le nombre de pas relus ; un run coupé illisible, troué ou d'une autre
  configuration est refusé avant tout run ; seul se reprend un run arrêté par une panne du
  serveur, interrompu ou sans ``run.json`` (J101 (2)) ;
- la commande enregistre, reprend et rejoue, avec les réglages d'infrastructure et les
  hypothèses actives dans ``run.json`` ; elle refuse les options incohérentes avant tout run,
  rend 1 si le serveur n'est pas prêt et rapporte une panne du serveur (J101 (3), (8)).

Le serveur est le LLM simulé (règle dure 16) : la commande reçoit son transport et son attente
du serveur par substitution, sans réseau.
"""

import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm import __main__ as command
from family_abm.__main__ import main
from family_abm.config.loader import (
    INFRASTRUCTURE_FILE,
    active_hypotheses_hash,
    load_config,
    load_hypotheses,
    load_infrastructure,
)
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import ConfigError, InferenceError, JournalError
from family_abm.core.types import MindKind
from family_abm.inference.journal import LLMRequest, LLMResponse
from family_abm.inference.mock import ScriptedLLM
from family_abm.io.parquet import JOURNAL_DIR, RESOLVED_CONFIG, RUN_JSON, RUNS_DIR, read_journal
from family_abm.minds.llm_mind import LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION
from family_abm.model.runner import (
    ActiveHypotheses,
    Record,
    Replay,
    RunSummary,
    read_resume,
    run_one,
)

ARM_A = {"household.allocation.choice_set": "reference"}
HORIZON = 12
CUT = 5  # pas achevés du run coupé
LLM_REASONS = frozenset({LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION})
INVALID_EVERY = 7
TABLES = ("ledger", "events", "mind_traces", "plans", "llm_calls", "nta_person_steps")
WITNESS_TABLES = tuple(name for name in TABLES if name != "llm_calls")


def _answer(request: LLMRequest) -> str:
    """Une option tirée de la graine ; pas du JSON pour une graine sur sept."""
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


class _FailingAfter:
    """Serveur qui tombe en panne après ``n`` réponses (ou dont l'appel est interrompu :
    ``error``)."""

    def __init__(self, n: int, error: BaseException | None = None) -> None:
        self._inner = _llm()
        self._left = n
        self._error = InferenceError("panne simulée du serveur") if error is None else error

    async def __call__(self, request: LLMRequest) -> LLMResponse:
        if self._left == 0:
            raise self._error
        self._left -= 1
        return await self._inner(request)


def _meta(run: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    return loaded


def _rows(run: Path, table: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = pq.read_table(run / f"{table}.parquet").to_pylist()
    return rows


def _assert_same_tables(
    first: Path, second: Path, *, resumed_at: int | None = None, tables: tuple[str, ...] = TABLES
) -> None:
    """Mêmes tables, hors ``run_id`` ; après une reprise au pas ``resumed_at``, la durée des
    appels nouveaux est mesurée à nouveau : seule celle des appels relus est comparée."""
    for name in tables:
        a = pq.read_table(first / f"{name}.parquet").drop_columns(["run_id"])
        b = pq.read_table(second / f"{name}.parquet").drop_columns(["run_id"])
        assert a.num_rows > 0, name
        if name == "llm_calls" and resumed_at is not None:
            relus = [
                (x["latency_s"], y["latency_s"])
                for x, y in zip(a.to_pylist(), b.to_pylist(), strict=True)
                if x["step"] < resumed_at
            ]
            assert all(x == y for x, y in relus)
            a, b = a.drop_columns(["latency_s"]), b.drop_columns(["latency_s"])
        assert a.equals(b), name


def _cut(run: RunSummary, into: Path, steps: int = CUT) -> Path:
    """Run coupé après ``steps`` pas achevés : sa configuration résolue, le journal de ces pas
    et le fichier provisoire du pas suivant, comme après un arrêt brutal."""
    cut = into / RUNS_DIR / run.run_dir.name
    (cut / JOURNAL_DIR).mkdir(parents=True)
    shutil.copy(run.run_dir / RESOLVED_CONFIG, cut / RESOLVED_CONFIG)
    for step in range(steps):
        name = f"step={step:04d}.parquet"
        shutil.copy(run.run_dir / JOURNAL_DIR / name, cut / JOURNAL_DIR / name)
    (cut / JOURNAL_DIR / f"step={steps:04d}.parquet.partial").write_bytes(b"inachev")
    return cut


@pytest.fixture(scope="module")
def config() -> SimulationConfig:
    return load_config(CONFIG_DIR, {**ARM_A, "horizon_months": HORIZON})


@pytest.fixture(scope="module")
def full(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois enregistré d'une traite, les six sur ``LLMMind`` (configuration de
    référence, T-135)."""
    return run_one(
        config, tmp_path_factory.mktemp("full"), mind=MindKind.LLM, journal=Record(_llm())
    )


def _father_only(config: SimulationConfig) -> SimulationConfig:
    """``config``, le père seul sur ``LLMMind`` (désignation de la phase 3, J101 (1))."""
    stylized = config.household.stylized.model_copy(update={"llm_members": ("father",)})
    household = config.household.model_copy(update={"stylized": stylized})
    return config.model_copy(update={"household": household})


@pytest.fixture(scope="module")
def alone(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois enregistré, le père seul sur ``LLMMind``."""
    out = tmp_path_factory.mktemp("alone")
    return run_one(_father_only(config), out, mind=MindKind.LLM, journal=Record(_llm()))


@pytest.fixture(scope="module")
def witness(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run du témoin de 12 mois, sur la même configuration que ``full``."""
    return run_one(config, tmp_path_factory.mktemp("witness"))


# --- esprit par membre


def test_the_reference_configuration_gives_llm_mind_to_the_six(
    config: SimulationConfig, full: RunSummary
) -> None:
    """T-135, J111 (3) : les six, le bébé compris ; sur 12 mois, le bébé (K = 1) retient son
    statu quo sans appel."""
    keys = [member.key for member in config.household.stylized.members]
    assert set(config.household.stylized.llm_members) == set(keys)
    assert set(_meta(full.run_dir)["inference"]["llm_members"]) == set(keys)
    traces = _rows(full.run_dir, "mind_traces")
    everyone = {f"h0000-p{index}" for index in range(len(keys))}
    assert {t["person_id"] for t in traces} == everyone
    assert {t["mind"] for t in traces} == {"llm"}
    baby = f"h0000-p{keys.index('baby')}"
    assert {t["reason"] for t in traces if t["person_id"] == baby} == {SINGLE_OPTION}
    calls = {row["person_id"] for row in _rows(full.run_dir, "llm_calls")}
    assert calls == everyone - {baby}


def test_only_the_designated_member_has_llm_mind(alone: RunSummary) -> None:
    assert _meta(alone.run_dir)["inference"]["llm_members"] == ["father"]
    traces = _rows(alone.run_dir, "mind_traces")
    father = {t["person_id"] for t in traces if t["reason"] in LLM_REASONS}
    assert father == {"h0000-p0"}
    witnesses = {t["person_id"] for t in traces if t["reason"] not in LLM_REASONS}
    assert witnesses >= {f"h0000-p{index}" for index in range(1, 6)}
    assert {row["person_id"] for row in _rows(alone.run_dir, "llm_calls")} == {"h0000-p0"}


def test_a_witness_run_gives_the_witness_to_everyone(witness: RunSummary) -> None:
    assert not {t["reason"] for t in _rows(witness.run_dir, "mind_traces")} & LLM_REASONS
    assert _meta(witness.run_dir)["inference"] is None


def test_a_witness_run_does_not_depend_on_the_designation(
    config: SimulationConfig, witness: RunSummary, tmp_path: Path
) -> None:
    father_only = run_one(_father_only(config), tmp_path)
    # la clé entre dans l'empreinte de la configuration
    assert _meta(father_only.run_dir)["config_hash"] != _meta(witness.run_dir)["config_hash"]
    _assert_same_tables(witness.run_dir, father_only.run_dir, tables=WITNESS_TABLES)


def test_a_member_not_designated_starts_as_in_the_witness_run(
    alone: RunSummary, witness: RunSummary
) -> None:
    """Au premier pas, rien de ce que décide le père n'a encore joué : les traces des membres
    non désignés sont celles du run du témoin (mêmes tirages, même esprit)."""

    def first_step(run: RunSummary) -> list[dict[str, Any]]:
        rows = _rows(run.run_dir, "mind_traces")
        kept = [r for r in rows if r["step"] == 0 and r["person_id"] != "h0000-p0"]
        return [{k: v for k, v in r.items() if k != "run_id"} for r in kept]

    assert first_step(alone)
    assert first_step(alone) == first_step(witness)


@pytest.mark.parametrize(
    ("members", "message"),
    [([], "llm_members"), (["father", "father"], "doublons"), (["uncle"], "pas des membres")],
)
def test_an_invalid_designation_is_refused(members: list[str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_config(CONFIG_DIR, {"household.stylized.llm_members": members})


# --- journal par pas


def test_each_finished_step_writes_its_calls_to_the_journal(full: RunSummary) -> None:
    steps, rows = read_journal(full.run_dir)
    assert steps == HORIZON
    assert rows == _rows(full.run_dir, "llm_calls")
    names = sorted(path.name for path in (full.run_dir / JOURNAL_DIR).iterdir())
    assert names == [f"step={step:04d}.parquet" for step in range(HORIZON)]


def test_a_failed_step_writes_no_journal_and_the_run_resumes_from_it(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    """Une panne du serveur au pas 3 arrête le run (J94 (3)) ; repris, il redonne le run
    d'une traite."""
    calls = _rows(full.run_dir, "llm_calls")
    before = sum(row["step"] < 3 for row in calls)
    assert any(row["step"] == 3 for row in calls)
    with pytest.raises(InferenceError, match="panne simulée"):
        run_one(config, tmp_path / "cut", mind=MindKind.LLM, journal=Record(_FailingAfter(before)))
    (failed,) = (tmp_path / "cut" / RUNS_DIR).iterdir()
    assert _meta(failed)["status"] == "failed" and _meta(failed)["failure"]["step"] == 3
    assert read_journal(failed)[0] == 3
    resumed = run_one(
        config, tmp_path / "resumed", mind=MindKind.LLM, journal=Record(_llm(), resume=failed)
    )
    assert resumed.status == "completed"
    _assert_same_tables(full.run_dir, resumed.run_dir, resumed_at=0)  # durées : autre serveur


def test_a_run_cut_before_its_first_step_ends_resumes_from_step_zero(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    with pytest.raises(InferenceError, match="panne simulée"):
        run_one(config, tmp_path / "cut", mind=MindKind.LLM, journal=Record(_FailingAfter(0)))
    (failed,) = (tmp_path / "cut" / RUNS_DIR).iterdir()
    assert read_journal(failed) == (0, [])  # journal vide, créé à l'ouverture
    resumed = run_one(
        config, tmp_path / "resumed", mind=MindKind.LLM, journal=Record(_llm(), resume=failed)
    )
    assert resumed.status == "completed"
    assert _meta(resumed.run_dir)["inference"]["resumed_from"]["steps"] == 0
    _assert_same_tables(full.run_dir, resumed.run_dir, resumed_at=0)


def test_an_interrupted_run_keeps_its_finished_steps_and_resumes(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    """Le noyau Kaggle interrompt le run (SIGINT) : ``run.json`` d'abord (J34), les pas
    achevés restent au journal, et le run se reprend."""
    before = sum(row["step"] < 2 for row in _rows(full.run_dir, "llm_calls"))
    server = _FailingAfter(before, KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        run_one(config, tmp_path / "cut", mind=MindKind.LLM, journal=Record(server))
    (cut,) = (tmp_path / "cut" / RUNS_DIR).iterdir()
    assert _meta(cut)["failure"]["type"] == "KeyboardInterrupt"
    assert read_journal(cut)[0] == 2
    resumed = run_one(
        config, tmp_path / "resumed", mind=MindKind.LLM, journal=Record(_llm(), resume=cut)
    )
    assert resumed.status == "completed"
    _assert_same_tables(full.run_dir, resumed.run_dir, resumed_at=0)


# --- reprise


def test_a_cut_run_resumes_bit_identically_without_asking_again(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    cut = _cut(full, tmp_path / "cut")
    server = _llm()
    resumed = run_one(
        config, tmp_path / "resumed", mind=MindKind.LLM, journal=Record(server, resume=cut)
    )
    assert (resumed.status, resumed.n_steps) == ("completed", HORIZON)
    _assert_same_tables(full.run_dir, resumed.run_dir, resumed_at=CUT)
    later = [row for row in _rows(full.run_dir, "llm_calls") if row["step"] >= CUT]
    assert len(server.requests) == len(later)
    inference = _meta(resumed.run_dir)["inference"]
    assert inference["journal"] == "record"
    assert inference["resumed_from"] == {"run_id": full.run_id, "steps": CUT}
    assert read_journal(resumed.run_dir)[0] == HORIZON
    replayed = run_one(
        config, tmp_path / "replayed", mind=MindKind.LLM, journal=Replay(resumed.run_dir)
    )
    _assert_same_tables(resumed.run_dir, replayed.run_dir)  # le rejeu reprend les durées


def test_a_cut_run_that_finished_every_step_asks_nothing(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    cut = _cut(full, tmp_path / "cut", steps=HORIZON)
    server = ScriptedLLM()
    resumed = run_one(config, tmp_path, mind=MindKind.LLM, journal=Record(server, resume=cut))
    assert resumed.status == "completed" and server.requests == ()
    _assert_same_tables(full.run_dir, resumed.run_dir)


def _gap(cut: Path) -> None:
    (cut / JOURNAL_DIR / "step=0002.parquet").unlink()


def _stray(cut: Path) -> None:
    (cut / JOURNAL_DIR / "notes.txt").write_text("?", encoding="utf-8")


def _no_journal(cut: Path) -> None:
    shutil.rmtree(cut / JOURNAL_DIR)


def _no_config(cut: Path) -> None:
    (cut / RESOLVED_CONFIG).unlink()


def _misplaced(cut: Path) -> None:
    journal = cut / JOURNAL_DIR
    (journal / "step=0001.parquet").replace(journal / "step=0000.parquet")
    shutil.copy(journal / "step=0002.parquet", journal / "step=0001.parquet")


def _truncated(cut: Path) -> None:
    (cut / JOURNAL_DIR / "step=0001.parquet").write_bytes(b"PAR1")


def _unreadable_meta(cut: Path) -> None:
    (cut / RUN_JSON).write_text("{coupé", encoding="utf-8")


@pytest.mark.parametrize(
    ("spoil", "message"),
    [
        (_gap, "troué"),
        (_stray, "pas un fichier du journal"),
        (_no_journal, "pas de journal"),
        (_no_config, "absent"),
        (_misplaced, "autre pas"),
        (_truncated, "fichier du journal illisible"),
        (_unreadable_meta, "illisible"),
    ],
    ids=lambda value: getattr(value, "__name__", str(value)),
)
def test_an_unusable_cut_run_is_refused_before_any_run(
    config: SimulationConfig, full: RunSummary, tmp_path: Path, spoil: Any, message: str
) -> None:
    cut = _cut(full, tmp_path / "cut")
    spoil(cut)
    out = tmp_path / "out"
    with pytest.raises(ConfigError, match=message):
        run_one(config, out, mind=MindKind.LLM, journal=Record(_llm(), resume=cut))
    assert not out.exists()


FAILURE: dict[str, Any] = {
    "type": None,
    "message": "arrêt",
    "inv_id": None,
    "step": CUT,
    "household_id": None,
    "detail": None,
    "collector_error": None,
}


def _stopped(full: RunSummary, cut: Path, **changes: Any) -> None:
    """``run.json`` du run coupé : celui du run d'une traite, arrêté, modifié par ``changes``."""
    meta = _meta(full.run_dir) | {"status": "failed"} | changes
    (cut / RUN_JSON).write_text(json.dumps(meta), encoding="utf-8")


@pytest.mark.parametrize("kind", ["InferenceError", "KeyboardInterrupt"])
def test_a_run_stopped_by_the_server_or_interrupted_resumes(
    config: SimulationConfig, full: RunSummary, tmp_path: Path, kind: str
) -> None:
    cut = _cut(full, tmp_path)
    _stopped(full, cut, failure=FAILURE | {"type": kind})
    assert read_resume(cut, config)[1] == CUT


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"status": "completed", "failure": None}, "run complet"),
        (
            {"failure": FAILURE | {"type": "InvariantViolation", "inv_id": "I1"}},
            "InvariantViolation",
        ),
        ({"failure": FAILURE | {"type": "JournalError"}}, "JournalError"),
        ({"failure": FAILURE | {"type": "ValueError"}}, "ValueError"),
        ({"failure": None}, "None"),
        ({"failure": FAILURE | {"type": "InferenceError"}, "scenario_id": "autre"}, "scénario"),
        ({"failure": FAILURE | {"type": "InferenceError"}, "mind": "rule"}, "esprit"),
    ],
)
def test_a_run_stopped_otherwise_or_finished_is_not_resumed(
    config: SimulationConfig,
    full: RunSummary,
    tmp_path: Path,
    changes: dict[str, Any],
    message: str,
) -> None:
    """Une autre réponse du serveur au pas en échec pourrait effacer l'échec (règle dure 5)."""
    cut = _cut(full, tmp_path)
    _stopped(full, cut, **changes)
    with pytest.raises(ConfigError, match=message):
        read_resume(cut, config)


def test_a_cut_run_of_another_configuration_or_directory_is_refused(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    cut = _cut(full, tmp_path / "cut")
    other = config.model_copy(update={"seed": config.seed + 1})
    with pytest.raises(ConfigError, match="configuration ou graine"):
        run_one(other, tmp_path, mind=MindKind.LLM, journal=Record(_llm(), resume=cut))
    renamed = cut.rename(cut.with_name("coupé"))
    with pytest.raises(ConfigError, match="pas un répertoire de run"):
        run_one(config, tmp_path, mind=MindKind.LLM, journal=Record(_llm(), resume=renamed))


def test_a_cut_run_that_diverges_stops_before_the_server(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    """Un journal dont les requêtes ne sont plus celles du run (code changé entre deux
    sessions, ici une autre graine sous la même configuration résolue) arrête le run au premier
    écart, sans appel au serveur."""
    cut = _cut(full, tmp_path / "cut")
    other = config.model_copy(update={"seed": config.seed + 1})
    text = yaml.safe_dump(other.model_dump(mode="json"), allow_unicode=True)
    (cut / RESOLVED_CONFIG).write_text(text, encoding="utf-8")
    server = _llm()
    with pytest.raises(JournalError, match="absente du journal"):
        run_one(other, tmp_path, mind=MindKind.LLM, journal=Record(server, resume=cut))
    assert server.requests == ()


# --- run.json d'un enregistrement de la commande


def test_the_record_metadata_carry_infrastructure_and_hypotheses(
    config: SimulationConfig, tmp_path: Path
) -> None:
    settings = load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE)
    hypotheses = ActiveHypotheses((), active_hypotheses_hash(load_hypotheses(CONFIG_DIR)))
    short = config.model_copy(update={"horizon_months": 2})
    journal = Record(_llm(), infrastructure=settings.summary(), hypotheses=hypotheses)
    run = run_one(short, tmp_path, mind=MindKind.LLM, journal=journal)
    inference = _meta(run.run_dir)["inference"]
    assert inference["infrastructure"] == settings.summary()
    assert inference["active_hypotheses"] == []
    assert inference["active_hypotheses_hash"] == hypotheses.hash


# --- commande


@pytest.fixture
def arm_a(tmp_path: Path) -> Path:
    """Copie de ``config/`` en bras A de M2 (J99 (2)), ``LLMMind`` aux membres que la
    configuration désigne (les six depuis T-135)."""
    config_dir = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config_dir)
    household = config_dir / "household.yaml"
    text = household.read_text(encoding="utf-8")
    assert text.count("choice_set: free") == 1
    household.write_text(text.replace("choice_set: free", "choice_set: reference"), "utf-8")
    return config_dir


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Any]]:
    """Le transport de la commande remplacé par le LLM simulé, et son attente par un relevé."""
    waited: list[Any] = []
    monkeypatch.setattr(command, "wait_for_server", lambda *args: waited.append(args))
    monkeypatch.setattr(command, "http_backend", lambda settings: _llm())
    yield waited


def _record(*args: str) -> list[str]:
    return ["run", "--mind", "llm", "--journal", "record", *args]


def test_the_command_records_then_replays(arm_a: Path, server: list[Any], tmp_path: Path) -> None:
    out = tmp_path / "recorded"
    assert main(_record("--config", str(arm_a), "--horizon", "3", "--out", str(out))) == 0
    (run,) = (out / RUNS_DIR).iterdir()
    settings = load_infrastructure(arm_a / INFRASTRUCTURE_FILE)
    ((waited_settings, model),) = server
    assert (waited_settings, model) == (settings, load_config(arm_a).inference.model)
    inference = _meta(run)["inference"]
    assert inference["infrastructure"] == settings.summary()
    assert inference["active_hypotheses"] == []
    assert inference["active_hypotheses_hash"] == active_hypotheses_hash(load_hypotheses(arm_a))
    assert read_journal(run)[0] == 3
    replay = ["run", "--mind", "llm", "--journal", "replay", "--source", str(run)]
    assert main([*replay, "--out", str(tmp_path / "replayed")]) == 0
    (replayed,) = (tmp_path / "replayed" / RUNS_DIR).iterdir()
    for name in TABLES:
        a = pq.read_table(run / f"{name}.parquet").drop_columns(["run_id"])
        assert a.equals(pq.read_table(replayed / f"{name}.parquet").drop_columns(["run_id"]))


def test_the_command_resumes_a_cut_run(full: RunSummary, server: list[Any], tmp_path: Path) -> None:
    cut = _cut(full, tmp_path / "cut")
    out = tmp_path / "resumed"
    assert main(_record("--resume", str(cut), "--out", str(out))) == 0
    (resumed,) = (out / RUNS_DIR).iterdir()
    _assert_same_tables(full.run_dir, resumed, resumed_at=CUT)
    assert _meta(resumed)["inference"]["resumed_from"] == {"run_id": full.run_id, "steps": CUT}


def test_the_server_option_replaces_the_address(
    arm_a: Path, server: list[Any], tmp_path: Path
) -> None:
    args = _record("--config", str(arm_a), "--horizon", "1", "--server", "http://10.0.0.9:8001")
    assert main([*args, "--out", str(tmp_path)]) == 0
    ((settings, _),) = server
    assert settings.server_url == "http://10.0.0.9:8001"


@pytest.mark.parametrize(
    "args",
    [
        _record("--seeds", "1-2"),
        _record("--source", "runs"),
        _record("--resume", "runs", "--seed", "4"),
        _record("--resume", "runs", "--config", "config"),
        _record("--resume", "runs", "--horizon", "2"),
        _record(),  # configuration de référence : bras B, refusé à LLMMind
        _record("--server", "localhost:8000"),
        _record("--infrastructure", "absent.yaml"),
        ["run", "--mind", "llm", "--journal", "replay", "--source", "runs", "--server", "x"],
        ["run", "--mind", "llm", "--journal", "replay", "--source", "runs", "--resume", "x"],
        ["run", "--mind", "rule", "--server", "http://127.0.0.1:8000"],
        ["run", "--mind", "rule", "--resume", "runs"],
    ],
    ids=str,
)
def test_an_inconsistent_record_command_exits_through_argparse(
    arm_a: Path, server: list[Any], tmp_path: Path, args: list[str]
) -> None:
    if "--server" in args and "record" in args or "--infrastructure" in args:
        args = [*args, "--config", str(arm_a)]
    with pytest.raises(SystemExit) as exit_:
        main([*args, "--out", str(tmp_path)])
    assert exit_.value.code == 2
    assert not server
    assert not (tmp_path / RUNS_DIR).exists()


def test_a_server_that_is_not_ready_exits_with_one_before_any_run(
    arm_a: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def not_ready(*args: Any) -> None:
        raise InferenceError("serveur http://127.0.0.1:8000 : pas prêt après 1800.0 s")

    monkeypatch.setattr(command, "wait_for_server", not_ready)
    with pytest.raises(SystemExit) as exit_:
        main(_record("--config", str(arm_a), "--out", str(tmp_path)))
    assert exit_.value.code == 1
    assert not (tmp_path / RUNS_DIR).exists()


def test_a_server_failure_ends_the_run_and_tells_how_to_resume(
    arm_a: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(command, "wait_for_server", lambda *args: None)
    monkeypatch.setattr(command, "http_backend", lambda settings: _FailingAfter(2))
    assert main(_record("--config", str(arm_a), "--horizon", "3", "--out", str(tmp_path))) == 1
    assert "--resume" in capsys.readouterr().err
    (run,) = (tmp_path / RUNS_DIR).iterdir()
    assert _meta(run)["status"] == "failed"
