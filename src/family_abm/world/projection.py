"""Projections du monde remises au chef : options de référence de l'allocation, et part des
frais de scolarité que l'allocation du mois couvrirait (ODD v2 SM6.2, SM13 ; v1.0 SM10 ; J53,
J85, J87).

Le monde rejoue chaque option de référence (``household.allocation.reference_options``) sur
l'horizon du chef, sous des anticipations naïves, par le calcul même que l'exécuteur écrit
(``world.allocation.allocate_month``), puis applique à chaque mois la règle de clôture que
``world.executor.close_finance`` écrit au Ledger (revenu des actifs, intérêts, coussin, dans
cet ordre) ; il en tire les grandeurs que lisent les critères C1 à C5
(``OptionOutlook``). Les deux esprits les reçoivent dans la situation d'allocation : ni le
témoin ni ``LLMMind`` ne rejouent le calcul du monde. Les seuils des critères n'interviennent
pas ici : ce sont des préférences de l'esprit (J72 (4)).

Pour l'inscription, il rejoue l'allocation que le chef vient de choisir, comme si les membres
concernés par la rentrée, et eux seuls, demandaient leurs frais (``education_coverage``).

Fonctions pures, sans tirage et sans écriture.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from types import MappingProxyType

from family_abm.config.schemas import ReferenceOption
from family_abm.core.types import Money, NeedKind, PersonId, q
from family_abm.protocol.actions import ProrataStructure, TieredStructure
from family_abm.world.allocation import (
    AllocatedMonth,
    AllocationPlan,
    FinancialConditions,
    HouseholdFinances,
    MemberDemand,
    Tiers,
    allocate_month,
    tiers,
)
from family_abm.world.perception import AllocationView, MonthOutlook, OptionOutlook, Percept

ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class MonthOutcome:
    """Un mois projeté d'une structure, en montants."""

    plan: AllocationPlan
    arrears: Money  # arriérés après le service du mois
    debt: Money  # dette en fin de mois projeté (intérêts compris)
    reserves: Money  # trésorerie résiduelle + actifs : le coussin du critère C5 (J54)


