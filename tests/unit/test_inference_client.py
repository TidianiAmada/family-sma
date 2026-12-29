"""Client d'inférence : requête, graine par délibération, concurrence bornée (ODD v2 SM18,
bloc C ; J95 (2), J96 ⚑ (a), J98 ; T-122).

Critères d'acceptation :
- la requête porte les réglages de ``config/inference.yaml`` (modèle, révision, échantillonnage,
  jetons) et passe par le journal (règle dure 15) ;
- la graine d'une requête dépend du pas, du délibérant, du domaine, du membre et de l'essai, et
  de rien d'autre : ni de l'ordre ni du nombre des autres appels (J95 (2)) ; elle tient dans la
  colonne ``int64`` de ``llm_calls`` ;
- la graine vient du flux ``inference`` de ``RngStreams`` (règle dure 8) ;
- ``bounded`` ne laisse pas plus de ``limit`` appels au serveur à la fois ; un appel annulé
  pendant son attente libère sa place ; une borne de moins d'un appel est refusée.
"""

import asyncio
from dataclasses import replace
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.config.inference import InferenceSettings
from family_abm.config.loader import load_config
from family_abm.core.errors import ConfigError, InferenceError
from family_abm.core.rng import RngStreams
from family_abm.core.types import DecisionDomain
from family_abm.inference.client import INFERENCE_STREAM, InferenceClient, bounded, inference_seed
from family_abm.inference.journal import (
    CallContext,
    Journal,
    LLMCall,
    LLMRequest,
    LLMResponse,
    Message,
)
from family_abm.inference.mock import ScriptedLLM

CONTEXT = CallContext(
    step=4, person_id="h0000-p1", domain=DecisionDomain.CARE, member="h0000-p5", attempt=1
)
MESSAGES = (Message("system", "rôle"), Message("user", "délibération"))


@pytest.fixture(scope="module")
def settings() -> InferenceSettings:
    return load_config(CONFIG_DIR).inference


def test_the_request_carries_the_inference_settings(settings: InferenceSettings) -> None:
    llm = ScriptedLLM(rule=lambda request: "{}")
    calls: list[LLMCall] = []
    client = InferenceClient(settings, Journal.recording(llm, calls.append), lambda c: 1234)
    asyncio.run(client.ask(CONTEXT, MESSAGES, '{"type":"object"}'))
    (request,) = llm.requests
    assert (request.model, request.revision) == (settings.model, settings.revision)
    assert (request.temperature, request.top_p, request.top_k) == (
        settings.temperature,
        settings.top_p,
        settings.top_k,
    )
    assert (request.max_tokens, request.seed) == (settings.max_tokens, 1234)
    assert request.thinking is settings.thinking is False
    assert (request.messages, request.response_schema) == (MESSAGES, '{"type":"object"}')
    assert [c.context for c in calls] == [CONTEXT]
    assert client.attempts == 1 + settings.retries


@pytest.mark.parametrize("top_k", [0, -2])
def test_unbounded_top_k_is_written_one_way(top_k: int) -> None:
    with pytest.raises(ConfigError, match="top_k"):
        load_config(CONFIG_DIR, {"inference.top_k": top_k})


def test_thinking_mode_cannot_be_enabled() -> None:
    with pytest.raises(ConfigError, match="thinking"):
        load_config(CONFIG_DIR, {"inference.thinking": True})


@pytest.mark.parametrize("retries", [-1, 2])
def test_at_most_one_retry(retries: int) -> None:
    with pytest.raises(ConfigError, match="retries"):
        load_config(CONFIG_DIR, {"inference.retries": retries})


# --- graine


def test_the_seed_is_drawn_from_the_inference_stream() -> None:
    streams = RngStreams(42)
    expected = streams.for_use(INFERENCE_STREAM, 4, "h0000-p1", "care", "h0000-p5", "1")
    assert inference_seed(streams, CONTEXT) == int(expected.integers(2**63 - 1, endpoint=True))
    assert INFERENCE_STREAM in RngStreams.NAMES


@pytest.mark.parametrize(
    "change",
    [
        {"step": 5},
        {"person_id": "h0000-p0"},
        {"domain": DecisionDomain.DEMAND},
        {"member": "h0000-p1"},
        {"attempt": 2},
    ],
)
def test_each_part_of_the_context_changes_the_seed(change: dict[str, Any]) -> None:
    streams = RngStreams(42)
    assert inference_seed(streams, replace(CONTEXT, **change)) != inference_seed(streams, CONTEXT)


def test_the_seed_ignores_the_other_calls_and_the_other_streams() -> None:
    fresh = RngStreams(42)
    busy = RngStreams(42)
    for attempt in (2, 1, 2):
        inference_seed(busy, replace(CONTEXT, step=9, attempt=attempt))
    busy["inference"].random(5)
    busy["health"].random(5)
    assert inference_seed(busy, CONTEXT) == inference_seed(fresh, CONTEXT)
    assert inference_seed(RngStreams(43), CONTEXT) != inference_seed(fresh, CONTEXT)


@given(st.integers(0, 2**32), st.integers(0, 600), st.integers(1, 2))
def test_the_seed_fits_the_journal(seed: int, step: int, attempt: int) -> None:
    value = inference_seed(RngStreams(seed), replace(CONTEXT, step=step, attempt=attempt))
    assert 0 <= value <= 2**63 - 1


# --- concurrence


def test_bounded_lets_at_most_limit_calls_reach_the_server() -> None:
    running = 0
    peak = 0

    async def server(request: LLMRequest) -> LLMResponse:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        running -= 1
        return LLMResponse(str(request.seed), "stop", 1, 1)

    async def many() -> list[str]:
        calls: list[LLMCall] = []
        client = InferenceClient(
            load_config(CONFIG_DIR).inference,
            Journal.recording(bounded(server, 3), calls.append),
            lambda c: c.step,
        )
        tasks = [client.ask(replace(CONTEXT, step=s), MESSAGES, None) for s in range(10)]
        return [r.text for r in await asyncio.gather(*tasks)]

    assert asyncio.run(many()) == [str(s) for s in range(10)]
    assert peak == 3


def test_a_cancelled_call_frees_its_place() -> None:
    gate = asyncio.Event()

    async def server(request: LLMRequest) -> LLMResponse:
        await gate.wait()
        return LLMResponse("ok", "stop", 1, 1)

    async def scenario() -> str:
        call = bounded(server, 1)
        blocked = asyncio.ensure_future(call(_bare_request()))
        waiting = asyncio.ensure_future(call(_bare_request()))
        await asyncio.sleep(0)
        waiting.cancel()
        gate.set()
        await blocked
        third = await asyncio.wait_for(call(_bare_request()), timeout=5)  # sinon, place perdue
        assert waiting.cancelled()
        return third.text

    assert asyncio.run(scenario()) == "ok"


def test_a_bound_below_one_call_is_refused() -> None:
    async def server(request: LLMRequest) -> LLMResponse:
        raise AssertionError("jamais appelé")

    with pytest.raises(InferenceError, match="au moins un appel"):
        bounded(server, 0)


def _bare_request() -> LLMRequest:
    return LLMRequest(
        model="m",
        revision="r",
        thinking=False,
        messages=MESSAGES,
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=8,
        seed=1,
        response_schema=None,
    )
