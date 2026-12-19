"""Esprit témoin ``RuleMind`` (ODD v2 SM21, SM13 ; J70 ; T-113).

Le témoin reprend le satisficing de l'ODD v1.0 (SM6) et le choix du gabarit par le chef (SM10)
derrière l'interface ``Mind.deliberate()`` : il reçoit une situation et rend une action typée.
Sa fidélité au moteur d'avant T-113 est prouvée par l'empreinte figée du run de référence
(``tests/regression/test_reference_run.py``) ; ces tests fixent l'interface et l'état propre
au témoin.
"""

from dataclasses import replace
from decimal import Decimal

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.baseline.satisficing import EffectiveCognitiveProfile, satisfice
from family_abm.baseline.templates import catalogue
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, NeedKind, Sector, Status, q
from family_abm.minds.mind import AllocationSituation, DemandSituation, Mind
from family_abm.protocol.actions import AllocationAction, DemandAction, DemandLevel
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world import executor
from family_abm.world.allocation import (
    AllocationParams,
    DemandBasis,
    DemandRecord,
    HouseholdFinances,
)
from family_abm.world.ledger import Ledger
from family_abm.world.perception import AllocationView, Percept, RequestView

F, OTHER, HEALTH, EDUC = NeedKind.FOOD, NeedKind.OTHER, NeedKind.HEALTH, NeedKind.EDUCATION
REQUIRED = {F: q(30000), OTHER: q(10000), HEALTH: q(1000), EDUC: q(0)}
H, HEAD, MOTHER, CHILD = "h0000", "h0000-p0", "h0000-p1", "h0000-p4"
MEMBERS = (HEAD, MOTHER, CHILD)
ASPIRATION = dict.fromkeys(NeedKind, 0.8)
FIRST = (Trigger(kind=TriggerKind.NO_PLAN),)  # déclencheurs de la première délibération


@pytest.fixture(scope="module")
def mind_settings(baseline_config: SimulationConfig) -> RuleMindSettings:
    return RuleMindSettings.from_config(baseline_config)


@pytest.fixture(scope="module")
def schedule(baseline_config: SimulationConfig) -> ProfileSchedule:
    return ProfileSchedule(baseline_config.profile_schedule, baseline_config.model.version)


def _mind(mind_settings: RuleMindSettings, seed: int = 0) -> RuleMind:
    return RuleMind(rng=np.random.default_rng(seed), aspiration=ASPIRATION, settings=mind_settings)


def _percept(
    person_id: str = HEAD, *, age: float = 48.0, ratio: float = 1.0, step: int = 0
) -> Percept:
    return Percept(
        step=step,
        person_id=person_id,
        age_years=age,
        is_head=person_id == HEAD,
        status=Status.EMPLOYED,
        sector=Sector.INFORMAL,
        educ_years=6.0,
        enrolled=False,
        health=1.0,
        sick=False,
        severity=0.0,
        work_capacity=1.0,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=ratio,
        requirements=REQUIRED,
        price_index=1.0,
        budget=q(200000),
        budget_tight=None,
        household_debt=q(0),
    )


def _demand(
    schedule: ProfileSchedule, *, ratio: float = 1.0, step: int = 0, age: float = 48.0
) -> DemandSituation:
    return DemandSituation(
        percept=_percept(age=age, ratio=ratio, step=step),
        scaffold=schedule.at(age),
        household_size=6,
        triggers=FIRST,
        plan=None,
    )


def _records(
    mind_settings: RuleMindSettings, levels: dict[str, tuple[DemandLevel, DemandLevel]]
) -> tuple[DemandRecord, ...]:
    ages = {HEAD: 48.0, MOTHER: 42.0, CHILD: 8.0}
    return tuple(
        executor.execute_demand(
            DemandAction(kind="demand", food=food, other=other),
            DemandBasis(pid, ages[pid], REQUIRED, False),
            mind_settings.needs,
        )
        for pid, (food, other) in levels.items()
    )


CASH = q(60000)  # trésorerie du foyer dans la situation d'allocation par défaut
HOUSING = q(20000)


def _finances(cash: Decimal = CASH) -> HouseholdFinances:
    return HouseholdFinances(
        cash=cash, assets=q(0), debt=q(0), arrears=q(0), interest_due=q(0), credit_limit=q(100000)
    )


def _allocation(
    schedule: ProfileSchedule,
    records: tuple[DemandRecord, ...],
    *,
    finances: HouseholdFinances | None = None,
    step: int = 0,
) -> AllocationSituation:
    view = AllocationView(
        finances=_finances() if finances is None else finances,
        income=q(80000),
        housing=HOUSING,
        reference_spending=q(70000),
        requests=tuple(RequestView.of(record) for record in records),
    )
    return AllocationSituation(
        percept=_percept(step=step),
        scaffold=schedule.at(48.0),
        view=view,
        triggers=FIRST,
        plan=None,
    )


