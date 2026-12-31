"""Calcul de l'allocation d'un mois à partir de l'action ``allocate`` (ODD v2 SM6.2 ; v1.0
SM10, SM12 ; J53, J54, J55, J67).

Fonctions pures, en montants décimaux au centime, sans tirage aléatoire et sans écriture :
l'exécuteur (``world.executor``) écrit au Ledger le plan calculé ici, et la projection des
options de référence (``world.projection``) rejoue le même calcul sur l'horizon du chef (J53,
J85).

Ordre : ``F_house`` → vital (``φ_sub·r_ALIM`` et soins si malade, financé au besoin par les
actifs puis l'emprunt dans la limite du crédit, puis réduit au prorata) → service de la dette
(J54 : le vital passe avant la dette) → structure de l'action :

- ``tiers`` : remboursement supplémentaire ``ρ_x·(dette − service)`` si demandé → éducation
  dans son palier (ordre ``priority``, couverte au besoin par les actifs puis l'emprunt si
  ``borrow`` ; avec un seul élève, ``min(disponible, frais)`` quelle que soit la priorité,
  J108 (1)) ou dans le reste → réserve ``s_res·trésorerie`` si demandée → reste au prorata
  des cibles (poids ``w_i = 1``) ;
- ``prorata`` : toutes les cibles réduites d'un même facteur sur la trésorerie, puis le manque
  de vital complété par les actifs puis l'emprunt ; le service sur ce qui reste (J55).

Les montants accordés au prorata sont arrondis au centime inférieur : la somme accordée ne
dépasse jamais les ressources. Un palier des études à un seul élève n'est pas servi au prorata
mais à hauteur de ``min(disponible, frais)``, comme par les ordres successifs (J108 (1)).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import ROUND_DOWN, Decimal
from types import MappingProxyType
from typing import NamedTuple, assert_never

from family_abm.config.schemas import Finance, Needs
from family_abm.core.types import MONEY_QUANTUM, Money, NeedKind, PersonId, q
from family_abm.protocol.actions import (
    CareOption,
    DemandAction,
    DemandLevel,
    EducationInRemainder,
    EducationOwnTier,
    ProrataStructure,
    TieredStructure,
)
from family_abm.world import needs

ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class MemberDemand:
    """Demande d'un membre (TEMPS 1.5), ou cible que le chef lui accorde (TEMPS 2) : montant
    par besoin et part vitale."""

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
class DemandBasis:
    """Ce que le monde lit pour traduire des niveaux en montants pour un membre : âge,
    exigences ``r_k`` du pas, maladie et indice des prix, tels que perçus au TEMPS 1, et la
    décision de soins du malade (J80)."""

    person_id: PersonId
    age_years: float
    requirements: Mapping[NeedKind, Money]
    sick: bool
    price_index: float  # indice des prix du pas, celui des exigences (SM4)
    # soins reportés (option ``postpone``, J80) : SANTÉ à la routine, hors de la part vitale
    care_postponed: bool = False


def member_demand(
    basis: DemandBasis, food: DemandLevel, other: DemandLevel, config: Needs
) -> MemberDemand:
    """Montants et part vitale pour des niveaux ALIM et AUTRES (SM6.1) : la demande d'un
    membre, ou la cible du niveau que le chef lui accorde. Si le malade reporte ses soins, la
    demande SANTÉ est sa routine ``r_routine(a)`` aux prix du pas, celle d'un membre en bonne
    santé, et la part vitale ne contient pas la santé (J80)."""
    amounts = needs.demand_amounts(food, other, basis.requirements, config)
    if basis.care_postponed:
        amounts[NeedKind.HEALTH] = needs.routine_health(basis.age_years, config, basis.price_index)
    care_sought = basis.sick and not basis.care_postponed
    vital = needs.vital_part(amounts, basis.requirements, sick=care_sought, config=config)
    # figés : la même demande va à l'esprit du chef, puis à l'exécuteur qui l'écrit (J70)
    return MemberDemand(
        basis.person_id, basis.age_years, MappingProxyType(amounts), MappingProxyType(vital)
    )


@dataclass(frozen=True, slots=True)
class DemandRecord:
    """Demande d'un membre au pas (TEMPS 1.5) : l'action qu'il a émise, ce qui la traduit en
    montants, et ces montants, traduits par l'exécuteur (SM6.1 ; J70)."""

    action: DemandAction
    basis: DemandBasis
    demand: MemberDemand

    @property
    def person_id(self) -> PersonId:
        return self.basis.person_id


