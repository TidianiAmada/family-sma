"""Domaines de décision du témoin ``RuleMind`` : options, critères et évaluation sous
anticipations (ODD v1.0 SM6, SM10 ; v2 SM21).

Usage du temps et demande de consommation (chaque membre), recours aux soins (le malade
majeur, le chef pour un mineur), allocation du foyer (le chef), inscription scolaire (le chef).

**Usage du temps** (J79). Le membre choisit une option parmi celles que le menu chiffré de sa
situation lui ouvre (``world.environment.TimeUseMenu``). Critères, dans l'ordre : pour un
étudiant ``C_études``, ``C_ration``, ``C_santé`` ; pour les autres ``C_ration``, ``C_santé`` :

- ``C_ration`` : ``ρ̂(o) = min(1, max(0, ρ_last + π_i·Δyl(o)/D̄_foyer)) ≥ A_ALIM``, part
  servie anticipée, bornée à [0, 1] ;
- ``C_santé`` : ``h / h*(a) ≥ A_h``, identique pour toutes les options (la santé ne dépend
  pas des heures, SM3) ;
- ``C_études`` : l'option poursuit les études (1) ou non (0), seuil 1.

Statu quo : l'option courante, fait du monde. Option la plus gratifiante : celle de moindre
effort, sans travail ni recherche (``rest``, ``inactive``, ``study``).

**Demande de consommation.** Le témoin choisit un seul niveau ℓ ∈ {sub = φ_sub ; norm = 1 ;
asp = 1 + α_asp} et l'émet pour ALIM et AUTRES (action ``demand``, J67) ; SANTÉ et EDUC sont
demandées à hauteur de l'exigence (les soins sont décidés ensuite, J80). Le
monde traduit les niveaux en montants (``world.needs``) ; le témoin lit la part de l'exigence
et le montant de chaque niveau dans le menu chiffré de sa situation (``world.needs.LevelMenu``,
J72 (4)). Critères, dans l'ordre :

- ``C_besoin_k`` : ``min(1, ρ̂·ℓ) ≥ A_k`` pour ALIM et AUTRES, ``ρ̂`` étant le ``ration_ratio``
  du pas précédent (anticipation naïve) ;
- ``C_retenue`` (à partir de l'âge où ``θ_ret`` est défini) : budget exact perçu (adulte ou
  chef) ⇒ demande totale ≤ ``θ_ret × trésorerie / nombre de membres`` ; signal « serré » ⇒
  demande totale ≤ ``θ_ret × Σ r_k`` ; signal « normal » ⇒ satisfait (J53).

**Recours aux soins** (J80). Le décideur choisit, pour un malade, ``seek`` ou ``postpone``
dans le menu chiffré de sa situation (``world.health.CareMenu``). Critères, dans l'ordre :

- ``C_santé`` : ``h'(o) / h*(a) ≥ A_h``, santé du malade projetée au mois suivant avec l'option,
  rapportée à sa santé de référence ; ``A_h`` est l'aspiration SANTÉ du décideur ;
- ``C_retenue`` (à partir de l'âge où ``θ_ret`` est défini) : demande totale du malade avec
  l'option ≤ plafond de la retenue du décideur, celui de la demande.

Statu quo : l'option retenue à la décision précédente des soins de ce malade (donné par
l'esprit). Option la plus gratifiante : ``seek``, la plus forte consommation au pas.

**Allocation (chef).** Options : les options de référence de la situation (gabarits G1–G6 ×
``education_priority``), que le monde a projetées sur l'horizon du chef
(``world.perception.OptionOutlook`` ; J85). Le témoin y lit, chaque mois projeté :
C1 couverture vitale ``min_i``, C2 part des coûts EDUC couverte, C3 dette /
(12 × revenu mis en commun anticipé) ≤ ``D_tol``, C4 ``min_k (s_k − A_k)`` du chef ≥ 0,
C5 coussin (trésorerie résiduelle + actifs, J54) en mois de dépenses ≥ ``b_buf`` ; ordre de
priorité configuré (Q-E). Seuls les seuils et l'ordre sont les siens (``HeadPreferences``) :
il ne rejoue aucun calcul du monde (contrat C19). Statu quo : l'option retenue à la décision
précédente. Option la plus gratifiante : celle qui emprunte pour l'éducation (G5, J55).

**Inscription** (J87). Le mois qui précède la rentrée, le chef choisit, pour chaque membre
concerné, ``enroll`` ou ``not_enroll``, dans le menu chiffré de sa situation
(``world.schooling.EnrollmentMenu``). Critères, dans l'ordre :

- ``C_coût`` : part des frais du membre que l'allocation du mois couvrirait ≥ ``A_ÉDUC``, le
  seuil de C2 ; 1 sans inscription, puisqu'il n'y a pas de frais ;
- ``C_études`` : le membre étudie (1) ou non (0), seuil 1.

Si les frais passent, seul ``enroll`` satisfait les deux critères ; sinon chaque option en
satisfait un, et le repli retient ``not_enroll`` par ``C_coût`` : c'est la règle de la v1.0 SM10,
« inscription si le coût passe dans le palier éducation du gabarit ». Statu quo : l'inscription
actuelle, fait du monde. Option la plus gratifiante : ``enroll``, la plus forte consommation.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from family_abm.baseline.satisficing import Criterion, DecisionProblem
from family_abm.config.schemas import AllocationSettings, HeadCriterion
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, Money, NeedKind, Status, q
from family_abm.protocol.actions import (
    CareOption,
    DemandLevel,
    EducationOwnTier,
    EnrollmentOption,
    ProrataStructure,
    TieredStructure,
    TimeUseOption,
)
from family_abm.world import needs as needs_model
from family_abm.world.environment import TimeUseMenu
from family_abm.world.health import CareMenu
from family_abm.world.needs import LevelMenu
from family_abm.world.perception import MonthOutlook, OptionOutlook, Percept
from family_abm.world.schooling import EnrollmentMenu

ZERO = Decimal(0)
LEAST_EFFORT = (TimeUseOption.REST, TimeUseOption.INACTIVE, TimeUseOption.STUDY)
"""Options sans travail ni recherche : les plus gratifiantes immédiatement (v1.0 SM6, 1.)."""

# --- usage du temps


def time_use_problem(
    percept: Percept,
    *,
    aspiration: Mapping[NeedKind, float],
    menu: TimeUseMenu,
    pooling: float,
    household_requirements: Money,
    reference_health: float,
) -> DecisionProblem[TimeUseOption]:
    """Domaine « usage du temps » d'une personne au TEMPS 1.5, avant sa demande (J79).

    Parameters
    ----------
    percept
        Perception du TEMPS 1.1 : part servie du pas précédent ``ρ_last``, santé ``h``, statut.
    aspiration
        Aspirations ``A_k`` du témoin : ``A_ALIM`` pour C_ration, ``A_h`` (SANTÉ) pour C_santé.
    menu
        Options ouvertes, revenu anticipé de chacune et de l'option courante (FCFA/mois).
    pooling
        ``π_i``, part de son revenu que le membre met en commun.
    household_requirements
        ``D̄_foyer``, somme des exigences des membres aux prix du pas (FCFA/mois), > 0.
    reference_health
        ``h*(a)``, santé de référence à l'âge du membre, > 0.

    Raises
    ------
    DecisionError
        Menu sans option, ``D̄_foyer`` ou ``h*(a)`` non positif : C_ration ou C_santé ne sont
        pas définis (⚑ J79 (e) pour h*(a) = 0).

    Référence : ODD v2 SM21 ; v1.0 SM6.
    """
    where = f"{percept.person_id} au pas {percept.step}"
    if not menu.entries:
        raise DecisionError(f"{where} : usage du temps sans option ouverte")
    if household_requirements <= 0 or reference_health <= 0:
        raise DecisionError(
            f"{where} : exigences du foyer {household_requirements} ou santé de référence"
            f" {reference_health} non positives, C_ration ou C_santé non définis"
        )
    studying = percept.status in (Status.STUDENT, Status.STUDENT_WORKER)  # C_études d'abord
    criteria = [Criterion("studies", 1.0)] if studying else []
    criteria += [
        Criterion("ration", aspiration[NeedKind.FOOD]),
        Criterion("health", aspiration[NeedKind.HEALTH]),
    ]
    entries = {entry.option: entry for entry in menu.entries}
    relative_health = percept.health / reference_health

    def evaluate(option: TimeUseOption, months: int) -> list[Sequence[float]]:
        entry = entries[option]
        gain = pooling * float((entry.income - menu.current_income) / household_requirements)
        values = [min(1.0, max(0.0, percept.ration_ratio + gain)), relative_health]
        if studying:
            values.insert(0, 1.0 if entry.studying else 0.0)
        return [values] * months

    current = menu.current
    return DecisionProblem(
        domain=DecisionDomain.TIME_USE,
        options=menu.options,
        label=lambda option: option.value,
        criteria=tuple(criteria),
        evaluate=evaluate,
        most_gratifying=tuple(o.value for o in menu.options if o in LEAST_EFFORT),
        status_quo=None if current is None else current.value,
    )


# --- demande de consommation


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
    menu: LevelMenu,
    status_quo: str | None,
) -> DecisionProblem[DemandLevel]:
    """Domaine « demande de consommation » d'une personne au TEMPS 1.5 ; ``menu`` : part de
    l'exigence et montants de chaque niveau, calculés par le monde (J72 (4))."""
    expected_ratio = percept.ration_ratio
    cap = restraint_cap(percept, restraint, n_members)
    criteria = [Criterion(f"need_{k.value}", aspiration[k]) for k in needs_model.SCALED_NEEDS]
    restrained = restraint is not None  # θ_ret : défini à partir de l'âge que fixe le calendrier
    if restrained:
        criteria.append(Criterion("restraint", 1.0, at_most=True))

    def evaluate(level: DemandLevel, months: int) -> list[Sequence[float]]:
        coverage = min(1.0, expected_ratio * menu.factors[level])
        values = [coverage] * len(needs_model.SCALED_NEEDS)
        if restrained:
            total = sum(menu.amounts[level].values(), ZERO)
            values.append(_ratio(total, cap))
        return [values] * months

    return DecisionProblem(
        domain=DecisionDomain.DEMAND,
        options=tuple(DemandLevel),
        label=lambda level: level.value,
        criteria=tuple(criteria),
        evaluate=evaluate,
        most_gratifying=(DemandLevel.ASP.value,),
        status_quo=status_quo,
    )


