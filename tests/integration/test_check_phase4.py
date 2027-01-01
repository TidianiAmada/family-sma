"""Mesures du premier run de la phase 4 (``scripts/check_phase4.py first`` ; ODD v2 SM18,
*Mesures de la phase 4* ; J111 ⚑ (m), (n) ; J113).

Le script n'est pas un module du paquet : il est chargé par son chemin. Il mesure ici des runs
courts des six membres sur ``LLMMind``, enregistrés sur le LLM simulé (règle dure 16) avec les
réglages d'infrastructure de la commande ``record``. Les cas d'entrée altérée (run.json,
configuration, tables, journal du serveur) se font sur des copies des runs.

Critères d'acceptation :
- les conditions déclarées du premier run se lisent une par une, et chacune, mise en défaut
  seule, est la seule à tomber ;
- le bloc E se donne aussi par délibérant, concordant entre traces et ``llm_calls`` ; le bébé,
  sans appel sur 12 mois, y figure avec ses délibérations à une option ; raisons de fin et
  plus long contexte se donnent par domaine, une réponse inachevée donne une alerte ;
- la mesure (n) lit la situation montrée du premier essai de chaque allocation avec appel, en
  compte autant que ``run.json``, et refuse des projections qui ne sont pas les options
  présentées ;
- le critère (1) suit la vérification des invariants à chaque pas ; le critère (2) tient à la
  tolérance cumulée sur l'année, et non à celle d'un pas, et tombe au-delà, avec un arrêt ;
- le débit se donne par session, une session reprise ne comptant que ses propres appels ; le
  journal du serveur de chaque session se lit sur ses relevés, et son absence, un format
  inconnu ou l'absence de relevé occupé donnent trois alertes distinctes ;
- la commande écrit le rapport, rejoue le run au bit près et rend 0 sans repli ; un repli au
  delà de 1 % demande un arrêt (3), comme un run en échec ; un run du témoin ou sans traces est
  refusé (2).
"""

import importlib.util
import json
import math
import shutil
import sys
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import INFRASTRUCTURE_FILE, load_config, load_infrastructure
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import InferenceError
from family_abm.core.types import MindKind
from family_abm.inference.journal import LLMRequest, LLMResponse
from family_abm.inference.mock import ScriptedLLM
from family_abm.io.parquet import RESOLVED_CONFIG, RUN_JSON, RUNS_DIR
from family_abm.model.runner import Record, RunSummary, run_one

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
HORIZON = 12
CUT = 4  # pas achevés du run coupé
INVALID_EVERY = 3
RELATIVE = 1e-9  # ε relatif de I3 à I5 (nta/invariants.py)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_phase4", SCRIPTS / "check_phase4.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_phase4"] = module
    spec.loader.exec_module(module)
    return module


check = _load()


def _valid(request: LLMRequest) -> str:
    assert request.response_schema is not None
    keys = list(json.loads(request.response_schema)["properties"].items())
    content: dict[str, str] = {keys[0][0]: "Raison simulée."}
    for rank, (key, schema) in enumerate(keys[1:]):
        content[key] = schema["enum"][(request.seed + rank) % len(schema["enum"])]
    return json.dumps(content, ensure_ascii=False)


def _answer(request: LLMRequest) -> str:
    """Invalide pour une graine sur trois : des reprises et des replis."""
    return "Je ne sais pas." if request.seed % INVALID_EVERY == 0 else _valid(request)


class _FailingAfter:
    """Serveur qui tombe en panne après ``n`` réponses."""

    def __init__(self, n: int) -> None:
        self._inner = ScriptedLLM(rule=_answer)
        self._left = n

    async def __call__(self, request: LLMRequest) -> LLMResponse:
        if self._left == 0:
            raise InferenceError("panne simulée du serveur")
        self._left -= 1
        return await self._inner(request)


def _record(backend: Any, resume: Path | None = None) -> Record:
    settings = load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE)
    return Record(backend, resume=resume, infrastructure=settings.summary())