# --- l'interface


def test_rule_mind_implements_the_single_polymorphic_point(
    mind_settings: RuleMindSettings,
) -> None:
    assert isinstance(_mind(mind_settings), Mind)


def test_situations_name_their_decision_domain() -> None:
    assert DemandSituation.domain is DecisionDomain.DEMAND
    assert AllocationSituation.domain is DecisionDomain.ALLOCATION


def test_the_witness_reads_neither_triggers_nor_the_plan_in_force(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM21, J71 : le témoin délibère quand le monde le lui demande, sans lire les déclencheurs
    ni le plan en vigueur ; même graine, même décision, quels qu'ils soient."""
    situation = _demand(schedule, ratio=0.7)
    first = _mind(mind_settings, seed=5).deliberate(situation)
    other = replace(
        situation,
        triggers=(
            Trigger(kind=TriggerKind.EXPIRED),
            Trigger(kind=TriggerKind.HEALTH, member=HEAD),
        ),
        plan=Plan(action=DemandAction(kind="demand", food=DemandLevel.ASP, other=DemandLevel.SUB)),
    )
    assert _mind(mind_settings, seed=5).deliberate(other) == first


# --- domaine « demande »


def test_demand_emits_the_chosen_level_for_food_and_other(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """J67 (2) : le témoin choisit un seul ℓ et l'émet pour ALIM et AUTRES."""
    plan = _mind(mind_settings).deliberate(_demand(schedule, ratio=0.7))
    assert plan.domain is DecisionDomain.DEMAND
    action = plan.action
    assert isinstance(action, DemandAction)
    assert action.food is action.other


def test_demand_is_the_satisficing_choice_of_odd_v1(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le témoin pose le problème de SM6 v1.0 et le résout par le satisficing, avec ses propres
    tirages : même graine, même choix que le moteur appelé directement."""
    situation = _demand(schedule, ratio=0.7)
    problem = domains.demand_problem(
        situation.percept,
        aspiration=ASPIRATION,
        restraint=situation.scaffold["restraint"],
        n_members=situation.household_size,
        config=mind_settings.needs,
        status_quo="norm",
    )
    expected = satisfice(
        problem,
        EffectiveCognitiveProfile.from_profile(situation.scaffold),
        np.random.default_rng(3),
    )
    mind = _mind(mind_settings, seed=3)
    action = mind.deliberate(situation).action
    assert isinstance(action, DemandAction)
    assert action.food.value == expected.label
    # le journal garde de quoi expliquer la décision (SM6 v1.0, 6.)
    recorded = mind.journal[-1]
    assert (recorded.reason, recorded.evaluated, recorded.k) == (
        expected.reason,
        expected.evaluated,
        expected.k,
    )
    assert recorded.criteria == tuple(problem.criteria) and recorded.status_quo == "norm"
    assert recorded.profile == EffectiveCognitiveProfile.from_profile(situation.scaffold)


def test_the_last_choice_is_the_next_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM6 v1.0, 1. : le statu quo, évalué en premier, est l'option retenue au pas précédent."""
    mind = _mind(mind_settings)
    assert mind.status_quo[DecisionDomain.DEMAND] == "norm"
    first = mind.deliberate(_demand(schedule, ratio=0.7, step=0)).action
    assert isinstance(first, DemandAction)
    assert mind.status_quo[DecisionDomain.DEMAND] == first.food.value
    mind.deliberate(_demand(schedule, ratio=1.0, step=1))
    second = mind.journal[-1]
    assert second.step == 1 and second.domain is DecisionDomain.DEMAND
    assert second.status_quo == second.evaluated[0].label == first.food.value


@given(ratios=st.lists(st.floats(0.0, 1.0), min_size=1, max_size=12), seed=st.integers(0, 2**16))
@settings(max_examples=40, deadline=None)
def test_the_journal_follows_every_decision(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule, ratios: list[float], seed: int
) -> None:
    """Une entrée par décision ; le statu quo de chaque décision est le choix précédent, évalué
    en premier ; le statu quo final est le dernier choix."""
    mind = _mind(mind_settings, seed=seed)
    for step, ratio in enumerate(ratios):
        mind.deliberate(_demand(schedule, ratio=ratio, step=step))
    journal = mind.journal
    assert [d.step for d in journal] == list(range(len(ratios)))
    previous = ["norm", *(d.label for d in journal[:-1])]
    assert [d.status_quo for d in journal] == previous
    assert [d.evaluated[0].label for d in journal] == previous
    assert mind.status_quo[DecisionDomain.DEMAND] == journal[-1].label


def test_the_aspiration_stays_fixed(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """J41 : en V1, les aspirations du témoin restent A₀(âge initial)."""
    mind = _mind(mind_settings)
    for step in range(5):
        mind.deliberate(_demand(schedule, ratio=0.5 + 0.1 * step, step=step))
    assert mind.aspiration == ASPIRATION


def test_same_seed_same_decisions(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Règle dure 8 : les tirages du témoin ne viennent que de son générateur."""
    situations = [_demand(schedule, ratio=r, step=s) for s, r in enumerate((0.6, 0.9, 0.7, 1.0))]
    first, second = _mind(mind_settings, seed=11), _mind(mind_settings, seed=11)
    assert [first.deliberate(s) for s in situations] == [second.deliberate(s) for s in situations]


def test_the_baby_keeps_its_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM6 v1.0 : à K = 1, le bébé n'examine que son statu quo (« norm »)."""
    plan = _mind(mind_settings).deliberate(_demand(schedule, ratio=0.5, age=1.0))
    norm = DemandLevel.NORM
    assert plan == Plan(action=DemandAction(kind="demand", food=norm, other=norm))


# --- domaine « allocation »


def test_allocation_grants_each_member_the_level_it_demanded(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM21, J67 : le gabarit retenu est compilé dans l'action, avec pour chaque membre, dans
    l'ordre du foyer, le niveau qu'il a demandé."""
    sub, norm, asp = DemandLevel
    records = _records(mind_settings, {HEAD: (sub, sub), MOTHER: (norm, norm), CHILD: (asp, asp)})
    mind = _mind(mind_settings)
    plan = mind.deliberate(_allocation(schedule, records))
    assert plan.domain is DecisionDomain.ALLOCATION
    action = plan.action
    assert isinstance(action, AllocationAction)
    assert [(g.member, g.food, g.other) for g in action.granted] == [
        (HEAD, sub, sub),
        (MOTHER, norm, norm),
        (CHILD, asp, asp),
    ]
    decision = mind.journal[-1]
    assert decision.domain is DecisionDomain.ALLOCATION
    templates = {t.label: t for t in catalogue(mind_settings.allocation.education_priorities)}
    assert action.structure == templates[decision.label].structure()
    assert mind.status_quo[DecisionDomain.ALLOCATION] == decision.label


def test_the_chosen_template_is_the_next_allocation_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le chef part sans statu quo ; ensuite, le gabarit retenu est évalué en premier."""
    norm = DemandLevel.NORM
    records = _records(mind_settings, dict.fromkeys(MEMBERS, (norm, norm)))
    mind = _mind(mind_settings)
    assert mind.status_quo[DecisionDomain.ALLOCATION] is None
    for step in range(2):
        mind.deliberate(_allocation(schedule, records, step=step))
    first, second = mind.journal
    assert first.status_quo is None
    assert second.status_quo == second.evaluated[0].label == first.label


def test_the_head_sees_demands_without_their_basis(mind_settings: RuleMindSettings) -> None:
    """J70 : le chef voit les niveaux et les montants demandés, figés, pas la base (exigences,
    maladie) qui les a traduits."""
    norm = DemandLevel.NORM
    (record,) = _records(mind_settings, {MOTHER: (norm, norm)})
    seen = RequestView.of(record)
    assert (seen.person_id, seen.action, seen.demand) == (MOTHER, record.action, record.demand)
    assert not hasattr(seen, "basis")
    with pytest.raises(TypeError):
        seen.demand.amounts[F] = q(1)  # type: ignore[index]


LEVELS = st.sampled_from(list(DemandLevel))


@given(
    levels=st.lists(st.tuples(LEVELS, LEVELS), min_size=3, max_size=3), cash=st.integers(0, 10**6)
)
@settings(max_examples=40, deadline=None)
def test_the_witness_action_is_always_executed(
    mind_settings: RuleMindSettings,
    schedule: ProfileSchedule,
    levels: list[tuple[DemandLevel, DemandLevel]],
    cash: int,
) -> None:
    """J69 (3) : le témoin émet toujours une action recevable ; l'exécuteur l'exécute et écrit
    le mois, sans refus."""
    records = _records(mind_settings, dict(zip(MEMBERS, levels, strict=True)))
    ledger = Ledger()
    ledger.register_members(H, list(MEMBERS))
    executor.post_opening_household(ledger, H, cash=q(cash), assets=q(0), debt=q(0))
    finances = executor.household_finances(ledger, 0, H, arrears=q(0), credit_limit=q(100000))
    situation = _allocation(schedule, records, finances=finances)
    action = _mind(mind_settings).deliberate(situation).action
    assert isinstance(action, AllocationAction)
    outcome = executor.execute_allocate(
        ledger,
        0,
        H,
        action,
        emitter=HEAD,
        head_id=HEAD,
        members=MEMBERS,
        requests=records,
        finances=finances,
        housing=HOUSING,
        needs=mind_settings.needs,
        params=AllocationParams.from_finance(mind_settings.finance),
    )
    assert outcome.refusals == () and outcome.month is not None
