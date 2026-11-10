"""``NTACalculator`` : LCD, τ⁺/τ⁻, Ya, S par personne et par pas (10 §11.1, 02 §9).

Mesure ex post, en lecture seule : tout provient des écritures du pas et des soldes de début
et de fin de pas, jamais d'un état d'agent, sauf la composition du foyer. Les calculs restent
en ``Decimal`` sans quantification intermédiaire ; seul ``residual`` est comparé à ε.

La règle d'imputation ONU est reçue en paramètre : ``tau_net_imputed`` figure dans la sortie
(04 §2.8) sans que ce module n'importe ``nta.imputation`` (contrat C3).
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from family_abm.agents.household import HouseholdAgent
from family_abm.core.errors import NTAError
from family_abm.core.types import HouseholdId, Money, PersonId, Step
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.nta.attribution import (
    TransferMatrix,
    beneficiary_of,
    owner_shares,
    transfer_matrix,
    wallet_owner,
)

_ZERO = Decimal(0)
_ASSET_ACCOUNTS = (
    AccountKind.HOUSEHOLD_POT,
    AccountKind.HOUSEHOLD_SAVINGS,
    AccountKind.HOUSEHOLD_LOAN,
)
_NO_PERSONAL_FLOW = frozenset(
    {
        FlowCategory.POOLING,  # intra-ménage : matrice T
        FlowCategory.ALLOCATION_CASH,  # intra-ménage : matrice T
        FlowCategory.SAVING_DEPOSIT,  # réallocations d'actifs : seulement dans S
        FlowCategory.SAVING_WITHDRAWAL,
        FlowCategory.BORROWING,
        FlowCategory.DEBT_REPAYMENT,
    }
)
"""Catégories sans grandeur NTA propre ; toute autre catégorie non traitée est refusée."""

type Imputer = Callable[
    [Sequence[LedgerEntry], Mapping[PersonId, Money], Sequence[PersonId], PersonId],
    Mapping[PersonId, Decimal],
]
"""Règle d'imputation : (écritures, Δwallet, membres, chef) → transfert net imputé."""


@dataclass(frozen=True, slots=True)
class HouseholdComposition:
    """Ce que la mesure lit d'un foyer en dehors du ``Ledger``."""

    household_id: HouseholdId
    members: tuple[PersonId, ...]
    ownership: Mapping[PersonId, float]
    head_id: PersonId
    ages: Mapping[PersonId, float]


@dataclass(frozen=True, slots=True)
class NTAStepRecord:
    """Une ligne de ``nta_person_steps`` (04 §2.8), avant conversion en ``float``."""

    step: Step
    household_id: HouseholdId
    person_id: PersonId
    age_years: float
    c: Decimal
    cf: Decimal
    cg: Decimal
    yl: Decimal
    lcd: Decimal
    tau_in_intra: Decimal
    tau_out_intra: Decimal
    tau_in_pub: Decimal
    tau_out_pub: Decimal
    tau_in_inter: Decimal
    tau_out_inter: Decimal
    ya: Decimal
    s: Decimal
    residual: Decimal
    tau_net_behav: Decimal
    tau_net_imputed: Decimal
    tau_gap: Decimal


@dataclass(slots=True)
class _Flows:
    cf: Decimal = _ZERO
    cg: Decimal = _ZERO
    yl: Decimal = _ZERO
    tau_in_intra: Decimal = _ZERO
    tau_out_intra: Decimal = _ZERO
    tau_in_pub: Decimal = _ZERO
    tau_out_pub: Decimal = _ZERO
    tau_in_inter: Decimal = _ZERO
    tau_out_inter: Decimal = _ZERO
    ya: Decimal = _ZERO


def _attributed(
    account: AccountId, amount: Money, shares: Mapping[PersonId, Decimal]
) -> list[tuple[PersonId, Decimal]]:
    """Un flux sur un portefeuille revient à son titulaire ; sur le pot, aux propriétaires."""
    if account.kind is AccountKind.PERSON_WALLET:
        return [(wallet_owner(account), amount)]
    return [(owner, amount * share) for owner, share in shares.items()]


def _person_flows(
    entries: Sequence[LedgerEntry],
    shares: Mapping[PersonId, Decimal],
    members: Sequence[PersonId],
) -> dict[PersonId, _Flows]:
    """Agrège les écritures du pas par personne (hors transferts intra-ménage)."""
    flows = {person: _Flows() for person in members}
    for entry in entries:
        amount = entry.amount
        if entry.category is FlowCategory.LABOR_INCOME:
            flows[wallet_owner(entry.dst)].yl += amount
        elif entry.category is FlowCategory.TAX:
            flows[wallet_owner(entry.src)].tau_out_pub += amount
        elif entry.category is FlowCategory.PUBLIC_CASH_TRANSFER:
            for person, part in _attributed(entry.dst, amount, shares):
                flows[person].tau_in_pub += part
        elif entry.category is FlowCategory.PUBLIC_INKIND:
            flows[beneficiary_of(entry)].cg += amount
            flows[beneficiary_of(entry)].tau_in_pub += amount
        elif entry.category is FlowCategory.PRIVATE_CONSUMPTION:
            flows[beneficiary_of(entry)].cf += amount
        elif entry.category is FlowCategory.ASSET_INCOME:
            for owner, share in shares.items():
                flows[owner].ya += amount * share
        elif entry.category is FlowCategory.INTEREST_ACCRUED:
            for owner, share in shares.items():
                flows[owner].ya -= amount * share
        elif entry.category is FlowCategory.INTER_HOUSEHOLD_TRANSFER:
            if entry.src.kind is AccountKind.OTHER_HOUSEHOLDS:
                for person, part in _attributed(entry.dst, amount, shares):
                    flows[person].tau_in_inter += part
            else:
                for person, part in _attributed(entry.src, amount, shares):
                    flows[person].tau_out_inter += part
        elif entry.category not in _NO_PERSONAL_FLOW:
            raise NTAError(
                f"pas {entry.step}, foyer {entry.household_id} : écriture {entry.entry_id} "
                f"de catégorie {entry.category} non prévue par la mesure"
            )
    return flows


