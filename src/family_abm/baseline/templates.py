"""Gabarits d'allocation du chef et sa projection : heuristique du témoin ``RuleMind`` (ODD
v1.0 SM10 ; v2 SM6.1, SM21 ; J53, J67, J70).

Le chef choisit un gabarit G1–G6 décliné selon la priorité scolaire, puis le compile dans la
structure de l'action ``allocate`` (``Template.structure``, tableau de compilation de SM6.1) ;
le monde exécute la structure (``world.allocation``, ``world.executor``) et ne connaît pas les
gabarits. Pour évaluer un gabarit, le chef rejoue sur son horizon, sous anticipations naïves,
le calcul même du monde (``project``, J53).

- G1 PALIERS ; G2 VITAL_PRORATA (l'éducation passe dans le reste) ; G3 PRORATA (toutes les
  demandes réduites d'un même facteur) ; G4 DÉSENDETTEMENT (G1 avec un remboursement
  supplémentaire ``ρ_x`` après le service de la dette) ; G5 EMPRUNT (G1 en couvrant au
  besoin l'éducation par les actifs puis l'emprunt) ; G6 ÉPARGNE (G1 en réservant ``s_res``
  avant le reste).

Le témoin accorde à chaque membre le niveau qu'il a demandé (``compile_template``) : son
action est toujours recevable (J69 (3)).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from functools import cache

from family_abm.core.types import EducationPriority, Money, q
from family_abm.protocol.actions import (
    AllocationAction,
    EducationInRemainder,
    EducationOwnTier,
    MemberGrant,
    ProrataStructure,
    TieredStructure,
)
from family_abm.world.allocation import (
    AllocationParams,
    AllocationPlan,
    HouseholdFinances,
    MemberDemand,
    Tiers,
    allocate_month,
    tiers,
)
from family_abm.world.perception import RequestView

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
        return _compile(self.kind, self.priority)


@cache
def _compile(kind: TemplateKind, priority: EducationPriority) -> TieredStructure | ProrataStructure:
    """Compilation d'un gabarit, gardée en cache : les structures sont immuables, et la
    projection du chef les demande à chaque décision pour les 18 gabarits."""
    if kind is TemplateKind.PRORATA:
        return ProrataStructure(tiering="prorata")
    education: EducationOwnTier | EducationInRemainder
    if kind is TemplateKind.VITAL_PRORATA:
        education = EducationInRemainder(placement="in_remainder")
    else:
        education = EducationOwnTier(
            placement="own_tier", priority=priority, borrow=kind is TemplateKind.BORROW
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


def compile_template(template: Template, requests: Sequence[RequestView]) -> AllocationAction:
    """Le gabarit dans l'action ``allocate`` : sa structure, et pour chaque membre, dans l'ordre
    des demandes, le niveau qu'il a demandé (ODD v2 SM6.1, SM21 ; J67)."""
    granted = tuple(
        MemberGrant(member=r.person_id, food=r.action.food, other=r.action.other) for r in requests
    )
    return AllocationAction(kind="allocate", granted=granted, structure=template.structure())


# --- projection du chef (SM10, J53) : le calcul du monde rejoué sous anticipations naïves


@dataclass(frozen=True, slots=True)
class Outlook:
    """Ce que le chef sait au TEMPS 2 : l'état financier du foyer, tel que l'exécuteur le relit
    (``world.executor.household_finances`` ; perception exacte, SM5), et ses anticipations
    naïves pour les mois suivants."""

    finances: HouseholdFinances
    income: Money  # revenu mis en commun anticipé par mois (celui du dernier mois)
    housing: Money
    reference_spending: Money  # dépense mensuelle de référence (coussin)
    debt_rate: float
    asset_rate: float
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
    params: AllocationParams,
    months: int,
) -> list[MonthOutcome]:
    """Rejoue le gabarit compilé sur ``months`` mois : mois 0 = l'état réel, puis chaque mois
    le revenu anticipé, les mêmes demandes, les intérêts et le balayage du coussin (SM9). Le
    mois 0 est le calcul que l'exécuteur écrit (``world.allocation.allocate_month``) pour le
    témoin, qui accorde à chaque membre le niveau qu'il a demandé (J69 (3))."""
    prepared = demands if isinstance(demands, Tiers) else tiers(demands)
    structure = template.structure()
    asset_rate = Decimal(repr(outlook.asset_rate))
    debt_rate = Decimal(repr(outlook.debt_rate))
    buffer = q(outlook.reference_spending * Decimal(repr(outlook.cash_buffer_months)))
    start = outlook.finances
    cash, assets, debt = start.cash, start.assets, start.debt
    arrears, interest_due, limit = start.arrears, start.interest_due, start.credit_limit
    outcomes: list[MonthOutcome] = []
    for month in range(months):
        if month > 0:
            cash += outlook.income
        finances = HouseholdFinances(cash, assets, debt, arrears, interest_due, limit)
        result = allocate_month(
            structure, prepared, finances, housing=outlook.housing, params=params
        )
        plan = result.plan
        assets, debt, arrears = result.assets, result.debt, result.arrears
        reserves = plan.cash_left + assets
        # TEMPS 3.3, dans l'ordre de l'exécution : revenu des actifs, intérêts, coussin
        cash = plan.cash_left + q(assets * asset_rate)
        interest_due = q(debt * debt_rate)
        debt += interest_due
        swept = max(ZERO, cash - buffer)
        cash, assets = cash - swept, assets + swept
        outcomes.append(MonthOutcome(plan, result.service_due, arrears, debt, reserves))
    return outcomes