def with_care(record: DemandRecord, option: CareOption, config: Needs) -> DemandRecord:
    """La demande d'un malade selon sa décision de soins (SM6.1, SM6.2 ; J80) : telle quelle
    s'il se soigne ; s'il reporte, les mêmes niveaux traduits de nouveau sur une base qui note
    le report. Le même calcul sert l'exécuteur et le menu chiffré des soins (J72 (4))."""
    postponed = option is CareOption.POSTPONE
    if postponed == record.basis.care_postponed:
        return record
    basis = replace(record.basis, care_postponed=postponed)
    action = record.action
    return DemandRecord(action, basis, member_demand(basis, action.food, action.other, config))


@dataclass(frozen=True, slots=True)
class AllocationParams:
    """Paramètres du monde lus par l'exécution d'une structure (``config/economic_params.yaml``,
    ``finance``)."""

    extra_repayment_share: float  # ρ_x : remboursement supplémentaire, part de la dette
    savings_reserve_share: float  # s_res : réserve d'épargne, part de la trésorerie
    min_repayment: float  # m : service de la dette = intérêts + m·dette

    @classmethod
    def from_finance(cls, finance: Finance) -> "AllocationParams":
        """Les trois paramètres, lus dans ``economic_params.finance`` (J69 (6))."""
        return cls(
            finance.extra_repayment_share, finance.savings_reserve_share, finance.min_repayment
        )


@dataclass(frozen=True, slots=True)
class FinancialConditions:
    """Conditions financières du monde, remises au chef dans sa situation d'allocation (ODD v2
    SM13 ; J72 (4)) : les paramètres de ``economic_params.finance`` qu'appliquent l'exécution
    d'une structure (``params`` : ρ_x, s_res, m) et la clôture financière du mois (taux,
    coussin). Le plafond de crédit L est dans l'état financier du foyer (``HouseholdFinances``)."""

    debt_rate: float  # r_d : intérêt débiteur mensuel
    asset_rate: float  # r_a : revenu mensuel des actifs
    cash_buffer_months: float  # c_buf : au-delà, la trésorerie va aux actifs (SM9)
    params: AllocationParams

    @classmethod
    def from_finance(cls, finance: Finance) -> "FinancialConditions":
        """Les conditions du pas, lues dans ``economic_params.finance`` (J72 (4))."""
        return cls(
            finance.debt_rate,
            finance.asset_rate,
            finance.cash_buffer_months,
            AllocationParams.from_finance(finance),
        )


@dataclass(frozen=True, slots=True)
class Funding:
    """Ce que l'allocation peut mobiliser une fois ``F_house`` payé."""

    cash: Money
    assets: Money
    borrowing_room: Money  # max(0, L − dette)
    debt: Money
    service_due: Money = ZERO  # intérêts dus + m·dette, payé après le vital (J54)


@dataclass(frozen=True, slots=True)
class AllocationPlan:
    """Plan d'allocation d'un mois, en FCFA au centime : parts accordées par membre et par
    besoin, mouvements de trésorerie qui les financent, et trésorerie qui reste. Par
    construction, parts + service + remboursement supplémentaire + réserve + trésorerie
    restante = trésorerie + retrait + emprunt."""

    grants: Mapping[PersonId, Mapping[NeedKind, Money]]
    withdrawal: Money = ZERO  # actifs → trésorerie
    borrowing: Money = ZERO  # emprunt → trésorerie
    service_paid: Money = ZERO  # service de la dette, payé après le vital (J54)
    extra_repayment: Money = ZERO  # remboursement supplémentaire (``extra_repayment``)
    savings: Money = ZERO  # réserve d'épargne (``savings_reserve``), trésorerie → actifs
    cash_left: Money = ZERO  # trésorerie après allocation

    def granted(self, person_id: PersonId) -> Money:
        """Total accordé au membre (zéro s'il n'a aucune part)."""
        return sum(self.grants.get(person_id, {}).values(), ZERO)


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
    """Ressources mobilisables pendant le calcul d'une allocation."""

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
    """Paliers des cibles d'un pas, calculés une fois et réutilisés par chaque structure et
    chaque mois projeté."""

    everything: Tier
    vital: Tier
    education: Tier
    rest: Tier  # hors vital et hors éducation
    rest_with_education: Tier  # hors vital (éducation dans le reste)
    younger_first: tuple[MemberDemand, ...]
    eldest_first: tuple[MemberDemand, ...]


