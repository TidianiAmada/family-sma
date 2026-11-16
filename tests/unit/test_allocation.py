"""Gabarits d'allocation, créances et projection du chef (ODD SM10, SM12 ; J53, J54)."""

from dataclasses import replace
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.core.types import NeedKind, q
from family_abm.economy import allocation
from family_abm.economy.allocation import (
    AllocationPlan,
    Funding,
    MemberDemand,
    Outlook,
    Template,
    TemplateKind,
    TemplateParams,
)

F, E, OTHER = NeedKind.FOOD, NeedKind.EDUCATION, NeedKind.OTHER
PARAMS = TemplateParams(extra_repayment_share=0.1, savings_reserve_share=0.2)
ZERO = Decimal(0)


def _demand(
    pid: str, age: float, food: int, vital: int, educ: int = 0, other: int = 0
) -> MemberDemand:
    amounts = {F: q(food), OTHER: q(other)}
    if educ:
        amounts[E] = q(educ)
    return MemberDemand(pid, age, amounts, {F: q(vital)})


DEMANDS = (
    _demand("parent", 40, food=1000, vital=600, other=500),
    _demand("teen", 15, food=800, vital=480, educ=300, other=200),
    _demand("child", 8, food=600, vital=360, educ=200, other=100),
)  # vital 1 440, éducation 500, reste 1 760 : total 3 700


def _funding(cash: int, assets: int = 0, room: int = 0, debt: int = 0, due: int = 0) -> Funding:
    return Funding(q(cash), q(assets), q(room), q(debt), q(due))


def _apply(kind: TemplateKind, funding: Funding, priority: str = "younger_first") -> AllocationPlan:
    return allocation.apply_template(Template(kind, priority), DEMANDS, funding, PARAMS)  # type: ignore[arg-type]


def _total(plan: AllocationPlan) -> Decimal:
    return sum((plan.granted(pid) for pid in plan.grants), ZERO)


def test_catalogue_declines_each_template_by_priority() -> None:
    templates = allocation.catalogue(("younger_first", "eldest_first", "proportional"))
    assert len(templates) == 18 and len({t.label for t in templates}) == 18
    assert templates[0].label == "G1/younger_first"


def test_ample_resources_cover_every_demand() -> None:
    plan = _apply(TemplateKind.TIERS, _funding(5000))
    assert plan.grants["teen"] == {F: q(800), OTHER: q(200), E: q(300)}
    assert _total(plan) == q(3700) and plan.cash_left == q(1300)


def test_tiers_vital_then_education_by_priority_then_rest() -> None:
    plan = _apply(TemplateKind.TIERS, _funding(1440 + 250))
    assert plan.grants["child"][E] == q(200)  # cadet d'abord
    assert plan.grants["teen"][E] == q(50)
    assert plan.grants["parent"] == {F: q(600)}  # vital seul, rien pour le reste
    eldest = _apply(TemplateKind.TIERS, _funding(1440 + 250), "eldest_first")
    assert (eldest.grants["teen"][E], eldest.grants["child"].get(E, ZERO)) == (q(250), ZERO)
    shared = _apply(TemplateKind.TIERS, _funding(1440 + 250), "proportional")
    assert (shared.grants["teen"][E], shared.grants["child"][E]) == (q(150), q(100))


def test_vital_is_financed_by_assets_then_borrowing_then_prorata() -> None:
    plan = _apply(TemplateKind.TIERS, _funding(1000, assets=300, room=100))
    assert (plan.withdrawal, plan.borrowing) == (q(300), q(100))
    assert _total(plan) == q(1400)  # 1 440 demandés : vital au prorata, à 40 près
    assert plan.grants["parent"][F] == q("583.33")
    no_borrow_for_rest = _apply(TemplateKind.TIERS, _funding(2000, assets=500, room=500))
    assert (no_borrow_for_rest.withdrawal, no_borrow_for_rest.borrowing) == (ZERO, ZERO)


def test_debt_service_comes_after_the_vital() -> None:
    """J54 : le vital passe avant le service de la dette ; l'impayé va aux arriérés."""
    tight = _apply(TemplateKind.TIERS, _funding(1500, debt=1000, due=200))
    assert (tight.service_paid, _total(tight) - q(1440)) == (q(60), ZERO)
    assert allocation.next_arrears(q(0), q(200), tight, q(940)) == q(140)
    ample = _apply(TemplateKind.TIERS, _funding(5000, debt=1000, due=200))
    assert ample.service_paid == q(200) and _total(ample) == q(3700)


