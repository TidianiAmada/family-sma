"""Scolarité du foyer : rentrée, assiduité et points de décision de l'inscription (ODD v1.0 SM1,
SM10, SM11 ; v2 SM6.1–SM6.3 ; J87 ; T-108).

- Étape 0.1 (``update_schooling``) : à la rentrée, année validée, inscription décidée par le chef
  le mois précédent, statut et occupation qui en découlent ; chaque mois, un enfant hors de
  l'école qui atteint ``min_work_age`` entre sur le marché du travail.
- Fin du TEMPS 2 du mois qui précède la rentrée (``enrollment_points``) : le chef décide, membre
  par membre, qui sera inscrit.
- TEMPS 3.1 (``attend``) : chaque inscrit compte un mois de plus dans l'année scolaire.

Les règles sont celles de ``world.schooling`` et de l'exécuteur ; ce module lit et met à jour
l'état des membres. Comme ``agents.budget``, il n'appelle pas les esprits.
"""

from collections.abc import Sequence
from functools import partial

from family_abm.agents.household import (
    DecisionPoint,
    HouseholdAgent,
    MemberEvent,
    occupation_of,
    occupy,
)
from family_abm.agents.person import PersonAgent
from family_abm.config.schemas import EconomicParams, Needs, Schooling
from family_abm.core.errors import DecisionError
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    DecisionDomain,
    MemberEventType,
    PersonId,
    Status,
    Step,
)
from family_abm.minds.mind import EnrollmentSituation
from family_abm.protocol.actions import EnrollmentAction, EnrollmentOption
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world import executor, needs, presentation, projection, schooling
from family_abm.world.allocation import AllocatedMonth
from family_abm.world.perception import Percept
from family_abm.world.schooling import EnrollmentEntry, EnrollmentMenu, SchoolRecord

# --- étape 0.1 : rentrée et âge de travailler


def update_schooling(
    household: HouseholdAgent, params: EconomicParams, *, opening: bool
) -> list[MemberEvent]:
    """Étape 0.1, après le vieillissement : rentrée si ``opening``, puis entrée sur le marché du
    travail des enfants hors de l'école qui en atteignent l'âge (v1.0 SM1).

    À la rentrée, dans l'ordre des membres : l'année qui finit est validée ou non, le compte des
    mois repart de zéro, la décision du chef prend effet (sans décision, le membre n'est pas
    concerné : il n'est pas inscrit) et les plans d'inscription, qui ne valent que pour cette
    rentrée, sont retirés, ainsi que le plan d'usage du temps d'un membre qui revient à l'école.

    Returns
    -------
    list[MemberEvent]
        ``school_year`` (année validée), ``enrolled`` (inscription d'un membre qui ne l'était
        pas) et ``left_school`` (inscription non renouvelée), avec les années validées.

    Référence : ODD v2 SM6.2 ; v1.0 SM1, SM11 ; J87.
    """
    events: list[MemberEvent] = []
    for person in household.members:
        if opening:
            events.extend(_open_year(household, person, params))
        if (
            person.econ.status is Status.TOO_YOUNG
            and person.age_years >= params.labour.min_work_age
        ):
            occupy(person, schooling.out_of_school(person.age_years, params))
    return events


def _open_year(
    household: HouseholdAgent, person: PersonAgent, params: EconomicParams
) -> list[MemberEvent]:
    """Rentrée d'un membre : ses événements, son état mis à jour."""
    econ = person.econ
    before, was_enrolled, enrolls = econ.educ_years, econ.enrolled, bool(econ.next_enrollment)
    econ.educ_years = schooling.validated_years(before, econ.attended_months, params.schooling)
    occupy(
        person,
        schooling.occupation_at_opening(
            occupation_of(person),
            was_enrolled=was_enrolled,
            enrolls=enrolls,
            age_years=person.age_years,
            educ_years=econ.educ_years,
            params=params,
        ),
    )
    econ.enrolled, econ.next_enrollment, econ.attended_months = enrolls, None, 0
    household.end_plans(DecisionDomain.ENROLLMENT, person.person_id)
    if enrolls and not was_enrolled:  # son plan d'avant (abandon compris) ne vaut plus
        household.end_plans(DecisionDomain.TIME_USE, person.person_id)
    found = []
    if econ.educ_years > before:
        found.append(MemberEventType.SCHOOL_YEAR)
    if enrolls != was_enrolled:
        found.append(MemberEventType.ENROLLED if enrolls else MemberEventType.LEFT_SCHOOL)
    detail = {"educ_years": repr(econ.educ_years)}
    return [MemberEvent(person.person_id, kind, detail) for kind in found]


# --- TEMPS 3.1 : étudier (SM11)


def attend(household: HouseholdAgent) -> None:
    """3.1 : un mois d'inscription de plus pour chaque inscrit. Un étudiant qui a abandonné au
    TEMPS 1.5 du pas n'est plus inscrit : le mois ne compte pas."""
    for person in household.members:
        if person.econ.enrolled:
            person.econ.attended_months += 1


# --- fin du TEMPS 2, le mois qui précède la rentrée : inscription (SM10)


