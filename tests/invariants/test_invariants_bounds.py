"""Bornes exactes et branches de chaque invariant, par appel direct (T-013, 10 §12).

Une faute de 0,01 FCFA fait échouer les invariants exacts ; les identités NTA passent à ε
exactement et échouent juste au-delà, dans les deux sens.
"""

from dataclasses import replace
from decimal import Decimal

import pytest
from tests.invariants.test_invariants_injection import _clean_records

from family_abm.agents.allocation import AllocationResult
from family_abm.core.errors import InvariantViolation
from family_abm.core.types import ActionKind, DemandStatus, NeedKind, Tier, q
from family_abm.decision.engine import Allocation, Demand
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import LedgerEntry
from family_abm.nta.invariants import (
    check_inv_04,
    check_inv_05,
    check_inv_06,
    check_inv_07,
    check_inv_08,
    check_inv_09,
    check_inv_10,
    check_inv_11,
    check_inv_12,
)

D = Decimal
H = "h0000"
A, B = f"{H}-p0", f"{H}-p1"
CENT = D("0.01")
JUST_OVER = D("0.011")
POT = AccountId(AccountKind.HOUSEHOLD_POT, H)
SAVINGS = AccountId(AccountKind.HOUSEHOLD_SAVINGS, H)
LOAN = AccountId(AccountKind.HOUSEHOLD_LOAN, H)
MARKET = AccountId(AccountKind.MARKET, None)
GOV = AccountId(AccountKind.GOV, None)
EMPLOYER = AccountId(AccountKind.EMPLOYER, None)
WALLET = AccountId(AccountKind.PERSON_WALLET, A)


def expect(inv_id: str, call: object, *args: object) -> InvariantViolation:
    with pytest.raises(InvariantViolation) as caught:
        call(*args)  # type: ignore[operator]
    assert caught.value.inv_id == inv_id
    return caught.value


@pytest.fixture(scope="module")
def records() -> list:
    return _clean_records()


def _first_changed(rows: list, **changes: Decimal) -> list:
    return [replace(rows[0], **changes), *rows[1:]]


@pytest.mark.parametrize("sign", [1, -1])
def test_inv_04_boundary(records: list, sign: int) -> None:
    check_inv_04(_first_changed(records, residual=sign * CENT))
    expect("INV-04", check_inv_04, _first_changed(records, residual=sign * JUST_OVER))


@pytest.mark.parametrize("sign", [1, -1])
def test_inv_05_boundary(records: list, sign: int) -> None:
    base = records[0].tau_in_intra
    check_inv_05(0, H, _first_changed(records, tau_in_intra=base + sign * CENT))
    tampered = _first_changed(records, tau_in_intra=base + sign * JUST_OVER)
    assert A in expect("INV-05", check_inv_05, 0, H, tampered).detail


@pytest.mark.parametrize("sign", [1, -1])
def test_inv_06_boundary(records: list, sign: int) -> None:
    base = records[0].s
    check_inv_06(0, H, _first_changed(records, s=base + sign * CENT))
    tampered = _first_changed(records, s=base + sign * JUST_OVER)
    assert "ΣYl" in expect("INV-06", check_inv_06, 0, H, tampered).detail


def test_inv_06_counts_inter_household_transfers(records: list) -> None:
    received = _first_changed(records, tau_in_inter=D(5))
    expect("INV-06", check_inv_06, 0, H, received)
    balanced = _first_changed(records, tau_in_inter=D(5), s=records[0].s + 5)
    check_inv_06(0, H, balanced)


@pytest.mark.parametrize("sign", [1, -1])
def test_inv_11_boundary(records: list, sign: int) -> None:
    base = records[0].tau_net_imputed
    check_inv_11(0, H, _first_changed(records, tau_net_imputed=base + sign * CENT))
    tampered = _first_changed(records, tau_net_imputed=base + sign * JUST_OVER)
    assert A in expect("INV-11", check_inv_11, 0, H, tampered).detail


