"""Scolarité dans le foyer stylisé (ODD v2 §3.1, SM6.1, SM6.2, SM6.3, SM13 ; v1.0 SM1, SM10,
SM11 ; J87 ; T-108).

Critères d'acceptation :
- le mois qui précède la rentrée, et seulement ce mois-là, le chef prend une décision par membre
  concerné, dans l'ordre du foyer, après l'allocation du pas ;
- la situation porte la perception du chef et le menu chiffré : âge et années validées à la
  rentrée, frais de ce niveau, part couverte par l'allocation exécutée au pas ;
- la décision ne change rien le mois même ; elle prend effet à la rentrée, avant la perception :
  statut, inscription, exigence d'éducation, demande, usage du temps et ``Cg`` suivent ;
- l'année est validée à la rentrée pour qui a été inscrit au moins dix mois, abandon compris ;
- un membre qui a quitté l'école peut y revenir à la rentrée suivante, sauf s'il a un emploi ;
- un enfant hors de l'école qui atteint l'âge de travailler devient chômeur ;
- un plan d'inscription ne vaut que pour une rentrée, dans les deux régimes ;
- un membre est inscrit si et seulement s'il est élève, étudiant ou étudiant-travailleur ;
- un plan pour un autre membre, une décision refusée et une inscription sans allocation sont des
  erreurs dures.
"""

from collections.abc import Callable
from typing import Any

import pytest
from tests.conftest import Enrolling, keep_enrollment, keep_time_use, observed_model

from family_abm.agents import schooling as agents_schooling
from family_abm.agents.household import HouseholdAgent, MemberEvent
from family_abm.config.schemas import DeliberationSettings, EconomicParams, SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import (
    DecisionDomain,
    DeliberationRegime,
    MemberEventType,
    NeedKind,
    Sector,
    Status,
    make_person_id,
)
from family_abm.minds.mind import EnrollmentSituation, Mind, Situation, TimeUseSituation
from family_abm.model.family_model import STUDYING, FamilyModel
from family_abm.protocol.actions import (
    EnrollmentAction,
    EnrollmentOption,
    Refusal,
    RefusalCode,
    TimeUseAction,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world import environment, executor, needs, projection
from family_abm.world.accounts import FlowCategory

FATHER, MOTHER, ELDEST, ADOLESCENT, CHILD, BABY = range(6)  # positions dans le foyer stylisé
DECISION, OPENING = 8, 9  # septembre et octobre de la première année (pas 0 : janvier)
YEAR = 12
ENROLL, NOT_ENROLL = EnrollmentOption.ENROLL, EnrollmentOption.NOT_ENROLL
SCHOOL_EVENTS = frozenset(
    {MemberEventType.SCHOOL_YEAR, MemberEventType.ENROLLED, MemberEventType.LEFT_SCHOOL}
)


def _choosing(option: EnrollmentOption) -> Callable[[EnrollmentSituation], EnrollmentAction]:
    return lambda s: EnrollmentAction(kind="enrollment", member=s.member, option=option)


def _only(*positions: int) -> Callable[[EnrollmentSituation], EnrollmentAction]:
    """Inscrit les membres de ces positions, et eux seuls."""
    enrolled = {make_person_id("h0000", position) for position in positions}

    def choose(situation: EnrollmentSituation) -> EnrollmentAction:
        option = ENROLL if situation.member in enrolled else NOT_ENROLL
        return EnrollmentAction(kind="enrollment", member=situation.member, option=option)

    return choose


def _model(
    config: SimulationConfig,
    choose: Callable[[EnrollmentSituation], EnrollmentAction] = keep_enrollment,
) -> tuple[FamilyModel, HouseholdAgent, Enrolling]:
    model = FamilyModel(config)
    household = model.households[0]
    mind = Enrolling(household.head.mind, choose)
    household.head.mind = mind
    return model, household, mind


def _able_to_pay(config: SimulationConfig) -> SimulationConfig:
    """Un foyer dont les actifs couvrent les frais de tous, et des frais qui changent à trois
    années validées. Valeurs de test, sans portée empirique : dans le run de référence, la
    couverture est nulle au pas de la décision, et un menu faux y passerait inaperçu."""
    stylized = config.household.stylized
    stocks = stylized.initial_stocks.model_copy(update={"assets": 5_000_000.0})
    household = config.household.model_copy(
        update={"stylized": stylized.model_copy(update={"initial_stocks": stocks})}
    )
    costs = config.needs.model_copy(
        update={"education_cost_by_years": ((0.0, 5045.0), (3.0, 9000.0))}
    )
    return config.model_copy(update={"household": household, "needs": costs})


def _advance(model: FamilyModel, until: int) -> None:
    """Avance jusqu'au pas ``until`` exclu."""
    while model.step_index < until:
        model.step()


def _no_job_shock(config: SimulationConfig) -> SimulationConfig:
    """Ni perte ni reprise d'emploi : la probabilité de retrouver un emploi (SM2) est
    proportionnelle à celle de le perdre."""
    params = config.economic_params
    still = params.labour.p_loss.model_copy(update={"formal": 0.0, "informal": 0.0})
    labour = params.labour.model_copy(update={"p_loss": still})
    return config.model_copy(
        update={"economic_params": params.model_copy(update={"labour": labour})}
    )


class _TimeUse(Mind):
    """Décide l'usage du temps par ``choose`` et délègue le reste à l'esprit d'origine."""

    def __init__(self, inner: Mind, choose: Callable[[TimeUseSituation], TimeUseAction]) -> None:
        self._inner = inner
        self._choose = choose

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, TimeUseSituation):
            return Plan(action=self._choose(situation))
        return await self._inner.deliberate(situation)


