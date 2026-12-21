"""Scolarité : calendrier, membres concernés, rentrée et années validées (ODD v1.0 SM1, SM10,
SM11 ; v2 SM6.1, SM6.2, SM13 ; J87 ; T-108).

- **Calendrier.** Le pas 0 est le mois civil ``start_month`` ; la rentrée est le mois
  ``opening_month`` (octobre, Q-H). Le chef décide des inscriptions à la fin du TEMPS 2 du mois
  qui précède, et la décision prend effet à l'étape 0.1 de la rentrée : ce mois-là, perception,
  usage du temps et demande se font sur le nouveau statut.
- **Membres concernés.** De ``first_age`` à ``last_age`` ans révolus à la rentrée, y compris
  après une interruption des études, sauf s'ils sont occupés dans un emploi ordinaire.
- **Année validée.** ``educ_years += 1`` à la rentrée suivante pour qui a été inscrit au moins
  ``validation_months`` mois depuis la rentrée ; ni échec ni redoublement, et le paiement des
  frais n'est pas une condition (v1.0 SM11).
- **Statut.** Inscrit : élève, ou étudiant à partir de ``higher_education_years`` années
  validées. Fin des études : l'étudiant-travailleur garde l'emploi ordinaire qu'il tient ; les
  autres sont chômeurs, en recherche, à partir de ``min_work_age``, trop jeunes avant.

Fonctions pures, sans tirage et sans écriture. Le menu chiffré remis au chef
(``EnrollmentMenu``) porte la part des frais que l'allocation du mois couvrirait
(``world.projection.education_coverage``) : ce module n'importe pas l'allocation, pour que le
témoin puisse lire le menu sans l'atteindre (contrat C19).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from family_abm.config.schemas import EconomicParams, Schooling, SimulationConfig
from family_abm.core.types import MONTHS_PER_YEAR, Money, PersonId, Sector, Status, Step
from family_abm.protocol.actions import EnrollmentOption
from family_abm.world.environment import Occupation, holds_job


@dataclass(frozen=True, slots=True)
class SchoolCalendar:
    """Place des pas de la simulation dans l'année scolaire."""

    start_month: int  # mois civil du pas 0 (1 = janvier)
    opening_month: int  # mois civil de la rentrée

    @classmethod
    def from_config(cls, config: SimulationConfig) -> "SchoolCalendar":
        return cls(config.start_month, config.economic_params.schooling.opening_month)

    def opens(self, step: Step) -> bool:
        """Vrai si le pas est une rentrée. Le pas 0 n'en est jamais une : aucune décision ne l'a
        précédé, et l'état initial vaut inscription pour l'année en cours."""
        return step > 0 and (step - self._months_to_first_opening()) % MONTHS_PER_YEAR == 0

    def decides(self, step: Step) -> bool:
        """Vrai si le chef décide des inscriptions à ce pas : le mois qui précède la rentrée."""
        return self.opens(step + 1)

    @property
    def months_already_attended(self) -> int:
        """Mois écoulés au pas 0 depuis la dernière rentrée : un membre inscrit à t = 0 l'a été
        pendant ces mois."""
        return (self.start_month - self.opening_month) % MONTHS_PER_YEAR

    def _months_to_first_opening(self) -> int:
        return (self.opening_month - self.start_month) % MONTHS_PER_YEAR


@dataclass(frozen=True, slots=True)
class SchoolRecord:
    """Situation d'un membre à la rentrée suivante, telle que le monde la connaît au mois de la
    décision : âge et années validées à la rentrée, statut et inscription du mois."""

    person_id: PersonId
    age_years: float
    educ_years: float
    status: Status
    enrolled: bool


@dataclass(frozen=True, slots=True)
class EnrollmentEntry:
    """Un membre concerné par l'inscription, dans le menu chiffré du chef : son âge et ses
    années validées à la rentrée, son inscription actuelle, ses frais mensuels à la rentrée aux
    prix du pas (FCFA/mois) et la part ∈ [0, 1] de ces frais que l'allocation du mois couvrirait
    si tous les membres concernés étaient inscrits."""

    person_id: PersonId
    age_years: float
    educ_years: float
    enrolled: bool
    cost: Money
    coverage: float