def enrollment_points(
    household: HouseholdAgent,
    step: Step,
    params: EconomicParams,
    needs_config: Needs,
    price_index: float,
) -> list[DecisionPoint[EnrollmentAction]]:
    """Points de décision de l'inscription : un par membre concerné par la rentrée suivante
    (``schooling.is_eligible``), dans l'ordre du foyer, tous pour le chef. Il délibère sur sa
    perception, son horizon, la liste présentée et le menu chiffré du membre
    (``EnrollmentSituation``) ; les frais et leur couverture, communs à la fratrie, sont
    calculés une seule fois. Le chef délibère toujours, puisque les plans d'inscription sont
    retirés à chaque rentrée : rien n'est à gagner à différer ce calcul. L'exécuteur contrôle
    l'action (refus : erreur dure en phase 1), et la décision est gardée jusqu'à la rentrée.

    À appeler le mois qui précède la rentrée, après l'exécution de l'allocation, que le menu
    rejoue. Préparer ces points ne modifie rien.

    Raises
    ------
    DecisionError
        Foyer sans allocation exécutée au pas, ou membre sans perception ; à l'exécution, plan
        d'inscription pour un autre membre que celui pour qui le chef est consulté, ou action
        refusée.

    Référence : ODD v2 SM6.1, SM6.2, SM6.3, SM13, SM21 ; v1.0 SM10 ; J87.
    """
    month = household.allocated
    if month is None:
        raise DecisionError(f"{household.household_id} au pas {step} : inscription sans allocation")
    head = household.head
    records = tuple(_record(person, params.schooling) for person in household.members)
    candidates = schooling.eligible(records, params.schooling)
    if not candidates:
        return []
    entries = _entries(candidates, month, needs_config, price_index)
    return [
        DecisionPoint(
            head,
            EnrollmentAction,
            household.member_context(household.perceived(household.member(candidate.person_id))),
            partial(
                _situation,
                household.perceived(head),
                head,
                EnrollmentMenu(candidate.person_id, entries),
            ),
            step,
            candidate.person_id,
            partial(
                _execute_enrollment,
                household,
                head,
                step,
                candidate.person_id,
                records,
                params.schooling,
            ),
        )
        for candidate in candidates
    ]


def _record(person: PersonAgent, params: Schooling) -> SchoolRecord:
    """Situation du membre à la rentrée, dans un mois ; le mois en cours compte dans l'année
    scolaire s'il est inscrit (``attend``, au TEMPS 3)."""
    econ = person.econ
    attended = econ.attended_months + (1 if econ.enrolled else 0)
    return SchoolRecord(
        person.person_id,
        (person.age_months + 1) / MONTHS_PER_YEAR,
        schooling.validated_years(econ.educ_years, attended, params),
        econ.status,
        econ.enrolled,
    )


def _entries(
    candidates: Sequence[SchoolRecord],
    month: AllocatedMonth,
    needs_config: Needs,
    price_index: float,
) -> tuple[EnrollmentEntry, ...]:
    """Frais et couverture de chaque membre concerné, par les calculs du monde : exigence
    d'éducation (SM4) et allocation du mois rejouée (``projection.education_coverage``)."""
    costs = {
        record.person_id: needs.education_cost(record.educ_years, needs_config, price_index)
        for record in candidates
    }
    coverage = projection.education_coverage(month, costs)
    return tuple(
        EnrollmentEntry(
            person_id=record.person_id,
            age_years=record.age_years,
            educ_years=record.educ_years,
            enrolled=record.enrolled,
            cost=costs[record.person_id],
            coverage=coverage[record.person_id],
        )
        for record in candidates
    )


def _situation(
    percept: Percept,
    head: PersonAgent,
    menu: EnrollmentMenu,
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
) -> EnrollmentSituation:
    """Situation d'inscription du membre : statu quo, son inscription actuelle (J87)."""
    enrolled = menu.entry.enrolled
    presented = head.present(
        tuple(EnrollmentOption),
        status_quo=(EnrollmentOption.ENROLL if enrolled else EnrollmentOption.NOT_ENROLL,),
        most_gratifying=presentation.AT_SCHOOL,
        step=percept.step,
        domain=DecisionDomain.ENROLLMENT,
        member=menu.member,
    )
    return EnrollmentSituation(percept, head.horizon, presented, menu, triggers, plan)


def _execute_enrollment(
    household: HouseholdAgent,
    head: PersonAgent,
    step: Step,
    member: PersonId,
    records: Sequence[SchoolRecord],
    params: Schooling,
    action: EnrollmentAction,
) -> None:
    """Décision contrôlée par l'exécuteur et gardée jusqu'à la rentrée (SM6.2)."""
    if action.member != member:
        raise DecisionError(
            f"{household.household_id} au pas {step} : {head.person_id} rend un plan"
            f" d'inscription pour {action.member} au lieu de {member}"
        )
    execution = executor.execute_enrollment(
        action,
        emitter=head.person_id,
        head_id=household.state.head_id,
        records=records,
        params=params,
    )
    if execution.enrolls is None:
        codes = ", ".join(refusal.code.value for refusal in execution.refusals)
        raise DecisionError(
            f"{household.household_id} au pas {step} : inscription {action.option.value} de"
            f" {action.member} par {head.person_id} refusée ({codes})"
        )
    household.member(member).econ.next_enrollment = execution.enrolls