def _school_events(model: FamilyModel, step: int) -> list[tuple[str | None, MemberEventType]]:
    return [
        (event.person_id, event.type)
        for event in model.events
        if event.step == step and event.type in SCHOOL_EVENTS
    ]


# --- quand, qui, sur quoi


def test_the_head_decides_once_per_concerned_member_the_month_before_the_opening(
    baseline_config: SimulationConfig,
) -> None:
    model, traces = observed_model(baseline_config)
    household = model.households[0]
    params = baseline_config.economic_params.schooling
    decided = 0
    for step in range(36):
        traces.clear()
        model.step()
        enrollments = [t for t in traces if t.domain is DecisionDomain.ENROLLMENT]
        if step % YEAR != DECISION:
            assert not enrollments
            continue
        concerned = [
            person.person_id
            for person in household.members
            if params.first_age <= (person.age_months + 1) // YEAR <= params.last_age
            and person.econ.status is not Status.EMPLOYED
        ]
        assert [t.member for t in enrollments] == concerned
        assert {t.person_id for t in enrollments} == {household.state.head_id}
        assert traces[-len(enrollments) :] == enrollments  # après l'allocation du pas
        decided += len(enrollments)
    assert decided


def test_the_menu_gives_the_facts_of_the_opening(baseline_config: SimulationConfig) -> None:
    model, household, mind = _model(baseline_config)
    _advance(model, DECISION)
    assert not mind.enrollments
    model.step()
    situations = mind.enrollments
    concerned = [household.members[i] for i in (ELDEST, ADOLESCENT, CHILD)]
    assert [s.member for s in situations] == [p.person_id for p in concerned]
    price = environment.price_index(baseline_config.economic_params)
    month = household.allocated
    assert month is not None
    for situation in situations:
        assert situation.percept is household.head.percept
        assert situation.triggers == (Trigger(kind=TriggerKind.NO_PLAN),)
        assert situation.plan is None
        assert situation.menu.entries == situations[0].menu.entries  # la fratrie concernée
    entries = situations[0].menu.entries
    costs = {}
    for entry, person in zip(entries, concerned, strict=True):
        assert entry.person_id == person.person_id and entry.enrolled
        assert entry.age_years == (person.age_months + 1) / YEAR
        # inscrit d'octobre à septembre : l'année sera validée à la rentrée
        assert entry.educ_years == person.econ.educ_years + 1
        cost = needs.education_cost(entry.educ_years, baseline_config.needs, price)
        assert entry.cost == cost > 0
        costs[person.person_id] = cost
    coverage = projection.education_coverage(month, costs)
    assert [e.coverage for e in entries] == list(coverage.values())


