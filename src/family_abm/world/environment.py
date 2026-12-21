"""Environnement : marché du travail, chocs, retraite, transferts reçus (ODD SM2), services
publics en nature (SM14).

Fonctions pures, appelées par le foyer à l'étape 0 du pas, sauf ``public_inkind`` (TEMPS 3.1).
Les tirages sont faits par l'appelant dans les flux nommés et passés ici, en nombre constant
par pas (nombres aléatoires communs entre scénarios) :

- flux ``labour`` de la personne : ``transition`` (perte ou retour à l'emploi), ``sector``
  (secteur à l'embauche) ;
- flux ``transfers`` du foyer : ``occurs``, ``amount`` (transferts reçus, J50).

La décision de chercher un emploi, de prendre un travail de subsistance, d'étudier ou de
travailler relève de l'usage du temps (action ``time_use``, ODD v2 SM6.1 ; J79). Ce module en
porte les règles du monde, sans tirage : options ouvertes selon le statut, l'âge et la
capacité de travail ; issue de chaque option (statut, secteur, heures, travail de
subsistance) ; revenu du travail d'une occupation, qui sert au menu chiffré de la situation
comme au revenu acquis du TEMPS 3.1. Tout travail obtenu sans recherche est un travail de
subsistance, payé ``w_sub = ω_sub × w_inf`` ; un emploi au salaire de l'équation de gains ne
s'obtient que par la recherche (``p_find``).

La consommation publique en nature ``Cg`` (J78) comprend des services consommés par la
personne au pas, financés par l'État, aux prix du pas :

- **éducation** : coût public par élève inscrit, selon le niveau déduit des années d'études
  validées (J87 ; primaire, moyen et secondaire, supérieur ; paliers de
  ``public_inkind.education_by_years``) ; rien hors inscription ;
- **santé** : même montant pour chacun (``public_inkind.health_per_capita``), simplification
  déclarée : le manuel ONU de 2013 répartit de préférence la santé publique selon un
  indicateur d'utilisation par âge.

L'exécuteur les écrit au Ledger, de l'ÉTAT vers le MARCHÉ, au bénéfice de la personne : aucun
compte du foyer n'est touché, si bien que ``Cg`` n'entre ni dans la trésorerie, ni dans le
patrimoine (I2), ni dans aucune décision. La mesure NTA le lit au Ledger (SM14).
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType
from typing import assert_never

from family_abm.config.schemas import EconomicParams, EmploymentGroup, PublicInKind, TimeUse
from family_abm.core.curves import step_lookup
from family_abm.core.types import MemberEventType, Money, NeedKind, Sector, Sex, Status, q
from family_abm.protocol.actions import TimeUseOption


def experience(age_years: float, educ_years: float, school_start_age: float) -> float:
    """``exp = max(0, a − educ − 6)`` (SM2)."""
    return max(0.0, age_years - educ_years - school_start_age)


def monthly_wage(
    age_years: float, educ_years: float, sex: Sex, sector: Sector, params: EconomicParams
) -> Money:
    """Salaire mensuel équivalent temps plein, par l'équation de gains (SM2)."""
    if sector is Sector.NONE:
        raise ValueError("salaire demandé sans secteur d'emploi")
    gains = params.earnings
    exp = experience(age_years, educ_years, gains.school_start_age)
    log_wage = (
        gains.intercept
        + gains.education * educ_years
        + gains.experience * exp
        + gains.experience_squared * exp * exp
        + gains.female * (sex is Sex.FEMALE)
        + gains.informal * (sector is Sector.INFORMAL)
    )
    return q(math.exp(log_wage))


def labour_income(wage: Money, hours: float, work_capacity: float) -> Money:
    """Revenu acquis au pas : ``yl = w × hours × wc`` (SM2, SM11), arrondi au centime."""
    return q(wage * Decimal(repr(hours * work_capacity)))


def employment_group(
    sex: Sex, age_years: float, educ_years: float, params: EconomicParams
) -> EmploymentGroup:
    """Groupe âge × sexe × éducation de la personne (SM2) ; erreur s'il n'y en a aucun."""
    for group in params.labour.groups:
        low_age, high_age = group.age
        low_educ, high_educ = group.educ_years
        if (
            group.sex is sex
            and low_age <= age_years < high_age
            and low_educ <= educ_years < high_educ
        ):
            return group
    raise ValueError(
        f"aucun groupe d'emploi pour {sex}, {age_years:.1f} ans, {educ_years} ans d'études"
    )


