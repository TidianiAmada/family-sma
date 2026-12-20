"""Usage du temps (ODD v1.0 SM2, SM6 ; v2 SM6.1, SM6.2, SM21 ; J79 ; T-106).

Critères d'acceptation :
- les options ouvertes suivent le catalogue de SM6 selon le statut, à partir de
  ``min_work_age`` (``student_decision_age`` pour un étudiant) ; un travail sans recherche n'est
  ouvert que si ``wc > subsistence_min_capacity``, sauf à qui garde son emploi ;
- l'option courante se lit dans l'état ; l'issue de chaque option est l'occupation de SM6.1 ;
  tout travail obtenu sans recherche est un travail de subsistance, payé ``w_sub = ω_sub × w_inf`` ;
- le menu chiffré donne pour chaque option le revenu même du TEMPS 3.1 (``w × heures × wc``) ;
- l'exécuteur refuse une option fermée (``option_unavailable``) et rend l'issue d'une option
  ouverte, sans écriture ;
- le témoin évalue C_études (étudiant), C_ration, C_santé ; son statu quo est l'option courante,
  ses options les plus gratifiantes celles de moindre effort.
"""

from decimal import Decimal
from functools import partial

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
from family_abm.config.schemas import EconomicParams
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, NeedKind, Sector, Sex, Status, q
from family_abm.minds.mind import TimeUseSituation
from family_abm.minds.traces import MindTrace
from family_abm.protocol.actions import RefusalCode, TimeUseAction, TimeUseOption
from family_abm.world import environment, executor
from family_abm.world.environment import Occupation, TimeUseMenu
from family_abm.world.perception import Percept

CONFIG = load_config(CONFIG_DIR)
PARAMS: EconomicParams = CONFIG.economic_params
SETTINGS = PARAMS.time_use
Opt = TimeUseOption
NONE, INFORMAL, FORMAL = Sector.NONE, Sector.INFORMAL, Sector.FORMAL
ABLE, WEAK = 0.9, 0.2  # capacité de travail au-dessus et au-dessous du seuil de subsistance

EMPLOYED = Occupation(Status.EMPLOYED, INFORMAL, 1.0, False)
UNEMPLOYED = Occupation(Status.UNEMPLOYED, NONE, 0.0, False)
INACTIVE = Occupation(Status.INACTIVE, NONE, 0.0, False)
STUDENT = Occupation(Status.STUDENT, NONE, 0.0, False)
STUDENT_WITH_JOB = Occupation(Status.STUDENT_WORKER, FORMAL, 0.5, False)
RETIRED = Occupation(Status.RETIRED, FORMAL, 0.0, False)


def _options(occupation: Occupation, *, age: float = 30.0, wc: float = ABLE) -> tuple[Opt, ...]:
    return environment.time_use_options(occupation, age_years=age, work_capacity=wc, params=PARAMS)


def _menu(occupation: Occupation, *, age: float = 30.0, wc: float = ABLE) -> TimeUseMenu:
    return environment.time_use_menu(
        occupation, age_years=age, educ_years=6.0, sex=Sex.FEMALE, work_capacity=wc, params=PARAMS
    )


# --- options ouvertes


@pytest.mark.parametrize(
    ("occupation", "expected"),
    [
        (EMPLOYED, (Opt.FULL, Opt.REDUCED, Opt.REST)),
        (UNEMPLOYED, (Opt.SEARCH, Opt.INACTIVE, Opt.SUBSISTENCE)),
        (INACTIVE, (Opt.SEARCH, Opt.INACTIVE, Opt.SUBSISTENCE)),
        (STUDENT, (Opt.STUDY, Opt.STUDY_WORK, Opt.DROP_OUT)),
        (STUDENT_WITH_JOB, (Opt.STUDY, Opt.STUDY_WORK, Opt.DROP_OUT)),
        (RETIRED, (Opt.REST, Opt.LIGHT_WORK)),
        (Occupation(Status.PUPIL, NONE, 0.0, False), ()),
        (Occupation(Status.TOO_YOUNG, NONE, 0.0, False), ()),
    ],
)
def test_open_options_follow_the_catalogue_of_sm6(
    occupation: Occupation, expected: tuple[Opt, ...]
) -> None:
    assert _options(occupation) == expected


def test_options_open_at_the_working_and_deciding_ages() -> None:
    work, decide = PARAMS.labour.min_work_age, SETTINGS.student_decision_age
    assert _options(UNEMPLOYED, age=work - 0.01) == ()
    assert _options(UNEMPLOYED, age=work) != ()
    assert _options(STUDENT, age=decide - 0.01) == ()
    assert _options(STUDENT, age=decide) != ()


