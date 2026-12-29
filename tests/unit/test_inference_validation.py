"""Sortie contrainte, lecture et reprise unique de ``LLMMind`` (ODD v2 SM18, bloc D ; J94 (3),
J98 (3) ; T-122).

Critères d'acceptation :
- le schéma de sortie est un objet à deux clés, la raison puis le choix parmi les options
  présentées, dans l'ordre montré ; il garde cet ordre jusque dans la requête (J98) ;
- une réponse est valide si elle est achevée (fin ``stop``), se lit en un objet JSON, porte
  exactement les deux clés, chacune une fois, une raison non vide et un choix de la liste ;
  sinon, l'erreur nommée est la première trouvée dans cet ordre ;
- une sortie invalide donne une seule reprise : la réponse invalide, un message qui nomme
  l'erreur, la graine de l'essai 2 ; après deux sorties invalides, pas de choix ;
- une panne du serveur, ou un rejeu infidèle, traverse la reprise : aucun appel de plus ;
- une délibération avec reprise, seule ou parmi d'autres lancées ensemble dont les réponses
  arrivent dans le désordre, se rejoue à l'identique (règle dure 8).
"""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.config.inference import InferenceSettings, OutputPrompts, PromptTemplates
from family_abm.config.loader import load_config
from family_abm.core.errors import InferenceError, JournalError
from family_abm.core.rng import RngStreams
from family_abm.core.types import DecisionDomain, OutputFault
from family_abm.inference.client import InferenceClient, bounded, inference_seed
from family_abm.inference.journal import (
    ASSISTANT,
    FINISH_LENGTH,
    USER,
    Backend,
    CallContext,
    Journal,
    LLMCall,
    LLMRequest,
    LLMResponse,
    canonical_json,
)
from family_abm.inference.mock import ScriptedLLM
from family_abm.inference.prompts import Prompt, build_prompt
from family_abm.inference.validation import (
    Choice,
    Outcome,
    choose,
    output_schema,
    read_choice,
)

OPTIONS = ("norm", "asp", "sub")
PEOPLE = ("h0000-p1", "h0000-p2", "h0000-p3")
CONTEXT = CallContext(
    step=4, person_id=PEOPLE[0], domain=DecisionDomain.DEMAND, member=PEOPLE[0], attempt=1
)
STREAMS = RngStreams(42)


@pytest.fixture(scope="module")
def templates() -> PromptTemplates:
    return load_config(CONFIG_DIR).prompts


@pytest.fixture(scope="module")
def settings() -> InferenceSettings:
    return load_config(CONFIG_DIR).inference


def _prompt(templates: PromptTemplates, person: str = PEOPLE[0]) -> Prompt:
    situation = {
        "domain": "demand",
        "presented": {"options": list(OPTIONS), "status_quo": ["norm"]},
        "percept": {"person_id": person, "step": 4},
        "menu": {},
    }
    return build_prompt(templates, canonical_json(situation))


@pytest.fixture(scope="module")
def prompt(templates: PromptTemplates) -> Prompt:
    return _prompt(templates)


def _answer(output: OutputPrompts, reason: object, choice: object) -> str:
    return json.dumps({output.reason: reason, output.choice: choice}, ensure_ascii=False)


def _response(text: str, finish: str = "stop") -> LLMResponse:
    return LLMResponse(text, finish, 900, 40)


def _seed(context: CallContext) -> int:
    return inference_seed(STREAMS, context)


def _recording(
    settings: InferenceSettings, backend: Backend
) -> tuple[InferenceClient, list[LLMCall]]:
    calls: list[LLMCall] = []
    return InferenceClient(settings, Journal.recording(backend, calls.append), _seed), calls


# --- schéma


def test_the_schema_asks_for_the_reason_then_a_presented_option(
    templates: PromptTemplates,
) -> None:
    output = templates.output
    schema = json.loads(output_schema(output, ("sub", "norm")))
    assert list(schema["properties"]) == [output.reason, output.choice]
    assert schema["properties"][output.choice] == {"type": "string", "enum": ["sub", "norm"]}
    assert schema["required"] == [output.reason, output.choice]
    assert schema["additionalProperties"] is False


# --- lecture


def test_a_valid_answer_gives_its_choice_and_reason(templates: PromptTemplates) -> None:
    output = templates.output
    text = _answer(output, "Le revenu baisse.", "sub")
    assert read_choice(_response(text), output, OPTIONS) == Choice("sub", "Le revenu baisse.")


