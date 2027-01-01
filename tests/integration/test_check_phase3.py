"""Mesures et critères de sortie de la phase 3 (``scripts/check_phase3.py`` ; ODD v2 SM18,
bloc E ; J102).

Le script n'est pas un module du paquet : il est chargé par son chemin. Il mesure ici des runs
courts du père seul sur ``LLMMind``, enregistrés sur le LLM simulé (règle dure 16) avec les
réglages d'infrastructure de la commande ``record`` ; le LLM simulé rend une réponse invalide
pour une graine sur trois : des reprises et des replis à compter. Les cas d'entrée altérée
(commit, membres, réponse inachevée, chaîne) se font sur des copies des runs.

Critères d'acceptation :
- les comptes se lisent dans deux sources concordantes (``run.json`` et ``llm_calls``) et
  rejoignent les traces ; les délibérations du témoin n'y entrent pas ;
- la durée d'un run repris est la somme des durées de sa chaîne de reprise ; les appels envoyés
  au serveur pendant une session sont ceux de sa propre table ``llm_calls`` à partir de son
  premier pas, pas en échec compris ; une chaîne incomplète laisse la durée et le débit
  inconnus, et le critère des mesures en écart ;
- le run est complet au seul horizon attendu, enregistré par la commande ``record`` (réglages
  d'infrastructure), le père seul sur ``LLMMind`` ;
- un taux de repli au-delà de 1 % demande un arrêt (code 3, qui prime sur l'écart d'un
  critère), sans effet sur les critères ; un rejeu différent ou non fait d'un run complet aussi ;
  les autres écarts donnent des alertes, appels illisibles d'une session compris ;
- la commande écrit le rapport et rejoue le run au bit près, chemins relatifs compris ; elle
  refuse un répertoire de rejeu déjà rempli, un run d'un autre esprit, antérieur à T-130 ou
  non conforme, un run en double ou une chaîne qui boucle (code 2) ;
- les taux suivent le nombre de reprises de la configuration.
"""

import importlib.util
import json
import shutil
import sys
from collections import Counter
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
from family_abm.inference.mock import Rule, ScriptedLLM
from family_abm.io.parquet import RESOLVED_CONFIG, RUN_JSON, RUNS_DIR
from family_abm.minds.llm_mind import LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION
from family_abm.model.runner import Record, RunSummary, run_one

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_phase3.py"
HORIZON = 12
CUT = 4  # pas achevés du run coupé
INVALID_EVERY = 3


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_phase3", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_phase3"] = module
    spec.loader.exec_module(module)
    return module


check = _load()


def _valid(request: LLMRequest) -> str:
    """Une option par clé, tirée de la graine."""
    assert request.response_schema is not None
    keys = list(json.loads(request.response_schema)["properties"].items())
    content: dict[str, str] = {keys[0][0]: "Raison simulée."}
    for rank, (key, schema) in enumerate(keys[1:]):
        content[key] = schema["enum"][(request.seed + rank) % len(schema["enum"])]
    return json.dumps(content, ensure_ascii=False)


def _answer(request: LLMRequest) -> str:
    """Invalide pour une graine sur trois ; sinon valide."""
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


def _rows(run: Path, table: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = pq.read_table(run / f"{table}.parquet").to_pylist()
    return rows


def _record(backend: Any, resume: Path | None = None) -> Record:
    """Journal de la commande ``record`` : réglages d'infrastructure recopiés."""
    settings = load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE)
    return Record(backend, resume=resume, infrastructure=settings.summary())


def _copy(run: Path, root: Path) -> Path:
    """Copie du run ``run`` sous ``root/runs/``, sous le même nom."""
    target = root / RUNS_DIR / run.name
    shutil.copytree(run, target)
    return target


def _edit_meta(run: Path, **changes: Any) -> None:
    meta = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    for key, value in changes.items():
        meta[key] = value
    (run / RUN_JSON).write_text(json.dumps(meta), encoding="utf-8")


@pytest.fixture(scope="module")
def config() -> SimulationConfig:
    return load_config(  # le père seul, comme le run de la phase 3 (J101 (1))
        CONFIG_DIR,
        {
            "household.allocation.choice_set": "reference",
            "horizon_months": HORIZON,
            "household.stylized.llm_members": ["father"],
        },
    )


def _run(config: SimulationConfig, out: Path, rule: Rule) -> RunSummary:
    return run_one(config, out, mind=MindKind.LLM, journal=_record(ScriptedLLM(rule=rule)))


