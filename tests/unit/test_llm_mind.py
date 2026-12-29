"""``LLMMind`` et la compilation de son plan (ODD v2 SM13, SM16, SM18 ; J76, J96 ⚑ (c), J99 ;
T-121).

Critères d'acceptation :
- d'un choix valide, le plan a pour action celle de l'option choisie : l'option d'un usage du
  temps, de soins ou d'une inscription, pour le membre concerné ; les deux niveaux d'une
  demande ; pour une allocation (bras A), la structure de l'option de référence et les niveaux
  demandés par chaque membre (J99 (1), (2)) ;
- une seule option présentée : pas d'appel, et la trace le dit (J99 (4)) ; un statu quo de
  demande à deux niveaux, seul présenté (K = 1), laisse un choix : l'esprit délibère ;
- une sortie invalide puis valide donne le choix du second essai ;
- après deux sorties invalides, le plan est celui du témoin de la personne, et sa trace passe
  dans celle de ``LLMMind`` ; sur un statu quo à deux niveaux, le repli rend un niveau pour
  les deux postes, que le contrôle du choix accepte (§1.4) ; une panne du serveur n'est pas un
  repli (J94 (3)) ;
- une délibération donne une trace, une seule, pour chacun des deux esprits (J76) ;
- une structure libre, un nombre de choix inattendu, une option hors de la liste sont refusés ;
- les traces d'une sous-phase sont remises dans l'ordre des requêtes (J96 ⚑ (c)).

Les situations sont celles de treize mois du run de référence du témoin, en bras A.
"""

import asyncio
import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial
from typing import Any

import pytest
from tests.conftest import CONFIG_DIR

from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError, InferenceError
from family_abm.core.rng import RngStreams
from family_abm.core.types import DecisionDomain, MindKind, NeedKind
from family_abm.inference.client import InferenceClient, inference_seed
from family_abm.inference.journal import Backend, Journal, LLMCall, LLMRequest, LLMResponse
from family_abm.inference.mock import ScriptedLLM
from family_abm.minds.deliberation import compile_plan, single_option
from family_abm.minds.llm_mind import (
    LLM_CHOICE,
    RULE_FALLBACK,
    SINGLE_OPTION,
    FallbackFactory,
    LLMMind,
)
from family_abm.minds.mind import (
    AllocationSituation,
    Mind,
    Situation,
    requested_grants,
)
from family_abm.minds.traces import MindTrace, TraceSink
from family_abm.model.deliberation import DeliberationRequest, is_presented, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.model.traces import TraceCollector
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    EnrollmentAction,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan
from family_abm.world.presentation import Presentation

STREAMS = RngStreams(7)
DELIBERATED = (
    DecisionDomain.TIME_USE,
    DecisionDomain.DEMAND,
    DecisionDomain.CARE,
    DecisionDomain.ALLOCATION,
    DecisionDomain.ENROLLMENT,
)
type Pick = Callable[[Sequence[str], int], str]


@pytest.fixture(scope="module")
def config() -> SimulationConfig:
    return load_config(CONFIG_DIR, {"household.allocation.choice_set": "reference"})


@pytest.fixture(scope="module")
def situations(config: SimulationConfig) -> dict[DecisionDomain, list[Situation]]:
    """Situations remises au témoin pendant treize mois, mois des inscriptions compris."""
    seen: dict[DecisionDomain, list[Situation]] = {}

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        for request in requests:
            seen.setdefault(request.situation.domain, []).append(request.situation)
        return await resolve_together(requests)

    with FamilyModel(config, resolver=resolver) as model:
        for _ in range(13):
            model.step()
    assert set(seen) == set(DELIBERATED)
    return seen


def _several(
    situations: dict[DecisionDomain, list[Situation]], domain: DecisionDomain
) -> Situation:
    """Première situation du domaine qui présente au moins deux options."""
    return next(s for s in situations[domain] if len(s.presented.options) > 1)


def _answering(pick: Pick) -> Callable[[LLMRequest], str]:
    """Réponse valide d'après le schéma de la requête : ``pick(options, rang de la clé)``."""

    def answer(request: LLMRequest) -> str:
        assert request.response_schema is not None
        keys = list(json.loads(request.response_schema)["properties"].items())
        content: dict[str, Any] = {keys[0][0]: "Raison simulée."}
        for rank, (key, schema) in enumerate(keys[1:]):
            content[key] = pick(schema["enum"], rank)
        return json.dumps(content, ensure_ascii=False)

    return answer


def _last_then_first(options: Sequence[str], rank: int) -> str:
    return options[-1] if rank == 0 else options[0]


