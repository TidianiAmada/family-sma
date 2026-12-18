"""Gabarits d'allocation du foyer et créances prioritaires (ODD SM10, SM12).

Fonctions pures, en montants décimaux au centime, partagées par l'exécution réelle (TEMPS 2,
écritures du Ledger par le foyer) et par la projection du chef (``project``), qui rejoue le
même gabarit sur son horizon sous anticipations naïves (J53). Aucun tirage aléatoire.

Ordre : ``F_house`` → vital (``φ_sub·r_ALIM`` et soins si malade) → service de la dette
(J54 : le vital passe avant la dette) → éducation (ordre selon ``education_priority``) →
reste au prorata des demandes (poids ``w_i = 1`` en V1).

- G1 PALIERS ; G2 VITAL_PRORATA (l'éducation passe dans le reste) ; G3 PRORATA (toutes les
  demandes réduites d'un même facteur) ; G4 DÉSENDETTEMENT (G1 avec un remboursement
  supplémentaire ``ρ_x·debt`` après le service de la dette) ; G5 EMPRUNT (G1 en empruntant
  pour couvrir vital et éducation) ; G6 ÉPARGNE (G1 en réservant ``s_res·R`` avant le reste).
- Dans tous les gabarits, si la trésorerie ne couvre pas le vital, le foyer puise dans ses
  actifs puis emprunte dans la limite du crédit ; au-delà, le vital est réduit au prorata.

Les montants accordés au prorata sont arrondis au centime inférieur : la somme accordée ne
dépasse jamais les ressources.

Depuis J67 (option (b) de J64 (1)), un gabarit s'exprime dans la structure de l'action
``allocate`` du langage d'actions (``Template.structure``, ODD v2 SM6) ; la répartition de ce
module entre l'exécuteur du monde et le témoin suit en T-112 et T-113.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from enum import StrEnum
from typing import NamedTuple

from family_abm.core.types import (
    MONEY_QUANTUM,
    EducationPriority,
    Money,
    NeedKind,
    PersonId,
    q,
)
from family_abm.protocol.actions import (
    EducationInRemainder,
    EducationOwnTier,
    ProrataStructure,
    TieredStructure,
)

ZERO = Decimal(0)


class TemplateKind(StrEnum):
    TIERS = "G1"  # paliers
    VITAL_PRORATA = "G2"
    PRORATA = "G3"
    DELEVERAGE = "G4"  # désendettement
    BORROW = "G5"  # emprunt
    SAVE = "G6"  # épargne


@dataclass(frozen=True, slots=True)
class Template:
    kind: TemplateKind
    priority: EducationPriority

    @property
    def label(self) -> str:
        return f"{self.kind.value}/{self.priority}"

    def structure(self) -> TieredStructure | ProrataStructure:
        """Le gabarit dans la structure de l'action ``allocate`` (ODD v2 SM6, tableau de
        compilation ; J67). La priorité scolaire est sans objet pour G2 et G3."""
        kind = self.kind
        if kind is TemplateKind.PRORATA:
            return ProrataStructure(tiering="prorata")
        education: EducationOwnTier | EducationInRemainder
        if kind is TemplateKind.VITAL_PRORATA:
            education = EducationInRemainder(placement="in_remainder")
        else:
            education = EducationOwnTier(
                placement="own_tier", priority=self.priority, borrow=kind is TemplateKind.BORROW
            )
        return TieredStructure(
            tiering="tiers",
            education=education,
            extra_repayment=kind is TemplateKind.DELEVERAGE,
            savings_reserve=kind is TemplateKind.SAVE,
        )


def catalogue(priorities: Sequence[EducationPriority]) -> tuple[Template, ...]:
    """Les gabarits G1–G6, chacun décliné selon ``education_priority`` (SM10)."""
    return tuple(Template(kind, priority) for kind in TemplateKind for priority in priorities)


@dataclass(frozen=True, slots=True)
class MemberDemand:
    """Demande d'un membre au TEMPS 1 : montant par besoin et part vitale de chacun."""

    person_id: PersonId
    age_years: float
    amounts: Mapping[NeedKind, Money]
    vital: Mapping[NeedKind, Money]

    @property
    def total(self) -> Money:
        return sum(self.amounts.values(), ZERO)

    @property
    def education(self) -> Money:
        return self.amounts.get(NeedKind.EDUCATION, ZERO)