def test_work_without_search_needs_capacity_above_the_threshold() -> None:
    """SM2 : travail de subsistance ouvert si ``wc > 0,3`` ; au seuil, il est fermé."""
    threshold = SETTINGS.subsistence_min_capacity
    assert _options(UNEMPLOYED, wc=WEAK) == (Opt.SEARCH, Opt.INACTIVE)
    assert _options(UNEMPLOYED, wc=threshold) == (Opt.SEARCH, Opt.INACTIVE)
    assert _options(STUDENT, wc=WEAK) == (Opt.STUDY,)
    assert _options(RETIRED, wc=WEAK) == (Opt.REST,)
    # qui tient un emploi le garde, quelle que soit sa capacité : rien ne se ferme
    assert _options(STUDENT_WITH_JOB, wc=WEAK) == (Opt.STUDY, Opt.STUDY_WORK, Opt.DROP_OUT)
    assert _options(EMPLOYED, wc=WEAK) == (Opt.FULL, Opt.REDUCED, Opt.REST)


# --- option courante et issue des options


@pytest.mark.parametrize(
    ("occupation", "current"),
    [
        (EMPLOYED, Opt.FULL),
        (Occupation(Status.EMPLOYED, INFORMAL, 0.5, False), Opt.REDUCED),
        (Occupation(Status.EMPLOYED, INFORMAL, 0.0, False), Opt.REST),
        (Occupation(Status.EMPLOYED, INFORMAL, 0.8, False), None),  # heures hors des niveaux
        (UNEMPLOYED, Opt.SEARCH),
        (Occupation(Status.UNEMPLOYED, NONE, 1.0, True), Opt.SUBSISTENCE),
        (INACTIVE, Opt.INACTIVE),
        (STUDENT, Opt.STUDY),
        (STUDENT_WITH_JOB, Opt.STUDY_WORK),
        (RETIRED, Opt.REST),
        (Occupation(Status.RETIRED, FORMAL, 0.5, True), Opt.LIGHT_WORK),
        (Occupation(Status.PUPIL, NONE, 0.0, False), None),
    ],
)
def test_the_current_option_is_read_in_the_state(
    occupation: Occupation, current: Opt | None
) -> None:
    assert environment.current_time_use(occupation, SETTINGS) == current


@pytest.mark.parametrize(
    ("option", "before", "after", "ends_enrollment"),
    [
        (Opt.FULL, EMPLOYED, EMPLOYED, False),
        (Opt.REDUCED, EMPLOYED, Occupation(Status.EMPLOYED, INFORMAL, 0.5, False), False),
        (Opt.REST, EMPLOYED, Occupation(Status.EMPLOYED, INFORMAL, 0.0, False), False),
        (Opt.SEARCH, INACTIVE, UNEMPLOYED, False),
        (Opt.INACTIVE, UNEMPLOYED, INACTIVE, False),
        (Opt.SUBSISTENCE, UNEMPLOYED, Occupation(Status.UNEMPLOYED, NONE, 1.0, True), False),
        (Opt.STUDY, STUDENT_WITH_JOB, STUDENT, False),  # quitte son emploi pour étudier
        (Opt.STUDY_WORK, STUDENT, Occupation(Status.STUDENT_WORKER, NONE, 0.5, True), False),
        (Opt.STUDY_WORK, STUDENT_WITH_JOB, STUDENT_WITH_JOB, False),  # garde son emploi
        (Opt.DROP_OUT, STUDENT, Occupation(Status.UNEMPLOYED, NONE, 1.0, True), True),
        (Opt.DROP_OUT, STUDENT_WITH_JOB, Occupation(Status.EMPLOYED, FORMAL, 1.0, False), True),
        (Opt.REST, RETIRED, RETIRED, False),
        (Opt.LIGHT_WORK, RETIRED, Occupation(Status.RETIRED, FORMAL, 0.5, True), False),
    ],
)
def test_each_option_leads_to_the_occupation_of_sm6_1(
    option: Opt, before: Occupation, after: Occupation, ends_enrollment: bool
) -> None:
    outcome = environment.time_use_outcome(option, before, SETTINGS)
    assert outcome.occupation == after
    assert outcome.ends_enrollment is ends_enrollment


OCCUPATIONS = st.builds(
    Occupation,
    status=st.sampled_from(list(Status)),
    sector=st.sampled_from(list(Sector)),
    hours=st.sampled_from([0.0, 0.5, 1.0, 0.8]),
    subsistence=st.booleans(),
)


