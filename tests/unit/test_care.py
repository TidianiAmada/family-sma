"""Recours aux soins (ODD v1.0 SM3, SM6 ; v2 SM6.1, SM6.2, SM6.3, SM13, SM21 ; J80 ; T-107).

Critères d'acceptation :
- reporter réduit la demande SANTÉ du malade à sa routine aux prix du pas, celle d'un membre
  en bonne santé, et retire la santé de la part vitale ; se soigner laisse la demande telle
  quelle ; les niveaux ALIM et AUTRES ne changent pas ;
- la santé projetée est la mise à jour de SM3 sans guérison ni malnutrition : soigné
  ``h + γ_care·(h* − h)``, non soigné ``h − κ_U·gravité``, bornée à [0, 1] ;
- le menu chiffré donne, pour chaque option, la demande même de l'exécuteur et la santé
  projetée ;
- le malade décide de ses soins à partir de ``care_decision_age``, le chef avant ;
- l'exécuteur refuse un membre inconnu, un membre non malade, un émetteur qui n'est ni le
  malade majeur ni le chef d'un malade mineur, au premier motif qui s'applique, et rend sinon
  la demande du malade ;
- le témoin évalue C_santé puis C_retenue (si θ_ret est défini) ; « se soigner » est l'option la
  plus gratifiante ; son statu quo est tenu par malade, relu et évalué en premier à la décision
  suivante pour ce malade, et sa trace nomme le malade ;
- issue du satisficing (v1.0 SM6) : sous un plafond compris entre les deux demandes totales,
  « reporter » au seuil si la maladie est légère, « se soigner » au repli si seule cette option
  passe C_santé, « reporter » au repli si aucune ne le passe ; « se soigner » au repli sous un
  plafond nul (⚑ J80 (f)) ;
- le chef reçoit tels quels les déclencheurs du mineur dont il décide les soins.
"""

from decimal import Decimal

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.baseline.satisficing import EffectiveCognitiveProfile, satisfice
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.loader import load_config
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, Money, NeedKind, PersonId, Sector, Status, q
from family_abm.minds.mind import CareSituation
from family_abm.minds.traces import MindTrace
from family_abm.protocol.actions import (
    CareAction,
    CareOption,
    DemandAction,
    DemandLevel,
    Refusal,
    RefusalCode,
)
from family_abm.protocol.plans import Trigger, TriggerKind
from family_abm.world import executor, health, needs
from family_abm.world.allocation import DemandBasis, DemandRecord, member_demand, with_care
from family_abm.world.perception import Percept
from family_abm.world.triggers import delivered

CONFIG = load_config(CONFIG_DIR)
NEEDS = CONFIG.needs
HEALTH = CONFIG.economic_params.health
PRICE = 1.1
SEEK, POSTPONE = CareOption.SEEK, CareOption.POSTPONE
HEAD, MOTHER, CHILD, BABY = "h0000-p0", "h0000-p1", "h0000-p4", "h0000-p5"
LEVELS = st.sampled_from(DemandLevel)


def _record(
    person: PersonId,
    age: float,
    *,
    sick: bool = True,
    severity: float = 0.5,
    food: DemandLevel = DemandLevel.NORM,
    other: DemandLevel = DemandLevel.NORM,
) -> DemandRecord:
    """Demande du TEMPS 1.5, avant la décision de soins, traduite par l'exécuteur."""
    required = needs.requirements(
        age,
        enrolled=False,
        educ_years=6.0,
        sick=sick,
        severity=severity if sick else 0.0,
        care_cost=HEALTH.care_cost,
        needs=NEEDS,
        price_index=PRICE,
    )
    basis = DemandBasis(person, age, required, sick, PRICE)
    return executor.execute_demand(
        DemandAction(kind="demand", food=food, other=other), basis, NEEDS
    )


# --- la demande selon la décision (monde)


