"""Épargne, actifs et dette (ODD SM12).

Stocks initiaux du foyer stylisé (§5.1) posés au Ledger au pas −1, exclus de toute mesure
(lot L2) ; plafond de crédit, mouvements de trésorerie, d'actifs et de dette, dettes d'études
(lot L4a). Le financement d'un déficit (trésorerie → actifs → emprunt) est calculé par
``economy.allocation`` et écrit ici.
"""

from collections.abc import Sequence
from decimal import Decimal

from family_abm.core.types import HouseholdId, Money, PersonId, Step, q
from family_abm.economy.accounts import OPENING_STEP, AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger

FINANCE = AccountId(AccountKind.FINANCE, None)
LENDERS = AccountId(AccountKind.LENDERS, None)


def post_opening_household(
    ledger: Ledger, household_id: HouseholdId, *, cash: Money, assets: Money, debt: Money
) -> None:
    """Trésorerie, actifs et dette du foyer à t = 0 (écritures ``OPENING_BALANCE``)."""
    for kind, amount in ((AccountKind.CASH, cash), (AccountKind.ASSETS, assets)):
        if amount > 0:
            ledger.post(
                OPENING_STEP,
                household_id,
                FINANCE,
                AccountId(kind, household_id),
                amount,
                FlowCategory.OPENING_BALANCE,
            )
    if debt > 0:
        ledger.post(
            OPENING_STEP,
            household_id,
            AccountId(AccountKind.DEBT, household_id),
            LENDERS,
            debt,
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


def post_opening_receivable(
    ledger: Ledger, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Revenu du travail acquis au mois −1, encaissé au pas 0 (§3.3, J53)."""
    if amount > 0:
        ledger.post(
            OPENING_STEP,
            household_id,
            FINANCE,
            AccountId(AccountKind.RECEIVABLE, person_id),
            amount,
            FlowCategory.OPENING_BALANCE,
        )


def owed(balance: Money) -> Money:
    """Montant dû d'un compte de passif (solde ≤ 0) ; zéro sans signe."""
    return -balance if balance else balance.copy_abs()


# --- lot L4a : crédit, service de la dette, épargne (SM12)


def credit_limit(pooled_income: Sequence[Money], multiple: float, window: int) -> Money:
    """Plafond ``L = κ·Ȳ``, Ȳ moyenne mensuelle du revenu mis en commun sur ``window`` mois
    (ou sur les mois disponibles en début de simulation, J53)."""
    recent = list(pooled_income)[-window:]
    if not recent:
        return q(0)
    mean = sum(recent, q(0)) / len(recent)
    return q(mean * Decimal(repr(multiple)))


def household_move(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    category: FlowCategory,
    amount: Money,
    *,
    initiator: str = "",
) -> None:
    """Mouvement entre la trésorerie, les actifs, la dette et l'extérieur du foyer, selon la
    catégorie ; un montant nul n'écrit rien."""
    if amount <= 0:
        return
    cash = AccountId(AccountKind.CASH, household_id)
    assets = AccountId(AccountKind.ASSETS, household_id)
    debt = AccountId(AccountKind.DEBT, household_id)
    routes = {
        FlowCategory.SAVING_WITHDRAWAL: (assets, cash),
        FlowCategory.SAVING_DEPOSIT: (cash, assets),
        FlowCategory.BORROWING: (debt, cash),
        FlowCategory.DEBT_REPAYMENT: (cash, debt),
        FlowCategory.ASSET_INCOME: (FINANCE, cash),
        FlowCategory.INTEREST_ACCRUED: (debt, LENDERS),
    }
    src, dst = routes[category]
    ledger.post(step, household_id, src, dst, amount, category, initiator=initiator)


def personal_debt_move(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    category: FlowCategory,
    amount: Money,
) -> None:
    """Intérêts (dette → prêteurs) ou remboursement (bourse → dette) d'une dette d'études."""
    if amount <= 0:
        return
    debt = AccountId(AccountKind.PERSONAL_DEBT, person_id)
    if category is FlowCategory.INTEREST_ACCRUED:
        src, dst = debt, LENDERS
    elif category is FlowCategory.DEBT_REPAYMENT:
        src, dst = AccountId(AccountKind.PURSE, person_id), debt
    else:
        raise ValueError(f"mouvement de dette d'études inconnu : {category}")
    ledger.post(step, household_id, src, dst, amount, category, initiator=person_id)
