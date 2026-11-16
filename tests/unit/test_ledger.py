"""Ledger en partie double sur le plan de comptes de l'ODD SM13."""

from decimal import Decimal

import pytest

from family_abm.core.errors import LedgerError
from family_abm.core.types import NeedKind, q
from family_abm.economy.accounts import (
    ALLOWED,
    OPENING_STEP,
    AccountId,
    AccountKind,
    FlowCategory,
    is_internal,
)
from family_abm.economy.ledger import Ledger, LedgerEntry

K = AccountKind
H = "h0001"
FATHER, ELDEST, BABY = "h0001-p0", "h0001-p2", "h0001-p5"
CASH, ASSETS, DEBT = (AccountId(k, H) for k in (K.CASH, K.ASSETS, K.DEBT))
RECEIVABLE = AccountId(K.RECEIVABLE, FATHER)
PURSE = AccountId(K.PURSE, FATHER)
MEMBER = AccountId(K.MEMBER, BABY)
STUDY_DEBT = AccountId(K.PERSONAL_DEBT, ELDEST)
EMPLOYERS, MARKET, STATE, LENDERS, OTHERS, FINANCE = (
    AccountId(k, None)
    for k in (K.EMPLOYERS, K.MARKET, K.STATE, K.LENDERS, K.OTHER_HOUSEHOLDS, K.FINANCE)
)


def _funded() -> Ledger:
    ledger = Ledger()
    ledger.post(OPENING_STEP, H, FINANCE, CASH, q(50000), FlowCategory.OPENING_BALANCE)
    ledger.post(OPENING_STEP, H, FINANCE, ASSETS, q(150000), FlowCategory.OPENING_BALANCE)
    ledger.post(OPENING_STEP, H, STUDY_DEBT, LENDERS, q(300000), FlowCategory.OPENING_BALANCE)
    ledger.post(0, H, EMPLOYERS, RECEIVABLE, q(100000), FlowCategory.LABOR_INCOME)
    return ledger


def _consume(ledger: Ledger, src: AccountId, amount: int, beneficiary: str = BABY) -> LedgerEntry:
    return ledger.post(
        0,
        H,
        src,
        MARKET,
        q(amount),
        FlowCategory.PRIVATE_CONSUMPTION,
        need=NeedKind.FOOD,
        beneficiary=beneficiary,
    )


# --- chaîne d'un revenu : acquis, encaissé, alloué, consommé (ODD §3.3, SM10, SM11)


def test_income_chain_moves_value_and_keeps_the_books_balanced() -> None:
    ledger = _funded()
    ledger.post(1, H, RECEIVABLE, CASH, q(80000), FlowCategory.ENCASHMENT)
    ledger.post(1, H, RECEIVABLE, PURSE, q(20000), FlowCategory.ENCASHMENT)
    ledger.post(1, H, CASH, MEMBER, q(30000), FlowCategory.ALLOCATION)
    _consume(ledger, MEMBER, 25000)
    ledger.post(0, H, MEMBER, CASH, q(5000), FlowCategory.ALLOCATION_RETURN)
    _consume(ledger, PURSE, 1000, FATHER)
    assert ledger.balance(RECEIVABLE) == 0 and ledger.balance(MEMBER) == 0
    assert ledger.balance(CASH) == q(50000 + 80000 - 30000 + 5000)
    assert ledger.balance(PURSE) == q(19000)
    assert sum(ledger.balances_snapshot().values(), Decimal(0)) == 0


def test_debts_are_liabilities() -> None:
    ledger = _funded()
    ledger.post(0, H, DEBT, CASH, q(30000), FlowCategory.BORROWING)
    ledger.post(0, H, DEBT, LENDERS, q(450), FlowCategory.INTEREST_ACCRUED)
    assert ledger.balance(DEBT) == q(-30450)
    ledger.post(0, H, CASH, DEBT, q(30450), FlowCategory.DEBT_REPAYMENT)
    assert ledger.balance(DEBT) == 0
    ledger.post(0, H, STUDY_DEBT, LENDERS, q(1500), FlowCategory.INTEREST_ACCRUED)
    assert ledger.balance(STUDY_DEBT) == q(-301500)


