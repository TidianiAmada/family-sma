"""Journal des appels au modèle de langage (ODD v2 SM18 ; J93 ; T-120).

Critères d'acceptation :
- l'empreinte d'une requête est le SHA-256 de sa forme canonique : stable, et changée par tout
  champ qui détermine la réponse ;
- en ``record``, chaque appel passe par le serveur injecté et le journal inscrit un appel
  (contexte, requête, rang, réponse, durée) dans le collecteur injecté ;
- en ``replay``, aucun serveur : la k-ième requête d'empreinte F reçoit la k-ième réponse
  enregistrée pour F (J93 (2)), quel que soit l'ordre des requêtes d'empreintes différentes ;
- une requête absente du journal, un contexte qui diffère de l'enregistrement, une réponse
  non lue à la fermeture sont des erreurs dures (``JournalError``) ;
- le rang est fixé à l'émission de la requête, non à l'arrivée de la réponse : des appels
  concurrents se rejouent à l'identique.
"""

import asyncio
import hashlib
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.core.errors import InferenceError, JournalError
from family_abm.core.types import DecisionDomain, JournalMode
from family_abm.inference.journal import (
    CallContext,
    Journal,
    LLMCall,
    LLMRequest,
    LLMResponse,
    Message,
    canonical_json,
    compact_json,
)
from family_abm.inference.mock import ScriptedLLM

P0, P1 = "h0000-p0", "h0000-p1"


def _request(content: str = "situation A", seed: int = 7, **changes: Any) -> LLMRequest:
    request = LLMRequest(
        model="Qwen/Qwen3-8B",
        revision="b968826d",
        thinking=False,
        messages=(Message("system", "consigne"), Message("user", content)),
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=512,
        seed=seed,
        response_schema=canonical_json({"type": "object"}),
    )
    return replace(request, **changes)


def _context(person: str = P0, step: int = 3, attempt: int = 1) -> CallContext:
    return CallContext(
        step=step, person_id=person, domain=DecisionDomain.DEMAND, member=person, attempt=attempt
    )


_run = asyncio.run


