"""Table ``llm_calls`` : écriture à chaque pas, relecture pour le rejeu (ODD v2 SM18 ; J93 (4) ;
T-120).

Critères d'acceptation :
- le collecteur injecté dans le journal rend les appels du pas dans un ordre qui ne dépend pas
  de l'arrivée des réponses, et se vide ;
- un appel devient une ligne de ``llm_calls`` aux colonnes exactes du schéma de
  ``io/parquet.py`` ;
- la table écrite, relue, redonne les appels à l'identique, et un journal de rejeu construit
  sur eux répond comme le run enregistré ;
- une table absente ou d'un autre schéma, une empreinte qui ne correspond plus à sa requête,
  sont des erreurs dures.
"""

import asyncio
import tempfile
from collections.abc import Sequence
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from family_abm.core.errors import JournalError, OutputError
from family_abm.core.types import DecisionDomain, make_run_id
from family_abm.inference.journal import (
    CallContext,
    Journal,
    LLMCall,
    LLMRequest,
    LLMResponse,
    Message,
    canonical_json,
)
from family_abm.inference.mock import ScriptedLLM
from family_abm.io.parquet import SCHEMAS, RunWriter, read_rows
from family_abm.model.llm_calls import CallCollector, call_rows, calls_from_rows, read_calls

P0, P1 = "h0000-p0", "h0000-p1"


def _request(content: str, schema: bool = True) -> LLMRequest:
    return LLMRequest(
        model="Qwen/Qwen3-8B",
        revision="b968826d",
        thinking=False,
        messages=(Message("system", "consigne"), Message("user", content)),
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=512,
        seed=2**62 + 5,
        response_schema=canonical_json({"enum": ["norm", "asp"]}) if schema else None,
    )


def _context(person: str, domain: DecisionDomain, attempt: int = 1) -> CallContext:
    return CallContext(step=5, person_id=person, domain=domain, member=person, attempt=attempt)


REQUESTS = (
    (_context(P1, DecisionDomain.DEMAND), _request("B")),
    (_context(P0, DecisionDomain.TIME_USE), _request("A", schema=False)),
    (_context(P0, DecisionDomain.DEMAND), _request("A")),
    (_context(P0, DecisionDomain.DEMAND, attempt=2), _request("A")),
)


class _Clock:
    """Horloge injectée : chaque appel dure 1,25 s."""

    def __init__(self) -> None:
        self.reads = 0

    def __call__(self) -> float:
        self.reads += 1
        return 1.25 * (self.reads % 2 == 0)


def _record(
    requests: Sequence[tuple[CallContext, LLMRequest]] = REQUESTS,
) -> tuple[CallCollector, ScriptedLLM]:
    collector = CallCollector()
    mock = ScriptedLLM(rule=lambda r: LLMResponse(f'"{r.messages[-1].content}"', "stop", 90, 3))
    journal = Journal.recording(mock, collector.record, clock=_Clock())
    for context, request in requests:
        asyncio.run(journal.complete(context, request))
    journal.close()
    return collector, mock


def test_the_collector_returns_the_calls_in_a_stable_order_and_empties() -> None:
    collector, _ = _record()
    calls = collector.drain()
    assert [(c.context.person_id, c.context.domain, c.context.attempt) for c in calls] == [
        (P0, DecisionDomain.DEMAND, 1),
        (P0, DecisionDomain.DEMAND, 2),
        (P0, DecisionDomain.TIME_USE, 1),
        (P1, DecisionDomain.DEMAND, 1),
    ]
    assert collector.drain() == ()


@given(st.permutations(REQUESTS[:2] + REQUESTS[3:]))
def test_the_order_of_the_drained_calls_does_not_depend_on_their_arrival(
    requests: list[tuple[CallContext, LLMRequest]],
) -> None:
    """Requêtes d'empreintes distinctes : leur rang ne dépend pas de l'ordre ; seul l'ordre
    d'inscription varie, et le collecteur le défait."""
    expected = _record(REQUESTS[:2] + REQUESTS[3:])[0].drain()
    assert _record(requests)[0].drain() == expected