def finding_probability(group: EmploymentGroup, params: EconomicParams) -> float:
    """``p_find = p_loss·e / (1 − e)``, relation de flux stationnaire du groupe (SM2). La perte
    est la moyenne des secteurs pondérée par la part informelle du groupe (J50)."""
    p_loss = params.labour.p_loss
    loss = group.informal_share * p_loss.informal + (1 - group.informal_share) * p_loss.formal
    rate = group.employment_rate
    return min(1.0, loss * rate / (1 - rate))


@dataclass(frozen=True, slots=True)
class EmploymentDraw:
    transition: float  # uniforme [0, 1[ : perte ou retour à l'emploi
    sector: float  # uniforme [0, 1[ : secteur à l'embauche


@dataclass(frozen=True, slots=True)
class EmploymentChange:
    status: Status
    sector: Sector
    event: MemberEventType | None


def next_employment(
    status: Status,
    sector: Sector,
    *,
    sex: Sex,
    age_years: float,
    educ_years: float,
    searching: bool,
    params: EconomicParams,
    draw: EmploymentDraw,
) -> EmploymentChange:
    """Transition mensuelle d'emploi (SM2).

    Occupé : retraite à l'âge légal dans le formel, sinon perte avec ``p_loss(secteur)``.
    Étudiant-travailleur qui tient un emploi : perte de l'emploi, retour au statut d'étudiant ;
    un travail de subsistance ne se perd pas (J79). Chômeur, en recherche, avec ou sans travail
    de subsistance, à partir de l'âge minimal : retour à l'emploi avec ``p_find(groupe)``,
    secteur tiré selon la part informelle du groupe. Les autres statuts ne changent pas ici.
    """
    labour = params.labour
    if (
        status is Status.EMPLOYED
        and sector is Sector.FORMAL
        and age_years >= params.retirement.formal_age
    ):
        return EmploymentChange(Status.RETIRED, Sector.FORMAL, MemberEventType.RETIREMENT)
    if status in (Status.EMPLOYED, Status.STUDENT_WORKER) and sector is not Sector.NONE:
        rate = labour.p_loss.formal if sector is Sector.FORMAL else labour.p_loss.informal
        if draw.transition < rate:
            after = Status.UNEMPLOYED if status is Status.EMPLOYED else Status.STUDENT
            return EmploymentChange(after, Sector.NONE, MemberEventType.JOB_LOSS)
        return EmploymentChange(status, sector, None)
    if status is Status.UNEMPLOYED and searching and age_years >= labour.min_work_age:
        group = employment_group(sex, age_years, educ_years, params)
        if draw.transition < finding_probability(group, params):
            hired = Sector.INFORMAL if draw.sector < group.informal_share else Sector.FORMAL
            return EmploymentChange(Status.EMPLOYED, hired, MemberEventType.JOB_FOUND)
    return EmploymentChange(status, sector, None)


def pension(last_wage: Money, params: EconomicParams) -> Money:
    """Pension mensuelle d'un retraité du formel : ``τ_pens × dernier salaire`` (SM2)."""
    return q(last_wage * Decimal(repr(params.retirement.pension_rate)))


@dataclass(frozen=True, slots=True)
class TransferDraw:
    occurs: float  # uniforme : un transfert est reçu ce mois-ci si < p_monthly
    amount: float  # uniforme : montant tiré dans la distribution observée


def remittance(params: EconomicParams, draw: TransferDraw) -> Money:
    """Transfert reçu d'autres ménages ce mois-ci, versé au chef ; 0 sinon (SM2)."""
    remittances = params.remittances
    if draw.occurs >= remittances.p_monthly:
        return q(0)
    total = sum(weight for _, weight in remittances.amounts)
    threshold = draw.amount * total
    cumulative = 0.0
    for value, weight in remittances.amounts:
        cumulative += weight
        if threshold < cumulative:
            return q(value)
    return q(remittances.amounts[-1][0])


def price_index(params: EconomicParams) -> float:
    """``P_t`` : constant en baseline (FCFA 2021) ; les chocs de prix viennent des scénarios."""
    return params.prices.base_index


