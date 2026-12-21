"""Scolarité (ODD v1.0 SM1, SM10, SM11 ; v2 SM6.1, SM6.2, SM13, SM21 ; J87 ; T-108).

Critères d'acceptation :
- la rentrée revient tous les douze mois au mois ``opening_month`` ; le pas 0 n'en est jamais
  une, et le chef décide le mois qui précède ;
- un membre est concerné de ``first_age`` à ``last_age`` ans révolus à la rentrée, inscrit ou
  non, sauf s'il est occupé dans un emploi ordinaire ;
- l'année est validée à partir de ``validation_months`` mois d'inscription, une à la fois, dans
  la limite des années d'études du modèle ;
- le statut à la rentrée suit la décision, le niveau et l'emploi tenu : élève ou étudiant s'il
  est inscrit ; emploi gardé, chômage ou trop jeune à la fin des études ; rien ne change pour
  qui n'étudiait pas et n'est pas inscrit ;
- la couverture des frais est le mois même que l'exécuteur écrit, rejoué avec les frais des
  membres concernés pour seule demande d'éducation : priorité scolaire, emprunt et concurrence
  entre enfants jouent ;
- l'exécuteur refuse un membre inconnu, un membre non concerné, un émetteur autre que le chef,
  au premier motif qui s'applique, et rend sinon la décision ;
- le témoin inscrit si la part couverte atteint son aspiration ÉDUC, sinon non, quels que soient
  ses tirages ; son statu quo est l'inscription actuelle, évaluée en premier.
"""

import math
from dataclasses import replace

import numpy as np
import pydantic
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR, REFERENCE_STRUCTURES

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.baseline.satisficing import EffectiveCognitiveProfile, satisfice
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.loader import load_config
from family_abm.config.schemas import EconomicParams, Schooling
from family_abm.core.types import (
    DecisionDomain,
    Money,
    NeedKind,
    PersonId,
    Sector,
    Status,
    Step,
    q,
)
from family_abm.minds.mind import EnrollmentSituation
from family_abm.minds.traces import MindTrace
from family_abm.protocol.actions import (
    AllocationAction,
    DemandAction,
    DemandLevel,
    EnrollmentAction,
    EnrollmentOption,
    MemberGrant,
    ProrataStructure,
    Refusal,
    RefusalCode,
    TieredStructure,
)
from family_abm.world import executor, projection, schooling
from family_abm.world.accounts import FlowCategory
from family_abm.world.allocation import (
    AllocatedMonth,
    AllocationParams,
    DemandBasis,
    HouseholdFinances,
    MemberDemand,
)
from family_abm.world.environment import Occupation
from family_abm.world.ledger import Ledger
from family_abm.world.perception import Percept
from family_abm.world.schooling import (
    EnrollmentEntry,
    EnrollmentMenu,
    SchoolCalendar,
    SchoolRecord,
)

CONFIG = load_config(CONFIG_DIR)
PARAMS = CONFIG.economic_params
SCHOOLING = Schooling(
    opening_month=10,
    first_age=6,
    last_age=25,
    validation_months=10,
    higher_education_years=13.0,
    max_years=20.0,
)
HEAD, ELDEST, TEEN, CHILD, BABY = "h0000-p0", "h0000-p2", "h0000-p3", "h0000-p4", "h0000-p5"
F, E, OTHER = NeedKind.FOOD, NeedKind.EDUCATION, NeedKind.OTHER
ENROLL, NOT_ENROLL = EnrollmentOption.ENROLL, EnrollmentOption.NOT_ENROLL
MONTHS = st.integers(1, 12)


# --- calendrier


@given(start=MONTHS, opening=MONTHS, step=st.integers(0, 300))
def test_the_opening_is_the_opening_month_of_every_year_but_step_zero(
    start: int, opening: int, step: Step
) -> None:
    calendar = SchoolCalendar(start, opening)
    civil_month = (start - 1 + step) % 12 + 1
    assert calendar.opens(step) == (step > 0 and civil_month == opening)
    assert calendar.decides(step) == calendar.opens(step + 1)


