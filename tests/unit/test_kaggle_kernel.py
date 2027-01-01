"""Noyau Kaggle de la phase 3 (``kaggle/run_simulation.py`` ; T-130, J101).

Le noyau n'est pas un module du paquet : il est chargé par son chemin, sans rien installer ni
lancer. Seules ses fonctions sans effet hors du disque sont testées : la commande du run, neuve
ou reprise, le run coupé trouvé dans les entrées (selon la règle de reprise de la commande), la
copie de la configuration en bras A, l'adresse du serveur, la durée laissée au run et sa borne,
l'archive du code, encodée par ``kaggle/bundle.py`` et décodée à l'octet près. La commande qu'il
lance est testée dans ``tests/integration/test_llm_record.py``.
"""

import base64
import importlib.util
import json
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import pytest
from tests.conftest import CONFIG_DIR

from family_abm.__main__ import _parser
from family_abm.config.loader import load_config
from family_abm.model.runner import RESUMABLE

SCRIPT = Path(__file__).resolve().parents[2] / "kaggle" / "run_simulation.py"
PARAMS = Path(__file__).resolve().parents[2] / "kaggle" / "simulation.json"
BUNDLE = Path(__file__).resolve().parents[2] / "kaggle" / "bundle.py"
RUN = "run_id=01MB1W7ERPPZPX5VX0ME1ST0BS"


def _load(path: Path = SCRIPT, name: str = "run_simulation") -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


kernel = _load()
bundle = _load(BUNDLE, "bundle")


def _params(**changes: object) -> dict[str, object]:
    params: dict[str, object] = json.loads(PARAMS.read_text(encoding="utf-8"))
    return params | changes


def test_a_new_record_command_is_one_the_engine_accepts(tmp_path: Path) -> None:
    command = kernel.run_command(
        Path("python"), tmp_path / "config", tmp_path / "out", _params(seed=42), None
    )
    assert command[:3] == ["python", "-m", "family_abm"]
    args = _parser().parse_args(command[3:])
    assert (args.mind_kind, args.journal, args.seed) == ("llm", "record", 42)
    assert args.config == tmp_path / "config" and args.resume is None
    assert args.infrastructure == tmp_path / "config" / "infrastructure.yaml"


def test_a_resume_command_keeps_the_configuration_of_the_cut_run(tmp_path: Path) -> None:
    command = kernel.run_command(
        Path("python"), tmp_path / "config", tmp_path / "out", _params(seed=42), tmp_path / RUN
    )
    args = _parser().parse_args(command[3:])
    assert args.resume == tmp_path / RUN
    assert (args.config, args.seed, args.regime, args.horizon) == (None, None, None, None)


def _run(inputs: Path, status: str | None, failure: str | None = None) -> Path:
    run = inputs / "session-1" / "out" / "runs" / RUN
    (run / "journal").mkdir(parents=True)
    if status is not None:
        meta = {"status": status, "failure": None if failure is None else {"type": failure}}
        (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    return run


@pytest.mark.parametrize(
    ("status", "failure"),
    [(None, None), ("failed", "InferenceError"), ("failed", "KeyboardInterrupt")],
)
def test_the_cut_run_is_found_in_the_inputs(
    tmp_path: Path, status: str | None, failure: str | None
) -> None:
    assert kernel.resume_source(tmp_path) is None
    run = _run(tmp_path, status, failure)
    assert kernel.resume_source(tmp_path) == run


@pytest.mark.parametrize("failure", ["InvariantViolation", "JournalError", "ValueError", None])
def test_a_run_the_command_would_refuse_stops_the_kernel(
    tmp_path: Path, failure: str | None
) -> None:
    _run(tmp_path, "failed", failure)
    with pytest.raises(SystemExit, match="ne se reprend pas"):
        kernel.resume_source(tmp_path)


def test_the_kernel_resumes_what_the_command_resumes() -> None:
    assert kernel.RESUMABLE == RESUMABLE


def test_a_completed_run_is_not_resumed_and_two_cut_runs_are_refused(tmp_path: Path) -> None:
    _run(tmp_path, "completed")
    assert kernel.resume_source(tmp_path) is None
    other = tmp_path / "session-2" / "runs" / "run_id=01MB1W7JMJSJEV1DYN4BWN3G6W"
    (other / "journal").mkdir(parents=True)
    _run(tmp_path / "again", None)
    with pytest.raises(SystemExit, match="plusieurs runs coupés"):
        kernel.resume_source(tmp_path)


def test_the_configuration_is_copied_in_arm_a(tmp_path: Path) -> None:
    config = kernel.arm_a(CONFIG_DIR, tmp_path / "config")
    loaded = load_config(config)
    assert loaded.household.allocation.choice_set == "reference"
    # le noyau garde la désignation de la configuration (T-135 : les six)
    reference = load_config(CONFIG_DIR).household.stylized.llm_members
    assert loaded.household.stylized.llm_members == reference
    assert (config / "infrastructure.yaml").is_file()
    with pytest.raises(SystemExit, match="attendu une fois"):
        kernel.arm_a(config, tmp_path / "again")


def test_the_run_stops_before_the_end_of_the_session() -> None:
    params = _params(session_hours=12, margin_minutes=45)
    seconds = kernel.time_left(1000.0, params, 1000.0)
    assert seconds == 12 * 3600 - 45 * 60
    assert kernel.timed(["run"], seconds) == [
        "timeout",
        "--signal=INT",
        f"--kill-after={kernel.KILL_AFTER_S}",
        f"{seconds}s",
        "run",
    ]
    late = kernel.time_left(1000.0, params, 1000.0 + 13 * 3600)
    assert late == 0
    with pytest.raises(SystemExit, match="run non lancé"):  # timeout 0s ne bornerait rien
        kernel.timed(["run"], late)


def test_the_session_record_times_each_stage() -> None:
    marks = {"start": 0.0, "install": 600.0, "weights": 900.0, "server_started": 960.0}
    record = kernel.session_record(marks | {"run": 4560.0}, 124)
    assert record["stages_s"] == {
        "install": 600.0,
        "weights": 300.0,
        "server_started": 60.0,
        "run": 3600.0,
    }
    assert (record["total_s"], record["run_exit"]) == (4560.0, 124)
    assert record["started_at"] == "1970-01-01T00:00:00+00:00"
    with pytest.raises(ValueError, match="start"):
        kernel.session_record({"install": 1.0}, 0)


def test_the_server_listens_where_the_command_calls_it() -> None:
    assert kernel.server_of(CONFIG_DIR) == ("127.0.0.1", "8000")


def test_the_code_archive_is_decoded_byte_for_byte_with_its_commit(tmp_path: Path) -> None:
    source = tmp_path / "source.tar.gz"
    with tarfile.open(source, "w:gz") as archive:
        archive.add(PARAMS, arcname="kaggle/simulation.json")
    dataset = tmp_path / "inputs" / "family-sma-code"
    dataset.mkdir(parents=True)
    (dataset / bundle.ENCODED).write_bytes(base64.b64encode(source.read_bytes()))
    (dataset / kernel.COMMIT).write_text("abc123\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    found = kernel.code_archive(tmp_path / "inputs", work)
    assert found == (work / kernel.ARCHIVE, "abc123")
    assert found[0].read_bytes() == source.read_bytes()
    with pytest.raises(SystemExit, match="archive"):
        kernel.code_archive(tmp_path / "vide", work)