def public_inkind(
    *, enrolled: bool, educ_years: float, params: PublicInKind, price_index: float
) -> dict[NeedKind, Money]:
    """``Cg`` de la personne au pas, par besoin, aux prix du pas (SM14, J78, J87).

    Paramètres
    ----------
    enrolled : inscription scolaire au pas ; sans elle, pas de clé ``EDUCATION``.
    educ_years : années d'études validées ; elles donnent le niveau, donc le coût public par
        élève (choix de l'auteur, J87, au lieu de l'âge).
    params : barème ``public_inkind`` (FCFA par mois, aux prix de base).
    price_index : ``P_t`` (sans unité).

    Retourne
    --------
    Montants en FCFA quantifiés au centime : ``HEALTH`` toujours, ``EDUCATION`` pour un inscrit
    seulement.
    """
    price = Decimal(repr(price_index))
    values = {NeedKind.HEALTH: params.health_per_capita}
    if enrolled:
        values[NeedKind.EDUCATION] = step_lookup(params.education_by_years, educ_years)
    return {kind: q(Decimal(repr(value)) * price) for kind, value in values.items()}


# --- usage du temps (ODD v1.0 SM6 ; v2 SM6.1, SM6.2 ; J79)


@dataclass(frozen=True, slots=True)
class Occupation:
    """Ce que fait une personne de son temps : statut, secteur de l'emploi qu'elle tient,
    heures en fraction d'un temps plein, travail de subsistance."""

    status: Status
    sector: Sector
    hours: float
    subsistence: bool


@dataclass(frozen=True, slots=True)
class TimeUseOutcome:
    """Issue d'une option d'usage du temps : la nouvelle occupation, et la fin de l'inscription
    pour un abandon des études."""

    occupation: Occupation
    ends_enrollment: bool


@dataclass(frozen=True, slots=True)
class TimeUseEntry:
    """Une option ouverte du menu chiffré : revenu du travail anticipé au pas (FCFA/mois) et
    poursuite des études."""

    option: TimeUseOption
    income: Money
    studying: bool


@dataclass(frozen=True, slots=True)
class TimeUseMenu:
    """Menu chiffré de l'usage du temps d'une personne au pas (J72 (4), J79) : ses options
    ouvertes dans l'ordre du catalogue, son option courante (``None`` si son occupation n'en
    est pas une option ouverte), le revenu anticipé de son occupation courante (FCFA/mois) et
    la capacité de travail wc qui a servi à le calculer, celle d'après la mise à jour de la
    santé (1.2), et non celle de la perception du TEMPS 1.1."""

    entries: tuple[TimeUseEntry, ...]
    current: TimeUseOption | None
    current_income: Money
    work_capacity: float

    @property
    def options(self) -> tuple[TimeUseOption, ...]:
        """Options ouvertes, dans l'ordre du catalogue."""
        return tuple(entry.option for entry in self.entries)


CATALOGUE: Mapping[Status, tuple[TimeUseOption, ...]] = MappingProxyType(
    {
        Status.EMPLOYED: (TimeUseOption.FULL, TimeUseOption.REDUCED, TimeUseOption.REST),
        Status.UNEMPLOYED: (
            TimeUseOption.SEARCH,
            TimeUseOption.INACTIVE,
            TimeUseOption.SUBSISTENCE,
        ),
        Status.INACTIVE: (TimeUseOption.SEARCH, TimeUseOption.INACTIVE, TimeUseOption.SUBSISTENCE),
        Status.STUDENT: (TimeUseOption.STUDY, TimeUseOption.STUDY_WORK, TimeUseOption.DROP_OUT),
        Status.STUDENT_WORKER: (
            TimeUseOption.STUDY,
            TimeUseOption.STUDY_WORK,
            TimeUseOption.DROP_OUT,
        ),
        Status.RETIRED: (TimeUseOption.REST, TimeUseOption.LIGHT_WORK),
    }
)
"""Options de chaque statut, dans l'ordre du catalogue de l'ODD v1.0 SM6 ; les autres statuts
(élève, trop jeune) n'en ont aucune."""
WITHOUT_SEARCH = frozenset(
    {
        TimeUseOption.SUBSISTENCE,
        TimeUseOption.STUDY_WORK,
        TimeUseOption.DROP_OUT,
        TimeUseOption.LIGHT_WORK,
    }
)
"""Options qui font travailler sans passer par la recherche : travail de subsistance, sauf
pour qui tient déjà un emploi (SM2 amendé, J79)."""
STUDY_OPTIONS = frozenset({TimeUseOption.STUDY, TimeUseOption.STUDY_WORK})
"""Options qui poursuivent les études."""