def test_the_menu_follows_the_level_and_the_means_of_the_household(
    baseline_config: SimulationConfig,
) -> None:
    """L'enfant aura trois années validées à la rentrée : ses frais sont ceux de ce niveau, et
    non de celui du mois. Les frais de tous sont couverts, et l'horizon remis est celui du chef."""
    model, household, mind = _model(_able_to_pay(baseline_config))
    _advance(model, DECISION + 1)
    child = next(s for s in mind.enrollments if s.member == household.members[CHILD].person_id)
    assert child.menu.entry.educ_years == 3.0
    assert (child.menu.entry.cost, child.menu.entry.coverage) == (9000, 1.0)
    assert all(entry.coverage == 1.0 for entry in child.menu.entries)
    assert child.horizon == household.head.horizon != household.members[CHILD].horizon


def test_the_witness_enrols_the_members_whose_costs_are_covered(
    baseline_config: SimulationConfig,
) -> None:
    model, traces = observed_model(_able_to_pay(baseline_config))
    _advance(model, OPENING + 1)
    labels = [t.label for t in traces if t.domain is DecisionDomain.ENROLLMENT]
    assert labels == [ENROLL.value] * 3
    members = model.households[0].members
    assert all(members[i].econ.enrolled for i in (ELDEST, ADOLESCENT, CHILD))


@pytest.mark.parametrize("months", [10, 12])
def test_the_menu_gives_the_years_that_the_opening_validates(
    baseline_config: SimulationConfig, months: int
) -> None:
    """Le mois de la décision compte dans l'année scolaire, même si douze mois l'exigent."""
    params = baseline_config.economic_params
    school = params.schooling.model_copy(update={"validation_months": months})
    config = baseline_config.model_copy(
        update={"economic_params": params.model_copy(update={"schooling": school})}
    )
    model, household, mind = _model(config)
    _advance(model, OPENING + 1)
    entries = mind.enrollments[0].menu.entries
    assert [e.educ_years for e in entries] == [
        household.member(e.person_id).econ.educ_years for e in entries
    ]
    assert household.members[CHILD].econ.educ_years == 3.0


def test_the_month_replayed_is_the_executed_month(baseline_config: SimulationConfig) -> None:
    """L'allocation gardée pour le menu redonne, avec les frais demandés au pas, ce que
    l'exécuteur a accordé, à chaque pas."""
    model, household, _ = _model(baseline_config)
    compared = 0
    for _ in range(OPENING):
        model.step()
        month, plan = household.allocated, household.allocation
        assert month is not None and plan is not None
        asked = {
            t.person_id: t.amounts[NeedKind.EDUCATION]
            for t in month.targets
            if t.amounts.get(NeedKind.EDUCATION)
        }
        coverage = projection.education_coverage(month, asked)
        for person, cost in asked.items():
            granted = plan.grants.get(person, {}).get(NeedKind.EDUCATION, 0)
            assert coverage[person] == float(granted / cost)
            compared += granted > 0
    assert compared  # des frais ont été accordés au moins une fois


# --- effet à la rentrée


def test_the_decision_takes_effect_at_the_opening_before_the_perception(
    baseline_config: SimulationConfig,
) -> None:
    model, household, _ = _model(baseline_config, _only(CHILD))
    _advance(model, DECISION + 1)
    eldest, adolescent, child = (household.members[i] for i in (ELDEST, ADOLESCENT, CHILD))
    before = {p.person_id: p.econ.educ_years for p in household.members}
    # le mois de la décision, rien ne change encore
    assert [p.econ.enrolled for p in (eldest, adolescent, child)] == [True, True, True]
    assert [p.econ.next_enrollment for p in (eldest, adolescent, child)] == [False, False, True]
    model.step()
    assert child.econ.status is Status.PUPIL and child.econ.enrolled
    assert adolescent.econ.status is Status.UNEMPLOYED and not adolescent.econ.enrolled
    assert not eldest.econ.enrolled and eldest.econ.status not in STUDYING
    for person in (eldest, adolescent, child):
        assert person.econ.educ_years == before[person.person_id] + 1
        assert person.econ.next_enrollment is None
        percept = person.percept
        assert percept is not None and percept.enrolled is person.econ.enrolled
    assert child.econ.attended_months == 1 and adolescent.econ.attended_months == 0
    # demande et Cg d'éducation : l'enfant seulement
    asking = [r.person_id for r in household.requests if r.demand.education > 0]
    assert asking == [child.person_id]
    public = [
        e.beneficiary
        for e in model.ledger.entries(OPENING)
        if e.category is FlowCategory.PUBLIC_INKIND and e.need is NeedKind.EDUCATION
    ]
    assert public == [child.person_id]
    assert _school_events(model, OPENING) == [
        (eldest.person_id, MemberEventType.SCHOOL_YEAR),
        (eldest.person_id, MemberEventType.LEFT_SCHOOL),
        (adolescent.person_id, MemberEventType.SCHOOL_YEAR),
        (adolescent.person_id, MemberEventType.LEFT_SCHOOL),
        (child.person_id, MemberEventType.SCHOOL_YEAR),
    ]


