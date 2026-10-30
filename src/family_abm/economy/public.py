"""Consommation publique en nature (Cg) et, plus tard, transferts publics (10 §9, 03 §6).

T-011 : ``PUBLIC_INKIND`` État → marché, au bénéfice nominatif d'une personne : éducation
pour une personne inscrite, soins de routine pour tous (``public.inkind_by_age × P_t``).
Les transferts en espèces et le scénario de soins gratuits (``care_paid_by = gov``) sont
livrés avec les scénarios (T-015).
"""

from decimal import Decimal

from family_abm.config.schemas import InkindByAge, lookup_by_age
from family_abm.core.types import HouseholdId, Money, NeedKind, PersonId, Step, q
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger


def inkind_amounts(
    age_years: float, *, enrolled: bool, inkind: InkindByAge, price_index: Decimal
) -> dict[NeedKind, Money]:
    """Montants en nature du mois : santé de routine pour tous, éducation si inscrit."""
    tables = {NeedKind.HEALTH: inkind.health}
    if enrolled:
        tables[NeedKind.EDUCATION] = inkind.education
    return {
        need: q(Decimal(repr(lookup_by_age(table, age_years))) * price_index)
        for need, table in tables.items()
    }


def post_inkind(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    amounts: dict[NeedKind, Money],
) -> None:
    """``PUBLIC_INKIND`` État → marché, une écriture par besoin à montant positif."""
    gov, market = AccountId(AccountKind.GOV, None), AccountId(AccountKind.MARKET, None)
    for need, amount in amounts.items():
        if amount > 0:
            ledger.post(
                step,
                household_id,
                gov,
                market,
                amount,
                FlowCategory.PUBLIC_INKIND,
                need=need,
                beneficiary=person_id,
            )
