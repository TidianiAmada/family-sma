"""Santé et capacité de travail (ODD SM2 chocs, SM3 dynamique).

Fonctions pures. Les tirages (flux ``health`` de la personne) sont faits par l'appelant, en
nombre constant par pas : ``onset`` et ``severity`` à l'étape 0.2, ``recovery`` au TEMPS 1.

- Santé de référence : ``h*(a) = 1 − η_old·max(0, a − decline_from)``.
- Non malade : ``h ← h + ρ_h·(h* − h)``.
- Malade et soigné (au mois de la dépense, soins non reportés et dépense de santé qui couvre
  la demande SANTÉ de ce mois, ``r_SANTÉ = q((r_routine(a) + c_care·severity)·P)`` ; J51,
  J108 (2)) : guérison avec ``p_rec_T`` et ``h ← h + γ_care·(h* − h)``.
- Malade et non soigné : ``h ← h − κ_U·severity`` ; guérison spontanée avec ``p_rec_U``.
- Malnutrition : si ``s_ALIM < φ_sub``, ``h ← h − κ_F·(φ_sub − s_ALIM)``.
- ``h`` borné à [0, 1] ; capacité de travail ``wc = h × g(a)``.

Recours aux soins (TEMPS 1.5, J80) : santé projetée au mois suivant pour chaque option et menu
chiffré des soins d'un malade (``care_menu``), remis au décideur dans sa situation.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from family_abm.config.schemas import HealthParams, Needs
from family_abm.core.curves import piecewise_linear, step_lookup
from family_abm.core.types import Money, NeedKind, PersonId, Status
from family_abm.protocol.actions import CareOption
from family_abm.world.allocation import DemandRecord, MemberDemand, with_care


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


def is_treated(health_spent: Money, request: DemandRecord | None) -> bool:
    """Soigné si, au mois de la dépense, le malade n'a pas reporté ses soins et que sa dépense
    de santé couvre sa demande SANTÉ de ce mois (J51, J108 (2)).

    Parameters
    ----------
    health_spent
        Consommation de santé réalisée au mois de la dépense (FCFA), ``x_SANTÉ``.
    request
        Demande du membre au mois de la dépense, après sa décision de soins (``with_care``) ;
        ``None`` s'il n'en a pas fait (premier pas).

    Returns
    -------
    bool
        Faux sans demande, pour un membre qui n'était pas malade ce mois-là, ou pour un malade
        qui a reporté ses soins ; sinon ``x_SANTÉ ≥ r_SANTÉ``, la demande SANTÉ calculée à
        l'âge et aux prix du mois de la dépense, arrondie une seule fois (SM4). L'allocation ne
        dépasse jamais la demande et la bourse ne sert pas la santé : soigné équivaut à servi
        en entier.

    Référence : ODD v1.0 SM3 ; ODD v2 SM6.1 ; J51, J80, J108 (2).
    """
    if request is None or not request.basis.sick or request.basis.care_postponed:
        return False
    return health_spent >= request.demand.amounts[NeedKind.HEALTH]


@dataclass(frozen=True, slots=True)
class HealthUpdate:
    health: float
    sick: bool
    recovered: bool


def _episode_month(
    health: float, *, severity: float, target: float, treated: bool, params: HealthParams
) -> float:
    """Un mois d'épisode (SM3), avant les bornes : ``h + γ_care·(h* − h)`` s'il est soigné,
    ``h − κ_U·severity`` sinon. Le même calcul sert la mise à jour du TEMPS 1.2 et la santé
    projetée des soins (J80 (3))."""
    if treated:
        return health + params.care_gain * (target - health)
    return health - params.untreated_loss * severity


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
        health = _episode_month(
            health, severity=severity, target=target, treated=treated, params=params
        )
        recovered = recovery < (params.recovery_treated if treated else params.recovery_untreated)
    if food_satisfaction is not None and food_satisfaction < subsistence_share:
        health -= params.malnutrition_loss * (subsistence_share - food_satisfaction)
    return HealthUpdate(min(1.0, max(0.0, health)), sick and not recovered, recovered)


# --- recours aux soins (TEMPS 1.5 ; J80)


def projected_health(
    health: float, *, severity: float, age_years: float, treated: bool, params: HealthParams
) -> float:
    """Santé d'un malade au mois suivant, par la formule de SM3, sans guérison aléatoire ni
    malnutrition : ``h + γ_care·(h* − h)`` s'il est soigné, ``h − κ_U·severity`` sinon, bornée à
    [0, 1] (J80 (3)). Anticipation naïve du critère C_santé des soins (ODD v2 SM21) : un pas
    de SM3 depuis la santé passée en argument, la santé perçue au TEMPS 1.1 dans le menu, et non
    depuis la santé du mois sur lequel la décision agit."""
    target = reference_health(age_years, params)
    health = _episode_month(
        health, severity=severity, target=target, treated=treated, params=params
    )
    return min(1.0, max(0.0, health))


@dataclass(frozen=True, slots=True)
class CareEntry:
    """Ce que vaut une option de soins pour le malade (J80)."""

    option: CareOption
    demand: MemberDemand  # demande du malade au pas avec l'option : montants, part vitale
    health: float  # santé projetée au mois suivant (``projected_health``)


@dataclass(frozen=True, slots=True)
class CareMenu:
    """Menu chiffré des soins d'un malade, remis au décideur dans sa situation (ODD v2 SM13 ;
    J72 (4), J80) : sa santé, la gravité de son épisode, son statut d'activité et la part servie
    de sa demande au pas précédent, perçus au TEMPS 1.1 (J89), sa santé de référence et, pour
    chaque option, sa demande au pas et sa santé projetée, calculées par le monde comme
    l'exécuteur traduit la demande. En lecture seule."""

    patient: PersonId
    health: float  # santé perçue au TEMPS 1.1
    severity: float  # gravité de l'épisode en cours
    status: Status  # statut d'activité (J89)
    ration_ratio: float  # part de sa demande servie au pas précédent (J89)
    reference_health: float  # h*(a) à l'âge du malade
    entries: tuple[CareEntry, ...]  # options présentées, dans l'ordre (world.presentation)