@pytest.mark.parametrize(
    ("text", "finish", "fault"),
    [
        ('{"raison": "Le revenu', FINISH_LENGTH, OutputFault.TRUNCATED),
        ('{"raison": "x", "choix": "sub"}', FINISH_LENGTH, OutputFault.TRUNCATED),
        ('{"raison": "x", "choix": "sub"}', "content_filter", OutputFault.TRUNCATED),
        ('{"raison": "x", "choix": "sub"}', "abort", OutputFault.TRUNCATED),
        ("Je choisis sub.", "stop", OutputFault.NOT_JSON),
        ('["sub"]', "stop", OutputFault.NOT_JSON),
        ("[" * 5000 + "]" * 5000, "stop", OutputFault.NOT_JSON),  # trop imbriqué
        ('{"choix": "sub"}', "stop", OutputFault.KEYS),
        ('{"raison": "x", "choix": "sub", "montant": 5}', "stop", OutputFault.KEYS),
        ('{"raison": "x", "choix": "max", "choix": "sub"}', "stop", OutputFault.KEYS),
        ('{"raison": "x", "choix": "sub", "raison": "y"}', "stop", OutputFault.KEYS),
        ('{"raison": "  ", "choix": "sub"}', "stop", OutputFault.EMPTY_REASON),
        ('{"raison": 3, "choix": "sub"}', "stop", OutputFault.EMPTY_REASON),
        ('{"raison": "x", "choix": "max"}', "stop", OutputFault.NOT_IN_LIST),
        ('{"raison": "x", "choix": ["sub"]}', "stop", OutputFault.NOT_IN_LIST),
        ('{"raison": "", "choix": "max"}', "stop", OutputFault.EMPTY_REASON),
    ],
)
def test_an_invalid_answer_is_named_by_its_first_fault(
    templates: PromptTemplates, text: str, finish: str, fault: OutputFault
) -> None:
    assert read_choice(_response(text, finish), templates.output, OPTIONS) is fault


VALUES = st.one_of(
    st.none(), st.booleans(), st.integers(), st.text(max_size=6), st.sampled_from([*OPTIONS, "max"])
)


@given(st.dictionaries(st.sampled_from(["raison", "choix", "choice", "montant"]), VALUES))
def test_an_object_is_valid_exactly_when_it_meets_every_rule(content: dict[str, Any]) -> None:
    output = OutputPrompts(reason="raison", choice="choix", instruction="{reason} {choice}")
    reading = read_choice(_response(json.dumps(content)), output, OPTIONS)
    reason, option = content.get("raison"), content.get("choix")
    valid = (
        content.keys() == {"raison", "choix"}
        and isinstance(reason, str)
        and bool(reason.strip())
        and option in OPTIONS
    )
    if valid:
        assert reading == Choice(str(option), str(reason))
    else:
        assert isinstance(reading, OutputFault)


@given(st.text(max_size=60))
def test_any_text_is_read_as_a_choice_or_a_fault(text: str) -> None:
    output = OutputPrompts(reason="raison", choice="choix", instruction="{reason} {choice}")
    reading = read_choice(_response(text), output, OPTIONS)
    assert isinstance(reading, OutputFault) or reading.option in OPTIONS


def test_an_outcome_has_at_least_one_attempt() -> None:
    with pytest.raises(InferenceError, match="au moins un essai"):
        Outcome(())


# --- reprise


def _choose(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt, replies: Sequence[str]
) -> tuple[Outcome, ScriptedLLM, list[LLMCall]]:
    llm = ScriptedLLM(in_order=replies)
    client, calls = _recording(settings, llm)
    outcome = asyncio.run(choose(client, templates, prompt, CONTEXT))
    llm.assert_exhausted()
    return outcome, llm, calls


