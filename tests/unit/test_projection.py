"""Projection des options de référence de l'allocation (ODD v2 SM13 ; v1.0 SM10 ; J53, J54,
J85 ; T-125).

Critères d'acceptation :
- le mois 0 d'une option est ce que l'exécuteur écrit si le chef la choisit et accorde les
  niveaux demandés ;
- chaque option de référence porte, pour chaque mois de l'horizon, les grandeurs des critères C1
  à C5, sans leurs seuils ;
- changer la mécanique d'allocation du monde change les projections et la décision du témoin,
  sans toucher à ``baseline/``.
"""

import asyncio
import math
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any, get_args

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR, REFERENCE_STRUCTURES, reference_structure, shown

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.loader import load_config
from family_abm.config.schemas import ReferenceOption
from family_abm.core.errors import DecisionError
from family_abm.core.types import NeedKind, Sector, Status, q
from family_abm.minds.mind import AllocationSituation
from family_abm.minds.traces import MindTrace
from family_abm.protocol.actions import (
    DemandAction,
    DemandLevel,
    EducationPriority,
    ProrataStructure,
)
from family_abm.protocol.plans import Trigger, TriggerKind
from family_abm.world import allocation, projection
from family_abm.world.allocation import (
    AllocationParams,
    FinancialConditions,
    Funding,
    HouseholdFinances,
    MemberDemand,
    tiers,
)
from family_abm.world.perception import AllocationView, OptionOutlook, Percept, RequestView

F, E, OTHER = NeedKind.FOOD, NeedKind.EDUCATION, NeedKind.OTHER
CONFIG = load_config(CONFIG_DIR)
OPTIONS = CONFIG.household.allocation.reference_options
PARAMS = AllocationParams(extra_repayment_share=0.1, savings_reserve_share=0.2, min_repayment=0.05)
CONDITIONS = FinancialConditions(
    debt_rate=0.01, asset_rate=0.0, cash_buffer_months=1.0, params=PARAMS
)
HEAD, TEEN, CHILD = "h0000-p0", "h0000-p3", "h0000-p4"
G1, G5, G6 = (REFERENCE_STRUCTURES[f"{kind}/younger_first"] for kind in ("G1", "G5", "G6"))
KINDS = ("G1", "G2", "G3", "G4", "G5", "G6")


def _demand(
    pid: str, age: float, food: int, vital: int, educ: int = 0, other: int = 0
) -> MemberDemand:
    amounts = {F: q(food), OTHER: q(other)}
    if educ:
        amounts[E] = q(educ)
    return MemberDemand(pid, age, amounts, {F: q(vital)})


DEMANDS = (
    _demand(HEAD, 40, food=1000, vital=600, other=500),
    _demand(TEEN, 15, food=800, vital=480, educ=300, other=200),
    _demand(CHILD, 8, food=600, vital=360, educ=200, other=100),
)  # vital 1 440, éducation 500, reste 1 760 : total 3 700
NORM = DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.NORM)


def _view(
    demands: Sequence[MemberDemand] = DEMANDS, *, income: int = 1000, **finances: int
) -> AllocationView:
    stocks = {
        "cash": 1500,
        "assets": 0,
        "debt": 0,
        "arrears": 0,
        "interest_due": 0,
        "credit_limit": 100000,
    } | finances
    return AllocationView(
        finances=HouseholdFinances(**{name: q(value) for name, value in stocks.items()}),
        income=q(income),
        housing=q(0),
        reference_spending=q(3700),
        requests=tuple(RequestView(NORM, demand) for demand in demands),
        members=(),
    )


def _head(requirements: dict[NeedKind, Decimal] | None = None) -> Percept:
    return Percept(
        step=0,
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
        requirements={F: q(1000), OTHER: q(500), E: q(0)} if requirements is None else requirements,
        price_index=1.0,
        budget=q(1500),
        budget_tight=None,
        household_debt=q(0),
    )


def _project(
    structure: Any,
    view: AllocationView,
    months: int,
    conditions: FinancialConditions = CONDITIONS,
) -> list[projection.MonthOutcome]:
    demands = [request.demand for request in view.requests]
    return projection.project(structure, tiers(demands), view, conditions, months)


