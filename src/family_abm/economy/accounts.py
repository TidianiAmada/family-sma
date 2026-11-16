"""Plan de comptes et catégories de flux du Ledger (ODD SM13, SM11, SM12).

Un compte est identifié par ``AccountId(kind, owner)``. Les comptes internes appartiennent à
une personne (créance de revenu, bourse, compte de passage de l'allocation, dette d'études)
ou au foyer (trésorerie, actifs, dette). Les comptes extérieurs n'ont pas de propriétaire et
un solde libre. ``ALLOWED`` dit, pour chaque catégorie, les couples (source, destination)
admis.

Les arriérés ne sont pas un compte : ils sont la part impayée, en FCFA, du service dû, et
restent dans le compte ``debt`` ; le foyer les suit dans son état (J44).
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import NamedTuple

from family_abm.core.types import Step


class AccountKind(StrEnum):
    # internes, par personne
    RECEIVABLE = "receivable"  # revenu du travail acquis en t, encaissé en t+1 (§3.3)
    PURSE = "purse"  # bourse personnelle
    MEMBER = "member"  # compte de passage de l'allocation du chef (SM10, SM11)
    PERSONAL_DEBT = "personal_debt"  # passif : dette d'études (SM12)
    # internes, par foyer
    CASH = "cash"  # trésorerie commune
    ASSETS = "assets"  # épargne et actifs financiers
    DEBT = "debt"  # passif : dette collective
    # extérieurs
    EMPLOYERS = "employers"
    MARKET = "market"
    STATE = "state"
    LENDERS = "lenders"
    OTHER_HOUSEHOLDS = "other_households"
    FINANCE = "finance"


class AccountId(NamedTuple):
    kind: AccountKind
    owner: str | None  # PersonId, HouseholdId, ou None pour un compte extérieur


class FlowCategory(StrEnum):
    LABOR_INCOME = "labor_income"  # Yl acquis au pas t
    ENCASHMENT = "encashment"  # revenu acquis en t−1, encaissé : part π au foyer, reste à la bourse
    PUBLIC_CASH_TRANSFER = "public_cash_transfer"  # pension, allocation familiale
    PUBLIC_INKIND = "public_inkind"  # Cg : consommation publique en nature imputée
    INTER_HOUSEHOLD_TRANSFER = "inter_household_transfer"
    ALLOCATION = "allocation"  # trésorerie → compte de passage du membre (TEMPS 2)
    ALLOCATION_RETURN = "allocation_return"  # allocation non dépensée, rendue à la trésorerie
    PRIVATE_CONSUMPTION = "private_consumption"  # Cf du bénéficiaire, par besoin
    HOUSING_CHARGE = "housing_charge"  # F_house, charge fixe du foyer (SM4)
    SAVING_DEPOSIT = "saving_deposit"
    SAVING_WITHDRAWAL = "saving_withdrawal"
    ASSET_INCOME = "asset_income"  # Ya = r_a · assets, versé au foyer
    INTEREST_ACCRUED = "interest_accrued"  # intérêts dus, ajoutés à la dette
    BORROWING = "borrowing"
    DEBT_REPAYMENT = "debt_repayment"
    OPENING_BALANCE = "opening_balance"  # stocks initiaux, au pas −1, hors de toute mesure


PERSON_ACCOUNTS = frozenset(
    {AccountKind.RECEIVABLE, AccountKind.PURSE, AccountKind.MEMBER, AccountKind.PERSONAL_DEBT}
)
HOUSEHOLD_ACCOUNTS = frozenset({AccountKind.CASH, AccountKind.ASSETS, AccountKind.DEBT})
LIABILITY_ACCOUNTS = frozenset({AccountKind.DEBT, AccountKind.PERSONAL_DEBT})

OPENING_STEP: Step = -1
"""Pas des écritures d'ouverture, exclues de toute mesure et de tout invariant de flux."""