def test_vital_prorata_puts_education_in_the_rest() -> None:
    plan = _apply(TemplateKind.VITAL_PRORATA, _funding(1440 + 240))
    assert plan.grants["teen"][E] == q(
        "31.85"
    )  # 300 × 240 / 2 260 (reste + éducation), arrondi bas


def test_prorata_reduces_every_demand_by_one_factor() -> None:
    plan = _apply(TemplateKind.PRORATA, _funding(1850))
    assert plan.grants["parent"] == {F: q(500), OTHER: q(250)}  # facteur 1/2 ; vital couvert
    serviced = _apply(TemplateKind.PRORATA, _funding(4000, debt=500, due=100))
    assert serviced.service_paid == q(100)  # sur ce qui reste une fois tout accordé


def test_prorata_tops_up_the_vital_with_assets_then_borrowing() -> None:
    """J55 : G3 répartit la trésorerie au prorata, puis complète le vital manquant par les
    actifs puis l'emprunt ; l'emprunt ne finance que le vital."""
    plan = _apply(TemplateKind.PRORATA, _funding(1000, assets=100, room=10000, due=50))
    for d in DEMANDS:
        assert plan.grants[d.person_id][F] >= d.vital[F]  # vital complété
    assert plan.withdrawal == q(100) and plan.borrowing > 0
    assert plan.withdrawal + plan.borrowing < q(1440)  # seulement le manque de vital
    assert plan.service_paid == 0


def test_deleverage_repays_extra_after_service() -> None:
    plan = _apply(TemplateKind.DELEVERAGE, _funding(5000, debt=1000, due=100))
    assert (plan.service_paid, plan.extra_repayment) == (q(100), q(90))  # 10 % de 900


def test_borrow_template_finances_education() -> None:
    plan = _apply(TemplateKind.BORROW, _funding(1440, room=1000))
    assert plan.borrowing == q(500)
    assert plan.grants["teen"][E] == q(300) and plan.grants["child"][E] == q(200)
    assert _apply(TemplateKind.TIERS, _funding(1440, room=1000)).borrowing == ZERO


def test_save_template_reserves_before_the_rest() -> None:
    plan = _apply(TemplateKind.SAVE, _funding(3000))
    assert plan.savings == q(600)  # 20 % de R
    assert _total(plan) + plan.cash_left == q(2400)  # 3 000 − 600 ; arrondis au centime inférieur


DEMAND_LISTS = st.lists(
    st.tuples(
        st.integers(0, 5000), st.integers(0, 5000), st.integers(0, 3000), st.integers(0, 2000)
    ),
    min_size=1,
    max_size=6,
)


@given(
    DEMAND_LISTS,
    st.sampled_from(list(TemplateKind)),
    st.sampled_from(["younger_first", "eldest_first", "proportional"]),
    st.integers(0, 20000),
    st.integers(0, 5000),
    st.integers(0, 5000),
    st.integers(0, 3000),
)
def test_every_template_is_executable_and_conserves_money(
    raw: list[tuple[int, int, int, int]],
    kind: TemplateKind,
    priority: str,
    cash: int,
    assets: int,
    room: int,
    due: int,
) -> None:
    demands = [
        MemberDemand(
            f"p{i}",
            float(i * 7),
            {F: q(food), E: q(educ), OTHER: q(other)},
            {F: q(min(vital, food))},
        )
        for i, (food, vital, educ, other) in enumerate(raw)
    ]
    funding = _funding(cash, assets, room, debt=due * 4, due=due)
    plan = allocation.apply_template(Template(kind, priority), demands, funding, PARAMS)  # type: ignore[arg-type]
    granted = _total(plan)
    outflows = granted + plan.service_paid + plan.extra_repayment + plan.savings + plan.cash_left
    assert outflows == funding.cash + plan.withdrawal + plan.borrowing  # rien ne se crée
    assert min(plan.cash_left, plan.withdrawal, plan.borrowing, plan.service_paid) >= 0
    assert plan.withdrawal <= funding.assets and plan.borrowing <= funding.borrowing_room
    for d in demands:
        for need, amount in plan.grants.get(d.person_id, {}).items():
            assert 0 <= amount <= d.amounts[need]