def test_postponing_reduces_health_to_routine_and_takes_it_out_of_the_vital_part() -> None:
    record = _record(MOTHER, 40.0)
    postponed = with_care(record, POSTPONE, NEEDS)
    routine = needs.routine_health(40.0, NEEDS, PRICE)
    assert postponed.basis.care_postponed and postponed.action == record.action
    assert postponed.demand.amounts[NeedKind.HEALTH] == routine
    assert routine < record.demand.amounts[NeedKind.HEALTH]
    healthy = _record(MOTHER, 40.0, sick=False)
    assert postponed.demand.amounts[NeedKind.HEALTH] == healthy.demand.amounts[NeedKind.HEALTH]
    for need in (NeedKind.FOOD, NeedKind.OTHER):
        assert postponed.demand.amounts[need] == record.demand.amounts[need]
    assert NeedKind.HEALTH in record.demand.vital
    assert dict(postponed.demand.vital) == {NeedKind.FOOD: record.demand.vital[NeedKind.FOOD]}


def test_seeking_care_leaves_the_demand_as_it_is() -> None:
    record = _record(MOTHER, 40.0)
    assert with_care(record, SEEK, NEEDS) is record
    assert with_care(with_care(record, POSTPONE, NEEDS), SEEK, NEEDS) == record


@given(
    food=LEVELS,
    other=LEVELS,
    granted=LEVELS,
    severity=st.floats(0.2, 0.8),
    age=st.floats(0.0, 90.0),
)
def test_postponing_saves_exactly_the_care_and_holds_for_any_granted_level(
    food: DemandLevel, other: DemandLevel, granted: DemandLevel, severity: float, age: float
) -> None:
    """La demande totale baisse de l'écart entre l'exigence SANTÉ et la routine ; la cible
    d'un niveau accordé, calculée sur la même base au TEMPS 2, garde SANTÉ à la routine."""
    record = _record(CHILD, age, severity=severity, food=food, other=other)
    postponed = with_care(record, POSTPONE, NEEDS)
    routine = needs.routine_health(age, NEEDS, PRICE)
    care = record.basis.requirements[NeedKind.HEALTH] - routine
    assert care > 0
    assert postponed.demand.total == record.demand.total - care
    target = member_demand(postponed.basis, granted, granted, NEEDS)
    assert target.amounts[NeedKind.HEALTH] == routine
    assert NeedKind.HEALTH not in target.vital


# --- santé projetée et menu chiffré (monde)


@given(
    level=st.floats(0.0, 1.0),
    severity=st.floats(0.2, 0.8),
    age=st.floats(0.0, 110.0),
    treated=st.booleans(),
)
def test_the_projection_is_the_sm3_update_without_recovery_nor_malnutrition(
    level: float, severity: float, age: float, treated: bool
) -> None:
    projected = health.projected_health(
        level, severity=severity, age_years=age, treated=treated, params=HEALTH
    )
    update = health.update_health(
        level,
        sick=True,
        severity=severity,
        new_episode=False,
        age_years=age,
        treated=treated,
        food_satisfaction=None,
        subsistence_share=NEEDS.subsistence_share,
        params=HEALTH,
        recovery=1.0,  # aucune guérison
    )
    assert projected == update.health
    assert 0.0 <= projected <= 1.0
    if not treated:
        assert projected <= level


def test_the_care_menu_holds_the_executor_s_demand_and_the_projected_health() -> None:
    record = _record(CHILD, 8.0, severity=0.4)
    menu = health.care_menu(record, health=0.6, severity=0.4, params=HEALTH, needs=NEEDS)
    assert (menu.patient, menu.health, menu.severity) == (CHILD, 0.6, 0.4)
    assert menu.reference_health == health.reference_health(8.0, HEALTH) == 1.0
    assert menu.options == (SEEK, POSTPONE)
    seek, postpone = menu.entries
    assert seek.demand == record.demand
    assert postpone.demand == with_care(record, POSTPONE, NEEDS).demand
    assert seek.health == pytest.approx(0.6 + HEALTH.care_gain * (1.0 - 0.6))
    assert postpone.health == pytest.approx(0.6 - HEALTH.untreated_loss * 0.4)