def test_a_valid_first_answer_ends_the_deliberation(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    answer = _answer(templates.output, "Rien ne change.", "norm")
    outcome, llm, calls = _choose(templates, settings, prompt, [answer])
    assert outcome.choice == Choice("norm", "Rien ne change.")
    assert [a.number for a in outcome.attempts] == [1]
    (request,) = llm.requests
    assert request.messages == prompt.messages
    assert request.response_schema == output_schema(templates.output, OPTIONS)
    assert [c.context.attempt for c in calls] == [1]


def test_an_invalid_answer_is_retried_once_with_a_correction(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    invalid = _answer(templates.output, "Plus de lait.", "max")
    valid = _answer(templates.output, "Plus de lait.", "asp")
    outcome, llm, calls = _choose(templates, settings, prompt, [invalid, valid])
    first, second = outcome.attempts
    assert (first.fault, first.choice) == (OutputFault.NOT_IN_LIST, None)
    assert (second.fault, second.choice) == (None, Choice("asp", "Plus de lait."))
    retry = llm.requests[1].messages
    assert retry[: len(prompt.messages)] == prompt.messages
    assert (retry[-2].role, retry[-2].content) == (ASSISTANT, invalid)
    fault = templates.retry.faults[OutputFault.NOT_IN_LIST]
    assert (retry[-1].role, retry[-1].content) == (
        USER,
        templates.retry.message.format(fault=fault),
    )
    assert [c.context.attempt for c in calls] == [1, 2]
    assert calls[0].request.seed != calls[1].request.seed


def test_two_invalid_answers_give_no_choice(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    outcome, _, calls = _choose(templates, settings, prompt, ["non", '{"choix": "sub"}'])
    assert outcome.choice is None
    assert [a.fault for a in outcome.attempts] == [OutputFault.NOT_JSON, OutputFault.KEYS]
    assert len(calls) == settings.attempts


def test_without_retry_an_invalid_answer_gives_no_choice(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    once = settings.model_copy(update={"retries": 0})
    outcome, _, calls = _choose(templates, once, prompt, ["non"])
    assert outcome.choice is None
    assert len(calls) == 1


def test_a_server_failure_is_not_retried(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    async def failing(request: LLMRequest) -> LLMResponse:
        raise InferenceError("serveur injoignable")

    client, calls = _recording(settings, failing)
    with pytest.raises(InferenceError, match="serveur injoignable"):
        asyncio.run(choose(client, templates, prompt, CONTEXT))
    assert calls == []


def test_a_server_failure_during_the_retry_ends_the_deliberation(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    served: list[int] = []

    async def failing_second(request: LLMRequest) -> LLMResponse:
        served.append(request.seed)
        if len(served) > 1:
            raise InferenceError("serveur injoignable")
        return _response("non")

    client, calls = _recording(settings, failing_second)
    with pytest.raises(InferenceError, match="serveur injoignable"):
        asyncio.run(choose(client, templates, prompt, CONTEXT))
    assert [c.context.attempt for c in calls] == [1]
    assert len(served) == settings.attempts


def test_an_unfaithful_replay_is_not_retried(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    client = InferenceClient(settings, Journal.replaying((), lambda call: None), _seed)
    with pytest.raises(JournalError):
        asyncio.run(choose(client, templates, prompt, CONTEXT))


# --- rejeu


def _replayed(
    settings: InferenceSettings, recorded: Sequence[LLMCall]
) -> tuple[InferenceClient, Journal, list[LLMCall]]:
    calls: list[LLMCall] = []
    journal = Journal.replaying(recorded, calls.append)
    return InferenceClient(settings, journal, _seed), journal, calls


def test_a_deliberation_with_a_retry_replays_identically(
    templates: PromptTemplates, settings: InferenceSettings, prompt: Prompt
) -> None:
    replies = ["non", _answer(templates.output, "Le budget suffit.", "asp")]
    outcome, _, recorded = _choose(templates, settings, prompt, replies)
    client, journal, replayed = _replayed(settings, recorded)
    assert asyncio.run(choose(client, templates, prompt, CONTEXT)) == outcome
    journal.close()  # aucune réponse non lue
    assert replayed == recorded


def test_deliberations_launched_together_replay_whatever_the_order_of_answers(
    templates: PromptTemplates, settings: InferenceSettings
) -> None:
    """Trois délibérations ensemble, au plus deux appels à la fois ; les réponses arrivent
    d'autant plus tard que la graine est petite, et la deuxième personne répond d'abord hors
    de la liste. Le rejeu redonne les mêmes issues et les mêmes appels."""
    valid = _answer(templates.output, "Le budget suffit.", "sub")
    first_length = len(_prompt(templates).messages)

    async def server(request: LLMRequest) -> LLMResponse:
        for _ in range(5 - request.seed % 5):
            await asyncio.sleep(0)
        first = len(request.messages) == first_length
        late = PEOPLE[1] in request.messages[1].content
        return _response(_answer(templates.output, "x", "max") if first and late else valid)

    def deliberations() -> list[tuple[Prompt, CallContext]]:
        return [
            (_prompt(templates, person), CallContext(4, person, DecisionDomain.DEMAND, person, 1))
            for person in PEOPLE
        ]

    async def together(client: InferenceClient) -> list[Outcome]:
        runs = (choose(client, templates, p, c) for p, c in deliberations())
        return list(await asyncio.gather(*runs))

    client, recorded = _recording(settings, bounded(server, 2))
    outcomes = asyncio.run(together(client))
    assert [len(o.attempts) for o in outcomes] == [1, 2, 1]
    replay, journal, replayed = _replayed(settings, recorded)
    assert asyncio.run(together(replay)) == outcomes
    journal.close()

    def key(call: LLMCall) -> tuple[str, int]:
        return call.context.person_id, call.context.attempt

    assert sorted(replayed, key=key) == sorted(recorded, key=key)