def _consumption(need: NeedKind | None, beneficiary: str | None) -> LedgerEntry:
    return LedgerEntry(
        0, 0, H, POT, MARKET, q(1), FlowCategory.PRIVATE_CONSUMPTION, need, beneficiary
    )


def test_inv_08_branches() -> None:
    check_inv_08(0, H, [_consumption(NeedKind.FOOD, A)], [A])
    expect("INV-08", check_inv_08, 0, H, [_consumption(None, A)], [A])
    expect("INV-08", check_inv_08, 0, H, [_consumption(NeedKind.FOOD, None)], [A])
    expect("INV-08", check_inv_08, 0, H, [_consumption(NeedKind.FOOD, B)], [A])
    inkind = LedgerEntry(0, 0, H, GOV, MARKET, q(1), FlowCategory.PUBLIC_INKIND, None, A)
    expect("INV-08", check_inv_08, 0, H, [inkind], [A])
    labor = LedgerEntry(0, 0, H, EMPLOYER, WALLET, q(1), FlowCategory.LABOR_INCOME)
    check_inv_08(0, H, [labor], [A])


def test_inv_10_tolerance() -> None:
    weights = {A: 1.0}
    check_inv_10(0, H, {A: 0.5, B: 0.5 + 0.5e-12}, weights)
    expect("INV-10", check_inv_10, 0, H, {A: 0.5, B: 0.5 + 2e-12}, weights)
    check_inv_10(0, H, {A: 1.0}, {A: 0.5, B: 0.5 + 0.5e-12})
    expect("INV-10", check_inv_10, 0, H, {A: 1.0}, {A: 0.5, B: 0.5 + 2e-12})


@pytest.mark.parametrize(
    ("ownership", "weights"),
    [
        ({A: float("nan")}, {A: 1.0}),
        ({A: 1.0}, {A: float("nan")}),
    ],
)
def test_inv_10_nan_fails(ownership: dict, weights: dict) -> None:
    expect("INV-10", check_inv_10, 0, H, ownership, weights)


def test_inv_12_members_and_boundaries() -> None:
    entries = [
        LedgerEntry(0, 0, H, EMPLOYER, WALLET, q(100), FlowCategory.LABOR_INCOME),
        _consumption(NeedKind.FOOD, B),
    ]
    good = {A: (D(0), D(100)), B: (D(1), D(0))}
    check_inv_12(0, H, entries, [A, B], good)
    assert B in expect("INV-12", check_inv_12, 0, H, entries, [A, B], {A: good[A]}).detail
    for sign in (1, -1):
        check_inv_12(0, H, entries, [A, B], {**good, A: (D(0), D(100) + sign * CENT)})
        check_inv_12(0, H, entries, [A, B], {**good, B: (D(1) + sign * CENT, D(0))})
        over_yl = {**good, A: (D(0), D(100) + sign * JUST_OVER)}
        over_cf = {**good, B: (D(1) + sign * JUST_OVER, D(0))}
        expect("INV-12", check_inv_12, 0, H, entries, [A, B], over_yl)
        expect("INV-12", check_inv_12, 0, H, entries, [A, B], over_cf)


# --- INV-09 : pot avant financement 100, épargne 50, dette 30, plafond 40


def _demand(key: str, amount: int, tier: Tier, *, divisible: bool = True) -> Demand:
    return Demand(
        demand_id=key,
        person_id=A,
        need=None if tier is Tier.SAVING else NeedKind.FOOD,
        tier=tier,
        amount_requested=q(amount),
        amount_min=q(0),
        priority=0,
        divisible=divisible,
        action=ActionKind.CONSUME,
    )