def _outlooks(
    view: AllocationView, months: int = 3, options: Sequence[ReferenceOption] = OPTIONS
) -> dict[str, OptionOutlook]:
    outlooks = projection.option_outlooks(
        options, _head(), view, CONDITIONS, months=months, debt_income_months=12
    )
    assert [o.option_id for o in outlooks] == [o.id for o in options]  # ordre de la configuration
    return {o.option_id: o for o in outlooks}


# --- le calcul du monde rejoué sur l'horizon


def test_month_zero_of_the_projection_is_the_executed_plan() -> None:
    month0 = _project(G1, _view(), 3)[0]
    funding = Funding(q(1500), q(0), q(100000), q(0), q(0))
    assert month0.plan == allocation.allocate(G1, DEMANDS, funding, PARAMS)


def test_each_projected_month_closes_like_the_real_one() -> None:
    """Trois mois calculés à la main (SM9). Le mois 0 paie 3 700 de demandes et 140 de service
    (40 d'intérêts dus et 5 % de 2 000) : il reste 1 160. À la clôture, les actifs rapportent 2 %,
    la dette 1 % d'intérêts, dus le mois suivant, et la trésorerie au-delà de 370 (0,1 mois de
    dépense) va aux actifs. Chaque mois suivant encaisse 4 000."""
    conditions = replace(CONDITIONS, asset_rate=0.02, cash_buffer_months=0.1)
    view = _view(cash=5000, assets=1000, debt=2000, interest_due=40, income=4000)
    months = _project(G1, view, 3, conditions)
    assert [m.plan.service_paid for m in months] == [q("140"), q("112.53"), q("106.85")]
    assert [m.debt for m in months] == [q("1878.60"), q("1783.73"), q("1693.65")]
    assert [m.reserves for m in months] == [q("2160"), q("2367.47"), q("2596.82")]


def test_unpaid_service_accumulates_in_arrears() -> None:
    """Sans ressources ni crédit : 100 impayés (5 % de 2 000), puis 121 (20 d'intérêts et 5 %
    de 2 020), en plus des 10 d'arriérés."""
    view = _view(cash=0, debt=2000, arrears=10, income=0, credit_limit=0)
    assert [m.arrears for m in _project(G1, view, 2)] == [q(110), q(231)]


def test_repeated_borrowing_raises_projected_debt() -> None:
    """J53 : l'option rejouée sur l'horizon fait apparaître l'endettement cumulé."""
    debts = [m.debt for m in _project(G5, _view(cash=0), 6)]
    assert debts == sorted(debts) and debts[-1] > debts[0] > 0


def test_reserves_count_cash_and_assets() -> None:
    """J54 : le coussin de C5 = trésorerie résiduelle + actifs."""
    view = _view(cash=5000, assets=1000)
    paid = _project(G1, view, 1)[0]
    assert paid.reserves == q(5000 - 3700 + 1000)
    saving = _project(G6, view, 1)[0]
    assert saving.reserves == paid.reserves  # l'épargne réservée reste dans le coussin


@given(
    st.sampled_from(KINDS),
    st.integers(0, 6000),
    st.integers(0, 3000),
    st.integers(0, 4000),
    st.integers(0, 3000),
    st.integers(0, 3000),
)
def test_projection_keeps_stocks_signed_and_borrowing_within_limit(
    kind: str, cash: int, assets: int, debt: int, limit: int, income: int
) -> None:
    view = _view(cash=cash, assets=assets, debt=debt, credit_limit=limit, income=income)
    opening = q(debt)
    for month in _project(reference_structure(kind, "younger_first"), view, 6):
        plan = month.plan
        assert min(plan.cash_left, plan.withdrawal, plan.borrowing, plan.service_paid) >= 0
        assert month.debt >= 0 and 0 <= month.arrears <= month.debt
        if plan.borrowing > 0:  # l'emprunt de l'option ne dépasse jamais le plafond
            assert plan.borrowing <= max(q(0), q(limit) - opening)
        opening = month.debt


# --- les grandeurs des critères


def test_outlooks_carry_the_quantities_of_the_criteria() -> None:
    """Trésorerie 1 690 = vital 1 440 + 250 : l'éducation du plus jeune (200) puis 50 du second
    (300) ; rien pour le reste, donc le chef n'a que sa part vitale."""
    month = _outlooks(_view(cash=1690))["G1/younger_first"].months[0]
    assert dict(month.vital) == {HEAD: 1.0, TEEN: 1.0, CHILD: 1.0}
    assert month.schooling == 0.5
    assert dict(month.head_needs) == {F: 0.6, OTHER: 0.0}  # sans l'exigence nulle (ÉDUC)
    assert month.debt_to_income == 0.0 and month.reserve_months == 0.0


