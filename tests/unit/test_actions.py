"""Revenu acquis au pas t, encaissé au pas t+1 (ODD §3.3, SM11)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.core.types import q
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.actions import accrue_labor_income, encash, pooled_share
from family_abm.economy.ledger import Ledger

H, MOTHER = "h0001", "h0001-p1"
CASH = AccountId(AccountKind.CASH, H)
PURSE = AccountId(AccountKind.PURSE, MOTHER)
RECEIVABLE = AccountId(AccountKind.RECEIVABLE, MOTHER)


def test_accrued_income_waits_in_a_receivable_until_next_step() -> None:
    ledger = Ledger()
    accrue_labor_income(ledger, 0, H, MOTHER, q(76963))
    assert ledger.balance(RECEIVABLE) == q(76963) and ledger.balance(CASH) == 0
    encash(ledger, 1, H, MOTHER, 0.8)
    assert ledger.balance(RECEIVABLE) == 0
    assert ledger.balance(CASH) == q("61570.40") and ledger.balance(PURSE) == q("15392.60")
    assert {e.category for e in ledger.entries(1)} == {FlowCategory.ENCASHMENT}


@pytest.mark.parametrize(("pooling", "to_cash"), [(1.0, 100), (0.0, 0)])
def test_full_or_no_pooling_writes_a_single_entry(pooling: float, to_cash: int) -> None:
    ledger = Ledger()
    accrue_labor_income(ledger, 0, H, MOTHER, q(100))
    encash(ledger, 1, H, MOTHER, pooling)
    assert len(ledger.entries(1)) == 1
    assert ledger.balance(CASH) == q(to_cash) and ledger.balance(PURSE) == q(100 - to_cash)


def test_nothing_to_encash_writes_nothing() -> None:
    ledger = Ledger()
    encash(ledger, 1, H, MOTHER, 0.8)
    accrue_labor_income(ledger, 1, H, MOTHER, q(0))
    assert ledger.all_entries() == ()


@given(st.integers(1, 10**9), st.floats(0, 1, allow_nan=False))
def test_pooled_share_never_exceeds_the_amount(cents: int, pooling: float) -> None:
    amount = Decimal(cents).scaleb(-2)
    share = pooled_share(amount, pooling)
    assert Decimal(0) <= share <= amount
    assert share == share.quantize(Decimal("0.01"))