@dataclass(frozen=True, slots=True)
class Funding:
    """Ce que le gabarit peut mobiliser après les créances prioritaires."""

    cash: Money
    assets: Money
    borrowing_room: Money  # max(0, L − dette)
    debt: Money
    service_due: Money = ZERO  # intérêts dus + m·dette, payé après le vital (J54)


@dataclass(frozen=True, slots=True)
class TemplateParams:
    extra_repayment_share: float  # ρ_x
    savings_reserve_share: float  # s_res


@dataclass(frozen=True, slots=True)
class AllocationPlan:
    grants: Mapping[PersonId, Mapping[NeedKind, Money]]
    withdrawal: Money = ZERO  # actifs → trésorerie
    borrowing: Money = ZERO  # emprunt → trésorerie
    service_paid: Money = ZERO  # service de la dette, payé après le vital (J54)
    extra_repayment: Money = ZERO  # G4
    savings: Money = ZERO  # G6, trésorerie → actifs
    cash_left: Money = ZERO  # trésorerie après allocation

    def granted(self, person_id: PersonId) -> Money:
        return sum(self.grants[person_id].values(), ZERO)


def _share(amount: Money, factor: Decimal) -> Money:
    return (amount * factor).quantize(MONEY_QUANTUM, rounding=ROUND_DOWN)


def _factor(available: Money, total: Money) -> Decimal:
    return Decimal(1) if total <= available else available / total


type Parts = Mapping[PersonId, Mapping[NeedKind, Money]]


class Tier(NamedTuple):
    """Un palier : parts par membre et par besoin, et leur total."""

    parts: Parts
    total: Money


@dataclass(slots=True)
class _Pot:
    """Ressources mobilisables pendant l'application d'un gabarit."""

    funding: Funding
    available: Money
    withdrawal: Money = ZERO
    borrowing: Money = ZERO
    grants: dict[PersonId, dict[NeedKind, Money]] = field(default_factory=dict)

    def raise_to(self, target: Money) -> None:
        """Actifs puis emprunt, dans la limite du crédit, jusqu'à ``available ≥ target``."""
        need = target - self.available
        if need <= 0:
            return
        withdrawal = min(self.funding.assets - self.withdrawal, need)
        borrowing = min(self.funding.borrowing_room - self.borrowing, need - withdrawal)
        self.withdrawal += withdrawal
        self.borrowing += borrowing
        self.available += withdrawal + borrowing

    def grant(self, person_id: PersonId, need: NeedKind, amount: Money) -> None:
        if amount <= 0:
            return
        self.available -= amount
        member = self.grants.setdefault(person_id, {})
        member[need] = member.get(need, ZERO) + amount

    def grant_share(self, tier: Tier) -> None:
        """Accorde chaque part d'un palier au prorata des ressources disponibles."""
        factor = _factor(self.available, tier.total)
        for person_id, part in tier.parts.items():
            for need, amount in part.items():
                self.grant(person_id, need, _share(amount, factor))


def _tier(parts: Parts) -> Tier:
    return Tier(parts, sum((sum(p.values(), ZERO) for p in parts.values()), ZERO))


@dataclass(frozen=True, slots=True)
class Tiers:
    """Paliers des demandes d'un pas, calculés une fois par décision et réutilisés par chaque
    gabarit et chaque mois projeté."""

    demands: tuple[MemberDemand, ...]
    everything: Tier
    vital: Tier
    education: Tier
    rest: Tier  # hors vital et hors éducation
    rest_with_education: Tier  # hors vital (G2)
    younger_first: tuple[MemberDemand, ...]
    eldest_first: tuple[MemberDemand, ...]