# --- recours aux soins (J80)


def care_problem(
    percept: Percept,
    *,
    aspiration: Mapping[NeedKind, float],
    restraint: float | None,
    n_members: int,
    menu: CareMenu,
    status_quo: str | None,
) -> DecisionProblem[CareOption]:
    """Domaine « recours aux soins » au TEMPS 1.5, après la demande (J80).

    Parameters
    ----------
    percept
        Perception du TEMPS 1.1 du décideur : le malade majeur, ou le chef pour un mineur.
    aspiration
        Aspirations ``A_k`` du décideur : ``A_h`` (SANTÉ) pour C_santé.
    restraint
        ``θ_ret`` du décideur à son âge ; None avant l'âge où il est défini (pas de C_retenue).
    n_members
        Taille du foyer, dénominateur de la part équitable du budget perçu.
    menu
        Menu chiffré des soins du malade : demande et santé projetée de chaque option.
    status_quo
        Option retenue à la décision précédente des soins de ce malade ; None avant.

    Raises
    ------
    DecisionError
        Santé de référence ``h*(a)`` non positive : C_santé n'est pas défini (⚑ J79 (e)).

    Référence : ODD v2 SM21 ; v1.0 SM6.
    """
    if menu.reference_health <= 0:
        raise DecisionError(
            f"{percept.person_id} au pas {percept.step} : santé de référence"
            f" {menu.reference_health} de {menu.patient} non positive, C_santé non défini"
        )
    cap = restraint_cap(percept, restraint, n_members)
    criteria = [Criterion("health", aspiration[NeedKind.HEALTH])]
    restrained = restraint is not None  # θ_ret : défini à partir de l'âge que fixe le calendrier
    if restrained:
        criteria.append(Criterion("restraint", 1.0, at_most=True))
    entries = {entry.option: entry for entry in menu.entries}

    def evaluate(option: CareOption, months: int) -> list[Sequence[float]]:
        entry = entries[option]
        values = [entry.health / menu.reference_health]
        if restrained:
            values.append(_ratio(entry.demand.total, cap))
        return [values] * months

    return DecisionProblem(
        domain=DecisionDomain.CARE,
        options=menu.options,
        label=lambda option: option.value,
        criteria=tuple(criteria),
        evaluate=evaluate,
        most_gratifying=(CareOption.SEEK.value,),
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


@dataclass(frozen=True, slots=True)
class HeadPreferences:
    """Préférences du témoin pour l'allocation (SM21) : l'ordre des critères C1 à C5 et les deux
    seuils qui ne viennent pas de ses aspirations."""

    criteria_order: tuple[HeadCriterion, ...]
    debt_tolerance: float  # D_tol, C3
    buffer_months: float  # b_buf, C5

    @classmethod
    def from_settings(cls, settings: AllocationSettings) -> "HeadPreferences":
        return cls(settings.criteria_order, settings.debt_tolerance, settings.buffer_months)


def _criterion(
    name: HeadCriterion, aspiration: Mapping[NeedKind, float], preferences: HeadPreferences
) -> Criterion:
    if name == "vital":
        return Criterion("vital", aspiration[NeedKind.FOOD])
    if name == "schooling":
        return Criterion("schooling", aspiration[NeedKind.EDUCATION])
    if name == "debt":
        return Criterion("debt", preferences.debt_tolerance, at_most=True)
    if name == "own_needs":
        return Criterion("own_needs", 0.0)
    return Criterion("buffer", preferences.buffer_months)


def _borrows_for_education(structure: TieredStructure | ProrataStructure) -> bool:
    """Toute structure qui emprunte pour l'éducation, tenue pour la plus gratifiante
    immédiatement (J55) ; dans la configuration de référence, celles de G5."""
    return (
        isinstance(structure, TieredStructure)
        and isinstance(structure.education, EducationOwnTier)
        and structure.education.borrow
    )


def allocation_problem(
    outlooks: Sequence[OptionOutlook],
    *,
    where: str,
    head_aspiration: Mapping[NeedKind, float],
    preferences: HeadPreferences,
    status_quo: str | None,
) -> DecisionProblem[OptionOutlook]:
    """Domaine « allocation » du chef au TEMPS 2 (SM10), sur les projections que le monde a
    mises dans sa situation (J85). ``where`` nomme le chef et le pas dans les erreurs.

    Raises
    ------
    DecisionError
        À l'évaluation, si une option n'est pas projetée sur l'horizon du chef.

    Référence : ODD v2 SM21, SM13 ; v1.0 SM10.
    """
    names = preferences.criteria_order

    def month_values(month: MonthOutlook) -> list[float]:
        margins = (share - head_aspiration[k] for k, share in month.head_needs.items())
        values: dict[HeadCriterion, float] = {
            "vital": min(month.vital.values(), default=1.0),
            "schooling": month.schooling,
            "debt": month.debt_to_income,
            "own_needs": min(margins, default=0.0),
            "buffer": month.reserve_months,
        }
        return [values[n] for n in names]

    def evaluate(option: OptionOutlook, months: int) -> list[Sequence[float]]:
        if len(option.months) != months:
            raise DecisionError(
                f"{where} : option {option.option_id} projetée sur {len(option.months)} mois,"
                f" horizon du chef : {months}"
            )
        return [month_values(month) for month in option.months]

    return DecisionProblem(
        domain=DecisionDomain.ALLOCATION,
        options=tuple(outlooks),
        label=lambda option: option.option_id,
        criteria=tuple(_criterion(n, head_aspiration, preferences) for n in names),
        evaluate=evaluate,
        # toutes les déclinaisons de G5 (J55), par leur structure et non par leur nom
        most_gratifying=tuple(o.option_id for o in outlooks if _borrows_for_education(o.structure)),
        status_quo=status_quo,
    )


# --- inscription scolaire (le chef, J87)


def enrollment_problem(
    menu: EnrollmentMenu, *, aspiration: Mapping[NeedKind, float]
) -> DecisionProblem[EnrollmentOption]:
    """Domaine « inscription » du chef pour un membre, le mois qui précède la rentrée (J87).

    Parameters
    ----------
    menu
        Menu chiffré de l'inscription : inscription actuelle du membre et part de ses frais que
        l'allocation du mois couvrirait.
    aspiration
        Aspirations ``A_k`` du chef : ``A_ÉDUC`` pour C_coût, le seuil du critère C2.

    Référence : ODD v2 SM21 ; v1.0 SM10.
    """
    values = {
        EnrollmentOption.ENROLL: (menu.entry.coverage, 1.0),
        EnrollmentOption.NOT_ENROLL: (1.0, 0.0),
    }
    current = EnrollmentOption.ENROLL if menu.entry.enrolled else EnrollmentOption.NOT_ENROLL

    def evaluate(option: EnrollmentOption, months: int) -> list[Sequence[float]]:
        return [values[option]] * months

    return DecisionProblem(
        domain=DecisionDomain.ENROLLMENT,
        options=menu.options,
        label=lambda option: option.value,
        criteria=(Criterion("cost", aspiration[NeedKind.EDUCATION]), Criterion("studies", 1.0)),
        evaluate=evaluate,
        most_gratifying=(EnrollmentOption.ENROLL.value,),
        status_quo=current.value,
    )