class _Clock:
    """Horloge injectée : chaque lecture avance d'une demi-seconde."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 0.5
        return self.now


def _recording(
    backend: Callable[[LLMRequest], Awaitable[LLMResponse]],
) -> tuple[Journal, list[LLMCall]]:
    calls: list[LLMCall] = []
    return Journal.recording(backend, calls.append, clock=_Clock()), calls


# --- empreinte -------------------------------------------------------------------------------


def test_the_fingerprint_is_the_sha256_of_the_canonical_request() -> None:
    request = _request()
    canonical = request.canonical()
    assert json.loads(canonical)["messages"][1] == {"role": "user", "content": "situation A"}
    assert canonical == canonical_json(json.loads(canonical))  # clés triées, sans espace
    assert request.fingerprint() == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_equal_requests_have_the_same_fingerprint() -> None:
    assert _request().fingerprint() == _request().fingerprint()


@pytest.mark.parametrize(
    "change",
    [
        {"model": "Qwen/Qwen3-14B"},
        {"revision": "0000000"},
        {"thinking": True},
        {"messages": (Message("user", "situation A"),)},
        {"temperature": 0.0},
        {"top_p": 1.0},
        {"top_k": -1},
        {"max_tokens": 256},
        {"seed": 8},
        {"response_schema": None},
    ],
)
def test_every_field_that_shapes_the_answer_changes_the_fingerprint(
    change: dict[str, object],
) -> None:
    assert _request(**change).fingerprint() != _request().fingerprint()


@given(st.text(), st.text())
def test_distinct_contents_give_distinct_fingerprints(a: str, b: str) -> None:
    assert (_request(a).fingerprint() == _request(b).fingerprint()) == (a == b)


def test_canonical_json_sorts_keys_and_refuses_non_finite_numbers() -> None:
    assert canonical_json({"b": 1, "a": [1.5, "é"]}) == '{"a":[1.5,"é"],"b":1}'
    with pytest.raises(ValueError):
        canonical_json({"x": float("nan")})


@pytest.mark.parametrize(
    "change",
    [
        {"temperature": 0},  # entier : s'écrirait 0 et se relirait 0.0
        {"top_p": 1},
        {"temperature": float("nan")},
        {"top_p": float("inf")},
        {"seed": 2**63},  # hors de la colonne int64
        {"seed": -1},
        {"seed": True},
        {"thinking": 0},  # s'écrirait 0 et se relirait False
        {"response_schema": '{"b": 1, "a": 2}'},  # JSON non compact
        {"response_schema": "pas du JSON"},
    ],
)
def test_a_request_that_would_not_read_back_identically_is_refused(
    change: dict[str, Any],
) -> None:
    with pytest.raises(InferenceError, match="requête"):
        _request(**change)


# --- record ----------------------------------------------------------------------------------


def test_record_calls_the_backend_and_journals_each_call() -> None:
    mock = ScriptedLLM(in_order=("réponse 1", "réponse 2"))
    journal, calls = _recording(mock)
    assert journal.mode is JournalMode.RECORD
    first = _run(journal.complete(_context(P0), _request("A")))
    second = _run(journal.complete(_context(P1), _request("B")))
    assert (first.text, second.text) == ("réponse 1", "réponse 2")
    assert mock.requests == (_request("A"), _request("B"))
    assert [call.context.person_id for call in calls] == [P0, P1]
    assert calls[0] == LLMCall(_context(P0), _request("A"), 0, first, 0.5)
    assert calls[0].fingerprint == _request("A").fingerprint()


def test_record_ranks_the_requests_of_a_same_fingerprint() -> None:
    journal, calls = _recording(ScriptedLLM(in_order=("x", "y", "z")))
    for request in (_request("A"), _request("B"), _request("A")):
        _run(journal.complete(_context(), request))
    assert [call.rank for call in calls] == [0, 0, 1]


def test_a_backend_failure_is_not_journaled() -> None:
    async def failing(request: LLMRequest) -> LLMResponse:
        raise ConnectionError("serveur absent")

    journal, calls = _recording(failing)
    with pytest.raises(ConnectionError):
        _run(journal.complete(_context(), _request()))
    assert calls == []


def test_after_a_backend_failure_the_rank_stays_taken() -> None:
    """Une reprise refaite au-dessus du journal prend un nouveau rang et ne se rejoue pas : la
    reprise après une panne se fait dans le serveur injecté (J93 (10))."""
    attempts = iter((ConnectionError("panne"), LLMResponse("a", "stop", 0, 0)))

    async def flaky(request: LLMRequest) -> LLMResponse:
        outcome = next(attempts)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    journal, calls = _recording(flaky)
    with pytest.raises(ConnectionError):
        _run(journal.complete(_context(), _request("A")))
    _run(journal.complete(_context(), _request("A")))
    assert [call.rank for call in calls] == [1]
    replay = Journal.replaying(calls, lambda call: None)
    with pytest.raises(JournalError, match="rang 0 absent"):
        _run(replay.complete(_context(), _request("A")))


# --- replay ----------------------------------------------------------------------------------


def _recorded(requests: Sequence[LLMRequest], answers: Sequence[str]) -> list[LLMCall]:
    journal, calls = _recording(ScriptedLLM(in_order=answers))
    for request in requests:
        _run(journal.complete(_context(), request))
    return calls


def test_replay_answers_from_the_journal_without_a_backend() -> None:
    recorded = _recorded([_request("A"), _request("B")], ["a", "b"])
    replayed: list[LLMCall] = []
    journal = Journal.replaying(recorded, replayed.append)
    assert journal.mode is JournalMode.REPLAY
    assert _run(journal.complete(_context(), _request("B"))).text == "b"
    assert _run(journal.complete(_context(), _request("A"))).text == "a"
    journal.close()
    assert replayed == [recorded[1], recorded[0]]  # les appels enregistrés, durées comprises


def test_replay_gives_the_kth_answer_of_a_fingerprint_to_its_kth_request() -> None:
    recorded = _recorded([_request("A"), _request("A"), _request("A")], ["1", "2", "3"])
    journal = Journal.replaying(recorded, lambda call: None)
    texts = [_run(journal.complete(_context(), _request("A"))).text for _ in range(3)]
    assert texts == ["1", "2", "3"]
    journal.close()


def test_a_request_absent_from_the_journal_is_a_hard_error() -> None:
    journal = Journal.replaying(_recorded([_request("A")], ["a"]), lambda call: None)
    with pytest.raises(JournalError, match="absente"):
        _run(journal.complete(_context(), _request("B")))


def test_a_request_beyond_the_recorded_ones_is_a_hard_error() -> None:
    journal = Journal.replaying(_recorded([_request("A")], ["a"]), lambda call: None)
    _run(journal.complete(_context(), _request("A")))
    with pytest.raises(JournalError, match="rang 1 absent"):
        _run(journal.complete(_context(), _request("A")))


@pytest.mark.parametrize(
    "context",
    [
        _context(P1),
        _context(step=4),
        _context(attempt=2),
        replace(_context(), member=P1),
        replace(_context(), domain=DecisionDomain.CARE),
    ],
)
def test_a_context_that_differs_from_the_record_is_a_hard_error(context: CallContext) -> None:
    journal = Journal.replaying(_recorded([_request("A")], ["a"]), lambda call: None)
    with pytest.raises(JournalError, match="contexte"):
        _run(journal.complete(context, _request("A")))


def test_an_unread_answer_at_closing_is_a_hard_error() -> None:
    journal = Journal.replaying(
        _recorded([_request("A"), _request("B")], ["a", "b"]), lambda call: None
    )
    _run(journal.complete(_context(), _request("A")))
    with pytest.raises(JournalError, match="non lue"):
        journal.close()


def test_a_journal_with_two_calls_of_the_same_rank_is_refused() -> None:
    (call,) = _recorded([_request("A")], ["a"])
    with pytest.raises(JournalError, match="rang"):
        Journal.replaying([call, call], lambda call: None)


def test_a_closed_journal_refuses_any_call() -> None:
    for journal in (
        _recording(ScriptedLLM(in_order=("a",)))[0],
        Journal.replaying((), lambda call: None),
    ):
        journal.close()
        with pytest.raises(JournalError, match="fermé"):
            _run(journal.complete(_context(), _request()))


def test_the_mode_and_the_backend_must_agree() -> None:
    mock = ScriptedLLM(in_order=("a",))
    (call,) = _recorded([_request("A")], ["a"])
    for mode, backend, recorded in (
        (JournalMode.RECORD, None, ()),
        (JournalMode.REPLAY, mock, ()),
        (JournalMode.RECORD, mock, (call,)),
    ):
        with pytest.raises(InferenceError, match="journal"):
            Journal(mode, lambda call: None, backend, recorded, _Clock())


def test_journal_errors_are_inference_errors() -> None:
    assert issubclass(JournalError, InferenceError)


# --- appels concurrents ----------------------------------------------------------------------


def test_concurrent_calls_are_ranked_at_issue_and_replay_identically() -> None:
    """Deux requêtes identiques émises l'une après l'autre, dont les réponses arrivent dans
    l'ordre inverse : le rang suit l'émission, et le rejeu redonne la même attribution."""
    releases = [asyncio.Event(), asyncio.Event()]
    started: list[int] = []

    async def backend(request: LLMRequest) -> LLMResponse:
        index = len(started)
        started.append(index)
        await releases[index].wait()
        return LLMResponse(f"émise {index}", "stop", 0, 0)

    journal, calls = _recording(backend)

    async def record_both() -> list[str]:
        first = asyncio.ensure_future(journal.complete(_context(), _request("A")))
        second = asyncio.ensure_future(journal.complete(_context(), _request("A")))
        await asyncio.sleep(0)  # les deux requêtes sont émises
        releases[1].set()
        await second
        releases[0].set()
        return [(await first).text, (await second).text]

    assert asyncio.run(record_both()) == ["émise 0", "émise 1"]
    assert [call.rank for call in calls] == [1, 0]  # inscrits dans l'ordre d'arrivée

    replay = Journal.replaying(calls, lambda call: None)

    async def replay_both() -> list[str]:
        responses = await asyncio.gather(
            replay.complete(_context(), _request("A")),
            replay.complete(_context(), _request("A")),
        )
        return [response.text for response in responses]

    assert asyncio.run(replay_both()) == ["émise 0", "émise 1"]
    replay.close()


def test_the_output_schema_keeps_the_order_of_its_keys() -> None:
    """Sous décodage guidé, l'ordre des propriétés fixe l'ordre de génération : deux ordres sont
    deux requêtes (J98)."""
    reason_first = _request(response_schema='{"raison":1,"choix":2}')
    choice_first = _request(response_schema='{"choix":2,"raison":1}')
    assert reason_first.response_schema == compact_json({"raison": 1, "choix": 2})
    assert reason_first.fingerprint() != choice_first.fingerprint()


# --- reprise d'un run coupé (J101 (2) ; T-130) ------------------------------------------------


def _cut(steps: Sequence[int], answers: Sequence[str]) -> list[LLMCall]:
    """Appels enregistrés d'un run, un par pas de ``steps``, de même requête."""
    journal, calls = _recording(ScriptedLLM(in_order=answers))
    for step in steps:
        _run(journal.complete(_context(step=step), _request("A")))
    return calls