@given(occupation=OCCUPATIONS, wc=st.floats(0.0, 1.0), age=st.floats(0.0, 90.0))
def test_an_open_option_leads_to_a_state_whose_current_option_is_itself(
    occupation: Occupation, wc: float, age: float
) -> None:
    """Propriété : les options ouvertes sont dans le catalogue du statut ; l'issue d'une option
    la réalise, si bien que, relue dans l'état, c'est l'option choisie (sauf ``drop_out``, qui
    change de catalogue) ; l'option courante, si elle existe, est dans le catalogue."""
    options = _options(occupation, age=age, wc=wc)
    assert set(options) <= set(environment.CATALOGUE.get(occupation.status, ()))
    for option in options:
        after = environment.time_use_outcome(option, occupation, SETTINGS).occupation
        if option is Opt.DROP_OUT:
            assert after.status in (Status.EMPLOYED, Status.UNEMPLOYED)
            continue
        assert environment.current_time_use(after, SETTINGS) == option
    current = environment.current_time_use(occupation, SETTINGS)
    assert current is None or current in environment.CATALOGUE[occupation.status]


# --- salaires et revenu


def test_subsistence_pays_a_share_of_the_informal_wage() -> None:
    informal = environment.monthly_wage(30.0, 6.0, Sex.FEMALE, INFORMAL, PARAMS)
    ratio = Decimal(repr(SETTINGS.subsistence_wage_ratio))
    assert environment.subsistence_wage(30.0, 6.0, Sex.FEMALE, PARAMS) == q(informal * ratio)


def test_wage_of_an_occupation() -> None:
    wage_of = partial(
        environment.wage_of, age_years=30.0, educ_years=6.0, sex=Sex.FEMALE, params=PARAMS
    )
    formal = environment.monthly_wage(30.0, 6.0, Sex.FEMALE, FORMAL, PARAMS)
    w_sub = environment.subsistence_wage(30.0, 6.0, Sex.FEMALE, PARAMS)
    assert wage_of(STUDENT_WITH_JOB) == formal
    subsistence = Occupation(Status.RETIRED, FORMAL, 0.5, True)  # le secteur gardé ne paie pas
    assert wage_of(subsistence) == w_sub
    for idle in (UNEMPLOYED, STUDENT, RETIRED, INACTIVE):
        assert wage_of(idle) is None


@given(
    occupation=st.sampled_from(
        [EMPLOYED, UNEMPLOYED, INACTIVE, STUDENT, STUDENT_WITH_JOB, RETIRED]
    ),
    wc=st.floats(0.0, 1.0),
    age=st.floats(18.0, 80.0),
)
def test_the_menu_prices_each_option_by_the_earnings_of_its_outcome(
    occupation: Occupation, wc: float, age: float
) -> None:
    """J72 (4) : le revenu anticipé d'une option est ``earnings`` de son issue, la fonction
    même du TEMPS 3.1 (l'égalité avec le revenu acquis est testée dans le modèle,
    ``tests/integration/test_model_time_use.py``) ; l'option courante est ouverte ou rien."""
    status = occupation
    menu = _menu(status, age=age, wc=wc)
    assert menu.options == _options(status, age=age, wc=wc)
    assert menu.current is None or menu.current in menu.options
    for entry in menu.entries:
        after = environment.time_use_outcome(entry.option, status, SETTINGS).occupation
        expected = environment.earnings(
            after, age_years=age, educ_years=6.0, sex=Sex.FEMALE, work_capacity=wc, params=PARAMS
        )
        assert entry.income == expected >= 0
        assert entry.studying is (entry.option in (Opt.STUDY, Opt.STUDY_WORK))
    assert menu.current_income == environment.earnings(
        status, age_years=age, educ_years=6.0, sex=Sex.FEMALE, work_capacity=wc, params=PARAMS
    )


def test_resting_or_searching_earns_nothing() -> None:
    menu = _menu(UNEMPLOYED)
    income = {entry.option: entry.income for entry in menu.entries}
    assert income[Opt.SEARCH] == income[Opt.INACTIVE] == q(0) < income[Opt.SUBSISTENCE]


# --- exécuteur


def test_the_executor_refuses_a_closed_option() -> None:
    action = TimeUseAction(kind="time_use", option=Opt.SUBSISTENCE)
    execution = executor.execute_time_use(
        action,
        emitter="h0000-p1",
        occupation=UNEMPLOYED,
        age_years=30.0,
        work_capacity=WEAK,
        params=PARAMS,
    )
    assert execution.outcome is None
    (refusal,) = execution.refusals
    assert refusal.code is RefusalCode.OPTION_UNAVAILABLE
    assert refusal.domain is DecisionDomain.TIME_USE
    assert refusal.members == ("h0000-p1",)