@pytest.mark.parametrize(
    ("start", "attended", "first_opening"), [(1, 3, 9), (10, 0, 12), (11, 1, 11), (9, 11, 1)]
)
def test_the_initial_state_counts_the_months_since_the_last_opening(
    start: int, attended: int, first_opening: int
) -> None:
    calendar = SchoolCalendar(start, 10)
    assert calendar.months_already_attended == attended
    assert next(s for s in range(13) if calendar.opens(s)) == first_opening


def test_the_calendar_of_the_configuration() -> None:
    """Janvier au pas 0, rentrée d'octobre : décisions aux pas 8, 20, … et rentrées aux pas 9,
    21, …"""
    calendar = SchoolCalendar.from_config(CONFIG)
    assert [s for s in range(34) if calendar.opens(s)] == [9, 21, 33]
    assert [s for s in range(34) if calendar.decides(s)] == [8, 20, 32]


# --- membres concernés


def _record(
    person: PersonId = CHILD,
    age: float = 8.0,
    status: Status = Status.PUPIL,
    *,
    educ_years: float = 2.0,
    enrolled: bool = True,
) -> SchoolRecord:
    return SchoolRecord(person, age, educ_years, status, enrolled)


@pytest.mark.parametrize(
    ("age", "status", "expected"),
    [
        (5.99, Status.TOO_YOUNG, False),
        (6.0, Status.TOO_YOUNG, True),
        (25.99, Status.STUDENT, True),
        (26.0, Status.STUDENT, False),
        (20.0, Status.UNEMPLOYED, True),  # reprise après une interruption
        (20.0, Status.INACTIVE, True),
        (20.0, Status.STUDENT_WORKER, True),
        (20.0, Status.EMPLOYED, False),
    ],
)
def test_who_is_concerned_by_the_opening(age: float, status: Status, expected: bool) -> None:
    for enrolled in (True, False):
        record = _record(age=age, status=status, enrolled=enrolled)
        assert schooling.is_eligible(record, SCHOOLING) is expected


def test_the_concerned_members_keep_the_order_of_the_household() -> None:
    records = [
        _record(HEAD, 48.0, Status.EMPLOYED),
        _record(ELDEST, 21.0, Status.STUDENT),
        _record(TEEN, 15.0),
        _record(CHILD),
        _record(BABY, 1.0, Status.TOO_YOUNG),
    ]
    concerned = schooling.eligible(records, SCHOOLING)
    assert [r.person_id for r in concerned] == [ELDEST, TEEN, CHILD]


def test_the_ages_and_the_threshold_are_checked_by_the_configuration() -> None:
    with pytest.raises(pydantic.ValidationError, match="first_age 26 > last_age 25"):
        Schooling.model_validate(SCHOOLING.model_dump() | {"first_age": 26})
    data = PARAMS.model_dump()
    data["schooling"]["higher_education_years"] = 12.0
    with pytest.raises(pydantic.ValidationError, match="higher_education_years"):
        EconomicParams.model_validate(data)


# --- année validée et statut à la rentrée


@pytest.mark.parametrize(
    ("before", "attended", "after"),
    [(2.0, 9, 2.0), (2.0, 10, 3.0), (2.0, 12, 3.0), (2.0, 0, 2.0), (19.5, 12, 20.0), (20, 12, 20)],
)
def test_a_year_is_validated_from_ten_months_of_enrolment(
    before: float, attended: int, after: float
) -> None:
    assert schooling.validated_years(before, attended, SCHOOLING) == after


NOTHING = (Sector.NONE, 0.0, False)
STUDENT_JOB = Occupation(Status.STUDENT_WORKER, Sector.INFORMAL, 0.5, False)
STUDENT_SUBSISTENCE = Occupation(Status.STUDENT_WORKER, Sector.NONE, 0.5, True)