def _rows(run: Path, table: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = pq.read_table(run / f"{table}.parquet").to_pylist()
    return rows


def _copy(run: Path, root: Path) -> Path:
    target = root / RUNS_DIR / run.name
    shutil.copytree(run, target)
    return target


def _set_column(run: Path, table: str, column: str, values: list[Any], kind: pa.DataType) -> None:
    path = run / f"{table}.parquet"
    data = pq.read_table(path)
    index = data.schema.get_field_index(column)
    pq.write_table(data.set_column(index, column, pa.array(values, kind)), path)


def _situation(messages: str) -> dict[str, Any]:
    """Lecture indépendante de la situation montrée : ligne JSON du premier message
    utilisateur."""
    user = next(m["content"] for m in json.loads(messages) if m["role"] == "user")
    (found,) = [json.loads(line) for line in user.splitlines() if line.startswith("{")]
    assert isinstance(found, dict)
    return found


@pytest.fixture(scope="module")
def config() -> SimulationConfig:
    """Bras A, six membres sur ``LLMMind`` (configuration de référence, T-135), 12 mois."""
    return load_config(
        CONFIG_DIR, {"household.allocation.choice_set": "reference", "horizon_months": HORIZON}
    )


@pytest.fixture(scope="module")
def full(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois d'une traite, avec des reprises et des replis."""
    out = tmp_path_factory.mktemp("full")
    return run_one(config, out, mind=MindKind.LLM, journal=_record(ScriptedLLM(rule=_answer)))


@pytest.fixture(scope="module")
def clean(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois d'une traite, toutes les réponses valides."""
    out = tmp_path_factory.mktemp("clean")
    return run_one(config, out, mind=MindKind.LLM, journal=_record(ScriptedLLM(rule=_valid)))


@pytest.fixture(scope="module")
def chain(
    config: SimulationConfig, full: RunSummary, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, Path]:
    """Run coupé au pas ``CUT`` après une réponse du pas en échec, puis repris."""
    before = sum(call["step"] < CUT for call in _rows(full.run_dir, "llm_calls"))
    root = tmp_path_factory.mktemp("chain")
    with pytest.raises(InferenceError, match="panne simulée"):
        run_one(config, root / "s1", mind=MindKind.LLM, journal=_record(_FailingAfter(before + 1)))
    (cut,) = (root / "s1" / RUNS_DIR).iterdir()
    backend = ScriptedLLM(rule=_answer)
    resumed = run_one(config, root / "s2", mind=MindKind.LLM, journal=_record(backend, cut))
    return cut, resumed.run_dir


@pytest.fixture(scope="module")
def report(full: RunSummary) -> dict[str, Any]:
    found: dict[str, Any] = check.measure(full.run_dir, [], HORIZON)
    return found


# --- conditions


def test_the_declared_conditions_of_the_first_run_are_read_one_by_one(
    report: dict[str, Any],
) -> None:
    assert report["conditions"] == dict.fromkeys(
        (
            "completed",
            "recorded",
            "six_members",
            "seed",
            "regime",
            "arm_a",
            "bound",
            "no_hypotheses",
        ),
        True,
    )
    assert report["criteria"]["first_run"]
    assert report["run"]["sampling"]["retries"] is not None  # recopié pour comparaison
    assert report["run"]["collect"]["decisions"] == "sample"


def _meta(key: str, value: Any) -> Callable[[dict[str, Any], dict[str, Any]], None]:
    def alter(meta: dict[str, Any], resolved: dict[str, Any]) -> None:
        meta[key] = value

    return alter


def _inference(key: str, value: Any) -> Callable[[dict[str, Any], dict[str, Any]], None]:
    def alter(meta: dict[str, Any], resolved: dict[str, Any]) -> None:
        meta["inference"][key] = value

    return alter


def _bound(meta: dict[str, Any], resolved: dict[str, Any]) -> None:
    meta["inference"]["infrastructure"]["max_concurrency"] = 4


def _father_only(meta: dict[str, Any], resolved: dict[str, Any]) -> None:
    resolved["household"]["stylized"]["llm_members"] = ["father"]


def _free_arm(meta: dict[str, Any], resolved: dict[str, Any]) -> None:
    resolved["household"]["allocation"]["choice_set"] = "free"


@pytest.mark.parametrize(
    ("condition", "alter"),
    [
        ("recorded", _inference("journal", "replay")),
        ("six_members", _father_only),
        ("seed", _meta("seed", 7)),
        ("regime", _meta("regime", "on_trigger")),
        ("arm_a", _free_arm),
        ("bound", _bound),
        ("no_hypotheses", _inference("active_hypotheses", ["H-01"])),
    ],
)
def test_each_condition_alone_falls_when_it_is_altered(
    full: RunSummary,
    tmp_path: Path,
    condition: str,
    alter: Callable[[dict[str, Any], dict[str, Any]], None],
) -> None:
    run = _copy(full.run_dir, tmp_path)
    meta = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    resolved = yaml.safe_load((run / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    alter(meta, resolved)
    (run / RUN_JSON).write_text(json.dumps(meta), encoding="utf-8")
    (run / RESOLVED_CONFIG).write_text(yaml.safe_dump(resolved), encoding="utf-8")
    found = check.measure(run, [], HORIZON)
    assert [name for name, holds in found["conditions"].items() if not holds] == [condition]
    assert not found["criteria"]["first_run"]


def test_a_run_short_of_the_declared_horizon_is_not_complete(full: RunSummary) -> None:
    other = check.measure(full.run_dir, [], HORIZON + 1)
    assert [name for name, holds in other["conditions"].items() if not holds] == ["completed"]


# --- bloc E


def test_block_e_is_given_by_deliberant_and_agrees_with_the_totals(
    report: dict[str, Any],
) -> None:
    found = report["measures"]
    people = found["by_deliberant"]
    assert set(people) == {f"h0000-p{index}" for index in range(6)}
    assert all(counted["consistent"] for counted in people.values())
    for field in ("deliberations", "with_call", "fallbacks", "single_option"):
        assert sum(counted[field] for counted in people.values()) == found[field]
    baby = people["h0000-p5"]  # K = 1 sur 12 mois : ses délibérations sont sans appel
    assert baby["with_call"] == 0
    assert baby["single_option"] == baby["deliberations"] > 0


def test_a_fallback_rate_above_one_percent_asks_a_stop_and_alerts_by_deliberant(
    report: dict[str, Any],
) -> None:
    assert report["measures"]["fallbacks"] > 0
    assert any("taux de repli" in stop for stop in report["stops"])
    assert any(alert.startswith("h0000-p0 : taux de repli") for alert in report["alerts"])


def test_finish_reasons_and_longest_context_are_given_by_domain(
    full: RunSummary, report: dict[str, Any], tmp_path: Path
) -> None:
    calls = _rows(full.run_dir, "llm_calls")
    by_domain = report["measures"]["completions_by_domain"]
    assert set(by_domain) == {call["domain"] for call in calls}
    for domain, counted in by_domain.items():
        mine = [call for call in calls if call["domain"] == domain]
        assert sum(counted["finish_reasons"].values()) == len(mine)
        longest = max(call["prompt_tokens"] + call["completion_tokens"] for call in mine)
        assert counted["context_tokens_max"] == longest
    run = _copy(full.run_dir, tmp_path)
    reasons = [call["finish_reason"] for call in calls]
    index = next(i for i, call in enumerate(calls) if call["domain"] == "care")
    reasons[index] = "length"
    _set_column(run, "llm_calls", "finish_reason", reasons, pa.string())
    alerts = check.measure(run, [], HORIZON)["alerts"]
    assert any(alert.startswith("care : réponses inachevées") for alert in alerts)


# --- mesure (n)


def test_the_same_projection_measure_counts_every_allocation_with_a_call(
    full: RunSummary, report: dict[str, Any]
) -> None:
    found = report["measures"]["same_projection"]
    allocation = report["measures"]["by_domain"]["allocation"]
    assert found["deliberations"] == allocation["with_call"] > 0
    assert found["consistent"]
    first = [
        call
        for call in _rows(full.run_dir, "llm_calls")
        if call["domain"] == "allocation" and call["attempt"] == 1
    ]
    single = sum(len(_situation(call["messages"])["projections"]) == 1 for call in first)
    assert found["single_projection"] == single
    assert sum(found["projections_by_presented"].values()) == len(first)
    by_k = defaultdict(int)
    for key, count in found["projections_by_presented"].items():
        by_k[int(key.split("x")[0])] += count
    assert by_k[1] == single


def test_projections_that_are_not_the_presented_options_are_refused(full: RunSummary) -> None:
    calls = [c for c in _rows(full.run_dir, "llm_calls") if c["domain"] == "allocation"]
    call = dict(calls[0])
    messages = json.loads(call["messages"])
    lines = messages[1]["content"].splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith("{"))
    situation = json.loads(lines[index])
    situation["projections"][0]["options"].append("G0")
    lines[index] = json.dumps(situation)
    messages[1]["content"] = "\n".join(lines)
    call["messages"] = json.dumps(messages)
    with pytest.raises(check.InputError, match=r"discordantes \(pas \d+, h0000-p0"):
        check.same_projection([call], 1)


def test_the_situation_of_a_second_attempt_is_read_in_the_first_user_message(
    full: RunSummary,
) -> None:
    retried = next(c for c in _rows(full.run_dir, "llm_calls") if c["attempt"] == 2)
    assert json.loads(retried["messages"])[-1]["role"] == "user"
    found = check.situation_in_messages(retried["messages"])
    assert found == _situation(retried["messages"])
    empty = json.dumps([{"role": "user", "content": "rien"}])
    with pytest.raises(check.InputError, match=r"\(0\) \(pas 3\)"):
        check.situation_in_messages(empty, "(pas 3)")


# --- critères (1) et (2)


def test_invariants_are_checked_at_every_step(full: RunSummary, report: dict[str, Any]) -> None:
    assert report["criteria"]["invariants_each_step"]
    meta = json.loads((full.run_dir / RUN_JSON).read_text(encoding="utf-8"))
    resolved = yaml.safe_load((full.run_dir / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    assert not check.invariants_each_step(meta | {"invariant_checks": HORIZON - 1}, resolved)
    resolved["checks"]["invariant_run_sample_rate"] = 0.5
    assert not check.invariants_each_step(meta, resolved)


def _annual_tolerance(run: Path, household: str, year: int) -> tuple[float, float]:
    """Tolérance de (2) sur l'année, et la plus grande tolérance d'un de ses pas."""
    by_step: dict[int, float] = defaultdict(float)
    for row in _rows(run, "ledger"):
        if row["household_id"] == household and row["step"] // 12 == year:
            by_step[row["step"]] += row["amount"]
    return RELATIVE * math.fsum(by_step.values()), RELATIVE * max(by_step.values())


@pytest.mark.parametrize(("factor", "holds"), [(0.5, True), (0.9, True), (1.1, False)])
def test_the_transfer_margins_hold_to_the_annual_tolerance_and_no_further(
    full: RunSummary, report: dict[str, Any], tmp_path: Path, factor: float, holds: bool
) -> None:
    assert report["criteria"]["transfer_margins"]
    assert report["transfer_margins"]["gaps"] == 0
    assert report["transfer_margins"]["compared"] > 0
    run = _copy(full.run_dir, tmp_path)
    rows = _rows(run, "nta_transfer_matrix")
    annual, one_step = _annual_tolerance(run, rows[0]["household_id"], rows[0]["year"])
    assert one_step < 0.9 * annual  # la tolérance d'un pas ne suffirait pas
    amounts = [row["amount"] for row in rows]
    amounts[0] += factor * annual
    _set_column(run, "nta_transfer_matrix", "amount", amounts, pa.float64())
    altered = check.measure(run, [], HORIZON)
    assert altered["criteria"]["transfer_margins"] is holds
    assert any("marges" in stop for stop in altered["stops"]) is not holds


# --- débit et journal du serveur

READING = (
    "INFO 01-02 10:00:05 [metrics.py:486] Avg prompt throughput: 900.5 tokens/s, Avg generation"
    " throughput: 40.0 tokens/s, Running: {running} reqs, Swapped: 0 reqs, Pending: {pending}"
    " reqs, GPU KV cache usage: {kv}%, CPU KV cache usage: 0.0%."
)


def _log(root: Path, *lines: str) -> None:
    (root / check.SERVER_LOG).write_text("\n".join(lines), encoding="utf-8")


def test_throughput_gives_the_batch_sizes_of_first_attempts(
    full: RunSummary, report: dict[str, Any]
) -> None:
    calls = _rows(full.run_dir, "llm_calls")
    session = report["measures"]["throughput"]["sessions"][0]
    assert session["calls"] == len(calls)
    assert session["latency_sum_s"] == math.fsum(call["latency_s"] for call in calls)
    sizes = report["measures"]["throughput"]["batches"]["sizes"]
    first = sum(1 for call in calls if call["attempt"] == 1)
    assert sum(int(size) * count for size, count in sizes.items()) == first
    assert max(int(size) for size in sizes) <= 6  # au plus un appel par membre et par sous-phase


def test_a_resumed_session_counts_its_own_calls_and_reads_its_own_server_log(
    chain: tuple[Path, Path], tmp_path: Path
) -> None:
    cut, resumed = chain
    first, last = _copy(cut, tmp_path / "s1"), _copy(resumed, tmp_path / "s2")
    _log(tmp_path / "s1", READING.format(running=2, pending=0, kv=1.0))
    _log(tmp_path / "s2", *(READING.format(running=6, pending=1, kv=9.0) for _ in range(3)))
    found = check.measure(last, [tmp_path / "s1"], HORIZON)
    one, two = found["measures"]["throughput"]["sessions"]
    cut_calls = _rows(first, "llm_calls")
    assert (one["calls"], one["latency_sum_s"]) == (
        len(cut_calls),
        math.fsum(call["latency_s"] for call in cut_calls),
    )
    own = [call for call in _rows(last, "llm_calls") if call["step"] >= CUT]
    assert (two["calls"], two["latency_sum_s"]) == (
        len(own),
        math.fsum(call["latency_s"] for call in own),
    )
    assert (one["server"]["busy_readings"], one["server"]["running"]["max"]) == (1, 2.0)
    assert (two["server"]["busy_readings"], two["server"]["with_pending"]) == (3, 3)
    assert two["server"]["kv"]["mean"] == 9.0


def test_the_server_log_is_read_on_its_busy_readings(full: RunSummary, tmp_path: Path) -> None:
    run = _copy(full.run_dir, tmp_path)
    _log(
        tmp_path,
        READING.format(running=0, pending=0, kv=0.0),  # serveur au repos : écarté
        READING.format(running=3, pending=0, kv=12.5),
        READING.format(running=6, pending=2, kv=12.5),
        "INFO autre ligne",
    )
    server = check.measure(run, [], HORIZON)["measures"]["throughput"]["sessions"][0]["server"]
    assert (server["readings"], server["busy_readings"], server["with_pending"]) == (3, 2, 1)
    assert server["running"]["max"] == 6.0
    assert server["kv"]["mean"] == 12.5


@pytest.mark.parametrize(
    ("lines", "alert"),
    [
        (None, "journal du serveur absent"),
        (("INFO Running: 3 reqs (autre format)",), "sans relevé au format"),
        ((READING.format(running=0, pending=0, kv=0.0),), "sans relevé occupé"),
    ],
)
def test_a_missing_unknown_or_idle_server_log_gives_distinct_alerts(
    full: RunSummary, tmp_path: Path, lines: tuple[str, ...] | None, alert: str
) -> None:
    run = _copy(full.run_dir, tmp_path)
    if lines is not None:
        _log(tmp_path, *lines)
    alerts = [a for a in check.measure(run, [], HORIZON)["alerts"] if "journal du serveur" in a]
    assert len(alerts) == 1 and alert in alerts[0]


# --- commande


def test_the_command_writes_the_report_and_replays_the_run(
    clean: RunSummary, tmp_path: Path
) -> None:
    code = check.main(["first", str(clean.run_dir), str(tmp_path / "out"), "--horizon", "12"])
    written = json.loads((tmp_path / "out" / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert written["replay"]["identical"]
    assert written["measures"]["fallbacks"] == 0
    assert all(written["criteria"].values())
    assert code == check.OK


def test_the_command_asks_a_stop_for_a_fallback_rate_above_one_percent(
    full: RunSummary, tmp_path: Path
) -> None:
    args = ["first", str(full.run_dir), str(tmp_path / "out"), "--horizon", "12", "--no-replay"]
    assert check.main(args) == check.STOP_ASKED
    written = json.loads((tmp_path / "out" / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert any(stop.startswith("taux de repli") for stop in written["stops"])


def test_a_failed_run_asks_a_stop(full: RunSummary, tmp_path: Path) -> None:
    run = _copy(full.run_dir, tmp_path)
    meta = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    meta |= {"status": "failed", "failure": "InvariantViolation"}
    (run / RUN_JSON).write_text(json.dumps(meta), encoding="utf-8")
    found = check.measure(run, [], HORIZON)
    assert any("run en échec" in stop and "InvariantViolation" in stop for stop in found["stops"])
    assert not found["criteria"]["invariants_each_step"]


def test_a_witness_run_or_a_run_without_traces_is_refused(
    config: SimulationConfig, full: RunSummary, tmp_path: Path
) -> None:
    witness = run_one(config, tmp_path / "witness")
    args = ["first", str(witness.run_dir), str(tmp_path / "a"), "--no-replay"]
    assert check.main(args) == check.INPUT_ERROR
    run = _copy(full.run_dir, tmp_path / "b")
    (run / "mind_traces.parquet").unlink()
    with pytest.raises(check.InputError, match="mind_traces"):
        check.measure(run, [], HORIZON)