def tiers(demands: Sequence[MemberDemand]) -> Tiers:
    """Découpe les demandes en paliers : vital, éducation, reste (SM10)."""
    without_vital = {
        d.person_id: {k: v - d.vital.get(k, ZERO) for k, v in d.amounts.items()} for d in demands
    }
    rest: dict[PersonId, dict[NeedKind, Money]] = {
        pid: {k: v for k, v in needs.items() if k is not NeedKind.EDUCATION}
        for pid, needs in without_vital.items()
    }
    pupils = [d for d in demands if d.education > 0]
    return Tiers(
        demands=tuple(demands),
        everything=_tier({d.person_id: dict(d.amounts) for d in demands}),
        vital=_tier({d.person_id: dict(d.vital) for d in demands}),
        education=_tier({d.person_id: {NeedKind.EDUCATION: d.education} for d in pupils}),
        rest=_tier(rest),
        rest_with_education=_tier(without_vital),
        younger_first=tuple(sorted(pupils, key=lambda d: d.age_years)),
        eldest_first=tuple(sorted(pupils, key=lambda d: -d.age_years)),
    )


def apply_template(
    template: Template,
    demands: Sequence[MemberDemand] | Tiers,
    funding: Funding,
    params: TemplateParams,
) -> AllocationPlan:
    """Plan d'allocation d'un gabarit, après ``F_house`` : vital (financé au besoin par les
    actifs puis l'emprunt), service de la dette sur ce qui reste, puis le reste du gabarit
    (J54 : le vital passe avant la dette)."""
    prepared = demands if isinstance(demands, Tiers) else tiers(demands)
    pot = _Pot(funding, funding.cash)
    kind = template.kind
    if kind is TemplateKind.PRORATA:
        return _prorata(pot, prepared, funding)
    pot.raise_to(prepared.vital.total)
    pot.grant_share(prepared.vital)
    service = min(pot.available, funding.service_due)
    pot.available -= service
    extra = ZERO
    if kind is TemplateKind.DELEVERAGE:
        remaining_debt = max(ZERO, funding.debt - service)
        share = Decimal(repr(params.extra_repayment_share))
        extra = min(pot.available, q(remaining_debt * share))
        pot.available -= extra
    if kind is TemplateKind.VITAL_PRORATA:
        rest = prepared.rest_with_education
    else:
        rest = prepared.rest
        if kind is TemplateKind.BORROW:
            pot.raise_to(prepared.education.total)
        if template.priority == "proportional":
            pot.grant_share(prepared.education)
        else:
            order = (
                prepared.younger_first
                if template.priority == "younger_first"
                else prepared.eldest_first
            )
            for d in order:
                pot.grant(d.person_id, NeedKind.EDUCATION, min(pot.available, d.education))
    savings = ZERO
    if kind is TemplateKind.SAVE:
        reserve = q(funding.cash * Decimal(repr(params.savings_reserve_share)))
        savings = min(pot.available, reserve)
        pot.available -= savings
    pot.grant_share(rest)
    return _plan(pot, service, extra, savings)


def _prorata(pot: _Pot, prepared: Tiers, funding: Funding) -> AllocationPlan:
    """G3 : toutes les demandes réduites d'un même facteur sur la trésorerie, puis le manque de
    vital de chacun complété par les actifs puis l'emprunt (garantie du vital, emprunt réservé
    au vital) ; le service de la dette sur ce qui reste (J54, J55)."""
    pot.grant_share(prepared.everything)
    shortfall: dict[PersonId, dict[NeedKind, Money]] = {}
    for pid, vital in prepared.vital.parts.items():
        granted = pot.grants.get(pid, {})
        missing = {
            k: v - granted.get(k, ZERO) for k, v in vital.items() if v > granted.get(k, ZERO)
        }
        if missing:
            shortfall[pid] = missing
    floor = _tier(shortfall)
    pot.raise_to(floor.total)
    pot.grant_share(floor)
    service = min(pot.available, funding.service_due)
    pot.available -= service
    return _plan(pot, service, ZERO, ZERO)


def _plan(pot: _Pot, service: Money, extra: Money, savings: Money) -> AllocationPlan:
    return AllocationPlan(
        grants={pid: dict(needs) for pid, needs in pot.grants.items()},
        withdrawal=pot.withdrawal,
        borrowing=pot.borrowing,
        service_paid=service,
        extra_repayment=extra,
        savings=savings,
        cash_left=pot.available,
    )


# --- créances prioritaires (SM10) : F_house, puis le service de la dette après le vital


@dataclass(frozen=True, slots=True)
class HousingClaim:
    """``F_house``, payé avant toute allocation, financé au besoin comme le vital."""

    withdrawal: Money  # actifs mobilisés
    borrowing: Money  # emprunt
    paid: Money