def test_outlooks_measure_debt_in_years_of_income_and_reserves_in_months_of_spending() -> None:
    view = _view(cash=5000, debt=6000, assets=740)
    month = _outlooks(view, months=1)["G1/younger_first"].months[0]
    outcome = _project(G1, view, 1)[0]
    assert month.debt_to_income == float(outcome.debt / q(12 * 1000))
    assert month.reserve_months == float(outcome.reserves / q(3700))


def test_a_debt_without_income_is_infinite() -> None:
    month = _outlooks(_view(debt=100, income=0), months=1)["G1/younger_first"].months[0]
    assert month.debt_to_income == math.inf


@pytest.mark.parametrize("cash", [Decimal("1080.77"), Decimal("1085.18"), Decimal("4000.00")])
def test_one_pupil_gives_the_same_outlook_whatever_the_priority(cash: Decimal) -> None:
    """J108 (1) : avec un seul élève, les projections des trois priorités sont identiques, et
    le prompt n'en montre qu'une (J95 (4)) ; 1 080,77 donnait un centime d'écart avant T-133."""
    demands = (
        _demand(HEAD, 40, food=1000, vital=600, other=500),
        _demand(TEEN, 15, food=800, vital=480, educ=5045, other=200),
    )
    outlooks = _outlooks(_view(demands, cash=cash))
    for kind in ("G1", "G4", "G5", "G6"):
        first, *others = (outlooks[f"{kind}/{p}"].months for p in get_args(EducationPriority))
        assert all(months == first for months in others), kind


def test_vital_coverage_names_only_members_with_a_vital_demand() -> None:
    demands = (*DEMANDS, _demand("h0000-p5", 1, food=0, vital=0))
    months = _outlooks(_view(demands, cash=720, credit_limit=0), months=1)[
        "G1/younger_first"
    ].months
    assert dict(months[0].vital) == {HEAD: 0.5, TEEN: 0.5, CHILD: 0.5}


def test_vital_coverage_adds_up_the_vital_needs_of_a_sick_member() -> None:
    """Un malade a deux besoins vitaux. Au prorata (770 pour 1 100), il reçoit 700 d'ALIM, dont
    600 vitaux, et 70 de SANTÉ sur 100 : l'excédent d'ALIM ne compense pas la SANTÉ."""
    health = NeedKind.HEALTH
    sick = MemberDemand(HEAD, 40, {F: q(1000), health: q(100)}, {F: q(600), health: q(100)})
    month = _outlooks(_view([sick], cash=770, credit_limit=0), months=1)["G3"].months[0]
    assert dict(month.vital) == {HEAD: float(Decimal(670) / Decimal(700))}


def test_schooling_is_covered_when_nobody_asks_for_it() -> None:
    demands = [_demand(HEAD, 40, food=1000, vital=600)]
    months = {
        m for o in _outlooks(_view(demands, cash=0)).values() for m in [o.months[0].schooling]
    }
    assert months == {1.0}


def test_the_head_need_is_at_most_fully_covered() -> None:
    """Le chef demande et reçoit 1 200 pour une exigence de 1 000 : la part couverte vaut 1."""
    demands = [_demand(HEAD, 40, food=1200, vital=600, other=500)]
    month = _outlooks(_view(demands, cash=5000), months=1)["G1/younger_first"].months[0]
    assert dict(month.head_needs) == {F: 1.0, OTHER: 1.0}


def test_school_priorities_are_told_apart_pupil_by_pupil() -> None:
    """C2 lit la part totale des coûts d'éducation couverte : 250 pour 500 demandés (300 pour
    l'adolescent, 200 pour l'enfant), quel que soit l'élève servi. La part de chaque élève,
    remise aux deux esprits, dit ce que change la priorité scolaire (choix de l'auteur, J88)."""
    outlooks = _outlooks(_view(cash=1690, credit_limit=0), months=1)
    months = {p: outlooks[f"G1/{p}"].months[0] for p in get_args(EducationPriority)}
    assert {month.schooling for month in months.values()} == {0.5}
    shares = {p: dict(month.schooling_by_member) for p, month in months.items()}
    assert shares == {
        "younger_first": {TEEN: pytest.approx(50 / 300), CHILD: 1.0},
        "eldest_first": {TEEN: pytest.approx(250 / 300), CHILD: 0.0},
        "proportional": {TEEN: pytest.approx(0.5), CHILD: pytest.approx(0.5)},
    }
    others = [replace(month, schooling_by_member={}) for month in months.values()]
    assert others[0] == others[1]  # le reste ne les distingue pas