def _build_record(
    step: Step,
    household: HouseholdComposition,
    person: PersonId,
    flow: _Flows,
    saving: Decimal,
    imputed: Decimal,
) -> NTAStepRecord:
    """Ligne d'une personne, résidu de l'identité 02 §9 compris."""
    consumption = flow.cf + flow.cg
    lcd = consumption - flow.yl
    behavioural = flow.tau_in_intra - flow.tau_out_intra
    net_transfers = (
        behavioural + flow.tau_in_pub - flow.tau_out_pub + flow.tau_in_inter - flow.tau_out_inter
    )
    return NTAStepRecord(
        step=step,
        household_id=household.household_id,
        person_id=person,
        age_years=household.ages[person],
        c=consumption,
        cf=flow.cf,
        cg=flow.cg,
        yl=flow.yl,
        lcd=lcd,
        tau_in_intra=flow.tau_in_intra,
        tau_out_intra=flow.tau_out_intra,
        tau_in_pub=flow.tau_in_pub,
        tau_out_pub=flow.tau_out_pub,
        tau_in_inter=flow.tau_in_inter,
        tau_out_inter=flow.tau_out_inter,
        ya=flow.ya,
        s=saving,
        residual=lcd - (net_transfers + flow.ya - saving),
        tau_net_behav=behavioural,
        tau_net_imputed=imputed,
        tau_gap=behavioural - imputed,
    )


def household_measure(
    step: Step,
    household: HouseholdComposition,
    entries: Sequence[LedgerEntry],
    opening: Mapping[AccountId, Money],
    closing: Mapping[AccountId, Money],
    imputer: Imputer,
) -> tuple[list[NTAStepRecord], TransferMatrix]:
    """Mesure d'un foyer au pas ``step`` : une ligne par membre et la matrice ``T``."""

    def change(account: AccountId) -> Money:
        return closing.get(account, _ZERO) - opening.get(account, _ZERO)

    members = household.members
    shares = owner_shares(household.ownership)
    matrix = transfer_matrix(entries, household.ownership, members)
    flows = _person_flows(entries, shares, members)
    for (giver, receiver), amount in matrix.items():
        flows[giver].tau_out_intra += amount
        flows[receiver].tau_in_intra += amount
    wallets = {p: change(AccountId(AccountKind.PERSON_WALLET, p)) for p in members}
    assets = sum((change(AccountId(k, household.household_id)) for k in _ASSET_ACCOUNTS), _ZERO)
    imputed = imputer(entries, wallets, members, household.head_id)
    records = [
        _build_record(
            step,
            household,
            person,
            flows[person],
            wallets[person] + shares.get(person, _ZERO) * assets,
            imputed[person],
        )
        for person in members
    ]
    return records, matrix


class NTACalculator:
    """Applique la mesure à chaque foyer, pas après pas, sans jamais écrire au ``Ledger``.

    Les soldes de début du pas sont ceux de la mesure précédente, ou ceux de la construction
    pour le pas 0 : le calculateur est créé après les écritures d'ouverture, qui restent
    donc hors de tout calcul (10 §13). Les pas doivent être mesurés dans l'ordre.
    """

    def __init__(
        self, ledger: Ledger, households: Sequence[HouseholdAgent], imputer: Imputer
    ) -> None:
        self._ledger = ledger
        self._households = households
        self._imputer = imputer
        self._opening = ledger.balances_snapshot()
        self._next_step: Step = 0
        self.last_transfers: dict[HouseholdId, TransferMatrix] = {}

    def compute(self, step: Step) -> list[NTAStepRecord]:
        """Mesure le pas ``step`` à la fin du Temps 3, avant le vieillissement."""
        if step != self._next_step:
            raise NTAError(f"pas {step} mesuré hors séquence (attendu : {self._next_step})")
        closing = self._ledger.balances_snapshot()
        by_household: dict[HouseholdId, list[LedgerEntry]] = {}
        for entry in self._ledger.entries(step):
            by_household.setdefault(entry.household_id, []).append(entry)
        unmeasured = by_household.keys() - {h.household_id for h in self._households}
        if unmeasured:
            raise NTAError(f"pas {step} : écritures de foyers non mesurés {sorted(unmeasured)}")
        records: list[NTAStepRecord] = []
        transfers: dict[HouseholdId, TransferMatrix] = {}
        for household in self._households:
            composition = HouseholdComposition(
                household_id=household.household_id,
                members=tuple(p.person_id for p in household.members),
                ownership=household.state.ownership,
                head_id=household.state.head_id,
                ages={p.person_id: p.age_years for p in household.members},
            )
            rows, matrix = household_measure(
                step,
                composition,
                by_household.get(household.household_id, ()),
                self._opening,
                closing,
                self._imputer,
            )
            records.extend(rows)
            transfers[household.household_id] = matrix
        self._opening = closing
        self._next_step = step + 1
        self.last_transfers = transfers
        return records