def test_housing_is_financed_like_the_vital() -> None:
    claim = allocation.settle_housing(
        cash=q(100), assets=q(50), debt=q(0), housing=q(300), credit_limit=q(100)
    )
    assert (claim.withdrawal, claim.borrowing, claim.paid) == (q(50), q(100), q(250))


def test_service_due_is_interest_plus_minimum_repayment() -> None:
    assert allocation.service_due(q(1000), q(15), 0.05) == q(65)
    assert allocation.service_due(q(10), q(15), 0.05) == q(10)  # borné par la dette


BASE_OUTLOOK = Outlook(
    cash=q(1500),
    assets=q(0),
    debt=q(0),
    arrears=q(0),
    interest_due=q(0),
    credit_limit=q(100000),
    income=q(1000),
    housing=q(0),
    reference_spending=q(3700),
    debt_rate=0.01,
    asset_rate=0.0,
    min_repayment=0.05,
    cash_buffer_months=1.0,
)
G1 = Template(TemplateKind.TIERS, "younger_first")


def test_month_zero_of_the_projection_is_the_executed_plan() -> None:
    month0 = allocation.project(G1, DEMANDS, BASE_OUTLOOK, PARAMS, 3)[0]
    direct = _apply(TemplateKind.TIERS, _funding(1500, room=100000))
    assert month0.plan == direct


def test_repeated_borrowing_raises_projected_debt() -> None:
    """J53 : le gabarit rejoué sur l'horizon fait apparaître l'endettement cumulé."""
    outlook = replace(BASE_OUTLOOK, cash=q(0))
    months = allocation.project(
        Template(TemplateKind.BORROW, "younger_first"), DEMANDS, outlook, PARAMS, 6
    )
    debts = [m.debt for m in months]
    assert debts == sorted(debts) and debts[-1] > debts[0] > 0


def test_reserves_count_cash_and_assets() -> None:
    """J54 : le coussin de C5 = trésorerie résiduelle + actifs ; G6 l'accroît."""
    outlook = replace(BASE_OUTLOOK, cash=q(5000), assets=q(1000))
    tiers = allocation.project(G1, DEMANDS, outlook, PARAMS, 1)[0]
    assert tiers.reserves == q(5000 - 3700 + 1000)
    saving = allocation.project(
        Template(TemplateKind.SAVE, "younger_first"), DEMANDS, outlook, PARAMS, 1
    )[0]
    assert saving.reserves == tiers.reserves  # l'épargne réservée reste dans le coussin


@pytest.mark.parametrize("arrears", [0, 50])
def test_arrears_are_reduced_by_extra_repayment_and_bounded_by_debt(arrears: int) -> None:
    plan = AllocationPlan(grants={}, service_paid=q(30), extra_repayment=q(40))
    assert allocation.next_arrears(q(arrears), q(100), plan, q(1000)) == q(max(0, arrears + 30))
    assert allocation.next_arrears(q(arrears), q(100), plan, q(10)) == q(min(10, arrears + 30))


@given(
    st.sampled_from(list(TemplateKind)),
    st.integers(0, 6000),
    st.integers(0, 3000),
    st.integers(0, 4000),
    st.integers(0, 3000),
    st.integers(0, 3000),
)
def test_projection_keeps_stocks_signed_and_borrowing_within_limit(
    kind: TemplateKind, cash: int, assets: int, debt: int, limit: int, income: int
) -> None:
    outlook = replace(
        BASE_OUTLOOK,
        cash=q(cash),
        assets=q(assets),
        debt=q(debt),
        credit_limit=q(limit),
        income=q(income),
    )
    opening = q(debt)
    for month in allocation.project(Template(kind, "younger_first"), DEMANDS, outlook, PARAMS, 6):
        plan = month.plan
        assert min(plan.cash_left, plan.withdrawal, plan.borrowing, plan.service_paid) >= 0
        assert month.debt >= 0 and 0 <= month.arrears <= month.debt
        if plan.borrowing > 0:  # l'emprunt du gabarit ne dépasse jamais le plafond
            assert plan.borrowing <= max(q(0), q(limit) - opening)
        opening = month.debt