CONSUMPTION_CATEGORIES = frozenset({FlowCategory.PRIVATE_CONSUMPTION, FlowCategory.PUBLIC_INKIND})
NEED_REQUIRED_CATEGORIES = CONSUMPTION_CATEGORIES
"""Catégories qui exigent un besoin."""
BENEFICIARY_REQUIRED_CATEGORIES = CONSUMPTION_CATEGORIES | {
    FlowCategory.PUBLIC_CASH_TRANSFER,
    FlowCategory.INTER_HOUSEHOLD_TRANSFER,
}
"""Catégories qui exigent un bénéficiaire membre du foyer : le consommateur, ou la personne à
qui la mesure NTA attribue un transfert reçu par le foyer (pension, transfert au chef, SM14)."""
OWN_ACCOUNT_SOURCES = frozenset({AccountKind.MEMBER, AccountKind.PURSE})
"""Comptes personnels dont la consommation bénéficie à leur titulaire (« consommation propre »,
SM11, SM14)."""

INCOME_CATEGORIES = frozenset(
    {
        FlowCategory.LABOR_INCOME,
        FlowCategory.ASSET_INCOME,
        FlowCategory.PUBLIC_CASH_TRANSFER,
    }
)
"""Flux entrants qui accroissent le patrimoine du foyer (I2), hors transferts inter-ménages."""
OUTLAY_CATEGORIES = frozenset(
    {
        FlowCategory.PRIVATE_CONSUMPTION,
        FlowCategory.HOUSING_CHARGE,
        FlowCategory.INTEREST_ACCRUED,
    }
)
"""Flux sortants qui réduisent le patrimoine du foyer (I2) : consommation, logement, intérêts."""


def is_internal(kind: AccountKind) -> bool:
    """Vrai pour un compte du foyer ou d'une personne (solde contraint)."""
    return kind in PERSON_ACCOUNTS or kind in HOUSEHOLD_ACCOUNTS


_K = AccountKind
ALLOWED: Mapping[FlowCategory, frozenset[tuple[AccountKind, AccountKind]]] = MappingProxyType(
    {
        FlowCategory.LABOR_INCOME: frozenset({(_K.EMPLOYERS, _K.RECEIVABLE)}),
        FlowCategory.ENCASHMENT: frozenset({(_K.RECEIVABLE, _K.CASH), (_K.RECEIVABLE, _K.PURSE)}),
        FlowCategory.PUBLIC_CASH_TRANSFER: frozenset({(_K.STATE, _K.CASH)}),
        FlowCategory.PUBLIC_INKIND: frozenset({(_K.STATE, _K.MARKET)}),
        FlowCategory.INTER_HOUSEHOLD_TRANSFER: frozenset({(_K.OTHER_HOUSEHOLDS, _K.CASH)}),
        FlowCategory.ALLOCATION: frozenset({(_K.CASH, _K.MEMBER)}),
        FlowCategory.ALLOCATION_RETURN: frozenset({(_K.MEMBER, _K.CASH)}),
        FlowCategory.PRIVATE_CONSUMPTION: frozenset(
            {(_K.MEMBER, _K.MARKET), (_K.PURSE, _K.MARKET)}
        ),
        FlowCategory.HOUSING_CHARGE: frozenset({(_K.CASH, _K.MARKET)}),
        FlowCategory.SAVING_DEPOSIT: frozenset({(_K.CASH, _K.ASSETS)}),
        FlowCategory.SAVING_WITHDRAWAL: frozenset({(_K.ASSETS, _K.CASH)}),
        FlowCategory.ASSET_INCOME: frozenset({(_K.FINANCE, _K.CASH)}),
        FlowCategory.INTEREST_ACCRUED: frozenset(
            {(_K.DEBT, _K.LENDERS), (_K.PERSONAL_DEBT, _K.LENDERS)}
        ),
        FlowCategory.BORROWING: frozenset({(_K.DEBT, _K.CASH)}),
        FlowCategory.DEBT_REPAYMENT: frozenset({(_K.CASH, _K.DEBT), (_K.PURSE, _K.PERSONAL_DEBT)}),
        FlowCategory.OPENING_BALANCE: frozenset(
            {
                (_K.FINANCE, _K.CASH),
                (_K.FINANCE, _K.ASSETS),
                (_K.FINANCE, _K.PURSE),
                (_K.FINANCE, _K.RECEIVABLE),  # revenu du mois −1, encaissé au pas 0 (J53)
                (_K.DEBT, _K.LENDERS),
                (_K.PERSONAL_DEBT, _K.LENDERS),
            }
        ),
    }
)