DEMANDS = {
    "food": _demand("food", 100, Tier.ESSENTIAL),
    "fees": _demand("fees", 10, Tier.EDUCATION, divisible=False),
    "saving": _demand("saving", 7, Tier.SAVING),
}
ALLOCATIONS = (
    Allocation("fees", q(10), DemandStatus.GRANTED, ""),
    Allocation("food", q(90), DemandStatus.PARTIAL, "rationed"),
    Allocation("saving", q(7), DemandStatus.GRANTED, ""),
)
RESULT = AllocationResult(
    allocations=ALLOCATIONS,
    housing_paid={A: q(18)},
    repayment_paid=q(5),
    withdrawal=q(20),
    borrowing=q(10),
    deposit=q(7),
    arrears=False,
)
LIMIT = q(40)
ENTRIES = [
    LedgerEntry(0, 0, H, SAVINGS, POT, q(20), FlowCategory.SAVING_WITHDRAWAL),
    LedgerEntry(1, 0, H, LOAN, POT, q(10), FlowCategory.BORROWING),
    LedgerEntry(2, 0, H, POT, LOAN, q(5), FlowCategory.DEBT_REPAYMENT),
    LedgerEntry(3, 0, H, POT, SAVINGS, q(7), FlowCategory.SAVING_DEPOSIT),
]
BALANCES = {POT: q(118), SAVINGS: q(37), LOAN: q(-35)}


def _inv_09(
    result: AllocationResult = RESULT,
    limit: Decimal = LIMIT,
    balances: dict = BALANCES,
    demands: dict = DEMANDS,
    entries: list = ENTRIES,
) -> None:
    check_inv_09(0, H, demands, result, limit, entries, balances)


def _with_grant(key: str, amount: Decimal) -> AllocationResult:
    allocations = tuple(
        replace(a, granted=amount) if a.demand_id == key else a for a in ALLOCATIONS
    )
    return replace(RESULT, allocations=allocations)


def test_inv_09_exact_boundaries_pass() -> None:
    _inv_09()  # emplois = ressources = 130 ; emprunt = marge = 10


def test_inv_09_resources_exceeded_by_one_cent() -> None:
    result = replace(RESULT, housing_paid={A: q(18) + CENT})
    assert "ressources" in expect("INV-09", _inv_09, result).detail


def test_inv_09_repayment_counts_as_a_use() -> None:
    result = replace(RESULT, housing_paid={A: q(13)}, repayment_paid=q(10))
    entries = [*ENTRIES[:2], replace(ENTRIES[2], amount=q(10)), ENTRIES[3]]
    balances = {POT: q(113), SAVINGS: q(37), LOAN: q(-30)}
    _inv_09(result, q(40), balances, DEMANDS, entries)  # 130 emplois, 130 ressources
    over = replace(result, housing_paid={A: q(13) + CENT})
    assert "ressources" in expect("INV-09", _inv_09, over, q(40), balances, DEMANDS, entries).detail


def test_inv_09_borrowing_bound_uses_debt_before_financing() -> None:
    assert "marge" in expect("INV-09", _inv_09, RESULT, LIMIT - CENT).detail


def test_inv_09_debt_above_limit_forbids_borrowing_but_not_silence() -> None:
    assert "marge" in expect("INV-09", _inv_09, RESULT, q(20)).detail
    no_borrowing = replace(RESULT, borrowing=q(0), housing_paid={A: q(8)})
    entries = [e for e in ENTRIES if e.category is not FlowCategory.BORROWING]
    balances = {POT: q(108), SAVINGS: q(37), LOAN: q(-25)}
    _inv_09(no_borrowing, q(20), balances, DEMANDS, entries)


def test_inv_09_withdrawal_above_savings() -> None:
    balances = {**BALANCES, SAVINGS: q(7) - CENT}  # épargne avant financement : 19,99
    assert "épargne" in expect("INV-09", _inv_09, RESULT, LIMIT, balances).detail
    _inv_09(RESULT, LIMIT, {**BALANCES, SAVINGS: q(7)})


