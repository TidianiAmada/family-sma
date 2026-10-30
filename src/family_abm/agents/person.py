"""``PersonAgent`` — la seule classe de personne (D1, règle 1).

Coquille mince : identité, parcours et états passifs (02 §4). Aucune logique métier ;
l'hétérogénéité vient uniquement du profil cognitif (``profile_key``) et de ses paramètres.
Le rôle est une étiquette descriptive, jamais testée.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal

import mesa

from family_abm.agents.allocation import feedback
from family_abm.agents.states import (
    AffectiveState,
    CognitiveState,
    EconomicState,
    NeedsState,
    PhysicalState,
)
from family_abm.config.schemas import CognitiveProfile
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    HouseholdId,
    Money,
    NeedKind,
    PersonId,
    Role,
    SchoolStatus,
    Step,
    q,
)
from family_abm.decision.engine import (
    Allocation,
    DecisionEngine,
    DemandSet,
    EffectiveCognitiveProfile,
    Percept,
)
from family_abm.economy.labor import EMPLOYED


class PersonAgent(mesa.Agent):
    """Un membre du foyer : perçoit (Temps 1), décide par son ``DecisionEngine``, agit (Temps 3)."""

    def __init__(
        self,
        model: mesa.Model,
        *,
        person_id: PersonId,
        household_id: HouseholdId,
        role: Role,
        profile_key: str,
        profiles: Mapping[str, CognitiveProfile],
        engine: DecisionEngine,
        streams: RngStreams,
        age_months: int,
        school_status: SchoolStatus,
        econ: EconomicState,
        phys: PhysicalState,
        needs: NeedsState,
        cog: CognitiveState,
        aff: AffectiveState,
    ) -> None:
        super().__init__(model)
        self.person_id = person_id
        self.household_id = household_id
        self.role = role
        self.profile_key = profile_key
        self.age_months = age_months
        self.school_status = school_status
        self.refused_edu_months = 0
        self.in_household = True  # V2
        self.econ = econ
        self.phys = phys
        self.needs = needs
        self.cog = cog
        self.aff = aff
        self.last_allocations: tuple[Allocation, ...] = ()
        self.last_demand_set: DemandSet | None = None
        self._profiles = profiles
        self._engine = engine
        self.streams = streams  # flux propres à la personne (« rng » est réservé par Mesa)

    @property
    def profile(self) -> CognitiveProfile:
        """Profil courant, résolu par sa clé (change par ``profile_transitions``)."""
        return self._profiles[self.profile_key]

    @property
    def age_years(self) -> float:
        return self.age_months / MONTHS_PER_YEAR

    def perceive(
        self,
        step: Step,
        *,
        ownership_share: float,
        requirements: Mapping[NeedKind, Money],
        savings: Money,
        savings_target: Money,
        price_ratio: Decimal,
    ) -> Percept:
        """Perception du Temps 1 (10 §7.1), à partir de l'état de la personne et du contexte
        fourni par le foyer (exigences r_k·P_t, épargne et cible d'épargne).

        Les montants minimaux sont calculés par le moteur (10 §7.3). L'habitude, le ratio
        accordé passé et l'enveloppe (accordé au pas précédent + portefeuille, ramenés aux
        prix du mois) viennent de la dernière allocation ; au pas 0 : aucune habitude,
        ratio 1, pas d'enveloppe.
        """
        first_sick_month = self.phys.sick and self.phys.episode_months == 0
        habitual: dict[NeedKind, Money] | None = None
        grant_ratio: dict[NeedKind, float] = {}
        envelope: Money | None = None
        if self.last_demand_set is not None:
            past = feedback(self.last_demand_set.demands, self.last_allocations)
            habitual, grant_ratio = past.habitual, past.grant_ratio
            # enveloppe aux prix du mois : × P_t / P_t−1 (décision J22)
            envelope = q((past.granted_total + self.econ.wallet_cached) * price_ratio)
        return Percept(
            step=step,
            person_id=self.person_id,
            age_years=self.age_years,
            needs_level=dict(self.needs.level),
            active_needs=self.needs.active,
            requirements=dict(requirements),
            amount_min={},
            expected_grant_ratio={need: grant_ratio.get(need, 1.0) for need in self.needs.active},
            envelope=envelope,
            habitual=habitual,
            savings_gap=max(Decimal(0), savings_target - savings),
            ownership_share=ownership_share,
            sick_first_month=first_sick_month,
            school_enrolled=self.school_status is SchoolStatus.ENROLLED,
            care_need=self.phys.care_need if first_sick_month else Decimal(0),
            sick=self.phys.sick,
            cared=self.phys.cared,
            employed=self.econ.employment in EMPLOYED,
            savings=savings,
            savings_target=savings_target,
            last_satisfaction=dict(self.needs.satisfaction),
        )

    def decide(self, percept: Percept) -> DemandSet:
        """Délègue au ``DecisionEngine`` avec le profil effectif (non modulé en V1) et le
        flux ``decision_ties`` propre à la personne."""
        base = self.profile
        self.last_demand_set = self._engine.decide(
            percept,
            EffectiveCognitiveProfile.from_profile(base),
            base,
            dict(self.cog.aspiration),
            self.streams["decision_ties"],
        )
        return self.last_demand_set

    def act(self, allocations: Sequence[Allocation]) -> None:
        """Temps 3 : la personne retient ses allocations (perception du pas suivant) ; le
        foyer exécute les dépenses en son nom (10 §9)."""
        self.last_allocations = tuple(allocations)
