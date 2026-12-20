"""Couche NTA, module ``accounts`` : transferts comportementaux (ODD v1.0 SM14 ; J49, J78).

Calculée à partir des seules écritures du pas d'un foyer, en lecture seule. Chaque compte
interne a un titulaire : la personne pour ses comptes (créance, bourse, compte de passage,
dette d'études), le chef pour ceux du foyer (trésorerie, actifs, dette), selon la convention
NTA qui lui attribue le pot commun et les actifs. Chaque écriture est traitée selon la règle
que la table ``RULES`` associe à sa catégorie et à son couple (source, destination) ; elle est
attribuée à son bénéficiaire si la règle en prévoit un, sinon au titulaire du compte interne
qu'elle touche. La charge de logement ``F_house``, sans bénéficiaire, est répartie selon les
poids ``e(a)`` de ``nta.housing_scale`` ; le chef prend le reste, si bien que la somme des
parts est exactement ``F_house``.

- **Revenu du travail** ``Yl`` : revenu acquis (EMPLOYEURS → créance) ;
- **Consommation** ``Cf_payé`` (consommation propre et part de ``F_house``), au prix payé,
  et ``Cf = Σ_k Cf_payé_k / (1 + tva_k)``, hors taxe, la TVA ne frappant que les catégories
  taxées (``nta.vat_by_need``, ``nta.housing_vat``) ;
- ``Cg`` : consommation publique en nature (ÉTAT → MARCHÉ, au bénéfice de la personne) ;
- **Transferts publics** : ``τg⁺ = Cg + transferts monétaires attribués`` (pension, allocation
  familiale), ``τg⁻ = Cf_payé − Cf`` (TVA) ;
- **Transferts inter-ménages** : reçus, attribués au bénéficiaire de l'écriture (le chef) ;
  aucun transfert versé n'existe encore au plan de comptes ;
- **Transferts intra-ménage** : toute valeur qui change de titulaire au sein du foyer, entre
  deux comptes internes (revenu mis en commun, allocation), ou par attribution (pension d'un
  membre versée à la trésorerie, part de ``F_house`` payée par le chef pour un membre). Le
  retour d'une allocation non dépensée annule l'allocation reçue au pas (J49) ; au-delà, c'est
  un transfert du membre au chef ;
- **Réallocations par les actifs** ``Ya − S`` : ``Ya`` = revenu des actifs − intérêts dus,
  au titulaire du compte ; ``S`` = variation des comptes internes que l'on détient (le
  passif compté négativement).

L'identité I3, ``Cf + Cg − Yl = (τ⁺ − τ⁻) + (Ya − S)``, est contrôlée par ``nta/invariants.py``
sur le résidu ``residual``. Une écriture que la mesure ne sait pas classer (couple absent de
``RULES``, bénéficiaire que la règle ne prévoit pas) est une violation de I3 : un nouveau flux
doit être classé ici avant d'être écrit. Une écriture qui touche un compte ou un bénéficiaire
hors du foyer est une ``NTAError``.

Les montants sont en FCFA, sans arrondi intermédiaire, à la précision du contexte décimal
de l'appelant (``core.types.NTA_CONTEXT`` dans ``nta.measure``).

Ne doit jamais importer ``nta.imputation`` (contrat C3).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum, auto
from types import MappingProxyType
from typing import assert_never

from family_abm.config.schemas import NTAConventions
from family_abm.core.curves import piecewise_linear
from family_abm.core.errors import InvariantViolation, NTAError
from family_abm.core.types import HouseholdId, NeedKind, PersonId, Step
from family_abm.world.accounts import (
    HOUSEHOLD_ACCOUNTS,
    AccountId,
    AccountKind,
    FlowCategory,
    is_internal,
)
from family_abm.world.ledger import LedgerEntry

type TransferMatrix = dict[tuple[PersonId, PersonId], Decimal]
"""Transferts intra-ménage d'un pas : ``(donneur, receveur) → montant``."""