def test_a_resumed_journal_replays_the_finished_steps_then_calls_the_server() -> None:
    """Les pas 0 et 1 viennent du journal ; le pas 2 part au serveur, au rang suivant."""
    done = _cut([0, 1], ["a0", "a1"])
    server = ScriptedLLM(in_order=("a2",))
    sunk: list[LLMCall] = []
    journal = Journal.resuming(done, server, sunk.append, from_step=2, clock=_Clock())
    assert journal.mode is JournalMode.RECORD
    texts = [_run(journal.complete(_context(step=s), _request("A"))).text for s in range(3)]
    assert texts == ["a0", "a1", "a2"]
    assert server.requests == (_request("A"),)
    assert sunk[:2] == done  # appels relus, durées comprises
    assert (sunk[2].rank, sunk[2].context.step) == (2, 2)
    journal.close()


def test_a_resumed_journal_must_read_every_finished_step_before_the_server() -> None:
    done = _cut([0, 1], ["a0", "a1"])
    server = ScriptedLLM(in_order=("x",))
    journal = Journal.resuming(done, server, lambda call: None, from_step=2)
    _run(journal.complete(_context(step=0), _request("A")))
    with pytest.raises(JournalError, match="1 réponse.* non lue.* avant le pas 2"):
        _run(journal.complete(_context(step=2), _request("B")))
    assert server.requests == ()