@pytest.mark.parametrize(
    ("occupation", "was_enrolled", "enrolls", "age", "educ_years", "expected"),
    [
        pytest.param(
            *(Occupation(Status.TOO_YOUNG, *NOTHING), False, True, 6.0, 0.0),
            Occupation(Status.PUPIL, *NOTHING),
            id="première inscription",
        ),
        pytest.param(
            *(Occupation(Status.PUPIL, *NOTHING), True, True, 19.0, 13.0),
            Occupation(Status.STUDENT, *NOTHING),
            id="élève qui entre dans le supérieur",
        ),
        pytest.param(
            *(Occupation(Status.UNEMPLOYED, Sector.NONE, 0.5, True), False, True, 17.0, 9.0),
            Occupation(Status.PUPIL, *NOTHING),
            id="retour à l'école : le travail de subsistance cesse",
        ),
        pytest.param(
            *(STUDENT_JOB, True, True, 22.0, 15.0),
            STUDENT_JOB,
            id="étudiant-travailleur réinscrit : occupation gardée",
        ),
        pytest.param(
            *(STUDENT_JOB, True, False, 22.0, 15.0),
            Occupation(Status.EMPLOYED, Sector.INFORMAL, 0.5, False),
            id="étudiant-travailleur non réinscrit : emploi gardé, mêmes heures",
        ),
        pytest.param(
            *(STUDENT_SUBSISTENCE, True, False, 22.0, 15.0),
            Occupation(Status.UNEMPLOYED, *NOTHING),
            id="étudiant en travail de subsistance non réinscrit",
        ),
        pytest.param(
            *(Occupation(Status.PUPIL, *NOTHING), True, False, 15.0, 9.0),
            Occupation(Status.UNEMPLOYED, *NOTHING),
            id="fin des études à l'âge de travailler",
        ),
        pytest.param(
            *(Occupation(Status.PUPIL, *NOTHING), True, False, 14.9, 8.0),
            Occupation(Status.TOO_YOUNG, *NOTHING),
            id="fin des études avant l'âge de travailler",
        ),
        pytest.param(
            *(Occupation(Status.INACTIVE, *NOTHING), False, False, 20.0, 9.0),
            Occupation(Status.INACTIVE, *NOTHING),
            id="hors de l'école et non inscrit : rien ne change",
        ),
        pytest.param(
            *(Occupation(Status.EMPLOYED, Sector.FORMAL, 1.0, False), False, False, 24.0, 15.0),
            Occupation(Status.EMPLOYED, Sector.FORMAL, 1.0, False),
            id="en emploi, non concerné : rien ne change",
        ),
    ],
)
def test_the_occupation_at_the_opening(
    occupation: Occupation,
    was_enrolled: bool,
    enrolls: bool,
    age: float,
    educ_years: float,
    expected: Occupation,
) -> None:
    after = schooling.occupation_at_opening(
        occupation,
        was_enrolled=was_enrolled,
        enrolls=enrolls,
        age_years=age,
        educ_years=educ_years,
        params=PARAMS,
    )
    assert after == expected


# --- couverture des frais : l'allocation du mois rejouée

FINANCE = AllocationParams(extra_repayment_share=0.1, savings_reserve_share=0.2, min_repayment=0.05)
G1, G5, G6 = (REFERENCE_STRUCTURES[f"{kind}/younger_first"] for kind in ("G1", "G5", "G6"))
ELDEST_FIRST = REFERENCE_STRUCTURES["G1/eldest_first"]


def _target(pid: PersonId, age: float, food: int, vital: int, educ: int = 0) -> MemberDemand:
    amounts = {F: q(food), OTHER: q(100)}
    if educ:
        amounts[E] = q(educ)
    return MemberDemand(pid, age, amounts, {F: q(vital)})


def _month(
    structure: TieredStructure | ProrataStructure, cash: int, *targets: MemberDemand
) -> AllocatedMonth:
    finances = HouseholdFinances(
        cash=q(cash),
        assets=q(0),
        debt=q(0),
        arrears=q(0),
        interest_due=q(0),
        credit_limit=q(100000),
    )
    demands = targets or (
        _target(HEAD, 48.0, 1000, 600),
        _target(TEEN, 15.8, 800, 480, educ=300),
        _target(CHILD, 8.8, 600, 360, educ=200),
    )  # vital : 1 440
    return AllocatedMonth(structure, demands, finances, q(100), FINANCE)