ZERO = Decimal(0)


class Rule(Enum):
    """Traitement d'une écriture par la mesure (SM14)."""

    TRANSFER = auto()  # entre deux comptes internes : la valeur change (ou non) de titulaire
    REVERSAL = auto()  # retour d'allocation : annule l'allocation du pas (J49)
    LABOR_INCOME = auto()  # Yl du titulaire de la créance
    PUBLIC_CASH = auto()  # transfert public monétaire, attribué au bénéficiaire
    INTER_HOUSEHOLD = auto()  # transfert reçu d'autres ménages, attribué au bénéficiaire
    ASSET_INCOME = auto()  # Ya du titulaire des actifs
    CONSUMPTION = auto()  # Cf_payé du bénéficiaire, par besoin
    HOUSING = auto()  # F_house, réparti selon e(a)
    INTEREST = auto()  # intérêts dus : Ya négatif du titulaire de la dette
    PUBLIC_INKIND = auto()  # Cg du bénéficiaire, hors des comptes du foyer


_C, _K = FlowCategory, AccountKind
RULES: Mapping[tuple[FlowCategory, AccountKind, AccountKind], Rule] = MappingProxyType(
    {
        (_C.LABOR_INCOME, _K.EMPLOYERS, _K.RECEIVABLE): Rule.LABOR_INCOME,
        (_C.ENCASHMENT, _K.RECEIVABLE, _K.CASH): Rule.TRANSFER,
        (_C.ENCASHMENT, _K.RECEIVABLE, _K.PURSE): Rule.TRANSFER,
        (_C.PUBLIC_CASH_TRANSFER, _K.STATE, _K.CASH): Rule.PUBLIC_CASH,
        (_C.PUBLIC_INKIND, _K.STATE, _K.MARKET): Rule.PUBLIC_INKIND,
        (_C.INTER_HOUSEHOLD_TRANSFER, _K.OTHER_HOUSEHOLDS, _K.CASH): Rule.INTER_HOUSEHOLD,
        (_C.ALLOCATION, _K.CASH, _K.MEMBER): Rule.TRANSFER,
        (_C.ALLOCATION_RETURN, _K.MEMBER, _K.CASH): Rule.REVERSAL,
        (_C.PRIVATE_CONSUMPTION, _K.MEMBER, _K.MARKET): Rule.CONSUMPTION,
        (_C.PRIVATE_CONSUMPTION, _K.PURSE, _K.MARKET): Rule.CONSUMPTION,
        (_C.HOUSING_CHARGE, _K.CASH, _K.MARKET): Rule.HOUSING,
        (_C.SAVING_DEPOSIT, _K.CASH, _K.ASSETS): Rule.TRANSFER,
        (_C.SAVING_WITHDRAWAL, _K.ASSETS, _K.CASH): Rule.TRANSFER,
        (_C.ASSET_INCOME, _K.FINANCE, _K.CASH): Rule.ASSET_INCOME,
        (_C.INTEREST_ACCRUED, _K.DEBT, _K.LENDERS): Rule.INTEREST,
        (_C.INTEREST_ACCRUED, _K.PERSONAL_DEBT, _K.LENDERS): Rule.INTEREST,
        (_C.BORROWING, _K.DEBT, _K.CASH): Rule.TRANSFER,
        (_C.DEBT_REPAYMENT, _K.CASH, _K.DEBT): Rule.TRANSFER,
        (_C.DEBT_REPAYMENT, _K.PURSE, _K.PERSONAL_DEBT): Rule.TRANSFER,
    }
)
"""Règle de chaque (catégorie, source, destination) que la mesure sait classer : tous les
couples admis par le Ledger (``world.accounts.ALLOWED``), hors écritures d'ouverture."""
BENEFICIARY_RULES = frozenset(
    {Rule.PUBLIC_CASH, Rule.INTER_HOUSEHOLD, Rule.CONSUMPTION, Rule.PUBLIC_INKIND}
)
"""Règles dont l'écriture porte un bénéficiaire, à qui la mesure l'attribue ; les autres
n'en ont pas."""


