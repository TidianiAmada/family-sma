"""Écritures des actions qui déplacent de la valeur (ODD SM11, §3.3).

Le revenu du travail **acquis** au pas t (créance ``receivable_i``) et son **encaissement**
au pas t+1 — part ``π_i`` à la trésorerie du foyer, reste à la bourse du membre (lot L2) ;
la charge de logement, le virement de l'allocation du chef, la consommation sur le compte de
passage ou sur la bourse, et le retour de l'allocation non dépensée (lot L4a).
"""

from decimal import ROUND_HALF_EVEN, Decimal

from family_abm.core.types import MONEY_QUANTUM, HouseholdId, Money, NeedKind, PersonId, Step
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


def pay_housing(ledger: Ledger, step: Step, household_id: HouseholdId, amount: Money) -> None:
    """Créance prioritaire ``F_house`` : trésorerie → MARCHÉ (SM10, SM4)."""
    if amount > 0:
        ledger.post(
            step,
            household_id,
            AccountId(AccountKind.CASH, household_id),
            AccountId(AccountKind.MARKET, None),
            amount,
            FlowCategory.HOUSING_CHARGE,
        )


def allocate(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Virement de l'allocation du chef : trésorerie → compte de passage du membre (TEMPS 2)."""
    if amount > 0:
        ledger.post(
            step,
            household_id,
            AccountId(AccountKind.CASH, household_id),
            AccountId(AccountKind.MEMBER, person_id),
            amount,
            FlowCategory.ALLOCATION,
            initiator=household_id,
        )


def consume(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    need: NeedKind,
    amount: Money,
    *,
    from_purse: bool = False,
) -> None:
    """Consommer, se soigner, étudier : compte de passage (ou bourse) → MARCHÉ, au bénéfice
    du titulaire (SM11)."""
    if amount > 0:
        kind = AccountKind.PURSE if from_purse else AccountKind.MEMBER
        ledger.post(
            step,
            household_id,
            AccountId(kind, person_id),
            AccountId(AccountKind.MARKET, None),
            amount,
            FlowCategory.PRIVATE_CONSUMPTION,
            need=need,
            beneficiary=person_id,
            initiator=person_id,
        )


def return_unspent(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId
) -> None:
    """Allocation non dépensée rendue à la trésorerie en fin de TEMPS 3."""
    member = AccountId(AccountKind.MEMBER, person_id)
    amount = ledger.balance(member)
    if amount > 0:
        ledger.post(
            step,
            household_id,
            member,
            AccountId(AccountKind.CASH, household_id),
            amount,
            FlowCategory.ALLOCATION_RETURN,
            initiator=person_id,
        )