def holds_job(occupation: Occupation) -> bool:
    """Vrai pour un emploi ordinaire, au salaire de l'équation de gains de son secteur :
    occupé ou étudiant-travailleur, avec un secteur, sans travail de subsistance."""
    return (
        occupation.status in (Status.EMPLOYED, Status.STUDENT_WORKER)
        and occupation.sector is not Sector.NONE
        and not occupation.subsistence
    )


def time_use_options(
    occupation: Occupation, *, age_years: float, work_capacity: float, params: EconomicParams
) -> tuple[TimeUseOption, ...]:
    """Options d'usage du temps ouvertes à une personne au TEMPS 1.5.

    Parameters
    ----------
    occupation
        Occupation courante de la personne.
    age_years
        Âge (années).
    work_capacity
        Capacité de travail wc ∈ [0, 1] du pas, après la mise à jour de la santé (1.2).
    params
        ``labour.min_work_age``, ``time_use.student_decision_age``,
        ``time_use.subsistence_min_capacity``.

    Returns
    -------
    tuple[TimeUseOption, ...]
        Dans l'ordre du catalogue ; vide pour un élève, un enfant trop jeune, un étudiant
        avant ``student_decision_age`` ou une personne avant ``min_work_age``. Un travail sans
        recherche n'est ouvert que si ``wc > subsistence_min_capacity`` (SM2), sauf à qui tient
        un emploi ordinaire et le garde.

    Référence : ODD v1.0 SM2, SM6 ; v2 SM6.1 ; J79.
    """
    status, settings = occupation.status, params.time_use
    if status in (Status.STUDENT, Status.STUDENT_WORKER):
        minimum = settings.student_decision_age
    elif status is Status.RETIRED:
        minimum = 0.0  # aucune condition d'âge pour le retraité (v1.0 SM6)
    else:
        minimum = params.labour.min_work_age
    if age_years < minimum:
        return ()
    able = work_capacity > settings.subsistence_min_capacity or holds_job(occupation)
    return tuple(
        option for option in CATALOGUE.get(status, ()) if able or option not in WITHOUT_SEARCH
    )


def time_use_outcome(
    option: TimeUseOption, occupation: Occupation, settings: TimeUse
) -> TimeUseOutcome:
    """Issue d'une option : l'occupation qu'elle réalise jusqu'à la décision suivante.

    Tout travail obtenu sans recherche est un travail de subsistance, sauf pour l'étudiant-
    travailleur qui tient un emploi ordinaire : il le garde à mi-temps (``study_work``) ou à
    plein temps (``drop_out``, occupé). L'option n'est pas contrôlée ici
    (``time_use_options``).

    Référence : ODD v2 SM6.1 ; J79.
    """
    hours, sector = settings.hours, occupation.sector
    job = holds_job(occupation)
    match option:
        case TimeUseOption.FULL:
            result = Occupation(Status.EMPLOYED, sector, hours.full, False)
        case TimeUseOption.REDUCED:
            result = Occupation(Status.EMPLOYED, sector, hours.reduced, False)
        case TimeUseOption.REST:
            result = Occupation(occupation.status, sector, 0.0, False)
        case TimeUseOption.SEARCH:
            result = Occupation(Status.UNEMPLOYED, Sector.NONE, 0.0, False)
        case TimeUseOption.INACTIVE:
            result = Occupation(Status.INACTIVE, Sector.NONE, 0.0, False)
        case TimeUseOption.SUBSISTENCE:
            result = Occupation(Status.UNEMPLOYED, Sector.NONE, hours.subsistence, True)
        case TimeUseOption.STUDY:
            result = Occupation(Status.STUDENT, Sector.NONE, 0.0, False)
        case TimeUseOption.STUDY_WORK:
            kept = sector if job else Sector.NONE
            result = Occupation(Status.STUDENT_WORKER, kept, hours.study_work, not job)
        case TimeUseOption.DROP_OUT if job:
            result = Occupation(Status.EMPLOYED, sector, hours.full, False)
        case TimeUseOption.DROP_OUT:
            result = Occupation(Status.UNEMPLOYED, Sector.NONE, hours.drop_out, True)
        case TimeUseOption.LIGHT_WORK:
            result = Occupation(Status.RETIRED, sector, hours.light_work, True)
        case unreachable:
            assert_never(unreachable)
    return TimeUseOutcome(result, ends_enrollment=option is TimeUseOption.DROP_OUT)