@dataclass(frozen=True, slots=True)
class HouseholdFacts:
    """Ce que la mesure sait d'un foyer au pas, hors du Ledger : son chef et l'âge de ses
    membres en années, dans l'ordre des membres. Lève ``NTAError`` si le chef n'en est pas."""

    household_id: HouseholdId
    head_id: PersonId
    ages: Mapping[PersonId, float]

    def __post_init__(self) -> None:
        if self.head_id not in self.ages:
            raise NTAError(
                f"foyer {self.household_id} : chef {self.head_id} absent des membres "
                f"{sorted(self.ages)}"
            )


@dataclass(frozen=True, slots=True)
class PersonAccounts:
    """Comptes comportementaux d'une personne au pas (SM14), en FCFA, sans arrondi."""

    person_id: PersonId
    yl: Decimal
    cf_paid: Decimal
    cf: Decimal
    cg: Decimal
    public_cash: Decimal  # transferts publics monétaires attribués (pension, allocation)
    tau_in_pub: Decimal
    tau_out_pub: Decimal
    tau_in_inter: Decimal
    tau_out_inter: Decimal
    tau_in_intra: Decimal
    tau_out_intra: Decimal
    ya: Decimal
    s: Decimal

    @property
    def lcd(self) -> Decimal:
        """Déficit du cycle de vie ``Cf + Cg − Yl``."""
        return self.cf + self.cg - self.yl

    @property
    def residual(self) -> Decimal:
        """Résidu de l'identité I3 : ``LCD − [(τ⁺ − τ⁻) + (Ya − S)]``."""
        transfers = (
            self.tau_in_pub
            - self.tau_out_pub
            + self.tau_in_inter
            - self.tau_out_inter
            + self.tau_in_intra
            - self.tau_out_intra
        )
        return self.lcd - (transfers + self.ya - self.s)


@dataclass(frozen=True, slots=True)
class HouseholdAccounts:
    """Comptes comportementaux d'un foyer au pas : une ligne par membre, dans l'ordre des
    membres, et la matrice des transferts intra-ménage, sans montant nul ni négatif."""

    household_id: HouseholdId
    head_id: PersonId
    persons: tuple[PersonAccounts, ...]
    transfers: TransferMatrix


@dataclass(slots=True)
class _Flows:
    """Flux d'une personne au pas, accumulés écriture par écriture."""

    yl: Decimal = ZERO
    paid: dict[NeedKind, Decimal] = field(default_factory=dict)  # consommation propre
    housing: Decimal = ZERO  # part de F_house
    cg: Decimal = ZERO
    public_cash: Decimal = ZERO
    inter_in: Decimal = ZERO
    intra_in: Decimal = ZERO
    intra_out: Decimal = ZERO
    ya: Decimal = ZERO
    s: Decimal = ZERO


def _housing_weight(age_years: float, conventions: NTAConventions) -> Decimal:
    weight = piecewise_linear(conventions.housing_scale, age_years)
    if weight is None:
        raise NTAError(f"nta.housing_scale : aucun poids à l'âge {age_years}")
    return Decimal(repr(weight))


def housing_shares(
    amount: Decimal, facts: HouseholdFacts, conventions: NTAConventions
) -> dict[PersonId, Decimal]:
    """Parts de ``F_house`` (FCFA) selon ``e_i / Σ e`` ; le chef prend le reste, si bien que
    la somme des parts est exactement ``amount``. Lève ``NTAError`` pour un âge sans poids.

    Référence : ODD v1.0 SM14 (J78 (6))."""
    weights = {person: _housing_weight(age, conventions) for person, age in facts.ages.items()}
    total = sum(weights.values(), ZERO)
    shares = {p: amount * w / total for p, w in weights.items() if p != facts.head_id}
    shares[facts.head_id] = amount - sum(shares.values(), ZERO)
    return shares


