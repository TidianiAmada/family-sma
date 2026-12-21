"""Besoins, exigences et satisfaction (ODD SM4).

Catégories : ALIM (vital jusqu'au seuil de subsistance), SANTÉ (vital pour un malade qui se
soigne, J80),
EDUC (si inscrit), AUTRES. Le logement et l'énergie forment une charge fixe du foyer
(``F_house``), payée avant toute allocation.

- Exigence par âge : ``r_k(a) = r_k^ref × e_k(a)``, échelle d'équivalence paramétrique
  ``e_k(a) = e0_k + (1 − e0_k)·min(1, a/a_ad)`` avant 60 ans, ``1 − e_old·(a − 60)`` après.
- EDUC : coût de scolarité du niveau, si inscrit. SANTÉ : ``r_routine(a) + [sick]·c_care·severity``.
- Satisfaction réalisée : ``s_k = min(1, x_k / r_k)``.
- Niveaux du langage d'actions (ODD v2 SM6.1, J67) : ``sub`` = φ_sub, ``norm`` = 1,
  ``asp`` = 1 + α_asp, appliqués à ALIM et AUTRES ; SANTÉ et ÉDUC à hauteur de l'exigence.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from family_abm.config.schemas import Needs, ScaledNeed
from family_abm.core.curves import step_lookup
from family_abm.core.types import Money, NeedKind, q
from family_abm.protocol.actions import DemandLevel

SCALED_NEEDS = (NeedKind.FOOD, NeedKind.OTHER)
ZERO_MONEY = Decimal(0)


def equivalence(age_years: float, need: ScaledNeed, needs: Needs) -> float:
    """``e_k(a)`` de l'échelle paramétrique (SM4), jamais négative."""
    if age_years < needs.old_age:
        share = min(1.0, age_years / needs.adult_age)
        return need.child_share + (1.0 - need.child_share) * share
    return max(0.0, 1.0 - needs.old_age_decline * (age_years - needs.old_age))


def requirements(
    age_years: float,
    *,
    enrolled: bool,
    educ_years: float,
    sick: bool,
    severity: float,
    care_cost: float,
    needs: Needs,
    price_index: float,
) -> dict[NeedKind, Money]:
    """Exigences mensuelles ``r_k`` de la personne, aux prix du pas (FCFA)."""
    price = Decimal(repr(price_index))
    values = {
        NeedKind.FOOD: needs.food.reference * equivalence(age_years, needs.food, needs),
        NeedKind.OTHER: needs.other.reference * equivalence(age_years, needs.other, needs),
        NeedKind.HEALTH: step_lookup(needs.health_routine_by_age, age_years)
        + (care_cost * severity if sick else 0.0),
    }
    amounts = {kind: q(Decimal(repr(value)) * price) for kind, value in values.items()}
    if enrolled:
        amounts[NeedKind.EDUCATION] = education_cost(educ_years, needs, price_index)
    return amounts


def education_cost(educ_years: float, needs: Needs, price_index: float) -> Money:
    """``r_EDUC`` d'un inscrit (SM4) : coût mensuel de scolarité de son niveau, selon ses années
    validées, aux prix du pas (FCFA)."""
    cost = step_lookup(needs.education_cost_by_years, educ_years)
    return q(Decimal(repr(cost)) * Decimal(repr(price_index)))


def routine_health(age_years: float, needs: Needs, price_index: float) -> Money:
    """Dépense de santé de routine ``r_routine(a)`` aux prix du pas (SM4)."""
    routine = step_lookup(needs.health_routine_by_age, age_years)
    return q(Decimal(repr(routine)) * Decimal(repr(price_index)))


def reference_spending(
    housing_cost: float, requirements_of: Iterable[Mapping[NeedKind, Money]], price_index: float
) -> Money:
    """Dépense mensuelle de référence d'un foyer : ``F_house·P`` plus les exigences ``r_k`` de
    ses membres (base de la trésorerie initiale, §5.1, J50 (9))."""
    total = q(Decimal(repr(housing_cost)) * Decimal(repr(price_index)))
    for required in requirements_of:
        total += sum(required.values(), Decimal(0))
    return total


