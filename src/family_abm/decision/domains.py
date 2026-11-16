"""Domaines de décision : options, critères et évaluation sous anticipations (ODD SM6, SM10).

Lot L4a : demande de consommation (chaque personne) et allocation du foyer (le chef). L'usage
du temps et le recours aux soins suivent au lot L4b.

**Demande de consommation.** Niveau ℓ ∈ {sub = φ_sub ; norm = 1 ; asp = 1 + α_asp}, appliqué
à ALIM et AUTRES ; SANTÉ et EDUC sont demandées à hauteur de l'exigence (le recours aux soins
devient une décision au lot L4b). Critères, dans l'ordre :

- ``C_besoin_k`` : ``min(1, ρ̂·ℓ) ≥ A_k`` pour ALIM et AUTRES, ``ρ̂`` étant le ``ration_ratio``
  du pas précédent (anticipation naïve) ;
- ``C_retenue`` (à partir de l'âge où ``θ_ret`` est défini) : budget exact perçu (adulte ou
  chef) ⇒ demande totale ≤ ``θ_ret × trésorerie / nombre de membres`` ; signal « serré » ⇒
  demande totale ≤ ``θ_ret × Σ r_k`` ; signal « normal » ⇒ satisfait (J53).

**Allocation (chef).** Options : gabarits G1–G6 × ``education_priority``. Le chef rejoue le
gabarit sur son horizon (``economy.allocation.project``) et lit, chaque mois projeté :
C1 couverture vitale ``min_i``, C2 part des coûts EDUC couverte, C3 dette /
(12 × revenu mis en commun anticipé) ≤ ``D_tol``, C4 ``min_k (s_k − A_k)`` du chef ≥ 0,
C5 coussin (trésorerie résiduelle + actifs, J54) en mois de dépenses ≥ ``b_buf`` ; ordre de
priorité configuré (Q-E).
"""

import math
from collections.abc import Mapping, Sequence
from decimal import Decimal
from enum import StrEnum

from family_abm.config.schemas import AllocationSettings, HeadCriterion, Needs
from family_abm.core.types import Money, NeedKind, PersonId, q
from family_abm.decision.engine import Criterion, DecisionProblem
from family_abm.decision.perception import Percept
from family_abm.economy import needs as needs_model
from family_abm.economy.allocation import (
    MemberDemand,
    MonthOutcome,
    Outlook,
    Template,
    TemplateKind,
    TemplateParams,
    Tiers,
    project,
    tiers,
)

ZERO = Decimal(0)
SCALED_NEEDS = (NeedKind.FOOD, NeedKind.OTHER)

# --- demande de consommation


class DemandLevel(StrEnum):
    SUB = "sub"
    NORM = "norm"
    ASP = "asp"


def level_factor(level: DemandLevel, config: Needs) -> float:
    if level is DemandLevel.SUB:
        return config.subsistence_share
    if level is DemandLevel.NORM:
        return 1.0
    return 1.0 + config.aspiration_margin


def demand_amounts(
    level: DemandLevel, requirements: Mapping[NeedKind, Money], config: Needs
) -> dict[NeedKind, Money]:
    """Demande ``ℓ·r_k`` pour ALIM et AUTRES, exigence pour SANTÉ et EDUC."""
    factor = Decimal(repr(level_factor(level, config)))
    return {
        need: q(amount * factor) if need in SCALED_NEEDS else amount
        for need, amount in requirements.items()
    }


def vital_part(
    amounts: Mapping[NeedKind, Money],
    requirements: Mapping[NeedKind, Money],
    *,
    sick: bool,
    config: Needs,
) -> dict[NeedKind, Money]:
    """Part vitale de la demande : ``φ_sub·r_ALIM`` (dans la limite de la demande) et, en cas
    de maladie, la santé (SM4)."""
    vital = {
        NeedKind.FOOD: min(amounts[NeedKind.FOOD], needs_model.subsistence(requirements, config))
    }
    if sick:
        vital[NeedKind.HEALTH] = amounts.get(NeedKind.HEALTH, ZERO)
    return vital


def restraint_cap(percept: Percept, restraint: float | None, n_members: int) -> Money | None:
    """Plafond de C_retenue ; ``None`` si le critère est inactif ou satisfait d'office."""
    if restraint is None:
        return None
    factor = Decimal(repr(restraint))
    if percept.budget is not None:
        return q(max(ZERO, percept.budget) * factor / n_members)
    if percept.budget_tight:
        return q(sum(percept.requirements.values(), ZERO) * factor)
    return None