def test_a_call_becomes_a_row_with_the_exact_columns() -> None:
    collector, _ = _record()
    rows = call_rows("run-test", collector.drain())
    assert all(list(row) == SCHEMAS["llm_calls"].names for row in rows)
    first = rows[0]
    assert (first["fingerprint"], first["rank"], first["latency_s"]) == (
        _request("A").fingerprint(),
        0,
        1.25,
    )
    assert (rows[1]["rank"], rows[2]["response_schema"]) == (1, None)


def test_the_written_table_gives_back_the_calls_and_replays_the_run(tmp_path: Path) -> None:
    collector, _ = _record()
    calls = collector.drain()
    writer = RunWriter(tmp_path, ("llm_calls",))
    writer.table("llm_calls").extend(call_rows(make_run_id(), calls))
    writer.close()

    read = read_calls(tmp_path)
    assert read == calls

    replayed = CallCollector()
    journal = Journal.replaying(read, replayed.record)
    for context, request in REQUESTS:
        response = asyncio.run(journal.complete(context, request))
        assert response.text == f'"{request.messages[-1].content}"'
    journal.close()
    assert replayed.drain() == calls


def test_a_missing_table_is_an_output_error(tmp_path: Path) -> None:
    with pytest.raises(OutputError, match="llm_calls"):
        read_rows(tmp_path, "llm_calls")


def test_a_table_of_another_schema_is_an_output_error(tmp_path: Path) -> None:
    pq.write_table(pa.table({"run_id": ["x"]}), tmp_path / "llm_calls.parquet")
    with pytest.raises(OutputError, match="schéma"):
        read_rows(tmp_path, "llm_calls")


def test_a_fingerprint_that_no_longer_matches_its_request_is_a_journal_error() -> None:
    collector, _ = _record()
    rows = [dict(row) for row in call_rows("run-test", collector.drain())]
    rows[0]["messages"] = rows[0]["messages"].replace("consigne", "consigne modifiée")
    with pytest.raises(JournalError, match="empreinte"):
        calls_from_rows(rows)


def test_calls_read_back_from_parquet_are_typed(tmp_path: Path) -> None:
    collector, _ = _record()
    writer = RunWriter(tmp_path, ("llm_calls",))
    writer.table("llm_calls").extend(call_rows(make_run_id(), collector.drain()))
    writer.close()
    (call, *_) = read_calls(tmp_path)
    assert isinstance(call, LLMCall)
    assert call.context.domain is DecisionDomain.DEMAND
    assert call.request.messages[0] == Message("system", "consigne")


@settings(max_examples=25, deadline=None)
@given(
    temperature=st.floats(allow_nan=False, allow_infinity=False),
    top_p=st.floats(allow_nan=False, allow_infinity=False),
    seed=st.integers(min_value=0, max_value=2**63 - 1),
    latency=st.floats(allow_nan=False, allow_infinity=False),
)
def test_finite_floats_and_int64_seeds_read_back_identically(
    tmp_path_factory: pytest.TempPathFactory,
    temperature: float,
    top_p: float,
    seed: int,
    latency: float,
) -> None:
    """Aller-retour exact, ``-0.0`` et flottants sous-normaux compris : l'empreinte relue est
    celle de la requête écrite."""
    request = LLMRequest(
        model="m",
        revision="r",
        thinking=False,
        messages=(Message("user", "x"),),
        temperature=temperature,
        top_p=top_p,
        top_k=20,
        max_tokens=16,
        seed=seed,
        response_schema=None,
    )
    call = LLMCall(
        _context(P0, DecisionDomain.CARE), request, 0, LLMResponse("y", "stop", 1, 1), latency
    )
    with tempfile.TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as folder:
        writer = RunWriter(Path(folder), ("llm_calls",))
        writer.table("llm_calls").extend(call_rows(make_run_id(), (call,)))
        writer.close()
        (read,) = read_calls(Path(folder))
    assert read == call
    assert read.request.canonical() == request.canonical()