@pytest.fixture(scope="module")
def full(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois d'une traite, le père seul sur ``LLMMind``, avec des replis."""
    return _run(config, tmp_path_factory.mktemp("full"), _answer)


@pytest.fixture(scope="module")
def clean(config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory) -> RunSummary:
    """Run de 12 mois d'une traite, toutes les réponses valides : aucun repli."""
    return _run(config, tmp_path_factory.mktemp("clean"), _valid)


@pytest.fixture(scope="module")
def chain(
    config: SimulationConfig, full: RunSummary, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, Path, int]:
    """Run coupé au pas ``CUT`` après une réponse du pas en échec, puis repris : répertoire
    du run coupé, du run repris, et nombre d'appels des pas achevés."""
    calls = _rows(full.run_dir, "llm_calls")
    before = sum(call["step"] < CUT for call in calls)
    assert sum(call["step"] == CUT for call in calls) >= 2  # une réponse, puis la panne
    root = tmp_path_factory.mktemp("chain")
    with pytest.raises(InferenceError, match="panne simulée"):
        run_one(config, root / "s1", mind=MindKind.LLM, journal=_record(_FailingAfter(before + 1)))
    (cut,) = (root / "s1" / RUNS_DIR).iterdir()
    resumed = run_one(
        config,
        root / "s2",
        mind=MindKind.LLM,
        journal=_record(ScriptedLLM(rule=_answer), resume=cut),
    )
    return cut, resumed.run_dir, before


def test_the_counts_agree_across_sources_and_leave_the_witness_out(full: RunSummary) -> None:
    report = check.measure(full.run_dir, [], HORIZON)
    measures = report["measures"]
    calls = _rows(full.run_dir, "llm_calls")
    traces = _rows(full.run_dir, "mind_traces")
    second = sum(call["attempt"] == 2 for call in calls)
    fallbacks = [trace for trace in traces if trace["reason"] == RULE_FALLBACK]
    assert measures["calls"] == len(calls)
    assert measures["with_call"] == sum(call["attempt"] == 1 for call in calls)
    assert measures["with_call"] == sum(t["reason"] in (LLM_CHOICE, RULE_FALLBACK) for t in traces)
    assert measures["deliberations"] == sum(
        t["reason"] in (LLM_CHOICE, RULE_FALLBACK, SINGLE_OPTION) for t in traces
    )
    assert measures["deliberations"] < len(traces)  # les délibérations du témoin n'y sont pas
    assert measures["fallbacks"] == len(fallbacks) > 0
    assert measures["retried_then_valid"] == second - len(fallbacks) > 0
    assert measures["first_attempt_valid"] == measures["with_call"] - second
    assert measures["fallback_rate"] == len(fallbacks) / measures["with_call"]
    assert measures["fallback_rate_all"] == len(fallbacks) / measures["deliberations"]
    assert measures["consistent"]
    by_domain = measures["by_domain"].values()
    assert sum(domain["with_call"] for domain in by_domain) == measures["with_call"]
    assert all(domain["consistent"] for domain in by_domain)


def test_the_traces_count_the_faults_and_the_two_level_fallbacks(full: RunSummary) -> None:
    measures = check.measure(full.run_dir, [], HORIZON)["measures"]
    invalid = measures["with_call"] - measures["first_attempt_valid"] + measures["fallbacks"]
    assert measures["traces"]["faults"] == {"not_json": invalid}  # un défaut par essai invalide
    two_levels = sum(
        len(set(json.loads(trace["detail"])["status_quo"])) > 1
        for trace in _rows(full.run_dir, "mind_traces")
        if trace["reason"] == RULE_FALLBACK
    )
    assert measures["traces"]["fallbacks_on_two_level_status_quo"] == two_levels


def test_a_run_in_one_session_meets_the_criteria_at_its_horizon(full: RunSummary) -> None:
    report = check.measure(full.run_dir, [], HORIZON)
    meta = json.loads((full.run_dir / RUN_JSON).read_text(encoding="utf-8"))
    measures = report["measures"]
    (session,) = report["sessions"]
    assert (session["first"], session["end"]) == (0, HORIZON)
    assert session["server_calls"] == measures["server_calls"] == measures["calls"]
    assert measures["duration_s"] == meta["duration_s"]
    assert measures["calls_per_second"] == measures["calls"] / meta["duration_s"]
    assert measures["latency_s"]["max"] >= measures["latency_s"]["p95"]
    assert measures["finish_reasons"] == {"stop": measures["calls"]}
    assert report["criteria"] == {"complete": True, "measures_recorded": True}
    assert report["run"]["llm_members"] == ["father"]
    assert report["run"]["sampling"]["retries"] == 1
    (stop,) = report["stops"]
    assert stop.startswith("taux de repli") and f"{measures['fallbacks']} sur" in stop
    assert any("taux de repli" in alert for alert in report["alerts"])  # par domaine
    assert not any("record" in alert for alert in report["alerts"])
    assert not check.measure(full.run_dir, [], 240)["criteria"]["complete"]


def test_a_run_outside_the_record_command_or_beyond_the_father_is_not_complete(
    full: RunSummary, tmp_path: Path
) -> None:
    run = _copy(full.run_dir, tmp_path / "a")
    meta = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    _edit_meta(run, inference=meta["inference"] | {"infrastructure": None})
    report = check.measure(run, [], HORIZON)
    assert not report["criteria"]["complete"]
    assert any("hors de la commande record" in alert for alert in report["alerts"])

    run = _copy(full.run_dir, tmp_path / "b")
    resolved = yaml.safe_load((run / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    resolved["household"]["stylized"]["llm_members"] = ["father", "mother"]
    (run / RESOLVED_CONFIG).write_text(yaml.safe_dump(resolved), encoding="utf-8")
    report = check.measure(run, [], HORIZON)
    assert not report["criteria"]["complete"]
    assert any("et non à ['father']" in alert for alert in report["alerts"])


def test_a_resumed_run_is_measured_over_its_chain(
    full: RunSummary, chain: tuple[Path, Path, int]
) -> None:
    cut, resumed, before = chain
    report = check.measure(resumed, [cut.parent.parent], HORIZON)
    first, last = report["sessions"]
    assert (first["run_dir"], first["first"], first["end"]) == (str(cut), 0, CUT)
    assert (first["failure"], first["journal_steps"]) == ("InferenceError", CUT)
    assert (last["first"], last["end"]) == (CUT, HORIZON)
    measures = report["measures"]
    assert first["server_calls"] == len(_rows(cut, "llm_calls")) > before  # pas en échec compris
    assert last["server_calls"] == sum(c["step"] >= CUT for c in _rows(resumed, "llm_calls"))
    assert measures["server_calls"] == first["server_calls"] + last["server_calls"]
    assert measures["duration_s"] == first["duration_s"] + last["duration_s"]
    assert measures["calls_per_second"] == measures["server_calls"] / measures["duration_s"]
    assert report["criteria"] == {"complete": True, "measures_recorded": True}
    once = check.measure(full.run_dir, [], HORIZON)["measures"]
    for key in ("calls", "with_call", "first_attempt_valid", "fallbacks", "by_domain"):
        assert measures[key] == once[key], key

    lost = check.measure(resumed, [], HORIZON)
    assert not lost["chain_complete"]
    assert (lost["sessions"][0]["run_dir"], lost["sessions"][0]["problem"]) == (
        None,
        "run introuvable",
    )
    assert lost["measures"]["duration_s"] is None
    assert lost["measures"]["calls_per_second"] is None
    assert lost["criteria"] == {"complete": True, "measures_recorded": False}
    assert any("chaîne de reprise incomplète" in alert for alert in lost["alerts"])


def test_a_session_stopped_without_run_json_breaks_the_chain(
    chain: tuple[Path, Path, int], tmp_path: Path
) -> None:
    cut, resumed, _ = chain
    copied = _copy(cut, tmp_path)
    (copied / RUN_JSON).unlink()
    report = check.measure(resumed, [tmp_path], HORIZON)
    assert not report["chain_complete"]
    first = report["sessions"][0]
    assert (first["run_dir"], first["problem"]) == (str(copied), "pas de run.json (arrêt brutal)")
    assert first["journal_steps"] == CUT
    assert not report["criteria"]["measures_recorded"]


def test_the_commits_of_the_sessions_are_compared(
    chain: tuple[Path, Path, int], tmp_path: Path
) -> None:
    cut, resumed, _ = chain
    first, last = _copy(cut, tmp_path / "s1"), _copy(resumed, tmp_path / "s2")
    _edit_meta(first, git_commit=None, git_dirty=None)
    (tmp_path / "s1" / check.ENVIRONMENT_FILE).write_text(
        json.dumps({"code_commit": "a" * 40}), encoding="utf-8"
    )
    _edit_meta(last, git_commit="b" * 40, git_dirty=True)
    report = check.measure(last, [tmp_path / "s1"], HORIZON)
    assert [entry["commit"] for entry in report["sessions"]] == ["a" * 40, "b" * 40]
    assert report["sessions"][0]["environment"] == {"code_commit": "a" * 40}
    alerts = " ; ".join(report["alerts"])
    assert "commits différents d'une session à l'autre" in alerts
    assert "code modifié au moment du run" in alerts


def test_an_unfinished_answer_gives_an_alert(full: RunSummary, tmp_path: Path) -> None:
    run = _copy(full.run_dir, tmp_path)
    table = pq.read_table(run / "llm_calls.parquet")
    finish = ["length"] + table["finish_reason"].to_pylist()[1:]
    index = table.schema.get_field_index("finish_reason")
    column = pa.array(finish, type=table.schema.field(index).type)
    pq.write_table(table.set_column(index, "finish_reason", column), run / "llm_calls.parquet")
    report = check.measure(run, [], HORIZON)
    assert report["measures"]["finish_reasons"]["length"] == 1
    assert any("réponses inachevées" in alert for alert in report["alerts"])


def test_bad_inputs_are_refused(
    full: RunSummary, chain: tuple[Path, Path, int], tmp_path: Path
) -> None:
    other = _copy(full.run_dir, tmp_path / "rule")
    _edit_meta(other, mind="rule")
    with pytest.raises(check.InputError, match="et non de LLMMind"):
        check.measure(other, [], HORIZON)
    assert check.main([str(other), str(tmp_path / "out"), "--no-replay"]) == check.INPUT_ERROR

    looping = _copy(full.run_dir, tmp_path / "loop")
    meta = json.loads((looping / RUN_JSON).read_text(encoding="utf-8"))
    resumed_from = {"run_id": meta["run_id"], "steps": CUT}
    _edit_meta(looping, inference=meta["inference"] | {"resumed_from": resumed_from})
    with pytest.raises(check.InputError, match="cycle"):
        check.measure(looping, [tmp_path / "loop"], HORIZON)

    cut, resumed, _ = chain
    _copy(cut, tmp_path / "twice")
    with pytest.raises(check.InputError, match="plusieurs fois"):
        check.measure(resumed, [cut.parent.parent, tmp_path / "twice"], HORIZON)

    assert check.main([str(tmp_path / "absent"), str(tmp_path / "out")]) == check.INPUT_ERROR

    older = _copy(full.run_dir, tmp_path / "older")
    resolved = yaml.safe_load((older / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    del resolved["household"]["stylized"]["llm_members"]
    (older / RESOLVED_CONFIG).write_text(yaml.safe_dump(resolved), encoding="utf-8")
    with pytest.raises(check.InputError, match="antérieur à T-130"):
        check.measure(older, [], HORIZON)

    bare = _copy(full.run_dir, tmp_path / "bare")
    _edit_meta(bare, deliberation=None)
    with pytest.raises(check.InputError, match="non conformes"):
        check.measure(bare, [], HORIZON)


def test_unreadable_calls_of_a_session_give_an_alert(
    chain: tuple[Path, Path, int], tmp_path: Path
) -> None:
    cut, resumed, _ = chain
    copied = _copy(cut, tmp_path)
    (copied / "llm_calls.parquet").unlink()
    report = check.measure(resumed, [tmp_path], HORIZON)
    assert report["chain_complete"]
    first = report["sessions"][0]
    assert (first["server_calls"], first["problem"]) == (None, None)
    assert "table absente ou illisible" in first["calls_error"]
    assert report["measures"]["calls_per_second"] is None
    assert not report["criteria"]["measures_recorded"]
    assert any(alert.startswith("appels inconnus pour") for alert in report["alerts"])


def test_the_distribution_uses_the_nearest_rank() -> None:
    found = check.distribution([float(value) for value in range(20, 0, -1)])
    assert found == {"mean": 10.5, "median": 10.5, "p95": 19.0, "max": 20.0, "sum": 210.0}
    assert check.distribution([])["p95"] is None


def test_a_clean_run_passes_with_its_replay(clean: RunSummary, tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert check.main([str(clean.run_dir), str(out), "--horizon", str(HORIZON)]) == check.OK
    report = json.loads((out / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert report["measures"]["fallbacks"] == 0
    assert report["replay"]["identical"]
    assert report["replay"]["differing_tables"] == []
    assert all(report["replay"]["same"].values())
    assert report["stops"] == []
    assert check.main([str(clean.run_dir), str(out), "--horizon", str(HORIZON)]) == 2  # rejeu
    no_replay = [str(clean.run_dir), str(out), "--horizon", str(HORIZON), "--no-replay"]
    assert check.main(no_replay) == check.STOP_ASKED
    report = json.loads((out / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert report["replay"] is None
    assert report["stops"] == ["rejeu de contrôle non fait (règle dure 8)"]
    other = tmp_path / "horizon"
    assert check.main([str(clean.run_dir), str(other)]) == check.CRITERIA_FAILED  # 12 pas
    report = json.loads((other / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert report["replay"]["identical"]
    assert (report["criteria"]["complete"], report["stops"]) == (False, [])


def test_a_differing_replay_asks_to_stop(
    clean: RunSummary, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def differing(run: Path, out: Path) -> dict[str, Any]:
        return {"exit": 0, "differing_tables": ["ledger"], "identical": False}

    monkeypatch.setattr(check, "replay", differing)
    args = [str(clean.run_dir), str(tmp_path), "--horizon", str(HORIZON)]
    assert check.main(args) == check.STOP_ASKED
    report = json.loads((tmp_path / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert report["stops"] == ["rejeu différent ou en échec (règle dure 8)"]


def test_the_replay_commit_is_checked() -> None:
    def report(**replay: Any) -> dict[str, Any]:
        return {
            "run": {"status": "completed"},
            "sessions": [{"commit": "a" * 40}],
            "replay": {"identical": True} | replay,
            "stops": [],
            "alerts": [],
        }

    same = report(code_commit="a" * 40, code_dirty=False)
    check.replay_warnings(same)
    assert (same["stops"], same["alerts"]) == ([], [])
    moved = report(code_commit="b" * 40, code_dirty=True)
    check.replay_warnings(moved)
    assert moved["stops"] == []
    assert moved["alerts"] == [
        "rejeu sur un autre commit que celui du run",
        "rejeu sur un code modifié (git_dirty)",
    ]
    failed = report(identical=False)
    check.replay_warnings(failed)
    assert failed["stops"] == ["rejeu différent ou en échec (règle dure 8)"]


def test_the_rates_follow_the_number_of_retries() -> None:
    reasons = Counter({LLM_CHOICE: 3, RULE_FALLBACK: 1})
    attempts = Counter({1: 4, 2: 2, 3: 1})  # deux premiers essais invalides, un repli
    found = check.rates(reasons, attempts, 2)
    assert found["consistent"]
    assert (found["first_attempt_valid"], found["retried_then_valid"]) == (2, 1)
    assert not check.rates(reasons, attempts, 1)["consistent"]  # troisième essai en trop


def test_the_command_takes_relative_paths_and_asks_to_stop_beyond_one_percent(
    full: RunSummary, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = full.run_dir.parent.parent
    monkeypatch.chdir(root)
    run = str(full.run_dir.relative_to(root))
    assert check.main([run, "mesures", "--horizon", str(HORIZON)]) == check.STOP_ASKED
    report = json.loads((root / "mesures" / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert report["replay"]["identical"]
    assert report["criteria"] == {"complete": True, "measures_recorded": True}
    assert report["stops"][0].startswith("taux de repli")


def test_a_failed_run_is_not_replayed(chain: tuple[Path, Path, int], tmp_path: Path) -> None:
    cut, _, _ = chain
    code = check.main([str(cut), str(tmp_path), "--horizon", str(HORIZON)])
    report = json.loads((tmp_path / check.MEASURES_FILE).read_text(encoding="utf-8"))
    assert code == (check.STOP_ASKED if report["stops"] else check.CRITERIA_FAILED)
    assert report["replay"] is None
    assert "rejeu de contrôle non fait : run incomplet" in report["alerts"]
    assert report["run"]["failure"]["type"] == "InferenceError"
    assert not report["criteria"]["complete"]


def test_a_differing_table_is_found(full: RunSummary, tmp_path: Path) -> None:
    run = _copy(full.run_dir, tmp_path)
    assert check.differing_tables(full.run_dir, run) == []
    table = pq.read_table(run / "llm_calls.parquet")
    pq.write_table(table.slice(1), run / "llm_calls.parquet")
    (run / "events.parquet").unlink()
    assert check.differing_tables(full.run_dir, run) == ["events", "llm_calls"]
