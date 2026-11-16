"""Épargne, actifs et dette (ODD SM12).

Lot L2 : les stocks initiaux du foyer stylisé (§5.1) posés au Ledger au pas −1, exclus de
toute mesure. Revenu des actifs, intérêts, plafond de crédit et financement d'un déficit
suivent au lot L4.
"""

from family_abm.core.types import HouseholdId, Money, PersonId, q
from family_abm.economy.accounts import OPENING_STEP, AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger

FINANCE = AccountId(AccountKind.FINANCE, None)
LENDERS = AccountId(AccountKind.LENDERS, None)


def post_opening_household(
    ledger: Ledger, household_id: HouseholdId, *, cash: float, assets: float, debt: float
) -> None:
    """Trésorerie, actifs et dette du foyer à t = 0 (écritures ``OPENING_BALANCE``)."""
    for kind, amount in ((AccountKind.CASH, cash), (AccountKind.ASSETS, assets)):
        if amount > 0:
            ledger.post(
                OPENING_STEP,
                household_id,
                FINANCE,
                AccountId(kind, household_id),
                q(amount),
                FlowCategory.OPENING_BALANCE,
            )
    if debt > 0:
        ledger.post(
            OPENING_STEP,
            household_id,
            AccountId(AccountKind.DEBT, household_id),
            LENDERS,
            q(debt),
            FlowCategory.OPENING_BALANCE,
        )


def post_opening_personal_debt(
    ledger: Ledger, household_id: HouseholdId, person_id: PersonId, amount: float
) -> None:
    """Dette d'études d'un membre à t = 0 (``personal_debt₀``, §5.1)."""
    if amount > 0:
        ledger.post(
            OPENING_STEP,
            household_id,
            AccountId(AccountKind.PERSONAL_DEBT, person_id),
            LENDERS,
            q(amount),
            FlowCategory.OPENING_BALANCE,
        )


def owed(balance: Money) -> Money:
    """Montant dû d'un compte de passif (solde ≤ 0) ; zéro sans signe."""
    return -balance if balance else balance.copy_abs()