@dataclass(frozen=True, slots=True)
class EnrollmentMenu:
    """Menu chiffré de l'inscription d'un membre (ODD v2 SM13 ; J72 (4), J87) : le membre dont
    le chef décide, et tous les membres concernés, lui compris, dans l'ordre du foyer. En
    lecture seule."""

    member: PersonId
    entries: tuple[EnrollmentEntry, ...]

    @property
    def options(self) -> tuple[EnrollmentOption, ...]:
        """Options, dans l'ordre de ``EnrollmentOption`` : les deux sont toujours ouvertes."""
        return tuple(EnrollmentOption)

    @property
    def entry(self) -> EnrollmentEntry:
        """L'entrée du membre dont le chef décide."""
        return next(entry for entry in self.entries if entry.person_id == self.member)


def is_eligible(record: SchoolRecord, params: Schooling) -> bool:
    """Vrai si le membre peut être inscrit à la rentrée suivante : ``first_age`` à ``last_age``
    ans révolus à la rentrée, sauf s'il est occupé dans un emploi ordinaire (choix de l'auteur,
    J87 (3)). Un étudiant-travailleur, déjà inscrit, est concerné.

    Référence : ODD v2 SM6.1 ; v1.0 SM10.
    """
    in_range = params.first_age <= record.age_years < params.last_age + 1
    return in_range and record.status is not Status.EMPLOYED


def eligible(records: Sequence[SchoolRecord], params: Schooling) -> tuple[SchoolRecord, ...]:
    """Les membres concernés, dans l'ordre de ``records``."""
    return tuple(record for record in records if is_eligible(record, params))


def validated_years(educ_years: float, attended_months: int, params: Schooling) -> float:
    """Années d'études validées à la rentrée : une de plus pour qui a été inscrit au moins
    ``validation_months`` mois depuis la rentrée précédente, dans la limite de
    ``max_years`` (v1.0 §2.2, SM11)."""
    if attended_months < params.validation_months:
        return educ_years
    return min(params.max_years, educ_years + 1)


def enrolled_status(educ_years: float, params: Schooling) -> Status:
    """Statut d'un inscrit selon son niveau : étudiant à partir de ``higher_education_years``
    années validées (le baccalauréat), élève avant."""
    return Status.STUDENT if educ_years >= params.higher_education_years else Status.PUPIL


def occupation_at_opening(
    occupation: Occupation,
    *,
    was_enrolled: bool,
    enrolls: bool,
    age_years: float,
    educ_years: float,
    params: EconomicParams,
) -> Occupation:
    """Occupation d'un membre à la rentrée, jusqu'à sa décision d'usage du temps du pas.

    Parameters
    ----------
    occupation
        Occupation du mois précédent.
    was_enrolled, enrolls
        Inscription de l'année qui finit ; décision du chef pour celle qui commence.
    age_years, educ_years
        Âge (années) et années validées à la rentrée, année qui finit comprise.
    params
        ``schooling`` et ``labour.min_work_age``.

    Returns
    -------
    Occupation
        Inscrit : élève ou étudiant, sans travail ; un étudiant-travailleur qui reste dans le
        supérieur garde son occupation. Études finies : un étudiant-travailleur garde l'emploi
        ordinaire qu'il tient, aux mêmes heures ; sinon ``out_of_school``. Un membre qui n'était
        pas inscrit et ne le devient pas garde son occupation.

    Référence : ODD v2 SM6.2 ; v1.0 SM1 ; J87.
    """
    if enrolls:
        status = enrolled_status(educ_years, params.schooling)
        if occupation.status is Status.STUDENT_WORKER and status is Status.STUDENT:
            return occupation
        return Occupation(status, Sector.NONE, 0.0, False)
    if not was_enrolled:
        return occupation
    if holds_job(occupation):
        return Occupation(Status.EMPLOYED, occupation.sector, occupation.hours, False)
    return out_of_school(age_years, params)


def out_of_school(age_years: float, params: EconomicParams) -> Occupation:
    """Occupation d'un membre qui n'est ni inscrit ni en emploi : trop jeune avant
    ``min_work_age``, chômeur, en recherche, à partir de cet âge. C'est le statut que donne
    l'abandon des études (J79), sans travail de subsistance, et ce que suppose ``p_find`` (SM2),
    dérivé du taux d'emploi de tout le groupe."""
    status = Status.TOO_YOUNG if age_years < params.labour.min_work_age else Status.UNEMPLOYED
    return Occupation(status, Sector.NONE, 0.0, False)