def test_the_opening_comes_before_the_shocks(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Qui vient de quitter l'école cherche un emploi dès le mois de la rentrée (étape 0.2)."""
    seen: list[Status] = []
    draw_shocks = HouseholdAgent.draw_shocks

    def observed(household: HouseholdAgent, params: EconomicParams) -> list[MemberEvent]:
        seen.append(household.members[ADOLESCENT].econ.status)
        return draw_shocks(household, params)

    monkeypatch.setattr(HouseholdAgent, "draw_shocks", observed)
    model, _, _ = _model(baseline_config, _choosing(NOT_ENROLL))
    _advance(model, OPENING + 1)
    assert seen[DECISION:] == [Status.PUPIL, Status.UNEMPLOYED]


def test_a_member_can_return_to_school_after_an_interruption(
    baseline_config: SimulationConfig,
) -> None:
    """L'enfant quitte l'école à la première rentrée et y revient à la deuxième : aucune année
    n'est validée hors de l'école."""
    model, household, mind = _model(baseline_config, _only())
    child = household.members[CHILD]
    _advance(model, OPENING + 1)
    assert child.econ.status is Status.TOO_YOUNG and child.econ.educ_years == 3.0
    mind.choose = _only(CHILD)
    _advance(model, OPENING + YEAR)
    entry = next(s for s in mind.enrollments[-3:] if s.member == child.person_id).menu.entry
    assert (entry.enrolled, entry.educ_years) == (False, 3.0)
    model.step()
    assert child.econ.status is Status.PUPIL and child.econ.enrolled
    assert child.econ.educ_years == 3.0
    assert _school_events(model, OPENING + YEAR) == [(child.person_id, MemberEventType.ENROLLED)]


def test_a_member_in_a_job_is_not_concerned(baseline_config: SimulationConfig) -> None:
    """Un membre en emploi ordinaire le mois de la décision n'est pas présenté au chef ; l'année
    qu'il a validée avant de quitter l'école l'est quand même à la rentrée."""
    model, household, mind = _model(_no_job_shock(baseline_config))
    adolescent = household.members[ADOLESCENT]
    adolescent.mind = _TimeUse(adolescent.mind, keep_time_use)
    _advance(model, DECISION)
    econ = adolescent.econ
    assert econ.attended_months == 11 and econ.educ_years == 8.0
    # embauché juste avant le mois de la décision
    econ.enrolled, econ.status, econ.sector = False, Status.EMPLOYED, Sector.FORMAL
    econ.hours, econ.last_wage = 1.0, household.head.econ.last_wage
    model.step()
    assert econ.status is Status.EMPLOYED
    assert adolescent.person_id not in [s.member for s in mind.enrollments]
    model.step()
    assert (econ.status, econ.enrolled, econ.educ_years) == (Status.EMPLOYED, False, 9.0)
    assert [
        kind for person, kind in _school_events(model, OPENING) if person == adolescent.person_id
    ] == [MemberEventType.SCHOOL_YEAR]


def _drop_out_at(at: int) -> Callable[[TimeUseSituation], TimeUseAction]:
    """Continue d'étudier, abandonne au pas ``at``, puis garde l'option courante."""

    def choose(situation: TimeUseSituation) -> TimeUseAction:
        options = situation.presented.options
        if TimeUseOption.STUDY not in options:
            return keep_time_use(situation)
        dropping = situation.percept.step >= at
        option = TimeUseOption.DROP_OUT if dropping else TimeUseOption.STUDY
        return TimeUseAction(kind="time_use", option=option)

    return choose


@pytest.mark.parametrize(("at", "gained"), [(6, 0.0), (7, 1.0)])
def test_dropping_out_before_ten_months_loses_the_year(
    baseline_config: SimulationConfig, at: int, gained: float
) -> None:
    """Inscrit depuis octobre (trois mois au pas 0), l'aîné compte 3 + ``at`` mois s'il abandonne
    au TEMPS 1.5 du pas ``at`` : le mois de l'abandon ne compte pas."""
    model, household, _ = _model(baseline_config, _choosing(NOT_ENROLL))
    eldest = household.members[ELDEST]
    before = eldest.econ.educ_years
    eldest.mind = _TimeUse(eldest.mind, _drop_out_at(at))
    _advance(model, at + 1)
    assert not eldest.econ.enrolled and eldest.econ.attended_months == 3 + at
    _advance(model, OPENING + 1)
    assert eldest.econ.educ_years == before + gained


def test_a_child_out_of_school_enters_the_labour_market_at_the_working_age(
    baseline_config: SimulationConfig,
) -> None:
    model, household, _ = _model(baseline_config, _choosing(NOT_ENROLL))
    adolescent = household.members[ADOLESCENT]
    minimum = baseline_config.economic_params.labour.min_work_age
    adolescent.age_months = minimum * YEAR - 12  # 14 ans révolus à la rentrée
    _advance(model, OPENING + 1)
    assert adolescent.econ.status is Status.TOO_YOUNG
    while adolescent.age_months < minimum * YEAR - 1:
        model.step()
        assert adolescent.econ.status is Status.TOO_YOUNG
    model.step()
    assert adolescent.age_years == minimum
    assert adolescent.econ.status in {Status.UNEMPLOYED, Status.INACTIVE, Status.EMPLOYED}
    percept = adolescent.percept
    assert percept is not None and percept.status is not Status.TOO_YOUNG


# --- plans


def _enrollment_plans(household: HouseholdAgent) -> list[str]:
    return [
        key.member for key in household.standing_plans if key.domain is DecisionDomain.ENROLLMENT
    ]


@pytest.mark.parametrize("regime", list(DeliberationRegime))
def test_an_enrolment_plan_is_worth_one_opening(
    baseline_config: SimulationConfig, regime: DeliberationRegime
) -> None:
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=regime)}
    )
    model, household, mind = _model(config)
    for year in range(3):
        _advance(model, DECISION + 1 + year * YEAR)
        concerned = _enrollment_plans(household)
        assert concerned and len(mind.enrollments) == len(concerned)
        assert all(s.triggers == (Trigger(kind=TriggerKind.NO_PLAN),) for s in mind.enrollments)
        mind.enrollments.clear()
        model.step()
        assert _enrollment_plans(household) == []