def _witness(config: SimulationConfig) -> FallbackFactory:
    settings = RuleMindSettings.from_config(config)

    def build(sink: TraceSink) -> Mind:
        return RuleMind(aspiration=dict.fromkeys(NeedKind, 1.0), settings=settings, trace_sink=sink)

    return build


def _mind(
    config: SimulationConfig,
    backend: Backend,
    traces: list[MindTrace],
    *,
    calls: list[LLMCall] | None = None,
    fallback: FallbackFactory | None = None,
) -> LLMMind:
    journal = Journal.recording(backend, (calls if calls is not None else []).append)
    return LLMMind(
        client=InferenceClient(config.inference, journal, partial(inference_seed, STREAMS)),
        templates=config.prompts,
        fallback=fallback if fallback is not None else _witness(config),
        trace_sink=traces.append,
    )


def _deliberate(mind: Mind, situation: Situation) -> Plan:
    return asyncio.run(mind.deliberate(situation))


# --- compilation du plan


def test_the_plan_takes_the_action_of_the_chosen_option(
    situations: dict[DecisionDomain, list[Situation]],
) -> None:
    for domain in (DecisionDomain.TIME_USE, DecisionDomain.CARE, DecisionDomain.ENROLLMENT):
        situation = _several(situations, domain)
        chosen = situation.presented.options[-1]
        action = compile_plan(situation, (str(chosen),)).action
        assert isinstance(action, TimeUseAction | CareAction | EnrollmentAction)
        assert action.option == chosen
        if not isinstance(action, TimeUseAction):
            assert action.member == situation.member


def test_the_demand_plan_takes_one_level_per_item(
    situations: dict[DecisionDomain, list[Situation]],
) -> None:
    situation = _several(situations, DecisionDomain.DEMAND)
    first, *_, last = situation.presented.options
    action = compile_plan(situation, (str(last), str(first))).action
    assert isinstance(action, DemandAction)
    assert (action.food, action.other) == (last, first)


def test_an_allocation_plan_takes_the_structure_and_grants_the_requested_levels(
    situations: dict[DecisionDomain, list[Situation]],
) -> None:
    """Bras A (J85 (5), J99 (2)) : comme le témoin et comme les projections."""
    situation = _several(situations, DecisionDomain.ALLOCATION)
    assert isinstance(situation, AllocationSituation)
    outlook = situation.outlooks[-1]
    action = compile_plan(situation, (outlook.option_id,)).action
    assert isinstance(action, AllocationAction)
    assert action.structure == outlook.structure
    assert action.granted == requested_grants(situation)
    for grant, request in zip(action.granted, situation.view.requests, strict=True):
        assert (grant.member, grant.food, grant.other) == (
            request.person_id,
            request.action.food,
            request.action.other,
        )


def test_a_plan_outside_the_rules_is_refused(
    situations: dict[DecisionDomain, list[Situation]],
) -> None:
    demand = _several(situations, DecisionDomain.DEMAND)
    level = str(demand.presented.options[0])
    with pytest.raises(DecisionError, match="1 choix"):
        compile_plan(demand, (level,))
    with pytest.raises(DecisionError, match="hors de la liste"):
        compile_plan(demand, (level, "max"))
    care = _several(situations, DecisionDomain.CARE)
    with pytest.raises(DecisionError, match="2 choix"):
        compile_plan(care, ("seek", "seek"))
    allocation = _several(situations, DecisionDomain.ALLOCATION)
    assert isinstance(allocation, AllocationSituation)
    free = replace(allocation, free_structure=True)
    with pytest.raises(DecisionError, match="structure libre"):
        compile_plan(free, (allocation.outlooks[0].option_id,))


def test_a_single_option_gives_both_items_of_a_demand(
    situations: dict[DecisionDomain, list[Situation]],
) -> None:
    demand = _several(situations, DecisionDomain.DEMAND)
    assert single_option(demand) is None
    only = demand.presented.options[0]
    alone = replace(demand, presented=Presentation(options=(only,), status_quo=(only,)))
    assert single_option(alone) == (str(only), str(only))
    care = _several(situations, DecisionDomain.CARE)
    seek = care.presented.options[0]
    assert single_option(replace(care, presented=Presentation((seek,), ()))) == (str(seek),)


# --- délibération de LLMMind