@pytest.mark.parametrize(
    ("field", "name"),
    [
        ("withdrawal", "retrait"),
        ("deposit", "dépôt"),
        ("borrowing", "emprunt"),
        ("repayment_paid", "remboursement"),
    ],
)
def test_inv_09_decisions_must_match_postings(field: str, name: str) -> None:
    for delta in (CENT, -CENT):
        result = replace(RESULT, **{field: getattr(RESULT, field) + delta})
        violation = expect("INV-09", _inv_09, result)
        assert name in violation.detail and "écritures" in violation.detail


def test_inv_09_deposit_must_equal_granted_saving() -> None:
    result = _with_grant("saving", q(7) - CENT)
    assert "épargne accordée" in expect("INV-09", _inv_09, result).detail


def test_inv_09_grant_bounds() -> None:
    assert "demandé" in expect("INV-09", _inv_09, _with_grant("food", q(100) + CENT)).detail
    assert "demandé" in expect("INV-09", _inv_09, _with_grant("food", -CENT)).detail
    partial = _with_grant("fees", q(10) - CENT)
    assert "divisible : False" in expect("INV-09", _inv_09, partial).detail


@pytest.mark.parametrize(
    "allocations",
    [
        ALLOCATIONS[:2],  # une demande sans allocation
        (*ALLOCATIONS, ALLOCATIONS[0]),  # une allocation en double
        (*ALLOCATIONS[:2], Allocation("ghost", q(7), DemandStatus.GRANTED, "")),
        (),
    ],
)
def test_inv_09_allocations_must_cover_demands(allocations: tuple) -> None:
    result = replace(RESULT, allocations=allocations)
    assert "couvrant" in expect("INV-09", _inv_09, result).detail


def test_inv_06_counts_outgoing_inter_household_transfers(records: list) -> None:
    sent = _first_changed(records, tau_out_inter=D(5))
    expect("INV-06", check_inv_06, 0, H, sent)
    check_inv_06(0, H, _first_changed(records, tau_out_inter=D(5), s=records[0].s - 5))


def test_inv_07_exact_in_both_directions() -> None:
    interest = LedgerEntry(0, 0, H, LOAN, MARKET, q(3), FlowCategory.INTEREST_ACCRUED)
    check_inv_07(0, H, [interest], q(10), q(13))
    expect("INV-07", check_inv_07, 0, H, [interest], q(10), q(13) + CENT)
    expect("INV-07", check_inv_07, 0, H, [interest], q(10), q(13) - CENT)


def test_inv_10_sum_below_one() -> None:
    weights = {A: 1.0}
    expect("INV-10", check_inv_10, 0, H, {A: 0.5, B: 0.5 - 2e-12}, weights)
    expect("INV-10", check_inv_10, 0, H, weights, {A: 0.5, B: 0.5 - 2e-12})


@pytest.mark.parametrize(
    "shares",
    [
        {A: float("inf"), B: float("-inf")},
        {A: 1e308, B: 1e308},
    ],
)
def test_inv_10_uncomputable_sum_is_a_violation(shares: dict) -> None:
    expect("INV-10", check_inv_10, 0, H, shares, {A: 1.0})


def test_inv_12_counts_only_the_right_flows() -> None:
    wallet_b = AccountId(AccountKind.PERSON_WALLET, B)
    entries = [
        LedgerEntry(0, 0, H, GOV, MARKET, q(9), FlowCategory.PUBLIC_INKIND, NeedKind.HEALTH, B),
        LedgerEntry(
            1, 0, H, WALLET, MARKET, q(4), FlowCategory.PRIVATE_CONSUMPTION, NeedKind.FOOD, B
        ),
        LedgerEntry(2, 0, H, GOV, WALLET, q(6), FlowCategory.PUBLIC_CASH_TRANSFER),
        LedgerEntry(3, 0, H, EMPLOYER, wallet_b, q(2), FlowCategory.LABOR_INCOME),
    ]
    check_inv_12(0, H, entries, [A, B], {A: (D(0), D(0)), B: (D(4), D(2))})
