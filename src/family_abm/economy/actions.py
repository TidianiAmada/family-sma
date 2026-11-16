"""Écritures des actions qui déplacent de la valeur (ODD SM11, §3.3).

Lot L2 : le revenu du travail **acquis** au pas t (créance ``receivable_i``) et son
**encaissement** au pas t+1 — part ``π_i`` à la trésorerie du foyer, reste à la bourse du
membre. Les autres actions (consommer, se soigner, étudier, bourse) suivent au lot L4.
"""

from decimal import ROUND_HALF_EVEN, Decimal

from family_abm.core.types import MONEY_QUANTUM, HouseholdId, Money, PersonId, Step
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger


def accrue_labor_income(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Travailler : ``yl`` acquis au pas t, en créance du membre (EMPLOYEURS → receivable_i).
    Un revenu nul n'écrit rien ; un revenu négatif est une erreur."""
    if amount < 0:
        raise ValueError(f"{person_id} au pas {step} : revenu du travail négatif {amount}")
    if amount > 0:
        ledger.post(
            step,
            household_id,
            AccountId(AccountKind.EMPLOYERS, None),
            AccountId(AccountKind.RECEIVABLE, person_id),
            amount,
            FlowCategory.LABOR_INCOME,
            initiator=person_id,
        )


def pooled_share(amount: Money, pooling: float) -> Money:
    """Part ``π × montant`` versée à la trésorerie, arrondie au centime (bancaire) ; le reste
    va à la bourse, si bien que les deux parts somment exactement au montant encaissé."""
    exact = amount * Decimal(repr(pooling))
    return exact.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_EVEN)


def encash(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    pooling: float,
) -> None:
    """Étape 0.3 : la créance acquise au pas précédent est encaissée — part ``π_i`` à la
    trésorerie du foyer, reste à la bourse personnelle (ODD §3.1, SM11)."""
    receivable = AccountId(AccountKind.RECEIVABLE, person_id)
    amount = ledger.balance(receivable)
    if amount <= 0:
        return
    to_cash = pooled_share(amount, pooling)
    for destination, part in (
        (AccountId(AccountKind.CASH, household_id), to_cash),
        (AccountId(AccountKind.PURSE, person_id), amount - to_cash),
    ):
        if part > 0:
            ledger.post(
                step,
                household_id,
                receivable,
                destination,
                part,
                FlowCategory.ENCASHMENT,
                initiator=person_id,
            )