COSTS: dict[PersonId, Money] = {TEEN: q(300), CHILD: q(200)}


@pytest.mark.parametrize(
    ("structure", "cash", "teen", "child"),
    [
        (G1, 1540, 0.0, 0.0),  # logement et vital payés, rien pour l'éducation
        (G1, 1840, 1 / 3, 1.0),  # 300 pour 500 de frais : le plus jeune d'abord
        (ELDEST_FIRST, 1840, 1.0, 0.0),
        (G1, 2040, 1.0, 1.0),
        (G5, 1540, 1.0, 1.0),  # emprunt pour l'éducation
    ],
)
def test_the_coverage_follows_the_priority_and_the_borrowing_of_the_chosen_structure(
    structure: TieredStructure, cash: int, teen: float, child: float
) -> None:
    coverage = projection.education_coverage(_month(structure, cash), COSTS)
    assert list(coverage) == [TEEN, CHILD]
    assert coverage == pytest.approx({TEEN: teen, CHILD: child}, abs=1e-4)


def test_only_the_concerned_members_compete_for_the_education_tier() -> None:
    """Les frais du mois sont remplacés par ceux de la rentrée : un inscrit qui n'est plus
    concerné, même servi le premier, ne demande plus rien ; un enfant hors de l'école demande
    les siens."""
    month = _month(
        ELDEST_FIRST,
        1840,
        _target(HEAD, 48.0, 1000, 600, educ=5000),
        _target(TEEN, 15.8, 800, 480),
        _target(CHILD, 8.8, 600, 360, educ=1),
    )
    assert projection.education_coverage(month, {CHILD: q(200)}) == {CHILD: 1.0}
    both = projection.education_coverage(month, COSTS)
    assert both == {TEEN: 1.0, CHILD: 0.0}


def test_no_cost_is_fully_covered() -> None:
    assert projection.education_coverage(_month(G1, 0), {CHILD: q(0)}) == {CHILD: 1.0}
    assert projection.education_coverage(_month(G1, 0), {}) == {}


def _executed(
    structure: TieredStructure | ProrataStructure,
    stocks: tuple[int, int, int],
    costs: dict[PersonId, Money],
) -> tuple[AllocatedMonth, dict[PersonId, Money]]:
    """Un mois exécuté dans son propre Ledger avec ces frais : l'allocation gardée par le foyer,
    et la dépense d'éducation de chacun, lue dans les écritures."""
    cash, debt, limit = stocks
    members = (HEAD, TEEN, CHILD)
    ledger = Ledger()
    ledger.register_members("h0000", members)
    executor.post_opening_household(ledger, "h0000", cash=q(cash), assets=q(0), debt=q(debt))
    demand = DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.NORM)
    requests = []
    for person, age in zip(members, (48.0, 15.8, 8.8), strict=True):
        required = {F: q(1000), NeedKind.HEALTH: q(50), OTHER: q(100)}
        if person in costs:
            required[E] = costs[person]
        basis = DemandBasis(person, age, required, False, 1.0)
        requests.append(executor.execute_demand(demand, basis, CONFIG.needs))
    finances = executor.household_finances(ledger, 0, "h0000", arrears=q(0), credit_limit=q(limit))
    outcome = executor.execute_allocate(
        ledger,
        0,
        "h0000",
        AllocationAction(
            kind="allocate",
            granted=tuple(
                MemberGrant(member=m, food=demand.food, other=demand.other) for m in members
            ),
            structure=structure,
        ),
        emitter=HEAD,
        head_id=HEAD,
        members=members,
        requests=requests,
        finances=finances,
        housing=q(100),
        needs=CONFIG.needs,
        params=FINANCE,
    )
    assert outcome.month is not None
    executor.execute_consumption(
        ledger,
        0,
        "h0000",
        outcome.month.plan,
        [r.demand for r in requests],
        student_min_repayment=0.0,
    )
    spent = dict.fromkeys(costs, q(0))
    for entry in ledger.entries(0):
        if entry.category is FlowCategory.PRIVATE_CONSUMPTION and entry.need is E:
            assert entry.beneficiary is not None
            spent[entry.beneficiary] += entry.amount
    return AllocatedMonth(structure, outcome.targets, finances, q(100), FINANCE), spent