def test_a_member_back_at_school_keeps_no_time_use_plan(baseline_config: SimulationConfig) -> None:
    """L'adolescent, hors de l'école, décide de son usage du temps à partir de l'âge de
    travailler ; réinscrit comme élève, il n'a plus d'option ouverte ni de plan."""
    model, household, mind = _model(_no_job_shock(baseline_config), _only())
    adolescent = household.members[ADOLESCENT]
    _advance(model, OPENING + 1)

    def has_plan() -> bool:
        return any(
            key.decider == adolescent.person_id and key.domain is DecisionDomain.TIME_USE
            for key in household.standing_plans
        )

    assert has_plan()
    mind.choose = _only(ADOLESCENT)
    _advance(model, OPENING + YEAR)
    assert has_plan()
    model.step()
    assert adolescent.econ.status is Status.PUPIL
    assert not has_plan()


@pytest.mark.parametrize("regime", list(DeliberationRegime))
def test_an_earlier_drop_out_plan_does_not_undo_a_new_enrolment(
    baseline_config: SimulationConfig, regime: DeliberationRegime
) -> None:
    """L'aîné abandonne le mois de la décision et le chef le réinscrit : à la rentrée, son statut
    et ses options sont ceux de l'adoption de son plan d'abandon, qu'aucun déclencheur ne ferait
    revoir. Ce plan est retiré : l'aîné délibère, et étudie s'il le choisit."""
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=regime)}
    )
    model, household, _ = _model(config, _choosing(ENROLL))
    eldest = household.members[ELDEST]

    def drop_out_once(situation: TimeUseSituation) -> TimeUseAction:
        if TimeUseOption.STUDY not in situation.presented.options:
            return keep_time_use(situation)
        dropping = situation.percept.step == DECISION
        option = TimeUseOption.DROP_OUT if dropping else TimeUseOption.STUDY
        return TimeUseAction(kind="time_use", option=option)

    eldest.mind = _TimeUse(eldest.mind, drop_out_once)
    _advance(model, DECISION + 1)
    assert not eldest.econ.enrolled and eldest.econ.next_enrollment
    model.step()
    assert eldest.econ.status is Status.STUDENT and eldest.econ.enrolled
    assert eldest.econ.attended_months == 1