def test_the_executor_returns_the_outcome_of_an_open_option() -> None:
    action = TimeUseAction(kind="time_use", option=Opt.DROP_OUT)
    execution = executor.execute_time_use(
        action,
        emitter="h0000-p2",
        occupation=STUDENT,
        age_years=21.0,
        work_capacity=ABLE,
        params=PARAMS,
    )
    assert execution.refusals == ()
    assert execution.outcome == environment.time_use_outcome(Opt.DROP_OUT, STUDENT, SETTINGS)


# --- domaine du témoin

FOOD_ASPIRATION = 0.8
ASPIRATION = {k: FOOD_ASPIRATION for k in NeedKind}
REQUIREMENTS = q(200000)


def _percept(*, ratio: float, health: float = 1.0, status: Status = Status.UNEMPLOYED) -> Percept:
    return Percept(
        step=5,
        person_id="h0000-p1",
        age_years=30.0,
        is_head=False,
        status=status,
        sector=NONE,
        educ_years=6.0,
        enrolled=False,
        health=health,
        sick=False,
        severity=0.0,
        work_capacity=ABLE,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=ratio,
        requirements={NeedKind.FOOD: q(1)},
        price_index=1.0,
        budget=q(0),
        budget_tight=None,
        household_debt=q(0),
    )


def _problem(
    menu: TimeUseMenu,
    *,
    ratio: float,
    pooling: float = 1.0,
    health: float = 1.0,
    status: Status = Status.UNEMPLOYED,
) -> domains.DecisionProblem[Opt]:
    return domains.time_use_problem(
        _percept(ratio=ratio, health=health, status=status),
        aspiration=ASPIRATION,
        menu=menu,
        pooling=pooling,
        household_requirements=REQUIREMENTS,
        reference_health=1.0,
    )


def test_criteria_come_in_the_order_of_sm6() -> None:
    names = [c.name for c in _problem(_menu(UNEMPLOYED), ratio=0.5).criteria]
    assert names == ["ration", "health"]
    student = _problem(_menu(STUDENT), ratio=0.5, status=Status.STUDENT)
    assert [c.name for c in student.criteria] == ["studies", "ration", "health"]


def test_ration_anticipates_the_pooled_income_gain_bounded_to_a_share() -> None:
    menu = _menu(UNEMPLOYED)
    income = {entry.option: entry.income for entry in menu.entries}
    problem = _problem(menu, ratio=0.5, pooling=0.8)
    gain = 0.8 * float(income[Opt.SUBSISTENCE] / REQUIREMENTS)
    (values,) = problem.evaluate(Opt.SUBSISTENCE, 1)
    assert values[0] == pytest.approx(min(1.0, 0.5 + gain))
    (values,) = problem.evaluate(Opt.SEARCH, 1)
    assert values[0] == 0.5  # aucun gain : la part servie du pas précédent
    # perdre un revenu ne rend jamais une part négative
    employed = _menu(EMPLOYED)
    (values,) = _problem(employed, ratio=0.0).evaluate(Opt.REST, 1)
    assert values[0] == 0.0


def test_health_is_relative_and_the_same_for_every_option() -> None:
    menu = _menu(UNEMPLOYED)
    problem = domains.time_use_problem(
        _percept(ratio=0.5, health=0.6),
        aspiration=ASPIRATION,
        menu=menu,
        pooling=1.0,
        household_requirements=REQUIREMENTS,
        reference_health=0.75,
    )
    values = [problem.evaluate(o, 1)[0][1] for o in menu.options]
    assert values == [pytest.approx(0.8)] * len(menu.options)


def test_status_quo_is_the_current_option_and_least_effort_is_most_gratifying() -> None:
    problem = _problem(_menu(Occupation(Status.UNEMPLOYED, NONE, 1.0, True)), ratio=0.5)
    assert problem.status_quo == Opt.SUBSISTENCE.value
    assert problem.most_gratifying == (Opt.INACTIVE.value,)
    assert _problem(_menu(EMPLOYED), ratio=0.5).most_gratifying == (Opt.REST.value,)
    assert _problem(_menu(STUDENT), ratio=0.5).most_gratifying == (Opt.STUDY.value,)


def test_a_problem_without_option_or_with_null_requirements_is_an_error() -> None:
    empty = TimeUseMenu((), None, q(0), ABLE)
    with pytest.raises(DecisionError, match="au pas 5 : usage du temps sans option"):
        _problem(empty, ratio=0.5)
    with pytest.raises(DecisionError, match="non positives"):
        domains.time_use_problem(
            _percept(ratio=0.5),
            aspiration=ASPIRATION,
            menu=_menu(UNEMPLOYED),
            pooling=1.0,
            household_requirements=q(0),
            reference_health=1.0,
        )


