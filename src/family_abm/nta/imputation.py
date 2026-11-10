"""Règle d'imputation du manuel ONU : le chef de ménage détient les actifs (10 §11.3).

Mesure de comparaison, calculée indépendamment de la mesure comportementale : l'écart entre
les deux est un résultat étudié (M15, Fiche 3). Le terme ``+Δwallet`` conserve l'épargne
personnelle du non-chef (détail tranché en 10 §11.3, à vérifier contre UN 2013).

Ne doit jamais importer ``nta.accounts`` (contrat C3). ``nta.attribution`` ne sert ici qu'à
lire les titulaires des écritures : la règle ω n'est pas utilisée.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal

from family_abm.core.errors import NTAError
from family_abm.core.types import Money, PersonId
from family_abm.economy.accounts import AccountKind, FlowCategory
from family_abm.economy.ledger import LedgerEntry
from family_abm.nta.attribution import beneficiary_of, check_members, wallet_owner

_ZERO = Decimal(0)


def impute(
    entries: Sequence[LedgerEntry],
    wallet_changes: Mapping[PersonId, Money],
    members: Sequence[PersonId],
    head_id: PersonId,
) -> dict[PersonId, Decimal]:
    """Transfert net imputé de chaque membre au pas (> 0 : reçu du chef) ; ``Σ = 0``.

    Pour ``i ≠ chef`` : ``τ_i = Cf_i + Δwallet_i − (Yl_i − impôt_i + transfert public en
    espèces vers i)`` ; le chef finance la somme, ``τ_chef = −Σ τ_i``.
    """
    if head_id not in members:
        raise NTAError(f"le chef {head_id} n'est pas membre du foyer")
    check_members(entries, members)
    consumption = dict.fromkeys(members, _ZERO)
    disposable = dict.fromkeys(members, _ZERO)
    for entry in entries:
        if entry.category is FlowCategory.PRIVATE_CONSUMPTION:
            consumption[beneficiary_of(entry)] += entry.amount
        elif entry.category is FlowCategory.TAX:
            disposable[wallet_owner(entry.src)] -= entry.amount
        elif entry.category is FlowCategory.LABOR_INCOME or (
            entry.category is FlowCategory.PUBLIC_CASH_TRANSFER
            and entry.dst.kind is AccountKind.PERSON_WALLET
        ):
            disposable[wallet_owner(entry.dst)] += entry.amount
    imputed = {
        person: consumption[person] + wallet_changes[person] - disposable[person]
        for person in members
        if person != head_id
    }
    imputed[head_id] = -sum(imputed.values(), _ZERO)
    return {person: imputed[person] for person in members}
