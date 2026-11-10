"""Règle d'attribution du pot commun : mesure comportementale (02 §9, Fiche 5, 10 §11.2).

Le pot, l'épargne et le prêt appartiennent aux propriétaires selon leurs parts ω. Les
écritures du pas se traduisent en transferts intra-ménage ``T[i → j]`` : aucune personne ne
se transfère rien à elle-même, et un transfert sort de l'un autant qu'il entre chez l'autre,
de sorte que ``Σ τ intra = 0`` par construction. Les montants restent en ``Decimal`` sans
quantification : une part ω d'un centime n'est pas un montant du ``Ledger``.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal

from family_abm.core.errors import NTAError
from family_abm.core.types import PersonId
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import LedgerEntry

type TransferMatrix = dict[tuple[PersonId, PersonId], Decimal]
"""Transferts intra-ménage d'un pas : ``(donneur, receveur) → montant > 0``."""


def owner_shares(owners: Mapping[PersonId, float]) -> dict[PersonId, Decimal]:
    """Parts ω des propriétaires, en ``Decimal`` ; les parts nulles n'y figurent pas."""
    return {person: Decimal(repr(share)) for person, share in owners.items() if share > 0}


def wallet_owner(account: AccountId) -> PersonId:
    """Titulaire d'un portefeuille ; lève ``NTAError`` pour un compte sans titulaire."""
    if account.kind is not AccountKind.PERSON_WALLET or account.owner is None:
        raise NTAError(f"{account} n'est pas le portefeuille d'une personne")
    return account.owner


def beneficiary_of(entry: LedgerEntry) -> PersonId:
    """Bénéficiaire d'une consommation ; lève ``NTAError`` s'il manque."""
    if entry.beneficiary is None:
        raise NTAError(
            f"pas {entry.step}, foyer {entry.household_id} : écriture {entry.entry_id} "
            f"({entry.category}) sans bénéficiaire"
        )
    return entry.beneficiary


def check_members(entries: Sequence[LedgerEntry], members: Sequence[PersonId]) -> None:
    """Lève ``NTAError`` si une écriture concerne une personne absente de ``members``."""
    known = frozenset(members)
    for entry in entries:
        persons = [a.owner for a in (entry.src, entry.dst) if a.kind is AccountKind.PERSON_WALLET]
        if entry.beneficiary is not None:
            persons.append(entry.beneficiary)
        for person in persons:
            if person not in known:
                raise NTAError(
                    f"pas {entry.step}, foyer {entry.household_id} : écriture {entry.entry_id} "
                    f"({entry.category}) sur {person}, qui n'est pas membre du foyer"
                )


def transfer_matrix(
    entries: Sequence[LedgerEntry],
    owners: Mapping[PersonId, float],
    members: Sequence[PersonId],
) -> TransferMatrix:
    """Matrice ``T[i → j]`` du pas selon la règle 02 §9.

    Seules ``POOLING``, ``ALLOCATION_CASH`` et ``PRIVATE_CONSUMPTION`` créent des transferts
    intra-ménage ; les flux entre le pot et l'extérieur sont attribués aux propriétaires par
    ``nta.accounts``.
    """
    shares = owner_shares(owners)
    unknown_owners = set(shares) - set(members)
    if unknown_owners:
        raise NTAError(f"propriétaires hors du foyer : {sorted(unknown_owners)}")
    check_members(entries, members)
    matrix: TransferMatrix = {}

    def add(giver: PersonId, receiver: PersonId, amount: Decimal) -> None:
        if giver != receiver:
            key = (giver, receiver)
            matrix[key] = matrix.get(key, Decimal(0)) + amount

    for entry in entries:
        if entry.category is FlowCategory.POOLING:
            contributor = wallet_owner(entry.src)
            for owner, share in shares.items():
                add(contributor, owner, entry.amount * share)
        elif entry.category is FlowCategory.ALLOCATION_CASH:
            receiver = wallet_owner(entry.dst)
            for owner, share in shares.items():
                add(owner, receiver, entry.amount * share)
        elif entry.category is FlowCategory.PRIVATE_CONSUMPTION:
            beneficiary = beneficiary_of(entry)
            if entry.src.kind is AccountKind.HOUSEHOLD_POT:
                for owner, share in shares.items():
                    add(owner, beneficiary, entry.amount * share)
            else:
                add(wallet_owner(entry.src), beneficiary, entry.amount)
    return matrix