def settle_housing(
    *, cash: Money, assets: Money, debt: Money, housing: Money, credit_limit: Money
) -> HousingClaim:
    """``F_house`` sur la trésorerie, puis les actifs, puis l'emprunt dans la limite de L."""
    withdrawal = min(assets, max(ZERO, housing - cash))
    borrowing = min(max(ZERO, credit_limit - debt), max(ZERO, housing - cash - withdrawal))
    return HousingClaim(withdrawal, borrowing, min(housing, cash + withdrawal + borrowing))


def service_due(debt: Money, interest_due: Money, min_repayment: float) -> Money:
    """Service dû : ``intérêts + m·dette``, borné par la dette (SM10)."""
    return min(debt, interest_due + q(debt * Decimal(repr(min_repayment))))


def next_arrears(arrears: Money, due: Money, plan: AllocationPlan, debt: Money) -> Money:
    """Arriérés : impayé cumulé du service, réduit par le remboursement supplémentaire de G4,
    borné par la dette (J44, J53)."""
    unpaid = arrears + due - plan.service_paid - plan.extra_repayment
    return min(debt, max(ZERO, unpaid))


# --- projection du chef (SM10, J53) : le même gabarit rejoué sous anticipations naïves


@dataclass(frozen=True, slots=True)
class Outlook:
    """État du foyer et anticipations naïves du chef au TEMPS 2."""

    cash: Money  # trésorerie avant créances
    assets: Money
    debt: Money
    arrears: Money
    interest_due: Money
    credit_limit: Money
    income: Money  # revenu mis en commun anticipé par mois (celui du dernier mois)
    housing: Money
    reference_spending: Money  # dépense mensuelle de référence (coussin)
    debt_rate: float
    asset_rate: float
    min_repayment: float
    cash_buffer_months: float


@dataclass(frozen=True, slots=True)
class MonthOutcome:
    plan: AllocationPlan
    service_due: Money  # intérêts dus + m·dette du mois
    arrears: Money  # arriérés après le service du mois
    debt: Money  # dette en fin de mois projeté (intérêts compris)
    reserves: Money  # trésorerie résiduelle + actifs : le coussin du critère C5 (J54)


def project(
    template: Template,
    demands: Sequence[MemberDemand] | Tiers,
    outlook: Outlook,
    params: TemplateParams,
    months: int,
) -> list[MonthOutcome]:
    """Rejoue le gabarit sur ``months`` mois : mois 0 = l'état réel, puis chaque mois le
    revenu anticipé, les mêmes demandes, les intérêts et le balayage du coussin (SM11)."""
    prepared = demands if isinstance(demands, Tiers) else tiers(demands)
    asset_rate = Decimal(repr(outlook.asset_rate))
    debt_rate = Decimal(repr(outlook.debt_rate))
    buffer = q(outlook.reference_spending * Decimal(repr(outlook.cash_buffer_months)))
    cash, assets, debt = outlook.cash, outlook.assets, outlook.debt
    arrears, interest_due = outlook.arrears, outlook.interest_due
    limit = outlook.credit_limit
    outcomes: list[MonthOutcome] = []
    for month in range(months):
        if month > 0:
            cash += outlook.income
        housing = settle_housing(
            cash=cash, assets=assets, debt=debt, housing=outlook.housing, credit_limit=limit
        )
        cash += housing.withdrawal + housing.borrowing - housing.paid
        assets -= housing.withdrawal
        debt += housing.borrowing
        due = service_due(debt, interest_due, outlook.min_repayment)
        funding = Funding(cash, assets, max(ZERO, limit - debt), debt, due)
        plan = apply_template(template, prepared, funding, params)
        assets += plan.savings - plan.withdrawal
        debt += plan.borrowing - plan.service_paid - plan.extra_repayment
        arrears = next_arrears(arrears, due, plan, debt)
        reserves = plan.cash_left + assets
        # TEMPS 3.3, dans l'ordre de l'exécution : revenu des actifs, intérêts, coussin
        cash = plan.cash_left + q(assets * asset_rate)
        interest_due = q(debt * debt_rate)
        debt += interest_due
        swept = max(ZERO, cash - buffer)
        cash, assets = cash - swept, assets + swept
        outcomes.append(MonthOutcome(plan, due, arrears, debt, reserves))
    return outcomes