def project(
    structure: TieredStructure | ProrataStructure,
    prepared: Tiers,
    view: AllocationView,
    conditions: FinancialConditions,
    months: int,
) -> list[MonthOutcome]:
    """Rejoue la structure sur ``months`` mois, chaque membre recevant les niveaux qu'il a
    demandés : mois 0 = l'état réel du foyer, puis chaque mois le revenu du pas, les mêmes
    demandes, les intérêts et le balayage du coussin (SM9). Le mois 0 est ce que l'exécuteur
    écrit si le chef choisit cette structure et accorde les niveaux demandés (J69 (3))."""
    asset_rate = Decimal(repr(conditions.asset_rate))
    debt_rate = Decimal(repr(conditions.debt_rate))
    buffer = q(view.reference_spending * Decimal(repr(conditions.cash_buffer_months)))
    start = view.finances
    cash, assets, debt = start.cash, start.assets, start.debt
    arrears, interest_due, limit = start.arrears, start.interest_due, start.credit_limit
    outcomes: list[MonthOutcome] = []
    for month in range(months):
        if month > 0:
            cash += view.income
        finances = HouseholdFinances(cash, assets, debt, arrears, interest_due, limit)
        result = allocate_month(
            structure, prepared, finances, housing=view.housing, params=conditions.params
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
        outcomes.append(MonthOutcome(plan, arrears, debt, reserves))
    return outcomes


def option_outlooks(
    options: Sequence[ReferenceOption],
    head: Percept,
    view: AllocationView,
    conditions: FinancialConditions,
    *,
    months: int,
    debt_income_months: int,
) -> tuple[OptionOutlook, ...]:
    """Projette chaque option de référence et en rend les grandeurs des critères C1 à C5.

    Parameters
    ----------
    options
        Options de référence de la configuration ; leur ordre est gardé.
    head
        Perception du chef : ses exigences ``r_k`` servent aux grandeurs de C4.
    view, conditions
        Ce que le chef perçoit pour allouer, et les conditions financières du monde.
    months
        Nombre de mois projetés, le mois 0 compris : 1 + ⌈H⌉, H étant l'horizon du chef
        (``ProfileValues.projected_months``, SM1, J40).
    debt_income_months
        Dénominateur de C3, en mois du revenu mis en commun du pas.

    Returns
    -------
    tuple[OptionOutlook, ...]
        Une projection par option. Deux options de même structure partagent la même projection
        (la priorité scolaire est sans objet pour G2 et G3).

    Référence : ODD v2 SM13 ; v1.0 SM10 ; J53, J54, J85.
    """
    prepared = tiers([request.demand for request in view.requests])
    vital = {
        pid: part for pid, part in prepared.vital.parts.items() if sum(part.values(), ZERO) > 0
    }
    income = view.income * debt_income_months
    projected: dict[TieredStructure | ProrataStructure, tuple[MonthOutlook, ...]] = {}
    for option in options:
        if option.structure not in projected:
            projected[option.structure] = tuple(
                MonthOutlook(
                    vital=_vital_coverage(vital, outcome.plan),
                    schooling=_schooling(prepared, outcome.plan),
                    schooling_by_member=_schooling_by_member(prepared, outcome.plan),
                    debt_to_income=_ratio(outcome.debt, income),
                    head_needs=_head_coverage(head, outcome.plan),
                    reserve_months=_ratio(outcome.reserves, view.reference_spending),
                )
                for outcome in project(option.structure, prepared, view, conditions, months)
            )
    return tuple(OptionOutlook(o.id, o.structure, projected[o.structure]) for o in options)


def education_coverage(
    month: AllocatedMonth, costs: Mapping[PersonId, Money]
) -> dict[PersonId, float]:
    """Part des frais de scolarité de chaque membre concerné que l'allocation du mois
    couvrirait à la rentrée : « le coût passe dans le palier éducation du gabarit » (v1.0 SM10).

    Parameters
    ----------
    month
        Allocation exécutée au pas : structure, cibles, finances d'avant l'exécution.
    costs
        Frais mensuels à la rentrée de chaque membre concerné (FCFA/mois).

    Returns
    -------
    dict[PersonId, float]
        Pour chaque membre de ``costs``, dans le même ordre, frais accordés / frais ∈ [0, 1],
        1 si les frais sont nuls. Le mois est rejoué par le calcul même de l'exécution
        (``allocate_month``) avec ces frais pour seule demande d'éducation : la priorité scolaire
        et l'emprunt de la structure jouent, et les membres concernés se disputent les mêmes
        ressources.

    Référence : ODD v2 SM13 ; choix de l'auteur, J87 (4).
    """
    demands = [_with_education(target, costs.get(target.person_id)) for target in month.targets]
    plan = allocate_month(
        month.structure, demands, month.finances, housing=month.housing, params=month.params
    ).plan
    return {
        person_id: (
            float(plan.grants.get(person_id, {}).get(NeedKind.EDUCATION, ZERO) / cost)
            if cost > 0
            else 1.0
        )
        for person_id, cost in costs.items()
    }


def _with_education(target: MemberDemand, cost: Money | None) -> MemberDemand:
    """La cible du membre avec ``cost`` pour frais d'éducation, sans éducation si None."""
    amounts = dict(target.amounts)
    amounts.pop(NeedKind.EDUCATION, None)
    if cost is not None:
        amounts[NeedKind.EDUCATION] = cost
    return replace(target, amounts=MappingProxyType(amounts))


def _vital_coverage(
    demanded: Mapping[PersonId, Mapping[NeedKind, Money]], plan: AllocationPlan
) -> Mapping[PersonId, float]:
    """C1 : part de sa demande vitale accordée à chaque membre qui en a une."""
    shares: dict[PersonId, float] = {}
    for person_id, vital in demanded.items():
        granted = plan.grants.get(person_id, {})
        covered = sum((min(granted.get(k, ZERO), v) for k, v in vital.items()), ZERO)
        shares[person_id] = float(covered / sum(vital.values(), ZERO))
    return MappingProxyType(shares)


def _schooling(prepared: Tiers, plan: AllocationPlan) -> float:
    """C2 : part des coûts ÉDUC demandés couverte, 1 si aucun n'est demandé."""
    required = prepared.education.total
    if required <= 0:
        return 1.0
    granted = sum(
        (
            plan.grants.get(person_id, {}).get(NeedKind.EDUCATION, ZERO)
            for person_id in prepared.education.parts
        ),
        ZERO,
    )
    return float(granted / required)


def _schooling_by_member(prepared: Tiers, plan: AllocationPlan) -> Mapping[PersonId, float]:
    """Part des coûts ÉDUC de chaque élève couverte, dans l'ordre du foyer ; sans coût, un
    membre n'y figure pas. ``schooling`` en est le total, qui ne dit pas quel élève est servi."""
    return MappingProxyType(
        {
            person_id: float(
                plan.grants.get(person_id, {}).get(NeedKind.EDUCATION, ZERO)
                / part[NeedKind.EDUCATION]
            )
            for person_id, part in prepared.education.parts.items()
        }
    )


def _head_coverage(head: Percept, plan: AllocationPlan) -> Mapping[NeedKind, float]:
    """C4 : part couverte de chaque exigence du chef, bornée à 1 ; sans les exigences nulles."""
    granted = plan.grants.get(head.person_id, {})
    return MappingProxyType(
        {
            need: min(1.0, float(granted.get(need, ZERO) / required))
            for need, required in head.requirements.items()
            if required > 0
        }
    )


def _ratio(total: Money, denominator: Money) -> float:
    """``total / denominator`` ; 0 si ``total`` est nul, l'infini si le dénominateur l'est."""
    if total <= 0:
        return 0.0
    if denominator <= 0:
        return math.inf
    return float(total / denominator)
