"""Règle dure 2 : l'orchestrateur du foyer tourne avec tout esprit qui implémente ``Mind`` ; un
plan hors du domaine de la situation, ou une action refusée par l'exécuteur, est une erreur dure
(ODD v2 SM13, SM6.2 ; J69 (3), J70). En régime ``monthly``, chaque esprit délibère chaque mois,
et sa situation porte les déclencheurs et le plan en vigueur (SM6.3 ; J71)."""

import json
from collections.abc import Callable

import pytest
from tests.conftest import REFERENCE_STRUCTURES, keep_enrollment, keep_time_use, seek_care

from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import AllocationError, DecisionError
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.minds.situation_json import to_canonical_json
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    AllocationAction,
    AnyAction,
    DemandAction,
    DemandLevel,
    MemberGrant,
    TimeUseAction,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world.accounts import FlowCategory
from family_abm.world.allocation import FinancialConditions

G1 = REFERENCE_STRUCTURES["G1/younger_first"]
SUB, NORM, ASP = DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP


class ScriptedMind(Mind):
    """Esprit scripté : une action écrite à l'avance par situation, rendue dans un plan à une
    règle (SM16), sans tirage."""

    def __init__(self, respond: Callable[[Situation], AnyAction]) -> None:
        self._respond = respond
        self.seen: list[Situation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        self.seen.append(situation)
        return Plan(action=self._respond(situation))


def _demand(level: DemandLevel) -> DemandAction:
    return DemandAction(kind="demand", food=level, other=level)


def _granting(granted: DemandLevel | None) -> Callable[[AllocationSituation], AllocationAction]:
    """Allocation G1 accordant à chacun ``granted``, ou le niveau demandé si ``None``."""

    def allocate(situation: AllocationSituation) -> AllocationAction:
        grants = tuple(
            MemberGrant(
                member=request.person_id,
                food=request.action.food if granted is None else granted,
                other=request.action.other if granted is None else granted,
            )
            for request in situation.view.requests
        )
        return AllocationAction(kind="allocate", granted=grants, structure=G1)

    return allocate


def _scripted(
    demand: DemandLevel, allocate: Callable[[AllocationSituation], AnyAction]
) -> Callable[[Situation], AnyAction]:
    def respond(situation: Situation) -> AnyAction:
        if isinstance(situation, TimeUseSituation):
            return keep_time_use(situation)
        if isinstance(situation, DemandSituation):
            return _demand(demand)
        if isinstance(situation, CareSituation):
            return seek_care(situation)
        if isinstance(situation, EnrollmentSituation):
            return keep_enrollment(situation)
        return allocate(situation)

    return respond


def _model(
    config: SimulationConfig, respond: Callable[[Situation], AnyAction]
) -> tuple[FamilyModel, dict[str, ScriptedMind]]:
    model = FamilyModel(config)
    minds: dict[str, ScriptedMind] = {}
    for person in model.households[0].members:
        minds[person.person_id] = person.mind = ScriptedMind(respond)
    return model, minds


def test_the_household_runs_with_another_mind(baseline_config: SimulationConfig) -> None:
    model, minds = _model(baseline_config, _scripted(NORM, _granting(None)))
    for _ in range(3):
        model.step()
    household = model.households[0]
    head = minds[household.state.head_id]
    allocations = [s for s in head.seen if isinstance(s, AllocationSituation)]
    assert [s.percept.step for s in allocations] == [0, 1, 2]
    members = [p.person_id for p in household.members]
    assert all([r.person_id for r in s.view.requests] == members for s in allocations)
    for person in household.members:
        seen = minds[person.person_id].seen
        uses = [s for s in seen if isinstance(s, TimeUseSituation)]
        # usage du temps : le père, la mère et l'aîné (21 ans), pas l'élève ni les enfants
        assert len(uses) == (3 if person.age_years >= 18 else 0)
        others = [s for s in seen if not isinstance(s, (TimeUseSituation, CareSituation))]
        assert len(others) == 3 + (3 if minds[person.person_id] is head else 0)
    assert all(0.0 <= p.needs.ration_ratio <= 1.0 for p in household.members)


def test_monthly_situations_carry_the_triggers_and_the_plan_in_force(
    baseline_config: SimulationConfig,
) -> None:
    """Régime ``monthly`` (référence) : la première délibération d'un domaine n'a pas de plan
    (``no_plan``) ; les suivantes viennent de l'échéance (``expired``, en tête) et reçoivent le
    plan du mois précédent."""
    model, minds = _model(baseline_config, _scripted(NORM, _granting(None)))
    for _ in range(3):
        model.step()
    for mind in minds.values():
        for domain in (TimeUseSituation, DemandSituation, AllocationSituation):
            seen = [s for s in mind.seen if isinstance(s, domain)]
            if not seen:
                continue
            assert seen[0].triggers == (Trigger(kind=TriggerKind.NO_PLAN),)
            assert seen[0].plan is None
            for situation in seen[1:]:
                assert situation.triggers[0] == Trigger(kind=TriggerKind.EXPIRED)
                assert situation.plan is not None and situation.plan.domain is domain.domain
    household = model.households[0]
    assert {s.expires_at - s.adopted_at for s in household.standing_plans.values()} == {1}


def test_situations_carry_the_horizon_and_no_other_calendar_parameter(
    baseline_config: SimulationConfig,
) -> None:
    """J72 (5), J88 : du calendrier, une situation ne porte que H, à l'âge du délibérant ; K et ι
    sont déjà appliqués à la liste présentée, R l'est à l'échéance, et ni A₀ ni les préférences du
    témoin ne sont remis aux esprits (ODD v2 SM13)."""
    model, minds = _model(baseline_config, _scripted(NORM, _granting(None)))
    for _ in range(2):
        model.step()
    seen = [situation for mind in minds.values() for situation in mind.seen]
    kinds = {TimeUseSituation, DemandSituation, AllocationSituation}
    assert kinds <= {type(s) for s in seen} <= kinds | {CareSituation}
    names = set(baseline_config.profile_schedule.parameters())
    assert all(not names & set(json.loads(to_canonical_json(s))) for s in seen)
    for person in model.households[0].members:
        horizons = {s.horizon for s in minds[person.person_id].seen}
        assert person.horizon in horizons and max(horizons) == person.horizon


def test_situations_carry_the_world_facts_the_executor_applies(
    baseline_config: SimulationConfig,
) -> None:
    """J72 (4) : le menu chiffré d'une situation de demande est la traduction même de
    l'exécuteur ; les conditions financières de la situation d'allocation sont lues dans
    ``economic_params.finance``, et leurs paramètres d'exécution (m, ρ_x, s_res) sont ceux de
    l'exécuteur."""
    model, minds = _model(baseline_config, _scripted(NORM, _granting(None)))
    model.step()
    household = model.households[0]
    for person, request in zip(household.members, household.requests, strict=True):
        (situation,) = [s for s in minds[person.person_id].seen if isinstance(s, DemandSituation)]
        assert request.action == _demand(NORM)
        assert situation.menu.amounts[NORM] == request.demand.amounts
    head = minds[household.state.head_id]
    (allocation,) = [s for s in head.seen if isinstance(s, AllocationSituation)]
    finance = baseline_config.economic_params.finance
    assert allocation.conditions == FinancialConditions.from_finance(finance)


def test_a_demand_from_another_domain_is_a_hard_error(baseline_config: SimulationConfig) -> None:
    model, _ = _model(baseline_config, _scripted(NORM, _granting(None)))
    child = model.households[0].members[4]  # ne délibère qu'au TEMPS 1.5
    grant = MemberGrant(member=child.person_id, food=NORM, other=NORM)
    wrong = AllocationAction(kind="allocate", granted=(grant,), structure=G1)
    child.mind = ScriptedMind(lambda _situation: wrong)
    expected = rf"h0000 au pas 0 : {child.person_id} rend un plan du domaine allocation"
    with pytest.raises(DecisionError, match=expected + " au lieu du domaine demand"):
        model.step()


def test_an_allocation_from_another_domain_is_a_hard_error(
    baseline_config: SimulationConfig,
) -> None:
    model, _ = _model(baseline_config, _scripted(NORM, lambda _s: _demand(NORM)))
    head = model.households[0].state.head_id
    expected = rf"h0000 au pas 0 : {head} rend un plan du domaine demand"
    with pytest.raises(DecisionError, match=expected + " au lieu du domaine allocation"):
        model.step()


def test_a_time_use_from_another_domain_is_a_hard_error(
    baseline_config: SimulationConfig,
) -> None:
    model, _ = _model(baseline_config, _scripted(NORM, _granting(None)))
    father = model.households[0].members[0]
    father.mind = ScriptedMind(lambda _situation: _demand(NORM))
    expected = rf"h0000 au pas 0 : {father.person_id} rend un plan du domaine demand"
    with pytest.raises(DecisionError, match=expected + " au lieu du domaine time_use"):
        model.step()


def test_a_closed_time_use_option_is_a_hard_error(baseline_config: SimulationConfig) -> None:
    """Le père, occupé, choisit d'étudier : option fermée à son statut, donc jamais présentée
    (J79, J88) ; son occupation ne change pas."""
    model, _ = _model(baseline_config, _scripted(NORM, _granting(None)))
    father = model.households[0].members[0]
    study = TimeUseAction(kind="time_use", option=TimeUseOption.STUDY)
    father.mind = ScriptedMind(lambda _situation: study)
    before = (father.econ.status, father.econ.sector, father.econ.hours)
    with pytest.raises(DecisionError, match="hors de la liste présentée .*study"):
        model.step()
    assert (father.econ.status, father.econ.sector, father.econ.hours) == before


def test_a_refused_allocation_is_a_hard_error(baseline_config: SimulationConfig) -> None:
    """Chacun demande « norm », le chef accorde « asp » : refus ``above_demand`` (SM6.2)."""
    model, _ = _model(baseline_config, _scripted(NORM, _granting(ASP)))
    with pytest.raises(AllocationError, match="refusée.*above_demand"):
        model.step()
    # rien n'est écrit au TEMPS 2 : ni F_house ni plan
    written = {e.category for e in model.ledger.entries(0)}
    assert not written & {FlowCategory.HOUSING_CHARGE, FlowCategory.ALLOCATION}