class _StepAccounts:
    """Classe une à une les écritures d'un foyer au pas, selon ``RULES``."""

    __slots__ = ("_conventions", "_facts", "_flows", "_returns", "_step", "_transfers")

    def __init__(self, step: Step, facts: HouseholdFacts, conventions: NTAConventions) -> None:
        self._step = step
        self._facts = facts
        self._conventions = conventions
        self._flows = {person: _Flows() for person in facts.ages}
        self._transfers: TransferMatrix = {}
        self._returns: TransferMatrix = {}  # (membre, titulaire) → allocations rendues

    def classify(self, entry: LedgerEntry) -> None:
        """Ajoute l'écriture aux flux de ses titulaires et bénéficiaires."""
        rule = RULES.get((entry.category, entry.src.kind, entry.dst.kind))
        if rule is None or (entry.beneficiary is not None and rule not in BENEFICIARY_RULES):
            raise InvariantViolation(
                "I3",
                self._step,
                self._facts.household_id,
                f"écriture non classée par la mesure : {entry}",
            )
        amount = entry.amount
        if is_internal(entry.src.kind):
            self._of(self._holder(entry.src)).s -= amount
        if is_internal(entry.dst.kind):
            self._of(self._holder(entry.dst)).s += amount
        match rule:
            case Rule.TRANSFER:
                self._transfer(self._holder(entry.src), self._holder(entry.dst), amount)
            case Rule.REVERSAL:
                member, holder = self._holder(entry.src), self._holder(entry.dst)
                if member != holder:
                    self._returns[member, holder] = (
                        self._returns.get((member, holder), ZERO) + amount
                    )
            case Rule.LABOR_INCOME:
                self._of(self._holder(entry.dst)).yl += amount
            case Rule.ASSET_INCOME:
                self._of(self._holder(entry.dst)).ya += amount
            case Rule.INTEREST:
                self._of(self._holder(entry.src)).ya -= amount
            case Rule.PUBLIC_CASH:
                beneficiary = self._beneficiary(entry)
                self._of(beneficiary).public_cash += amount
                self._transfer(beneficiary, self._holder(entry.dst), amount)
            case Rule.INTER_HOUSEHOLD:
                beneficiary = self._beneficiary(entry)
                self._of(beneficiary).inter_in += amount
                self._transfer(beneficiary, self._holder(entry.dst), amount)
            case Rule.CONSUMPTION:
                beneficiary, need = self._beneficiary(entry), self._need(entry)
                paid = self._of(beneficiary).paid
                paid[need] = paid.get(need, ZERO) + amount
                self._transfer(self._holder(entry.src), beneficiary, amount)
            case Rule.HOUSING:
                payer = self._holder(entry.src)
                for member, share in housing_shares(amount, self._facts, self._conventions).items():
                    self._of(member).housing += share
                    self._transfer(payer, member, share)
            case Rule.PUBLIC_INKIND:
                self._of(self._beneficiary(entry)).cg += amount
            case _:
                assert_never(rule)

    def accounts(self) -> HouseholdAccounts:
        """Comptes du foyer au pas, une fois toutes ses écritures classées."""
        matrix = self._matrix()
        for (giver, receiver), amount in matrix.items():
            self._flows[giver].intra_out += amount
            self._flows[receiver].intra_in += amount
        return HouseholdAccounts(
            household_id=self._facts.household_id,
            head_id=self._facts.head_id,
            persons=tuple(
                _person_accounts(person, flows, self._conventions)
                for person, flows in self._flows.items()
            ),
            transfers=matrix,
        )

    def _matrix(self) -> TransferMatrix:
        """Transferts du pas, les retours d'allocation déduits de ce que le titulaire a remis
        au membre ; un retour qui le dépasse devient un transfert du membre au titulaire."""
        matrix = dict(self._transfers)
        for (member, holder), returned in self._returns.items():
            given = matrix.get((holder, member), ZERO)
            matrix[holder, member] = given - min(given, returned)
            if returned > given:
                matrix[member, holder] = matrix.get((member, holder), ZERO) + returned - given
        return {pair: amount for pair, amount in matrix.items() if amount != 0}

    def _transfer(self, giver: PersonId, receiver: PersonId, amount: Decimal) -> None:
        if giver != receiver:
            key = (giver, receiver)
            self._transfers[key] = self._transfers.get(key, ZERO) + amount

    def _of(self, person: PersonId) -> _Flows:
        flows = self._flows.get(person)
        if flows is None:
            raise NTAError(
                f"pas {self._step}, foyer {self._facts.household_id} : {person} n'en est pas membre"
            )
        return flows

    def _holder(self, account: AccountId) -> PersonId:
        """Titulaire d'un compte interne : le chef pour un compte du foyer, sinon la personne."""
        if account.kind in HOUSEHOLD_ACCOUNTS:
            if account.owner != self._facts.household_id:
                raise NTAError(
                    f"pas {self._step}, foyer {self._facts.household_id} : compte {account} "
                    "d'un autre foyer"
                )
            return self._facts.head_id
        if account.owner is None or account.owner not in self._flows:
            raise NTAError(
                f"pas {self._step}, foyer {self._facts.household_id} : compte {account} "
                "d'une personne hors du foyer"
            )
        return account.owner

    def _beneficiary(self, entry: LedgerEntry) -> PersonId:
        if entry.beneficiary is None:
            raise NTAError(
                f"pas {self._step}, foyer {self._facts.household_id} : écriture sans "
                f"bénéficiaire : {entry}"
            )
        return entry.beneficiary

    def _need(self, entry: LedgerEntry) -> NeedKind:
        if entry.need is None:
            raise NTAError(
                f"pas {self._step}, foyer {self._facts.household_id} : consommation sans "
                f"besoin : {entry}"
            )
        return entry.need