# --- exécution (contrôle et refus motivés)


@pytest.mark.parametrize(
    ("patient", "age", "decider"),
    [(MOTHER, 40.0, MOTHER), (BABY, 18.0, BABY), (BABY, 17.99, HEAD), (CHILD, 8.0, HEAD)],
)
def test_the_patient_decides_from_the_decision_age_and_the_head_before(
    patient: PersonId, age: float, decider: PersonId
) -> None:
    assert HEALTH.care_decision_age == 18.0
    found = executor.care_decider(patient, age, head_id=HEAD, decision_age=HEALTH.care_decision_age)
    assert found == decider


RECORDS = (
    _record(HEAD, 45.0, sick=False),
    _record(MOTHER, 40.0),
    _record(CHILD, 8.0),
    _record(BABY, 18.0),  # exactement l'âge de décision : il décide lui-même
)


def _care(member: PersonId, option: CareOption, emitter: PersonId) -> executor.CareExecution:
    return executor.execute_care(
        CareAction(kind="care", member=member, option=option),
        emitter=emitter,
        head_id=HEAD,
        records=RECORDS,
        decision_age=HEALTH.care_decision_age,
        needs=NEEDS,
    )


@pytest.mark.parametrize(
    ("member", "emitter"), [(MOTHER, MOTHER), (CHILD, HEAD), (BABY, BABY)], ids=str
)
@pytest.mark.parametrize("option", list(CareOption))
def test_the_authorized_decider_gets_the_patient_s_demand(
    member: PersonId, emitter: PersonId, option: CareOption
) -> None:
    execution = _care(member, option, emitter)
    (record,) = [r for r in RECORDS if r.person_id == member]
    assert execution.refusals == ()
    assert execution.record == with_care(record, option, NEEDS)


@pytest.mark.parametrize(
    ("member", "emitter", "code"),
    [
        ("h0000-p9", HEAD, RefusalCode.MEMBER_UNKNOWN),
        (HEAD, HEAD, RefusalCode.NOT_SICK),
        (CHILD, CHILD, RefusalCode.NOT_AUTHORIZED),  # un mineur ne décide pas de ses soins
        (CHILD, MOTHER, RefusalCode.NOT_AUTHORIZED),  # seul le chef décide pour un mineur
        (MOTHER, HEAD, RefusalCode.NOT_AUTHORIZED),  # le chef ne décide pas pour un majeur
        (BABY, HEAD, RefusalCode.NOT_AUTHORIZED),
        (HEAD, MOTHER, RefusalCode.NOT_SICK),  # deux motifs : le premier dans l'ordre l'emporte
    ],
)
def test_a_refused_care_names_its_patient_and_returns_no_demand(
    member: PersonId, emitter: PersonId, code: RefusalCode
) -> None:
    execution = _care(member, POSTPONE, emitter)
    assert execution.record is None
    assert execution.refusals == (
        Refusal(domain=DecisionDomain.CARE, code=code, members=(member,)),
    )


# --- le témoin

ASPIRATION = {k: 0.8 for k in NeedKind}
BUDGET = q(600000)  # part équitable : 100 000 FCFA pour 6 membres


def _percept(person: PersonId = HEAD, *, budget: Money | None = BUDGET) -> Percept:
    return Percept(
        step=7,
        person_id=person,
        age_years=45.0,
        is_head=person == HEAD,
        status=Status.EMPLOYED,
        sector=Sector.INFORMAL,
        educ_years=6.0,
        enrolled=False,
        health=0.9,
        sick=False,
        severity=0.0,
        work_capacity=0.9,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=1.0,
        requirements={NeedKind.FOOD: q(1)},
        price_index=PRICE,
        budget=budget,
        budget_tight=None,
        household_debt=q(0),
    )