def test_a_household_without_pupil_has_no_share_by_pupil() -> None:
    demands = [_demand(HEAD, 40, food=1000, vital=600)]
    for outlook in _outlooks(_view(demands, cash=0)).values():
        assert dict(outlook.months[0].schooling_by_member) == {}


def test_every_option_covers_the_horizon() -> None:
    outlooks = _outlooks(_view(), months=4)
    assert {len(o.months) for o in outlooks.values()} == {4}


def test_outlooks_are_read_only() -> None:
    month = _outlooks(_view(), months=1)["G1/younger_first"].months[0]
    with pytest.raises(TypeError):
        month.vital[HEAD] = 0.0  # type: ignore[index]
    with pytest.raises(TypeError):
        month.head_needs[F] = 0.0  # type: ignore[index]
    with pytest.raises(TypeError):
        month.schooling_by_member[CHILD] = 0.0  # type: ignore[index]


# --- le témoin suit la mécanique du monde


def _choices(view: AllocationView) -> list[MindTrace]:
    """Allocation du témoin pour chaque liste de quatre options consécutives, sur les projections
    du monde."""
    traces: list[MindTrace] = []
    scaffold = ProfileSchedule(CONFIG.profile_schedule, CONFIG.model.version).at(48.0)
    horizon = scaffold["planning_horizon"]
    assert horizon is not None
    outlooks = projection.option_outlooks(
        OPTIONS,
        _head(),
        view,
        CONDITIONS,
        months=scaffold.projected_months,
        debt_income_months=CONFIG.household.allocation.debt_income_months,
    )
    for start in range(len(outlooks)):
        examined = tuple((outlooks * 2)[start : start + 4])
        mind = RuleMind(
            aspiration=dict.fromkeys(NeedKind, 0.8),
            settings=RuleMindSettings.from_config(CONFIG),
            trace_sink=traces.append,
        )
        asyncio.run(
            mind.deliberate(
                AllocationSituation(
                    percept=_head(),
                    horizon=horizon,
                    presented=shown(*(outlook.option_id for outlook in examined)),
                    free_structure=False,
                    view=view,
                    conditions=CONDITIONS,
                    outlooks=examined,
                    triggers=(Trigger(kind=TriggerKind.NO_PLAN),),
                    plan=None,
                )
            )
        )
    return traces


def test_a_change_in_the_world_mechanics_reaches_the_witness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un monde qui exécuterait toute structure au prorata : l'exécuteur et les projections
    changent ensemble, et le témoin choisit autrement, sur les mêmes listes."""
    view = _view(cash=2500, income=2500)
    before, choices = _outlooks(view), _choices(view)
    execute = allocation.allocate

    def always_prorata(structure: Any, *args: Any) -> allocation.AllocationPlan:
        return execute(ProrataStructure(tiering="prorata"), *args)

    monkeypatch.setattr(allocation, "allocate", always_prorata)
    after, changed = _outlooks(view), _choices(view)
    assert after["G3"] == before["G3"]
    assert after["G1/younger_first"].months == before["G3"].months
    assert after["G1/younger_first"].months != before["G1/younger_first"].months
    assert [t.detail["presented"] for t in changed] == [t.detail["presented"] for t in choices]
    assert [t.label for t in changed] != [t.label for t in choices]


def test_the_witness_refuses_outlooks_that_miss_its_horizon() -> None:
    problem = domains.allocation_problem(
        tuple(_outlooks(_view(), months=3).values()),
        where="h0000-p0 au pas 7",
        head_aspiration=dict.fromkeys(NeedKind, 0.8),
        preferences=RuleMindSettings.from_config(CONFIG).allocation,
    )
    assert len(problem.evaluate(problem.options[0], 3)) == 3
    with pytest.raises(DecisionError, match="h0000-p0 au pas 7 .* projetée sur 3 mois"):
        problem.evaluate(problem.options[0], 4)