FEES = st.dictionaries(
    st.sampled_from([TEEN, CHILD]), st.integers(1, 900).map(q), min_size=1, max_size=2
)


@given(
    structure=st.sampled_from(list(REFERENCE_STRUCTURES.values())),
    stocks=st.tuples(st.integers(0, 6000), st.integers(0, 3000), st.integers(0, 6000)),
    before=st.one_of(st.just({}), FEES),
    costs=FEES,
)
def test_the_coverage_is_what_the_executor_would_write_with_the_costs_of_the_opening(
    structure: TieredStructure | ProrataStructure,
    stocks: tuple[int, int, int],
    before: dict[PersonId, Money],
    costs: dict[PersonId, Money],
) -> None:
    """Le mois est exécuté avec les frais de septembre ; la part couverte des frais d'octobre est
    ce que l'exécuteur écrit dans un second Ledger, où le même foyer les demande vraiment."""
    month, _ = _executed(structure, stocks, before)
    _, spent = _executed(structure, stocks, costs)
    coverage = projection.education_coverage(month, costs)
    assert coverage == {person: float(spent[person] / cost) for person, cost in costs.items()}
    assert all(0.0 <= share <= 1.0 for share in coverage.values())


# --- exécuteur


def _execute(
    member: PersonId, emitter: PersonId = HEAD, option: EnrollmentOption = ENROLL
) -> executor.EnrollmentExecution:
    records = (
        _record(HEAD, 48.0, Status.EMPLOYED, enrolled=False),
        _record(ELDEST, 21.0, Status.EMPLOYED, enrolled=False),
        _record(CHILD),
    )
    return executor.execute_enrollment(
        EnrollmentAction(kind="enrollment", member=member, option=option),
        emitter=emitter,
        head_id=HEAD,
        records=records,
        params=SCHOOLING,
    )


@pytest.mark.parametrize(("option", "enrolls"), [(ENROLL, True), (NOT_ENROLL, False)])
def test_the_executor_returns_the_decision_of_the_head(
    option: EnrollmentOption, enrolls: bool
) -> None:
    execution = _execute(CHILD, option=option)
    assert execution.refusals == () and execution.enrolls is enrolls


@pytest.mark.parametrize(
    ("member", "emitter", "code"),
    [
        ("h0001-p4", HEAD, RefusalCode.MEMBER_UNKNOWN),
        ("h0001-p4", CHILD, RefusalCode.MEMBER_UNKNOWN),
        (HEAD, HEAD, RefusalCode.NOT_ELIGIBLE),
        (ELDEST, HEAD, RefusalCode.NOT_ELIGIBLE),
        (ELDEST, ELDEST, RefusalCode.NOT_ELIGIBLE),
        (CHILD, CHILD, RefusalCode.NOT_AUTHORIZED),
        (CHILD, ELDEST, RefusalCode.NOT_AUTHORIZED),
    ],
)
def test_the_first_refusal_that_applies_names_the_member(
    member: PersonId, emitter: PersonId, code: RefusalCode
) -> None:
    execution = _execute(member, emitter)
    refusal = Refusal(domain=DecisionDomain.ENROLLMENT, code=code, members=(member,))
    assert execution.refusals == (refusal,) and execution.enrolls is None


# --- témoin

ASPIRATION = {k: 0.8 for k in NeedKind}
WHOLE_CATALOGUE = EffectiveCognitiveProfile(max_alternatives=2, planning_horizon=1, impulsivity=0)


def _menu(coverage: float, *, enrolled: bool = True, member: PersonId = CHILD) -> EnrollmentMenu:
    entries = (
        EnrollmentEntry(TEEN, 15.8, 9.0, True, q(300), 0.5),
        EnrollmentEntry(CHILD, 8.8, 3.0, enrolled, q(200), coverage),
    )
    return EnrollmentMenu(member, entries)