def _menu(level: float, *, patient: PersonId = CHILD) -> health.CareMenu:
    record = _record(patient, 8.0, severity=0.5)
    return health.care_menu(record, health=level, severity=0.5, params=HEALTH, needs=NEEDS)


def _problem(
    menu: health.CareMenu,
    *,
    restraint: float | None = 1.5,
    status_quo: str | None = None,
    budget: Money = BUDGET,
) -> domains.DecisionProblem[CareOption]:
    return domains.care_problem(
        _percept(budget=budget),
        aspiration=ASPIRATION,
        restraint=restraint,
        n_members=6,
        menu=menu,
        status_quo=status_quo,
    )


def test_care_criteria_come_in_the_order_of_sm6() -> None:
    assert [c.name for c in _problem(_menu(0.6)).criteria] == ["health", "restraint"]
    assert [c.name for c in _problem(_menu(0.6), restraint=None).criteria] == ["health"]
    restraint = _problem(_menu(0.6)).criteria[1]
    assert (restraint.threshold, restraint.at_most) == (1.0, True)


def test_care_values_are_projected_relative_health_and_total_demand_over_the_cap() -> None:
    menu = _menu(0.6)
    problem = _problem(menu)
    cap = Decimal("1.5") * BUDGET / 6
    for entry in menu.entries:
        (values,) = problem.evaluate(entry.option, 1)
        assert values[0] == pytest.approx(entry.health / menu.reference_health)
        assert values[1] == pytest.approx(float(entry.demand.total / cap))
    assert problem.evaluate(SEEK, 3) == [problem.evaluate(SEEK, 1)[0]] * 3  # naïf, constant


def test_seeking_care_is_the_most_gratifying_and_the_status_quo_is_given() -> None:
    problem = _problem(_menu(0.6), status_quo=POSTPONE.value)
    assert problem.most_gratifying == (SEEK.value,)
    assert problem.status_quo == POSTPONE.value
    assert problem.options == (SEEK, POSTPONE)


# Seuil de santé 0,8 (ASPIRATION) ; avec γ_care = 0,3 et κ_U = 0,05, gravité 0,5, h* = 1 :
# légère, les deux options passent C_santé ; moyenne, « se soigner » seulement ; grave, aucune.
MILD, MEDIUM, GRAVE = 0.95, 0.81, 0.5
WHOLE_CATALOGUE = EffectiveCognitiveProfile(max_alternatives=2, planning_horizon=1, impulsivity=0)


def _between_the_totals(menu: health.CareMenu) -> Money:
    """Budget perçu dont le plafond ``θ_ret·B/n`` tombe entre les deux demandes totales."""
    seek, postpone = (entry.demand.total for entry in menu.entries)
    return q((seek + postpone) / 2 * 6 / Decimal("1.5"))


@pytest.mark.parametrize(
    ("level", "budget", "option", "reason"),
    [
        (MILD, "between", POSTPONE, "threshold"),
        (MEDIUM, "between", SEEK, "fallback"),
        (GRAVE, "between", POSTPONE, "fallback"),
        (MILD, "nought", SEEK, "fallback"),
        (MEDIUM, "nought", SEEK, "fallback"),
        (GRAVE, "nought", SEEK, "fallback"),
    ],
)
def test_the_witness_s_care_choice_follows_the_satisficing_of_sm6(
    level: float, budget: str, option: CareOption, reason: str
) -> None:
    """Fidèle à la v1.0 SM6 : le repli compte d'abord les critères passés, puis C_santé
    départage. Sous un plafond entre les deux totaux, le choix n'est donc pas monotone en
    gravité (⚑ J80 (f)). Tout le catalogue est évalué : l'ordre ne change pas l'issue."""
    menu = _menu(level)
    seek, postpone = (entry.health / menu.reference_health for entry in menu.entries)
    assert (postpone >= 0.8, seek >= 0.8) == {
        MILD: (True, True),
        MEDIUM: (False, True),
        GRAVE: (False, False),
    }[level]
    perceived = _between_the_totals(menu) if budget == "between" else q(0)
    problem = _problem(menu, budget=perceived)
    for seed in range(4):
        decision = satisfice(problem, WHOLE_CATALOGUE, np.random.default_rng(seed))
        assert (decision.choice, decision.reason) == (option, reason)