def current_time_use(occupation: Occupation, settings: TimeUse) -> TimeUseOption | None:
    """Option que l'occupation réalise : la première du catalogue de son statut dont l'issue
    est l'occupation elle-même ; ``None`` si aucune (heures hors des niveaux de la
    configuration, statut sans option). Une seule source de vérité, ``time_use_outcome`` ;
    la configuration garantit que deux options n'ont pas la même issue (``TimeUseHours``).

    Référence : ODD v2 SM6.2 ; J79.
    """
    for option in CATALOGUE.get(occupation.status, ()):
        if time_use_outcome(option, occupation, settings).occupation == occupation:
            return option
    return None


def subsistence_wage(
    age_years: float, educ_years: float, sex: Sex, params: EconomicParams
) -> Money:
    """``w_sub = ω_sub × w_inf`` (FCFA/mois, temps plein) : salaire informel de l'équation de
    gains de la personne multiplié par ``subsistence_wage_ratio`` (SM2 amendé, J79)."""
    informal = monthly_wage(age_years, educ_years, sex, Sector.INFORMAL, params)
    return q(informal * Decimal(repr(params.time_use.subsistence_wage_ratio)))


def wage_of(
    occupation: Occupation,
    *,
    age_years: float,
    educ_years: float,
    sex: Sex,
    params: EconomicParams,
) -> Money | None:
    """Salaire mensuel à temps plein de l'occupation (FCFA/mois) : celui de l'équation de gains
    du secteur pour un emploi ordinaire, ``w_sub`` pour un travail de subsistance ; ``None``
    sinon."""
    if occupation.subsistence:
        return subsistence_wage(age_years, educ_years, sex, params)
    if holds_job(occupation):
        return monthly_wage(age_years, educ_years, sex, occupation.sector, params)
    return None


def earnings(
    occupation: Occupation,
    *,
    age_years: float,
    educ_years: float,
    sex: Sex,
    work_capacity: float,
    params: EconomicParams,
) -> Money:
    """Revenu du travail du mois de l'occupation, ``w × heures × wc`` (FCFA ; SM2) ; 0 sans
    travail. Seule fonction qui chiffre ce revenu : pour le menu de la situation comme pour le
    revenu acquis au TEMPS 3.1 (J72 (4), J79)."""
    wage = wage_of(occupation, age_years=age_years, educ_years=educ_years, sex=sex, params=params)
    if wage is None:
        return q(0)
    return labour_income(wage, occupation.hours, work_capacity)


def time_use_menu(
    occupation: Occupation,
    *,
    age_years: float,
    educ_years: float,
    sex: Sex,
    work_capacity: float,
    params: EconomicParams,
) -> TimeUseMenu:
    """Menu chiffré de l'usage du temps d'une personne au pas.

    Parameters
    ----------
    occupation
        Occupation courante.
    age_years, educ_years, sex
        Profil de la personne pour l'équation de gains (années, années d'études).
    work_capacity
        wc ∈ [0, 1] du pas, après la mise à jour de la santé (1.2).
    params
        Paramètres économiques du monde.

    Returns
    -------
    TimeUseMenu
        Pour chaque option ouverte (``time_use_options``), le revenu du travail que le TEMPS
        3.1 acquerra si elle est choisie (``earnings`` de son issue) ; l'option courante si
        elle est ouverte, et le revenu de l'occupation courante.

    Référence : ODD v2 SM13 ; J72 (4), J79.
    """

    def income(of: Occupation) -> Money:
        return earnings(
            of,
            age_years=age_years,
            educ_years=educ_years,
            sex=sex,
            work_capacity=work_capacity,
            params=params,
        )

    options = time_use_options(
        occupation, age_years=age_years, work_capacity=work_capacity, params=params
    )
    entries = tuple(
        TimeUseEntry(
            option,
            income(time_use_outcome(option, occupation, params.time_use).occupation),
            option in STUDY_OPTIONS,
        )
        for option in options
    )
    current = current_time_use(occupation, params.time_use)
    return TimeUseMenu(
        entries, current if current in options else None, income(occupation), work_capacity
    )