def demand_problem(
    percept: Percept,
    *,
    aspiration: Mapping[NeedKind, float],
    restraint: float | None,
    n_members: int,
    config: Needs,
    status_quo: str | None,
) -> DecisionProblem[DemandLevel]:
    """Domaine « demande de consommation » d'une personne au TEMPS 1.5."""
    expected_ratio = percept.ration_ratio
    cap = restraint_cap(percept, restraint, n_members)
    criteria = [Criterion(f"need_{k.value}", aspiration[k]) for k in SCALED_NEEDS]
    restrained = restraint is not None  # θ_ret n'est défini qu'à partir de 12 ans
    if restrained:
        criteria.append(Criterion("restraint", 1.0, at_most=True))

    def evaluate(level: DemandLevel, months: int) -> list[Sequence[float]]:
        coverage = min(1.0, expected_ratio * level_factor(level, config))
        values = [coverage] * len(SCALED_NEEDS)
        if restrained:
            total = sum(demand_amounts(level, percept.requirements, config).values(), ZERO)
            values.append(_ratio(total, cap))
        return [values] * months

    return DecisionProblem(
        domain="demand",
        options=tuple(DemandLevel),
        label=lambda level: level.value,
        criteria=tuple(criteria),
        evaluate=evaluate,
        most_gratifying=(DemandLevel.ASP.value,),
        status_quo=status_quo,
    )


def _ratio(total: Money, cap: Money | None) -> float:
    """``total / cap`` ; 0 si ``total`` est nul ou si le plafond n'existe pas (critère
    satisfait d'office), l'infini si le plafond est nul."""
    if cap is None or total <= 0:
        return 0.0
    if cap <= 0:
        return math.inf
    return float(total / cap)


# --- allocation du foyer (chef)


def _criterion(
    name: HeadCriterion, aspiration: Mapping[NeedKind, float], settings: AllocationSettings
) -> Criterion:
    if name == "vital":
        return Criterion("vital", aspiration[NeedKind.FOOD])
    if name == "schooling":
        return Criterion("schooling", aspiration[NeedKind.EDUCATION])
    if name == "debt":
        return Criterion("debt", settings.debt_tolerance, at_most=True)
    if name == "own_needs":
        return Criterion("own_needs", 0.0)
    return Criterion("buffer", settings.buffer_months)


def _vital_coverage(prepared: Tiers, outcome: MonthOutcome) -> float:
    """C1 : ``min_i`` (vital accordé / vital demandé), 1 si aucun vital n'est demandé."""
    shares = []
    for pid, vital in prepared.vital.parts.items():
        required = sum(vital.values(), ZERO)
        if required <= 0:
            continue
        granted = outcome.plan.grants.get(pid, {})
        covered = sum((min(granted.get(k, ZERO), v) for k, v in vital.items()), ZERO)
        shares.append(float(covered / required))
    return min(shares, default=1.0)


def _schooling(prepared: Tiers, outcome: MonthOutcome) -> float:
    """C2 : part des coûts EDUC demandés couverte, 1 si aucun n'est demandé."""
    required = prepared.education.total
    if required <= 0:
        return 1.0
    grants = outcome.plan.grants
    granted = sum(
        (grants.get(pid, {}).get(NeedKind.EDUCATION, ZERO) for pid in prepared.education.parts),
        ZERO,
    )
    return float(granted / required)


def allocation_problem(
    templates: Sequence[Template],
    demands: Sequence[MemberDemand],
    *,
    outlook: Outlook,
    params: TemplateParams,
    head_id: PersonId,
    head_requirements: Mapping[NeedKind, Money],
    head_aspiration: Mapping[NeedKind, float],
    settings: AllocationSettings,
    status_quo: str | None,
) -> DecisionProblem[Template]:
    """Domaine « allocation » du chef au TEMPS 2 (SM10)."""
    names = settings.criteria_order
    criteria = tuple(_criterion(n, head_aspiration, settings) for n in names)
    prepared = tiers(demands)
    denominator = outlook.income * settings.debt_income_months

    def month_values(outcome: MonthOutcome) -> list[float]:
        granted = outcome.plan.grants.get(head_id, {})
        own = min(
            (
                min(1.0, float(granted.get(k, ZERO) / r)) - head_aspiration[k]
                for k, r in head_requirements.items()
                if r > 0
            ),
            default=0.0,
        )
        values: dict[HeadCriterion, float] = {
            "vital": _vital_coverage(prepared, outcome),
            "schooling": _schooling(prepared, outcome),
            "debt": _ratio(outcome.debt, denominator),
            "own_needs": own,
            "buffer": _ratio(outcome.reserves, outlook.reference_spending),
        }
        return [values[n] for n in names]

    def evaluate(template: Template, months: int) -> list[Sequence[float]]:
        return [month_values(o) for o in project(template, prepared, outlook, params, months)]

    gratifying = tuple(t.label for t in templates if t.kind is TemplateKind.BORROW)
    return DecisionProblem(
        domain="allocation",
        options=tuple(templates),
        label=lambda template: template.label,
        criteria=criteria,
        evaluate=evaluate,
        most_gratifying=gratifying,  # toutes les déclinaisons de G5 (J55)
        status_quo=status_quo,
    )