def test_household_flows_of_the_odd() -> None:
    ledger = _funded()
    ledger.post(0, H, CASH, MARKET, q(40000), FlowCategory.HOUSING_CHARGE)  # F_house
    ledger.post(0, H, CASH, ASSETS, q(1000), FlowCategory.SAVING_DEPOSIT)
    ledger.post(0, H, ASSETS, CASH, q(500), FlowCategory.SAVING_WITHDRAWAL)
    ledger.post(0, H, FINANCE, CASH, q(370), FlowCategory.ASSET_INCOME)
    ledger.post(0, H, STATE, CASH, q(25000), FlowCategory.PUBLIC_CASH_TRANSFER, beneficiary=FATHER)
    ledger.post(
        0, H, OTHERS, CASH, q(10000), FlowCategory.INTER_HOUSEHOLD_TRANSFER, beneficiary=FATHER
    )
    ledger.post(
        0,
        H,
        STATE,
        MARKET,
        q(1000),
        FlowCategory.PUBLIC_INKIND,
        need=NeedKind.HEALTH,
        beneficiary=BABY,
    )
    assert ledger.balance(CASH) == q(50000 - 40000 - 1000 + 500 + 370 + 25000 + 10000)


def test_entries_by_step_and_household() -> None:
    ledger = _funded()
    other = AccountId(K.RECEIVABLE, "h0002-p0")
    ledger.post(1, "h0002", EMPLOYERS, other, q(1000), FlowCategory.LABOR_INCOME)
    assert len(ledger.entries(OPENING_STEP)) == 3
    assert len(ledger.entries(0, H)) == 1
    assert ledger.entries(1, H) == () and len(ledger.entries(1)) == 1


def test_subscribers_receive_each_entry() -> None:
    ledger = Ledger()
    seen: list[LedgerEntry] = []
    ledger.subscribe(H, seen.append)
    entry = ledger.post(0, H, EMPLOYERS, RECEIVABLE, q(10), FlowCategory.LABOR_INCOME)
    other = AccountId(K.RECEIVABLE, "h0002-p0")
    ledger.post(0, "h0002", EMPLOYERS, other, q(10), FlowCategory.LABOR_INCOME)
    assert seen == [entry]  # seules les écritures du foyer abonné


def test_every_category_has_internal_or_measured_pairs() -> None:
    for category, pairs in ALLOWED.items():
        assert pairs, category
        for src, dst in pairs:
            assert src != dst
            assert is_internal(src) or is_internal(dst) or category is FlowCategory.PUBLIC_INKIND


# --- refus


@pytest.mark.parametrize("amount", [q(0), q(-1)])
def test_non_positive_amount_is_refused(amount: Decimal) -> None:
    with pytest.raises(LedgerError, match="montant"):
        Ledger().post(0, H, EMPLOYERS, RECEIVABLE, amount, FlowCategory.LABOR_INCOME)


@pytest.mark.parametrize("amount", [Decimal("1.005"), Decimal("1"), 1.0, 100])
def test_unquantized_or_non_decimal_amount_is_refused(amount: object) -> None:
    with pytest.raises(LedgerError, match="quantifié"):
        Ledger().post(0, H, EMPLOYERS, RECEIVABLE, amount, FlowCategory.LABOR_INCOME)  # type: ignore[arg-type]


def test_consumption_needs_a_beneficiary_and_a_need() -> None:
    ledger = _funded()
    ledger.post(0, H, CASH, MEMBER, q(1000), FlowCategory.ALLOCATION)
    with pytest.raises(LedgerError, match="bénéficiaire"):
        ledger.post(
            0, H, MEMBER, MARKET, q(100), FlowCategory.PRIVATE_CONSUMPTION, need=NeedKind.FOOD
        )
    with pytest.raises(LedgerError, match="besoin"):
        ledger.post(
            0, H, MEMBER, MARKET, q(100), FlowCategory.PRIVATE_CONSUMPTION, beneficiary=BABY
        )
    with pytest.raises(LedgerError, match="membre"):
        _consume(ledger, MEMBER, 100, beneficiary="h0002-p1")