# --- invariants d'état


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_enrolled_if_and_only_if_studying(baseline_config: SimulationConfig, seed: int) -> None:
    """Inscriptions et fins d'études alternées d'une rentrée et d'un membre à l'autre : à chaque
    pas, l'inscription et le statut se répondent, l'année scolaire ne compte pas plus de douze
    mois, et les années validées ne baissent jamais."""

    def alternate(situation: EnrollmentSituation) -> EnrollmentAction:
        year = situation.percept.step // YEAR
        position = int(situation.member.rpartition("-p")[2])
        option = ENROLL if (year + position + seed) % 3 else NOT_ENROLL
        return EnrollmentAction(kind="enrollment", member=situation.member, option=option)

    config = baseline_config.model_copy(update={"seed": seed})
    model, household, _ = _model(config, alternate)
    years = [p.econ.educ_years for p in household.members]
    for _ in range(84):
        model.step()
        for i, person in enumerate(household.members):
            econ = person.econ
            assert econ.enrolled == (econ.status in STUDYING)
            assert 0 <= econ.attended_months <= YEAR
            assert years[i] <= econ.educ_years <= years[i] + 1
            assert econ.status is not Status.TOO_YOUNG or person.age_years < 15
            years[i] = econ.educ_years
    kinds = {event.type for event in model.events}
    assert kinds >= SCHOOL_EVENTS  # le run traverse des années validées, des retours, des départs


# --- erreurs dures


def test_a_plan_for_another_member_is_an_error(baseline_config: SimulationConfig) -> None:
    other = make_person_id("h0000", CHILD)
    model, _, _ = _model(
        baseline_config, lambda s: EnrollmentAction(kind="enrollment", member=other, option=ENROLL)
    )
    _advance(model, DECISION)
    with pytest.raises(DecisionError, match="plan d'inscription pour h0000-p4 au lieu de h0000-p2"):
        model.step()


def test_a_refused_enrolment_is_an_error(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(action: EnrollmentAction, **_: Any) -> executor.EnrollmentExecution:
        refusal = Refusal(
            domain=action.domain, code=RefusalCode.NOT_ELIGIBLE, members=(action.member,)
        )
        return executor.EnrollmentExecution((refusal,), None)

    monkeypatch.setattr(executor, "execute_enrollment", refuse)
    model, _, _ = _model(baseline_config)
    _advance(model, DECISION)
    with pytest.raises(DecisionError, match=r"inscription enroll de h0000-p2 .*\(not_eligible\)"):
        model.step()


@pytest.mark.parametrize("steps", [0, 1])
def test_an_enrolment_without_allocation_is_an_error(
    baseline_config: SimulationConfig, steps: int
) -> None:
    """Modèle neuf, ou pas dont la demande est ouverte : l'allocation du pas précédent ne vaut
    plus."""
    model = FamilyModel(baseline_config)
    household = model.households[0]
    _advance(model, steps)
    if steps:
        assert household.allocated is not None
        household.demand_points(baseline_config.needs)
    with pytest.raises(DecisionError, match="inscription sans allocation"):
        agents_schooling.enrollment_points(
            household, steps, baseline_config.economic_params, baseline_config.needs, 1.0
        )