def test_a_finished_step_that_diverges_is_a_hard_error_without_the_server() -> None:
    done = _cut([0], ["a0"])
    server = ScriptedLLM(in_order=("x",))
    journal = Journal.resuming(done, server, lambda call: None, from_step=1)
    with pytest.raises(JournalError, match="absente"):
        _run(journal.complete(_context(step=0), _request("autre situation")))
    with pytest.raises(JournalError, match="contexte"):
        _run(journal.complete(_context(P1, step=0), _request("A")))
    assert server.requests == ()


def test_a_resume_with_calls_from_its_resumption_step_on_is_refused() -> None:
    done = _cut([0, 1], ["a0", "a1"])
    with pytest.raises(InferenceError, match="reprise au pas 1"):
        Journal.resuming(done, ScriptedLLM(), lambda call: None, from_step=1)
    with pytest.raises(InferenceError, match="pas de reprise"):
        Journal(JournalMode.REPLAY, lambda call: None, None, done, _Clock(), resume_step=2)


def test_a_resume_from_step_zero_is_a_plain_record() -> None:
    server = ScriptedLLM(in_order=("a",))
    journal = Journal.resuming((), server, lambda call: None, from_step=0)
    assert _run(journal.complete(_context(step=0), _request("A"))).text == "a"
    journal.close()