@pytest.mark.parametrize("domain", DELIBERATED)
def test_a_valid_answer_becomes_the_plan(
    config: SimulationConfig,
    situations: dict[DecisionDomain, list[Situation]],
    domain: DecisionDomain,
) -> None:
    situation = _several(situations, domain)
    traces: list[MindTrace] = []
    calls: list[LLMCall] = []
    llm = ScriptedLLM(rule=_answering(_last_then_first))
    plan = _deliberate(_mind(config, llm, traces, calls=calls), situation)
    options = [str(option) for option in situation.presented.options]
    chosen = (options[-1], options[0]) if domain is DecisionDomain.DEMAND else (options[-1],)
    assert plan == compile_plan(situation, chosen)
    (trace,) = traces
    assert (trace.mind_kind, trace.reason, trace.domain) == (MindKind.LLM, LLM_CHOICE, domain)
    assert (trace.person_id, trace.member) == (situation.percept.person_id, situation.member)
    assert trace.label == "/".join(chosen)
    detail = trace.detail
    assert detail["presented"] == tuple(options)
    assert detail["chosen"] == chosen
    assert detail["positions"] == tuple(options.index(option) for option in chosen)
    assert (detail["faults"], detail["llm_reason"], detail["fallback"]) == (
        (None,),
        "Raison simulée.",
        None,
    )
    (call,) = calls
    context = call.context
    assert (context.step, context.person_id, context.member, context.attempt) == (
        situation.percept.step,
        situation.percept.person_id,
        situation.member,
        1,
    )


