"""Plafond de crédit (SM12, J53) et mouvements de trésorerie, d'actifs et de dette, écrits par
l'exécuteur (ODD v2 SM6.2)."""

import pytest

from family_abm.core.errors import LedgerError
from family_abm.core.types import q
from family_abm.world import executor, finance
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.ledger import Ledger

H, P = "h0000", "h0000-p0"


def _ledger() -> Ledger:
    """Ledger d'un foyer d'un membre : trésorerie, actifs, dette et bourse ouverts à 100."""
    ledger = Ledger()
    ledger.register_members(H, [P])
    executor.post_opening_household(ledger, H, cash=q(100), assets=q(100), debt=q(100))
    ledger.post(
        -1,
        H,
        AccountId(AccountKind.FINANCE, None),
        AccountId(AccountKind.PURSE, P),
        q(100),
        FlowCategory.OPENING_BALANCE,
    )
    return ledger


def test_credit_limit_is_a_multiple_of_mean_pooled_income() -> None:
    history = [q(100), q(200), q(300)]
    assert finance.credit_limit(history, 3.0, 12) == q(600)  # 3 × moyenne des mois disponibles
    assert finance.credit_limit(history, 3.0, 2) == q(750)  # fenêtre de deux mois
    assert finance.credit_limit([], 3.0, 12) == q(0)


@pytest.mark.parametrize(
    ("category", "src", "dst"),
    [
        (FlowCategory.SAVING_WITHDRAWAL, AccountKind.ASSETS, AccountKind.CASH),
        (FlowCategory.SAVING_DEPOSIT, AccountKind.CASH, AccountKind.ASSETS),
        (FlowCategory.BORROWING, AccountKind.DEBT, AccountKind.CASH),
        (FlowCategory.DEBT_REPAYMENT, AccountKind.CASH, AccountKind.DEBT),
        (FlowCategory.ASSET_INCOME, AccountKind.FINANCE, AccountKind.CASH),
        (FlowCategory.INTEREST_ACCRUED, AccountKind.DEBT, AccountKind.LENDERS),
    ],
)
def test_household_moves_follow_the_chart_of_accounts(
    category: FlowCategory, src: AccountKind, dst: AccountKind
) -> None:
    ledger = _ledger()
    executor.household_move(ledger, 0, H, category, q(10))
    executor.household_move(ledger, 0, H, category, q(0))  # un montant nul n'écrit rien
    (entry,) = ledger.entries(0)
    assert (entry.src.kind, entry.dst.kind, entry.amount) == (src, dst, q(10))


def test_personal_debt_moves() -> None:
    ledger = _ledger()
    executor.personal_debt_move(ledger, 0, H, P, FlowCategory.INTEREST_ACCRUED, q(5))
    executor.personal_debt_move(ledger, 0, H, P, FlowCategory.DEBT_REPAYMENT, q(3))
    assert ledger.balance(AccountId(AccountKind.PERSONAL_DEBT, P)) == q(-2)
    with pytest.raises(LedgerError, match="inconnu"):
        executor.personal_debt_move(ledger, 0, H, P, FlowCategory.BORROWING, q(1))