def test_the_witness_keeps_its_satisfying_current_option() -> None:
    """Statu quo satisfaisant (couverture et santé au-dessus des aspirations) : retenu."""
    traces: list[MindTrace] = []
    mind = RuleMind(
        rng=np.random.default_rng(0),
        aspiration=ASPIRATION,
        settings=RuleMindSettings.from_config(CONFIG),
        trace_sink=traces.append,
    )
    schedule = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version)
    situation = TimeUseSituation(
        _percept(ratio=1.0, status=Status.EMPLOYED),
        schedule.at(40.0),
        _menu(EMPLOYED, age=40.0),
        1.0,
        REQUIREMENTS,
        1.0,
        (),
        None,
    )
    plan = mind.deliberate(situation)
    assert plan.action == TimeUseAction(kind="time_use", option=Opt.FULL)
    (trace,) = traces
    assert (trace.domain, trace.label, trace.reason) == (
        DecisionDomain.TIME_USE,
        "full",
        "threshold",
    )
    assert trace.detail["status_quo"] == "full"


# --- repli du témoin quand aucune option ne passe tous les critères (revue T-106)

EVERYONE = EffectiveCognitiveProfile(max_alternatives=10.0, planning_horizon=1.0, impulsivity=0.0)
"""Profil qui évalue toutes les options, sans impulsivité : le résultat ne dépend d'aucun
tirage."""
PART_TIME = Occupation(Status.EMPLOYED, INFORMAL, 0.5, False)


def test_c_health_ranks_no_option_but_switches_the_witness_to_its_fallback() -> None:
    """C_santé vaut la même chose pour toutes les options : il ne les classe pas. Mais quand la
    santé relative est sous A_h, aucune option ne passe : le témoin ne garde plus son statu quo
    suffisant (``reduced``) et prend, parmi les options évaluées, la plus rémunératrice
    (``full``), par le repli lexicographique de la v1.0 SM6 (⚑ J79, à confirmer par l'auteur)."""
    menu = _menu(PART_TIME, age=40.0)
    healthy = satisfice(_problem(menu, ratio=0.9, health=1.0), EVERYONE, np.random.default_rng(0))
    assert (healthy.choice, healthy.reason) == (Opt.REDUCED, "threshold")
    weak = satisfice(_problem(menu, ratio=0.9, health=0.5), EVERYONE, np.random.default_rng(0))
    assert (weak.choice, weak.reason) == (Opt.FULL, "fallback")


def test_in_the_fallback_the_status_quo_wins_ties() -> None:
    """Toutes les options échouent et ont la même part servie anticipée (plafonnée à 1, ou
    nulle) : le statu quo, évalué en premier, l'emporte."""
    menu = _menu(PART_TIME, age=40.0)
    capped = satisfice(_problem(menu, ratio=1.0, health=0.5), EVERYONE, np.random.default_rng(0))
    assert (capped.choice, capped.reason) == (Opt.REDUCED, "fallback")
    searching = _menu(UNEMPLOYED, wc=WEAK)  # search ou inactive, sans revenu
    none = satisfice(_problem(searching, ratio=0.0), EVERYONE, np.random.default_rng(0))
    assert (none.choice, none.reason) == (Opt.SEARCH, "fallback")


def test_the_status_quo_is_the_current_option_not_the_previous_choice() -> None:
    """Le témoin choisit ``full`` au premier mois ; perdant cet emploi puis travaillant à mi-temps,
    son statu quo du mois suivant est ``reduced``, l'option courante de la situation (J79)."""
    traces: list[MindTrace] = []
    mind = RuleMind(
        rng=np.random.default_rng(0),
        aspiration=ASPIRATION,
        settings=RuleMindSettings.from_config(CONFIG),
        trace_sink=traces.append,
    )
    scaffold = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version).at(40.0)

    def situation(occupation: Occupation) -> TimeUseSituation:
        percept = _percept(ratio=1.0, status=occupation.status)
        menu = _menu(occupation, age=40.0)
        return TimeUseSituation(percept, scaffold, menu, 1.0, REQUIREMENTS, 1.0, (), None)

    mind.deliberate(situation(EMPLOYED))
    mind.deliberate(situation(PART_TIME))
    assert [t.detail["status_quo"] for t in traces] == ["full", "reduced"]
    assert DecisionDomain.TIME_USE not in mind.status_quo