def subsistence(requirements_of: Mapping[NeedKind, Money], needs: Needs) -> Money:
    """Part vitale de l'alimentation : ``φ_sub·r_ALIM`` (SM4)."""
    return q(requirements_of[NeedKind.FOOD] * Decimal(repr(needs.subsistence_share)))


def satisfaction(consumed: Money, required: Money) -> float:
    """``s_k = min(1, x_k / r_k)`` ; 1 si rien n'est requis."""
    if required <= 0:
        return 1.0
    return min(1.0, float(consumed / required))


def level_factor(level: DemandLevel, config: Needs) -> float:
    """Facteur d'un niveau, en part de l'exigence (SM6.1)."""
    if level is DemandLevel.SUB:
        return config.subsistence_share
    if level is DemandLevel.NORM:
        return 1.0
    return 1.0 + config.aspiration_margin


def demand_amounts(
    food: DemandLevel,
    other: DemandLevel,
    requirements_of: Mapping[NeedKind, Money],
    config: Needs,
) -> dict[NeedKind, Money]:
    """Montants ``ℓ_k·r_k`` pour ALIM et AUTRES, exigence pour SANTÉ et ÉDUC (SM6.1)."""
    levels = {NeedKind.FOOD: food, NeedKind.OTHER: other}
    return {
        need: (
            q(amount * Decimal(repr(level_factor(levels[need], config))))
            if need in SCALED_NEEDS
            else amount
        )
        for need, amount in requirements_of.items()
    }


@dataclass(frozen=True, slots=True)
class LevelMenu:
    """Menu chiffré de la demande d'un membre, remis dans sa situation (ODD v2 SM13 ;
    J72 (4)) : ce que vaut chaque niveau, calculé par le monde comme l'exécuteur le traduit.

    Il ne porte que les niveaux présentés au membre (``world.presentation``). Le témoin et
    ``LLMMind`` reçoivent ainsi les mêmes faits du monde (φ_sub, α_asp, exigences aux prix du
    pas) ; le niveau ALIM et le niveau AUTRES d'une action se lisent besoin par besoin dans
    ``amounts``. En lecture seule.
    """

    factors: Mapping[DemandLevel, float]  # ℓ en part de l'exigence : φ_sub, 1, 1 + α_asp
    amounts: Mapping[DemandLevel, Mapping[NeedKind, Money]]  # FCFA/mois, par besoin


def level_menu(
    requirements_of: Mapping[NeedKind, Money], config: Needs, levels: Sequence[DemandLevel]
) -> LevelMenu:
    """Menu chiffré d'un membre à partir de ses exigences du pas.

    Parameters
    ----------
    requirements_of
        Exigences ``r_k`` du membre au pas, FCFA/mois aux prix du pas (perception du TEMPS 1.1).
    config
        Besoins (``needs.yaml``) : φ_sub et α_asp.
    levels
        Niveaux présentés au membre.

    Returns
    -------
    LevelMenu
        Pour chaque niveau ℓ présenté : ``level_factor(ℓ)`` et ``demand_amounts(ℓ, ℓ)``, soit
        ``ℓ·r_k`` pour ALIM et AUTRES et l'exigence pour SANTÉ et ÉDUC.

    Référence : ODD v2 SM6.1, SM13 ; J72 (4).
    """
    return LevelMenu(
        factors=MappingProxyType({level: level_factor(level, config) for level in levels}),
        amounts=MappingProxyType(
            {
                level: MappingProxyType(demand_amounts(level, level, requirements_of, config))
                for level in levels
            }
        ),
    )


def vital_part(
    amounts: Mapping[NeedKind, Money],
    requirements_of: Mapping[NeedKind, Money],
    *,
    sick: bool,
    config: Needs,
) -> dict[NeedKind, Money]:
    """Part vitale : ``φ_sub·r_ALIM`` (dans la limite du montant ALIM) et, si ``sick``, la
    santé (SM4, SM6.1). ``sick`` : malade qui ne reporte pas ses soins (J80)."""
    vital = {NeedKind.FOOD: min(amounts[NeedKind.FOOD], subsistence(requirements_of, config))}
    if sick:
        vital[NeedKind.HEALTH] = amounts.get(NeedKind.HEALTH, ZERO_MONEY)
    return vital