def test_a_demand_of_one_level_for_both_items_is_labelled_by_that_level(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    situation = _several(situations, DecisionDomain.DEMAND)
    traces: list[MindTrace] = []
    llm = ScriptedLLM(rule=_answering(lambda options, rank: options[-1]))
    plan = _deliberate(_mind(config, llm, traces), situation)
    last = situation.presented.options[-1]
    assert isinstance(plan.action, DemandAction)
    assert (plan.action.food, plan.action.other) == (last, last)
    assert traces[0].label == str(last)


def test_a_single_presented_option_is_kept_without_a_call(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    """J99 (4) : rien à choisir, aucun appel ; ni sortie valide ni repli."""
    demand = _several(situations, DecisionDomain.DEMAND)
    only = demand.presented.options[-1]
    alone = replace(demand, presented=Presentation(options=(only,), status_quo=()))
    traces: list[MindTrace] = []
    llm = ScriptedLLM()  # toute requête serait une erreur
    plan = _deliberate(_mind(config, llm, traces), alone)
    assert llm.requests == ()
    assert plan == compile_plan(alone, (str(only), str(only)))
    (trace,) = traces
    assert (trace.reason, trace.label) == (SINGLE_OPTION, str(only))
    assert (trace.detail["faults"], trace.detail["chosen"], trace.detail["positions"]) == (
        (),
        (str(only), str(only)),
        (0, 0),
    )


def _two_level_status_quo(situations: dict[DecisionDomain, list[Situation]]) -> Situation:
    """Demande dont le statu quo porte deux niveaux, seul présenté : la liste à K = 1 (J88)."""
    demand = _several(situations, DecisionDomain.DEMAND)
    food, other = demand.presented.options[:2]
    return replace(demand, presented=Presentation(options=(food, other), status_quo=(food, other)))


def test_a_two_level_status_quo_alone_is_deliberated(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    """J99 (4) : un statu quo à deux niveaux compte pour une option, mais en présente deux."""
    situation = _two_level_status_quo(situations)
    assert single_option(situation) is None
    traces: list[MindTrace] = []
    llm = ScriptedLLM(rule=_answering(_last_then_first))
    plan = _deliberate(_mind(config, llm, traces), situation)
    assert len(llm.requests) == 1
    food, other = (str(option) for option in situation.presented.options)
    assert plan == compile_plan(situation, (other, food))
    assert (traces[0].reason, traces[0].detail["positions"]) == (LLM_CHOICE, (1, 0))


def test_an_invalid_then_valid_answer_is_the_choice_of_the_second_attempt(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    situation = _several(situations, DecisionDomain.TIME_USE)
    invalid = iter(["non"])  # la première réponse seulement

    def retried(request: LLMRequest) -> str:
        return next(invalid, None) or _answering(_last_then_first)(request)

    traces: list[MindTrace] = []
    calls: list[LLMCall] = []
    plan = _deliberate(_mind(config, ScriptedLLM(rule=retried), traces, calls=calls), situation)
    assert plan == compile_plan(situation, (str(situation.presented.options[-1]),))
    (trace,) = traces
    assert (trace.reason, trace.detail["faults"]) == (LLM_CHOICE, ("not_json", None))
    assert [call.context.attempt for call in calls] == [1, 2]


def test_two_invalid_answers_fall_back_on_the_witness(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    situation = _several(situations, DecisionDomain.ALLOCATION)
    witness_traces: list[MindTrace] = []
    expected = _deliberate(_witness(config)(witness_traces.append), situation)
    (witness,) = witness_traces
    traces: list[MindTrace] = []
    calls: list[LLMCall] = []
    plan = _deliberate(
        _mind(config, ScriptedLLM(rule=lambda r: "non"), traces, calls=calls), situation
    )
    assert plan == expected
    (trace,) = traces
    assert (trace.mind_kind, trace.reason, trace.label) == (
        MindKind.LLM,
        RULE_FALLBACK,
        witness.label,
    )
    assert trace.detail["faults"] == ("not_json", "not_json")
    assert (trace.detail["chosen"], trace.detail["positions"]) == ((), ())
    assert trace.detail["fallback"] == {"reason": witness.reason, "detail": witness.detail}
    assert [call.context.attempt for call in calls] == [1, 2]


def test_the_fallback_on_a_two_level_status_quo_gives_one_level_that_is_presented(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    """§1.4 : le témoin ne rend qu'un niveau, pour les deux postes, pris dans la liste."""
    situation = _two_level_status_quo(situations)
    traces: list[MindTrace] = []
    plan = _deliberate(_mind(config, ScriptedLLM(rule=lambda r: "non"), traces), situation)
    action = plan.action
    assert isinstance(action, DemandAction)
    assert action.food == action.other
    assert action.food in situation.presented.options
    assert is_presented(situation, action)
    assert traces[0].reason == RULE_FALLBACK
    assert traces[0].detail["status_quo"] == tuple(map(str, situation.presented.status_quo))


@pytest.mark.parametrize("written", [0, 2])
def test_a_fallback_must_write_one_trace(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]], written: int
) -> None:
    situation = _several(situations, DecisionDomain.CARE)
    witness = _witness(config)

    def writing(sink: TraceSink) -> Mind:
        return witness(lambda trace: [sink(trace) for _ in range(written)])

    mind = _mind(config, ScriptedLLM(rule=lambda r: "non"), [], fallback=writing)
    with pytest.raises(DecisionError, match=f"{written} traces"):
        _deliberate(mind, situation)


def test_a_server_failure_is_not_a_fallback(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    built: list[TraceSink] = []

    def fallback(sink: TraceSink) -> Mind:
        built.append(sink)
        return _witness(config)(sink)

    async def failing(request: LLMRequest) -> LLMResponse:
        raise InferenceError("serveur injoignable")

    traces: list[MindTrace] = []
    mind = _mind(config, failing, traces, fallback=fallback)
    with pytest.raises(InferenceError, match="serveur injoignable"):
        _deliberate(mind, _several(situations, DecisionDomain.TIME_USE))
    assert (built, traces) == ([], [])


def test_one_deliberation_gives_one_trace_for_both_minds(
    config: SimulationConfig, situations: dict[DecisionDomain, list[Situation]]
) -> None:
    """J76 : un choix, une option seule, un repli donnent chacun une trace, comme le témoin."""

    def sometimes_invalid(request: LLMRequest) -> str:
        return "non" if request.seed % 3 == 0 else _answering(_last_then_first)(request)

    llm_traces: list[MindTrace] = []
    llm = _mind(config, ScriptedLLM(rule=sometimes_invalid), llm_traces)
    witness_traces: list[MindTrace] = []
    witness = _witness(config)(witness_traces.append)
    count = 0
    for domain_situations in situations.values():
        for situation in domain_situations:
            count += 1
            for mind, traces in ((llm, llm_traces), (witness, witness_traces)):
                _deliberate(mind, situation)
                assert len(traces) == count
    assert {t.reason for t in llm_traces} == {LLM_CHOICE, SINGLE_OPTION, RULE_FALLBACK}


# --- ordre des traces


def _trace(person: str, domain: DecisionDomain) -> MindTrace:
    return MindTrace(
        step=0,
        person_id=person,
        domain=domain,
        member=person,
        mind_kind=MindKind.LLM,
        label="norm",
        reason=LLM_CHOICE,
        detail={},
    )


def test_traces_are_put_back_in_the_order_of_requests() -> None:
    """J96 ⚑ (c) : les délibérations finissent dans l'ordre des réponses."""
    collector = TraceCollector()
    earlier = _trace("h0000-p5", DecisionDomain.TIME_USE)
    collector.record(earlier)
    mark = len(collector)
    a, b, c = (_trace(f"h0000-p{i}", DecisionDomain.DEMAND) for i in range(3))
    stray = _trace("h0000-p4", DecisionDomain.DEMAND)
    for trace in (c, stray, a, b):
        collector.record(trace)
    keys = [(t.person_id, t.domain, t.member) for t in (a, b, c)]
    collector.order_since(mark, keys)
    assert collector.drain() == (earlier, a, b, c, stray)
