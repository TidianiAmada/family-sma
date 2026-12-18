"""Santé et capacité de travail (ODD SM2 chocs, SM3 dynamique).

Fonctions pures. Les tirages (flux ``health`` de la personne) sont faits par l'appelant, en
nombre constant par pas : ``onset`` et ``severity`` à l'étape 0.2, ``recovery`` au TEMPS 1.

- Santé de référence : ``h*(a) = 1 − η_old·max(0, a − decline_from)``.
- Non malade : ``h ← h + ρ_h·(h* − h)``.
- Malade et soigné (dépense de santé au-delà de la routine ≥ ``c_care·severity``, aux prix
  du pas de la dépense, J51) : guérison avec ``p_rec_T`` et ``h ← h + γ_care·(h* − h)``.
- Malade et non soigné : ``h ← h − κ_U·severity`` ; guérison spontanée avec ``p_rec_U``.
- Malnutrition : si ``s_ALIM < φ_sub``, ``h ← h − κ_F·(φ_sub − s_ALIM)``.
- ``h`` borné à [0, 1] ; capacité de travail ``wc = h × g(a)``.
"""

from dataclasses import dataclass
from decimal import Decimal

from family_abm.config.schemas import HealthParams
from family_abm.core.curves import piecewise_linear, step_lookup
from family_abm.core.types import Money, q


def reference_health(age_years: float, params: HealthParams) -> float:
    """``h*(a)``, bornée à [0, 1]."""
    decline = params.old_age_decline * max(0.0, age_years - params.decline_from)
    return min(1.0, max(0.0, 1.0 - decline))


def work_capacity(health: float, age_years: float, params: HealthParams) -> float:
    """``wc = h × g(a)`` ; ``g = 0`` avant la première ancre de ``capacity_by_age``."""
    profile = piecewise_linear(params.capacity_by_age, age_years)
    return health * (profile if profile is not None else 0.0)


@dataclass(frozen=True, slots=True)
class Onset:
    sick: bool
    severity: float


def draw_onset(
    sick: bool, age_years: float, params: HealthParams, onset: float, severity: float
) -> Onset | None:
    """Choc de santé de l'étape 0.2 : ``sick ← Bernoulli(p_sick(a))``, gravité uniforme.

    Rend ``None`` si la personne est déjà malade ou si le choc ne survient pas.
    """
    if sick or onset >= step_lookup(params.p_sick_by_age, age_years):
        return None
    return Onset(
        True, params.severity.low + severity * (params.severity.high - params.severity.low)
    )


def is_treated(
    health_spent: Money, *, routine: Money, severity: float, care_cost: float, price_index: float
) -> bool:
    """Soigné si la dépense de santé au-delà de la routine couvre ``c_care·severity·P`` (J51)."""
    threshold = q(Decimal(repr(care_cost * severity)) * Decimal(repr(price_index)))
    return health_spent - routine >= threshold


@dataclass(frozen=True, slots=True)
class HealthUpdate:
    health: float
    sick: bool
    recovered: bool


def update_health(
    health: float,
    *,
    sick: bool,
    severity: float,
    new_episode: bool,
    age_years: float,
    treated: bool,
    food_satisfaction: float | None,
    subsistence_share: float,
    params: HealthParams,
    recovery: float,
) -> HealthUpdate:
    """Mise à jour du TEMPS 1.2 (SM3), d'après les dépenses du pas précédent.

    Un épisode survenu à l'étape 0.2 de ce pas n'est ni soigné ni laissé sans soins avant
    le TEMPS 3 : il n'est pas évalué ce mois-ci (J50). Sans consommation alimentaire connue
    (premier pas), pas de terme de malnutrition.
    """
    target = reference_health(age_years, params)
    recovered = False
    if not sick:
        health += params.convergence * (target - health)
    elif not new_episode:
        if treated:
            health += params.care_gain * (target - health)
            recovered = recovery < params.recovery_treated
        else:
            health -= params.untreated_loss * severity
            recovered = recovery < params.recovery_untreated
    if food_satisfaction is not None and food_satisfaction < subsistence_share:
        health -= params.malnutrition_loss * (subsistence_share - food_satisfaction)
    return HealthUpdate(min(1.0, max(0.0, health)), sick and not recovered, recovered)
