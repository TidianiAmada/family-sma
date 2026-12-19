"""``PersonAgent`` — le seul type d'agent individuel (ODD §2.1, D-01).

Le bébé et le père sont deux instances de la même classe : le comportement dépend de l'âge,
du statut et de l'état, jamais de l'étiquette de rôle (``role``), conservée pour
l'initialisation et l'observation seulement. Les capacités cognitives suivent l'âge par le
calendrier de maturation (SM1) ; l'agent orchestre son pas sans logique métier propre.

Les décisions viennent de l'esprit de la personne (``mind``), dont l'orchestrateur n'appelle que
``deliberate()`` (règle dure 2) : l'état mental reste dans l'esprit (règle dure 7 ; J70).
"""

from collections.abc import Mapping
from types import MappingProxyType

import mesa

from family_abm.agents.states import EconomicState, NeedsState, PhysicalState
from family_abm.cognition.maturation import ProfileSchedule, ProfileValues, age_years
from family_abm.config.schemas import PerceptionAges
from family_abm.core.rng import RngStreams
from family_abm.core.types import HouseholdId, Money, NeedKind, PersonId, RoleLabel, Sex, Step
from family_abm.minds.mind import Mind
from family_abm.world.perception import HouseholdView, Percept, household_signals


class PersonAgent(mesa.Agent):
    """Une personne : identité, états, flux aléatoires propres, profil du moment, esprit."""

    def __init__(
        self,
        model: mesa.Model,
        *,
        person_id: PersonId,
        household_id: HouseholdId,
        role: RoleLabel,
        sex: Sex,
        age_months: int,
        schedule: ProfileSchedule,
        streams: RngStreams,
        econ: EconomicState,
        phys: PhysicalState,
        needs: NeedsState,
        mind: Mind,
    ) -> None:
        super().__init__(model)
        self.person_id = person_id
        self.household_id = household_id
        self.role = role  # étiquette seulement : jamais lue par la logique (D-01)
        self.sex = sex
        self.age_months = age_months
        self.streams = streams
        self.econ = econ
        self.phys = phys
        self.needs = needs
        self.mind = mind  # seul ``deliberate()`` est appelé (règle dure 2)
        self._schedule = schedule
        self.profile: ProfileValues = schedule.at(self.age_years)
        self.percept: Percept | None = None  # perception du TEMPS 1.1 du pas courant

    @property
    def age_years(self) -> float:
        return age_years(self.age_months)

    def grow_older(self) -> None:
        """Étape 0.1 : un mois de plus, puis profil recalculé (SM1). L'esprit n'est pas
        touché : son contenu (aspirations, statu quo, mémoire, plan) lui appartient."""
        self.age_months += 1
        self.profile = self._schedule.at(self.age_years)

    def perceive(
        self,
        step: Step,
        view: HouseholdView,
        *,
        requirements: Mapping[NeedKind, Money],
        price_index: float,
        ages: PerceptionAges,
    ) -> Percept:
        """TEMPS 1.1 : perception bornée de SM5, conservée pour la décision du pas."""
        is_head = self.person_id == view.head_id
        budget, tight, debt = household_signals(self.age_years, is_head, view, ages)
        econ, phys = self.econ, self.phys
        self.percept = Percept(
            step=step,
            person_id=self.person_id,
            age_years=self.age_years,
            is_head=is_head,
            status=econ.status,
            sector=econ.sector,
            educ_years=econ.educ_years,
            enrolled=econ.enrolled,
            health=phys.health,
            sick=phys.sick,
            severity=phys.severity,
            work_capacity=phys.work_capacity,
            purse=econ.purse_cached,
            personal_debt=econ.personal_debt_cached,
            ration_ratio=self.needs.ration_ratio,
            requirements=MappingProxyType(dict(requirements)),
            price_index=price_index,
            budget=budget,
            budget_tight=tight,
            household_debt=debt,
        )
        return self.percept
