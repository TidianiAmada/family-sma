"""``PersonAgent`` — le seul type d'agent individuel (ODD §2.1, D-01).

Le bébé et le père sont deux instances de la même classe : le comportement dépend de l'âge,
du statut et de l'état, jamais de l'étiquette de rôle (``role``), conservée pour
l'initialisation et l'observation seulement. Les capacités cognitives suivent l'âge par le
calendrier de maturation (SM1) ; l'agent orchestre son pas sans logique métier propre.
"""

import mesa

from family_abm.agents.states import (
    AffectiveState,
    CognitiveState,
    EconomicState,
    NeedsState,
    PhysicalState,
)
from family_abm.cognition.maturation import ProfileSchedule, ProfileValues, age_years
from family_abm.core.rng import RngStreams
from family_abm.core.types import HouseholdId, PersonId, RoleLabel, Sex


class PersonAgent(mesa.Agent):
    """Une personne : identité, états, flux aléatoires propres, profil du moment."""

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
        cog: CognitiveState,
        aff: AffectiveState,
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
        self.cog = cog
        self.aff = aff
        self._schedule = schedule
        self.profile: ProfileValues = schedule.at(self.age_years)

    @property
    def age_years(self) -> float:
        return age_years(self.age_months)

    def grow_older(self) -> None:
        """Étape 0.1 : un mois de plus, puis profil recalculé (SM1). Le contenu cognitif
        (aspirations, croyances, mémoire, intention) n'est pas touché."""
        self.age_months += 1
        self.profile = self._schedule.at(self.age_years)