def test_the_menu_gives_both_options_and_the_entry_of_the_member() -> None:
    menu = _menu(0.9)
    assert menu.options == (ENROLL, NOT_ENROLL)
    assert menu.entry is menu.entries[1]


@given(
    coverage=st.floats(0.0, 1.0),
    aspiration=st.floats(0.01, 1.0),
    enrolled=st.booleans(),
    impulsivity=st.floats(0.0, 1.0),
    horizon=st.floats(0.0, 12.0),
    seed=st.integers(0, 2**32 - 1),
)
def test_the_witness_enrols_when_the_coverage_reaches_its_aspiration(
    coverage: float,
    aspiration: float,
    enrolled: bool,
    impulsivity: float,
    horizon: float,
    seed: int,
) -> None:
    """« Inscription si le coût passe dans le palier éducation du gabarit » (v1.0 SM10), quels
    que soient l'inscription actuelle et les tirages, dès que les deux options sont évaluées.
    L'égalité au dernier chiffre près est écartée : le satisficing prend la moyenne pondérée des
    mois projetés, qui arrondit une valeur constante."""
    assume(not math.isclose(coverage, aspiration, rel_tol=1e-12))
    problem = domains.enrollment_problem(
        _menu(coverage, enrolled=enrolled), aspiration=ASPIRATION | {E: aspiration}
    )
    profile = replace(WHOLE_CATALOGUE, planning_horizon=horizon, impulsivity=impulsivity)
    decision = satisfice(problem, profile, np.random.default_rng(seed))
    if coverage >= aspiration:
        assert (decision.choice, decision.reason) == (ENROLL, "threshold")
    else:
        assert (decision.choice, decision.reason) == (NOT_ENROLL, "fallback")


def test_the_witness_criteria_and_its_most_gratifying_option() -> None:
    problem = domains.enrollment_problem(_menu(0.4), aspiration=ASPIRATION)
    assert [(c.name, c.threshold) for c in problem.criteria] == [("cost", 0.8), ("studies", 1.0)]
    assert problem.evaluate(ENROLL, 2) == [(0.4, 1.0), (0.4, 1.0)]
    assert problem.evaluate(NOT_ENROLL, 1) == [(1.0, 0.0)]
    assert problem.most_gratifying == (ENROLL.value,)


def _percept() -> Percept:
    return Percept(
        step=8,
        person_id=HEAD,
        age_years=48.0,
        is_head=True,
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
        ration_ratio=1.0,
        requirements={F: q(1000), OTHER: q(500)},
        price_index=1.0,
        budget=q(600000),
        budget_tight=False,
        household_debt=q(0),
    )


@pytest.mark.parametrize("enrolled", [True, False])
def test_the_status_quo_of_the_witness_is_the_enrolment_of_the_member(enrolled: bool) -> None:
    """Le statu quo est lu dans la situation et évalué en premier ; le témoin n'en garde rien, et
    sa trace nomme le membre concerné."""
    traces: list[MindTrace] = []
    mind = RuleMind(
        rng=np.random.default_rng(0),
        aspiration=ASPIRATION,
        settings=RuleMindSettings.from_config(CONFIG),
        trace_sink=traces.append,
    )
    before = dict(mind.status_quo)
    scaffold = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version).at(48.0)
    situation = EnrollmentSituation(_percept(), scaffold, _menu(0.0, enrolled=enrolled), (), None)
    plan = mind.deliberate(situation)
    assert plan.action == EnrollmentAction(kind="enrollment", member=CHILD, option=NOT_ENROLL)
    (trace,) = traces
    assert (trace.person_id, trace.domain, trace.member) == (HEAD, DecisionDomain.ENROLLMENT, CHILD)
    current = ENROLL if enrolled else NOT_ENROLL
    assert trace.detail["status_quo"] == current.value
    evaluated = trace.detail["evaluated"]
    assert isinstance(evaluated, tuple) and evaluated[0]["label"] == current.value
    assert mind.status_quo == before