def tiers(demands: Sequence[MemberDemand]) -> Tiers:
    """Découpe les cibles en paliers : vital, éducation, reste (SM6.2)."""
    without_vital = {
        d.person_id: {k: v - d.vital.get(k, ZERO) for k, v in d.amounts.items()} for d in demands
    }
    rest: dict[PersonId, dict[NeedKind, Money]] = {
        pid: {k: v for k, v in amounts.items() if k is not NeedKind.EDUCATION}
        for pid, amounts in without_vital.items()
    }
    pupils = [d for d in demands if d.education > 0]
    return Tiers(
        everything=_tier({d.person_id: dict(d.amounts) for d in demands}),
        vital=_tier({d.person_id: dict(d.vital) for d in demands}),
        education=_tier({d.person_id: {NeedKind.EDUCATION: d.education} for d in pupils}),
        rest=_tier(rest),
        rest_with_education=_tier(without_vital),
        younger_first=tuple(sorted(pupils, key=lambda d: d.age_years)),
        eldest_first=tuple(sorted(pupils, key=lambda d: -d.age_years)),
    )


def allocate(
    structure: TieredStructure | ProrataStructure,
    demands: Sequence[MemberDemand] | Tiers,
    funding: Funding,
    params: AllocationParams,
) -> AllocationPlan:
    """Plan d'allocation d'une structure, après ``F_house`` (ordre du docstring du module)."""
    prepared = demands if isinstance(demands, Tiers) else tiers(demands)
    pot = _Pot(funding, funding.cash)
    if isinstance(structure, ProrataStructure):
        return _prorata(pot, prepared, funding)
    return _tiered(pot, structure, prepared, funding, params)


def _tiered(
    pot: _Pot,
    structure: TieredStructure,
    prepared: Tiers,
    funding: Funding,
    params: AllocationParams,
) -> AllocationPlan:
    """Paliers : vital, service, remboursement supplémentaire, éducation, réserve, reste."""
    pot.raise_to(prepared.vital.total)
    pot.grant_share(prepared.vital)
    service = min(pot.available, funding.service_due)
    pot.available -= service
    extra = ZERO
    if structure.extra_repayment:
        remaining_debt = max(ZERO, funding.debt - service)
        share = Decimal(repr(params.extra_repayment_share))
        extra = min(pot.available, q(remaining_debt * share))
        pot.available -= extra
    education = structure.education
    if isinstance(education, EducationInRemainder):
        rest = prepared.rest_with_education
    else:
        rest = prepared.rest
        _own_tier_education(pot, education, prepared)
    savings = ZERO
    if structure.savings_reserve:
        reserve = q(funding.cash * Decimal(repr(params.savings_reserve_share)))
        savings = min(pot.available, reserve)
        pot.available -= savings
    pot.grant_share(rest)
    return _plan(pot, service, extra, savings)


def _own_tier_education(pot: _Pot, rule: EducationOwnTier, prepared: Tiers) -> None:
    """Palier de l'éducation, couvert au besoin par les actifs puis l'emprunt si ``borrow``,
    servi dans l'ordre ``priority``. Un seul élève n'a pas d'ordre : ``proportional`` le sert
    alors comme les ordres successifs, sans l'arrondi du prorata, et les trois priorités
    donnent le même plan (J108 (1))."""
    if rule.borrow:
        pot.raise_to(prepared.education.total)
    several_pupils = len(prepared.younger_first) > 1
    match rule.priority:
        case "proportional" if several_pupils:
            pot.grant_share(prepared.education)
            return
        case "proportional" | "younger_first":
            order = prepared.younger_first
        case "eldest_first":
            order = prepared.eldest_first
        case unreachable:
            assert_never(unreachable)
    for d in order:
        pot.grant(d.person_id, NeedKind.EDUCATION, min(pot.available, d.education))