@pytest.mark.parametrize(
    ("src", "dst", "category"),
    [
        (EMPLOYERS, PURSE, FlowCategory.LABOR_INCOME),  # le revenu est d'abord acquis (§3.3)
        (CASH, MARKET, FlowCategory.PRIVATE_CONSUMPTION),  # pas de consommation sans allocation
        (CASH, DEBT, FlowCategory.BORROWING),  # sens inversé
        (RECEIVABLE, MEMBER, FlowCategory.ENCASHMENT),
        (CASH, PURSE, FlowCategory.ALLOCATION),
    ],
)
def test_incompatible_account_pair_is_refused(
    src: AccountId, dst: AccountId, category: FlowCategory
) -> None:
    with pytest.raises(LedgerError, match="incompatible"):
        _funded().post(0, H, src, dst, q(10), category)


@pytest.mark.parametrize("account", [CASH, ASSETS, RECEIVABLE, PURSE, MEMBER])
def test_overdraft_of_an_internal_asset_is_refused(account: AccountId) -> None:
    ledger = _funded()
    pairs = {
        CASH: (ASSETS, FlowCategory.SAVING_DEPOSIT),
        ASSETS: (CASH, FlowCategory.SAVING_WITHDRAWAL),
        RECEIVABLE: (CASH, FlowCategory.ENCASHMENT),
        PURSE: (MARKET, FlowCategory.PRIVATE_CONSUMPTION),
        MEMBER: (CASH, FlowCategory.ALLOCATION_RETURN),
    }
    dst, category = pairs[account]
    amount = ledger.balance(account) + q("0.01")
    with pytest.raises(LedgerError, match="découvert"):
        ledger.post(0, H, account, dst, amount, category, need=NeedKind.FOOD, beneficiary=FATHER)


def test_repayment_beyond_debt_is_refused() -> None:
    ledger = _funded()
    ledger.post(0, H, DEBT, CASH, q(1000), FlowCategory.BORROWING)
    with pytest.raises(LedgerError, match="dette"):
        ledger.post(0, H, CASH, DEBT, q("1000.01"), FlowCategory.DEBT_REPAYMENT)


def test_account_of_another_household_is_refused() -> None:
    with pytest.raises(LedgerError, match="foyer"):
        Ledger().post(0, H, FINANCE, AccountId(K.CASH, "h0002"), q(1), FlowCategory.ASSET_INCOME)


def test_opening_balance_only_at_step_minus_one() -> None:
    with pytest.raises(LedgerError, match="OPENING_BALANCE"):
        Ledger().post(0, H, FINANCE, CASH, q(1), FlowCategory.OPENING_BALANCE)
    with pytest.raises(LedgerError, match="OPENING_BALANCE"):
        Ledger().post(OPENING_STEP, H, FINANCE, CASH, q(1), FlowCategory.ASSET_INCOME)


def test_own_consumption_benefits_the_account_holder() -> None:
    """SM11, SM14 : la consommation depuis une bourse ou un compte de passage est propre."""
    ledger = _funded()
    ledger.post(0, H, CASH, MEMBER, q(1000), FlowCategory.ALLOCATION)
    with pytest.raises(LedgerError, match="titulaire"):
        _consume(ledger, MEMBER, 100, beneficiary=FATHER)
    _consume(ledger, MEMBER, 100, beneficiary=BABY)


@pytest.mark.parametrize(
    "category", [FlowCategory.PUBLIC_CASH_TRANSFER, FlowCategory.INTER_HOUSEHOLD_TRANSFER]
)
def test_transfers_received_name_the_person_they_are_attributed_to(
    category: FlowCategory,
) -> None:
    source = STATE if category is FlowCategory.PUBLIC_CASH_TRANSFER else OTHERS
    with pytest.raises(LedgerError, match="bénéficiaire"):
        Ledger().post(0, H, source, CASH, q(10), category)


def test_no_transfer_to_other_households() -> None:
    """Q-A (J37) : aucune interaction entre foyers ; transferts reçus au chef seulement."""
    with pytest.raises(LedgerError, match="incompatible"):
        _funded().post(
            0, H, CASH, OTHERS, q(1), FlowCategory.INTER_HOUSEHOLD_TRANSFER, beneficiary=FATHER
        )


def test_declared_members_are_enforced_before_journaling() -> None:
    ledger = Ledger()
    ledger.register_members(H, [FATHER, BABY])
    stranger = AccountId(K.PURSE, "h0001-p9")  # format valide, membre inexistant
    with pytest.raises(LedgerError, match="hors du foyer"):
        ledger.post(OPENING_STEP, H, FINANCE, stranger, q(1), FlowCategory.OPENING_BALANCE)
    assert ledger.all_entries() == ()