def care_menu(
    record: DemandRecord,
    options: Sequence[CareOption],
    *,
    health: float,
    severity: float,
    status: Status,
    ration_ratio: float,
    params: HealthParams,
    needs: Needs,
) -> CareMenu:
    """Menu chiffré des soins d'un malade.

    Parameters
    ----------
    record
        Demande du malade au TEMPS 1.5 (``execute_demand``), avant la décision de soins.
    options
        Options présentées au décideur.
    health, severity, status, ration_ratio
        Santé du malade, gravité de son épisode, statut d'activité et part servie de sa demande
        au pas précédent, perçus au TEMPS 1.1 (SM5 ; J89).
    params
        Santé (``economic_params.health``) : η_old, γ_care, κ_U.
    needs
        Besoins (``needs.yaml``) : routine de santé, φ_sub, facteurs de niveau.

    Returns
    -------
    CareMenu
        Pour chaque option présentée, dans l'ordre : la demande du malade
        (``allocation.with_care``) et sa santé projetée au mois suivant, soignée pour ``seek``,
        non soignée pour ``postpone``.

    Référence : ODD v2 SM6.1, SM13 ; v1.0 SM3, SM6 ; J80.
    """
    age = record.basis.age_years
    entries = tuple(
        CareEntry(
            option,
            with_care(record, option, needs).demand,
            projected_health(
                health,
                severity=severity,
                age_years=age,
                treated=option is CareOption.SEEK,
                params=params,
            ),
        )
        for option in options
    )
    return CareMenu(
        record.person_id,
        health,
        severity,
        status,
        ration_ratio,
        reference_health(age, params),
        entries,
    )
