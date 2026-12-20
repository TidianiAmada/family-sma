"""Environnement : marché du travail, chocs, retraite, transferts reçus (ODD SM2), services
publics en nature (SM14).

Fonctions pures, appelées par le foyer à l'étape 0 du pas, sauf ``public_inkind`` (TEMPS 3.1).
Les tirages sont faits par l'appelant dans les flux nommés et passés ici, en nombre constant
par pas (nombres aléatoires communs entre scénarios) :

- flux ``labour`` de la personne : ``transition`` (perte ou retour à l'emploi), ``sector``
  (secteur à l'embauche) ;
- flux ``transfers`` du foyer : ``occurs``, ``amount`` (transferts reçus, J50).

La décision de chercher un emploi, de prendre un emploi de subsistance ou de partir à la
retraite dans l'informel relève du moteur de décision (SM6, lot L4).

La consommation publique en nature ``Cg`` (J78) comprend des services consommés par la
personne au pas, financés par l'État, aux prix du pas :

- **éducation** : coût public par élève inscrit, selon le niveau déduit de l'âge (primaire,
  moyen et secondaire, supérieur ; paliers de ``public_inkind.education_by_age``) ; rien hors
  inscription ;
- **santé** : même montant pour chacun (``public_inkind.health_per_capita``), simplification
  déclarée : le manuel ONU de 2013 répartit de préférence la santé publique selon un
  indicateur d'utilisation par âge.

L'exécuteur les écrit au Ledger, de l'ÉTAT vers le MARCHÉ, au bénéfice de la personne : aucun
compte du foyer n'est touché, si bien que ``Cg`` n'entre ni dans la trésorerie, ni dans le
patrimoine (I2), ni dans aucune décision. La mesure NTA le lit au Ledger (SM14).
"""

import math
from dataclasses import dataclass
from decimal import Decimal

from family_abm.config.schemas import EconomicParams, EmploymentGroup, PublicInKind
from family_abm.core.curves import step_lookup
from family_abm.core.types import MemberEventType, Money, NeedKind, Sector, Sex, Status, q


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
    Étudiant-travailleur : perte de l'emploi, retour au statut d'étudiant. Chômeur en
    recherche, à partir de l'âge minimal : retour à l'emploi avec ``p_find(groupe)``, secteur
    tiré selon la part informelle du groupe. Les autres statuts ne changent pas ici.
    """
    labour = params.labour
    if (
        status is Status.EMPLOYED
        and sector is Sector.FORMAL
        and age_years >= params.retirement.formal_age
    ):
        return EmploymentChange(Status.RETIRED, Sector.FORMAL, MemberEventType.RETIREMENT)
    if status in (Status.EMPLOYED, Status.STUDENT_WORKER):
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
    age_years: float, *, enrolled: bool, params: PublicInKind, price_index: float
) -> dict[NeedKind, Money]:
    """``Cg`` de la personne au pas, par besoin, aux prix du pas (SM14, J78).

    Paramètres
    ----------
    age_years : âge au pas, en années.
    enrolled : inscription scolaire au pas ; sans elle, pas de clé ``EDUCATION``.
    params : barème ``public_inkind`` (FCFA par mois, aux prix de base).
    price_index : ``P_t`` (sans unité).

    Retourne
    --------
    Montants en FCFA quantifiés au centime : ``HEALTH`` toujours, ``EDUCATION`` pour un inscrit
    seulement (nul avant le premier palier d'âge).
    """
    price = Decimal(repr(price_index))
    values = {NeedKind.HEALTH: params.health_per_capita}
    if enrolled:
        values[NeedKind.EDUCATION] = step_lookup(params.education_by_age, age_years)
    return {kind: q(Decimal(repr(value)) * price) for kind, value in values.items()}