def test_a_null_reference_health_is_an_error() -> None:
    menu = _menu(0.6)
    nought = health.CareMenu(menu.patient, 0.6, 0.5, 0.0, menu.entries)
    with pytest.raises(DecisionError, match="santé de référence 0.0 de h0000-p4"):
        _problem(nought)


def test_the_head_s_witness_keeps_a_status_quo_per_patient_and_names_it_in_its_trace() -> None:
    traces: list[MindTrace] = []
    mind = RuleMind(
        rng=np.random.default_rng(0),
        aspiration=ASPIRATION,
        settings=RuleMindSettings.from_config(CONFIG),
        trace_sink=traces.append,
    )
    scaffold = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version).at(45.0)
    actions = []
    for patient in (CHILD, BABY):
        situation = CareSituation(_percept(), scaffold, 6, _menu(0.6, patient=patient), (), None)
        plan = mind.deliberate(situation)
        assert isinstance(plan.action, CareAction)
        actions.append(plan.action)
    assert [a.member for a in actions] == [CHILD, BABY]
    assert mind.care_status_quo == {CHILD: actions[0].option.value, BABY: actions[1].option.value}
    assert [(t.person_id, t.domain, t.member) for t in traces] == [
        (HEAD, DecisionDomain.CARE, CHILD),
        (HEAD, DecisionDomain.CARE, BABY),
    ]
    assert [t.detail["status_quo"] for t in traces] == [None, None]
    assert DecisionDomain.CARE not in mind.status_quo


def test_the_witness_rereads_the_patient_s_status_quo_and_evaluates_it_first() -> None:
    """Le statu quo d'un malade est l'option retenue à la décision précédente pour lui, dans
    l'épisode comme d'un épisode à l'autre (J80 (7)) ; celui d'un autre malade n'y est pas lu."""
    traces: list[MindTrace] = []
    mind = RuleMind(
        rng=np.random.default_rng(0),
        aspiration=ASPIRATION,
        settings=RuleMindSettings.from_config(CONFIG),
        trace_sink=traces.append,
    )
    scaffold = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version).at(45.0)
    mind.care_status_quo.update({CHILD: POSTPONE.value, BABY: SEEK.value})
    situation = CareSituation(_percept(), scaffold, 6, _menu(0.6), (), None)
    plan = mind.deliberate(situation)
    (trace,) = traces
    assert trace.detail["status_quo"] == POSTPONE.value
    evaluated = trace.detail["evaluated"]
    assert isinstance(evaluated, tuple) and isinstance(evaluated[0], dict)
    assert evaluated[0]["label"] == POSTPONE.value
    assert isinstance(plan.action, CareAction)
    assert mind.care_status_quo == {CHILD: plan.action.option.value, BABY: SEEK.value}


# --- déclencheurs remis au chef pour les soins d'un mineur


def test_the_head_receives_the_minor_s_triggers_as_they_are() -> None:
    found = (
        Trigger(kind=TriggerKind.HEALTH, member=CHILD),
        Trigger(kind=TriggerKind.STATUS, member=CHILD),
        Trigger(kind=TriggerKind.HEALTH, member=MOTHER),
    )
    assert delivered(found, CHILD) == (
        Trigger(kind=TriggerKind.HEALTH, member=CHILD),
        Trigger(kind=TriggerKind.STATUS, member=CHILD),
        Trigger(kind=TriggerKind.MEMBER, member=MOTHER),
    )