def _prorata(pot: _Pot, prepared: Tiers, funding: Funding) -> AllocationPlan:
    """Toutes les cibles réduites d'un même facteur sur la trésorerie, puis le manque de vital
    de chacun complété par les actifs puis l'emprunt (garantie du vital, emprunt réservé au
    vital) ; le service de la dette sur ce qui reste (J54, J55)."""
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
        grants={pid: dict(amounts) for pid, amounts in pot.grants.items()},
        withdrawal=pot.withdrawal,
        borrowing=pot.borrowing,
        service_paid=service,
        extra_repayment=extra,
        savings=savings,
        cash_left=pot.available,
    )


# --- créances prioritaires : F_house, puis le service de la dette après le vital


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
    """Service dû : ``intérêts + m·dette``, borné par la dette (SM9)."""
    return min(debt, interest_due + q(debt * Decimal(repr(min_repayment))))


def next_arrears(arrears: Money, due: Money, plan: AllocationPlan, debt: Money) -> Money:
    """Arriérés : impayé cumulé du service, réduit par le remboursement supplémentaire, borné
    par la dette (J44, J53)."""
    unpaid = arrears + due - plan.service_paid - plan.extra_repayment
    return min(debt, max(ZERO, unpaid))


# --- un mois : créances, allocation, arriérés


@dataclass(frozen=True, slots=True)
class HouseholdFinances:
    """Stocks du foyer au TEMPS 2, avant ``F_house``."""

    cash: Money
    assets: Money
    debt: Money
    arrears: Money
    interest_due: Money  # intérêts acquis au pas précédent, dus ce pas
    credit_limit: Money


@dataclass(frozen=True, slots=True)
class MonthAllocation:
    """Ce que l'exécuteur écrit au TEMPS 2 : ``F_house``, puis le plan ; et les stocks qui en
    résultent."""

    housing: HousingClaim
    service_due: Money  # intérêts dus + m·dette du mois
    plan: AllocationPlan
    arrears: Money  # arriérés après le service du mois
    assets: Money  # actifs après l'allocation
    debt: Money  # dette après l'allocation, avant les intérêts du mois


@dataclass(frozen=True, slots=True)
class AllocatedMonth:
    """Les entrées de l'allocation exécutée au pas : structure choisie par le chef, cibles des
    niveaux accordés, finances et logement d'avant l'exécution. Elles permettent de rejouer le
    mois avec d'autres frais d'éducation (``world.projection.education_coverage``, J87)."""

    structure: TieredStructure | ProrataStructure
    targets: tuple[MemberDemand, ...]
    finances: HouseholdFinances
    housing: Money
    params: AllocationParams


def allocate_month(
    structure: TieredStructure | ProrataStructure,
    demands: Sequence[MemberDemand] | Tiers,
    finances: HouseholdFinances,
    *,
    housing: Money,
    params: AllocationParams,
) -> MonthAllocation:
    """``F_house`` (financé comme le vital), service dû, plan de la structure, arriérés."""
    claim = settle_housing(
        cash=finances.cash,
        assets=finances.assets,
        debt=finances.debt,
        housing=housing,
        credit_limit=finances.credit_limit,
    )
    cash = finances.cash + claim.withdrawal + claim.borrowing - claim.paid
    assets = finances.assets - claim.withdrawal
    debt = finances.debt + claim.borrowing
    due = service_due(debt, finances.interest_due, params.min_repayment)
    funding = Funding(cash, assets, max(ZERO, finances.credit_limit - debt), debt, due)
    plan = allocate(structure, demands, funding, params)
    assets += plan.savings - plan.withdrawal
    debt += plan.borrowing - plan.service_paid - plan.extra_repayment
    arrears = next_arrears(finances.arrears, due, plan, debt)
    return MonthAllocation(claim, due, plan, arrears, assets, debt)
