"""Critères de sortie de la phase 2 (``scripts/check_phase2.py`` ; J100).

Le script n'est pas un module du paquet : il est chargé par son chemin. Seules ses fonctions
sont testées ici (LLM simulé, bras A, comparaison des tables, audit des reprises et des
replis) ; les runs eux-mêmes sont ceux de ``tests/integration/test_llm_run.py``.
"""

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import load_config
from family_abm.inference.journal import LLMRequest, Message, compact_json

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_phase2.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_phase2", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_phase2"] = module
    spec.loader.exec_module(module)
    return module


check = _load()
SCHEMA = compact_json(
    {
        "type": "object",
        "properties": {
            "raison": {"type": "string"},
            "alimentation": {"enum": ["norm", "asp", "sub"]},
            "autres": {"enum": ["norm", "asp", "sub"]},
        },
    }
)


def _request(seed: int) -> LLMRequest:
    return LLMRequest(
        model="m",
        revision="r",
        thinking=False,
        messages=(Message("user", "situation"),),
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=100,
        seed=seed,
        response_schema=SCHEMA,
    )


def test_the_simulated_llm_is_invalid_for_one_seed_in_seven() -> None:
    assert check.answer(_request(14)) == check.INVALID_ANSWER
    content = json.loads(check.answer(_request(15)))
    assert list(content) == ["raison", "alimentation", "autres"]
    assert (content["alimentation"], content["autres"]) == ("norm", "asp")  # 15 % 3, 16 % 3


def test_the_configuration_is_copied_in_arm_a(tmp_path: Path) -> None:
    config = check.arm_a_config(CONFIG_DIR, tmp_path)
    text = (config / "household.yaml").read_text(encoding="utf-8")
    assert "choice_set: reference" in text
    assert "choice_set: free" not in text
    stylized = load_config(config).household.stylized
    assert stylized.llm_members == tuple(member.key for member in stylized.members)
    with pytest.raises(ValueError, match="choice_set: free"):
        check.arm_a_config(config, tmp_path / "again")


REFERENCE_LINE = "  llm_members: [father, mother, eldest, adolescent, child, baby]\n"


def _designated(tmp_path: Path, line: str) -> Path:
    """Copie de ``config/`` dont la ligne de la désignation de référence devient ``line``."""
    source = tmp_path / "source"
    shutil.copytree(CONFIG_DIR, source)
    household = source / "household.yaml"
    text = household.read_bytes().decode()
    assert text.count(REFERENCE_LINE) == 1
    household.write_bytes(text.replace(REFERENCE_LINE, line).encode())
    return source


@pytest.mark.parametrize(
    "line",
    [
        "  llm_members: [father]\n",
        "  llm_members: [father, mother]\n",
        "  llm_members: [father]  # phase 3\n",
    ],
)
def test_arm_a_gives_llm_mind_to_everyone_whatever_the_designation(
    tmp_path: Path, line: str
) -> None:
    """Le bras A ne dépend pas de la désignation de la configuration (phase 3 : le père seul ;
    T-135 : les six) ; un commentaire en fin de ligne est gardé."""
    config = check.arm_a_config(_designated(tmp_path, line), tmp_path / "out")
    stylized = load_config(config).household.stylized
    assert stylized.llm_members == tuple(member.key for member in stylized.members)
    text = (config / "household.yaml").read_text(encoding="utf-8")
    assert ("# phase 3" in text) == ("# phase 3" in line)


@pytest.mark.parametrize("line", ["", "  llm_members:\n    - father\n"], ids=["absente", "en bloc"])
def test_arm_a_requires_one_designation_on_one_line(tmp_path: Path, line: str) -> None:
    source = _designated(tmp_path, line)
    assert "llm_members: [" not in (source / "household.yaml").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="trouvé 0"):
        check.arm_a_config(source, tmp_path / "out")


def _table(directory: Path, name: str, rows: list[dict[str, Any]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), directory / f"{name}.parquet")


def test_tables_are_compared_without_their_run_id(tmp_path: Path) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    _table(first, "ledger", [{"run_id": "A", "amount": 1.0}])
    _table(second, "ledger", [{"run_id": "B", "amount": 1.0}])
    _table(first, "events", [{"run_id": "A", "kind": "x"}])
    _table(second, "events", [{"run_id": "B", "kind": "y"}])
    _table(first, "plans", [{"run_id": "A", "step": 0}])
    _table(second, "extra", [{"run_id": "B", "step": 0}])
    assert check.differing_tables(first, second) == ["events", "plans", "extra"]


def _trace(step: int, reason: str, faults: list[Any], status_quo: list[str]) -> dict[str, Any]:
    detail = {
        "faults": faults,
        "status_quo": status_quo,
        "fallback": {"reason": "threshold", "detail": {}} if reason == "rule_fallback" else None,
    }
    return {
        "step": step,
        "person_id": "h0000-p1",
        "domain": "demand",
        "member": "h0000-p1",
        "reason": reason,
        "detail": json.dumps(detail),
    }


def _call(step: int, attempt: int) -> dict[str, Any]:
    return {
        "step": step,
        "person_id": "h0000-p1",
        "domain": "demand",
        "member": "h0000-p1",
        "attempt": attempt,
    }


def test_retries_and_journaled_fallbacks_are_counted(tmp_path: Path) -> None:
    """Pas 0 : reprise puis choix ; pas 1 : repli complet ; pas 2 : repli sans second essai."""
    traces = [
        _trace(0, "llm_choice", ["not_json", None], ["norm"]),
        _trace(1, "rule_fallback", ["not_json", "not_json"], ["norm", "asp"]),
        _trace(2, "rule_fallback", ["not_json", "not_json"], ["norm"]),
        _trace(3, "single_option", [], ["norm"]),
    ]
    calls = [_call(0, 1), _call(0, 2), _call(1, 1), _call(1, 2), _call(2, 1)]
    plans = [{key: row[key] for key in ("step", "person_id", "domain", "member")} for row in traces]
    _table(tmp_path, "mind_traces", traces)
    _table(tmp_path, "llm_calls", calls)
    _table(tmp_path, "plans", plans)
    found = check.audit(tmp_path)
    assert found["reasons"] == {"llm_choice": 1, "rule_fallback": 2, "single_option": 1}
    assert (found["retried_then_valid"], found["fallbacks_journaled"]) == (1, 1)
    assert (found["fallbacks_incomplete"], found["fallbacks_on_two_level_status_quo"]) == (1, 1)
    assert found["fallback_rate_with_call"] == pytest.approx(2 / 3)