def household_accounts(
    step: Step,
    facts: HouseholdFacts,
    entries: Iterable[LedgerEntry],
    conventions: NTAConventions,
) -> HouseholdAccounts:
    """Comptes comportementaux d'un foyer au pas (FCFA, sans arrondi).

    ``entries`` sont les écritures du pas de ce foyer, dans l'ordre du Ledger. Lève
    ``InvariantViolation("I3")`` pour une écriture non classée (couple absent de ``RULES``,
    bénéficiaire que sa règle ne prévoit pas), ``NTAError`` pour une écriture qui touche un
    compte ou un bénéficiaire hors du foyer.

    Référence : ODD v1.0 SM14 (J49, J78)."""
    classifier = _StepAccounts(step, facts, conventions)
    for entry in entries:
        classifier.classify(entry)
    return classifier.accounts()


def _vat_rate(need: NeedKind, conventions: NTAConventions) -> Decimal:
    return Decimal(repr(conventions.vat_by_need[need]))


def _person_accounts(
    person_id: PersonId, flows: _Flows, conventions: NTAConventions
) -> PersonAccounts:
    housing_vat = Decimal(repr(conventions.housing_vat))
    cf_paid = sum(flows.paid.values(), ZERO) + flows.housing
    cf = sum(
        (amount / (1 + _vat_rate(need, conventions)) for need, amount in flows.paid.items()),
        ZERO,
    ) + flows.housing / (1 + housing_vat)
    return PersonAccounts(
        person_id=person_id,
        yl=flows.yl,
        cf_paid=cf_paid,
        cf=cf,
        cg=flows.cg,
        public_cash=flows.public_cash,
        tau_in_pub=flows.cg + flows.public_cash,
        tau_out_pub=cf_paid - cf,
        tau_in_inter=flows.inter_in,
        tau_out_inter=ZERO,  # aucun transfert versé à d'autres ménages au plan de comptes
        tau_in_intra=flows.intra_in,
        tau_out_intra=flows.intra_out,
        ya=flows.ya,
        s=flows.s,
    )
