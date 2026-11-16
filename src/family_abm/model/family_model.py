"""``FamilyModel`` — le modèle Mesa et l'ordonnancement d'un pas (ODD §3.1, Annexe C).

Toute l'aléa passe par ``RngStreams`` (règle 8) : le générateur propre de Mesa est
initialisé avec la seed mais aucune logique n'y tire. La population existe dès la V1
(N ≥ 1, Annexe C) ; le foyer stylisé du §5.1 en est le cas N = 1.

Lots L1–L2 : construction du foyer stylisé et de ses stocks initiaux (écritures
d'ouverture au pas −1), étape 0.1 (vieillissement et maturation), étape 0.3 (encaissement
des revenus acquis au pas précédent), invariants I1, I2, I6, I7 à la clôture. Les autres
étapes sont annoncées à l'observateur dans l'ordre normatif et remplies par les lots L3 à
L5 (``docs/PLAN_ALIGNEMENT_ODD.md``) ; la collecte et ``run.json`` reviennent en L5.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

import mesa

from family_abm.agents.household import HouseholdAgent
from family_abm.agents.person import PersonAgent
from family_abm.agents.states import (
    AffectiveState,
    CognitiveState,
    EconomicState,
    HouseholdState,
    NeedsState,
    PhysicalState,
)
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.schemas import MemberSpec, SimulationConfig, StylizedHousehold
from family_abm.core.errors import ConfigError
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    HouseholdId,
    NeedKind,
    PersonId,
    Status,
    Step,
    make_household_id,
    make_person_id,
    make_run_id,
)
from family_abm.economy import finance
from family_abm.economy.ledger import Ledger
from family_abm.model import scheduler
from family_abm.model.events import ModelEvent
from family_abm.model.scheduler import Phase
from family_abm.nta.invariants import InvariantChecker

type PhaseObserver = Callable[[Step, Phase, HouseholdId | None], None]
"""Observateur de l'ordonnancement : (pas, étape, foyer ou None pour une étape globale)."""

ASPIRATION_PARAMETER = "aspiration_init"  # A₀ du calendrier (ODD §2.3)
STUDYING = frozenset({Status.PUPIL, Status.STUDENT, Status.STUDENT_WORKER})


@dataclass(frozen=True, slots=True)
class RunResult:
    """Issue d'un run ; ``failure`` décrit l'erreur qui l'a arrêté."""

    run_id: str
    status: Literal["completed", "failed"]
    failure: Mapping[str, Any] | None
    duration_s: float
    n_steps: int


class FamilyModel(mesa.Model):
    """Simulation d'un ou plusieurs foyers indépendants, pas mensuel."""

    def __init__(
        self,
        config: SimulationConfig,
        *,
        run_id: str | None = None,
        on_phase: PhaseObserver | None = None,
    ) -> None:
        super().__init__(rng=config.seed)
        self.config = config
        self.run_id = run_id if run_id is not None else make_run_id()
        self.streams = RngStreams(config.seed)  # « rng » est réservé par Mesa
        self.ledger = Ledger()
        self.schedule_of_profiles = ProfileSchedule(config.profile_schedule, config.model.version)
        self.step_index: Step = 0
        self.events: list[ModelEvent] = []
        self._on_phase = on_phase
        self.households: list[HouseholdAgent] = [self._build_household(0)]
        checks = config.checks
        self.invariants = InvariantChecker(
            self.ledger,
            self.households,
            every_step=self.streams["invariant_sampling"].random()
            < checks.invariant_run_sample_rate,
            period=checks.invariant_period_unsampled,
            last_step=config.horizon_months - 1,
        )

    # --- initialisation (ODD §5.1)

    def _build_household(self, index: int) -> HouseholdAgent:
        stylized = self.config.household.stylized
        household_id = make_household_id(index)
        ids: dict[str, PersonId] = {
            member.key: make_person_id(household_id, position)
            for position, member in enumerate(stylized.members)
        }
        state = HouseholdState(
            head_id=ids[stylized.head],
            pooling={ids[member.key]: member.pooling for member in stylized.members},
        )
        household = HouseholdAgent(
            self,
            household_id=household_id,
            index=index,
            state=state,
            streams=self.streams.for_household(index),
            ledger=self.ledger,
        )
        for position, member in enumerate(stylized.members):
            streams = household.streams.for_member(position)
            household.add_member(self._build_person(member, ids[member.key], household_id, streams))
        self.ledger.register_members(household_id, [p.person_id for p in household.members])
        self._post_opening_balances(household, stylized, ids)
        return household

    def _post_opening_balances(
        self, household: HouseholdAgent, stylized: StylizedHousehold, ids: Mapping[str, PersonId]
    ) -> None:
        """Stocks à t = 0 (ODD §5.1), au pas −1. La trésorerie initiale vaut ``cash_months``
        mois de dépenses de référence, connues avec les besoins (SM4, lot L3) : nulle d'ici là."""
        stocks = stylized.initial_stocks
        finance.post_opening_household(
            self.ledger, household.household_id, cash=0.0, assets=stocks.assets, debt=stocks.debt
        )
        for member in stylized.members:
            finance.post_opening_personal_debt(
                self.ledger, household.household_id, ids[member.key], member.personal_debt
            )

    def _build_person(
        self,
        member: MemberSpec,
        person_id: PersonId,
        household_id: HouseholdId,
        streams: RngStreams,
    ) -> PersonAgent:
        # age_m = 12 × âge exactement (déterministe pour le foyer stylisé, ODD §5.1)
        age_months = member.age * MONTHS_PER_YEAR
        aspiration = self.schedule_of_profiles.at(age_months / MONTHS_PER_YEAR)[
            ASPIRATION_PARAMETER
        ]
        if aspiration is None:
            raise ConfigError(f"{household_id}, {member.key} : A₀ non défini à {member.age} ans")
        return PersonAgent(
            self,
            person_id=person_id,
            household_id=household_id,
            role=member.role,
            sex=member.sex,
            age_months=age_months,
            schedule=self.schedule_of_profiles,
            streams=streams,
            econ=EconomicState(
                status=member.status,
                sector=member.sector,
                educ_years=member.educ_years,
                enrolled=member.status in STUDYING,
                hours=member.hours,
            ),
            phys=PhysicalState(),  # h₀ = h*(âge) et wc : SM3, lot L3 ; personne malade
            needs=NeedsState(),
            cog=CognitiveState(aspiration=dict.fromkeys(NeedKind, aspiration)),  # A_k = A₀(âge)
            aff=AffectiveState(),
        )

    # --- ordonnancement (ODD §3.1)

    def _phase(self, phase: Phase, household_id: HouseholdId | None = None) -> None:
        if self._on_phase is not None:
            self._on_phase(self.step_index, phase, household_id)

    def step(self) -> None:
        """Un pas mensuel : étape 0 → TEMPS 1 → TEMPS 2 → TEMPS 3 → clôture → mesure → collecte."""
        for household in self.households:
            self._phase(Phase.ENVIRONMENT, household.household_id)
            scheduler.grow_older(household)  # 0.1 ; chocs (0.2) : lot L3
            household.encash_receivables(self.step_index)  # 0.3
        for household in self.households:
            self._phase(Phase.TIME1, household.household_id)  # perception et demande : L3, L4
        for household in self.households:
            self._phase(Phase.TIME2, household.household_id)  # décision du chef : L4
        for household in self.households:
            self._phase(Phase.TIME3, household.household_id)  # actions : L4
        for household in self.households:
            self._phase(Phase.CLOSE, household.household_id)  # finance du foyer : L4
        self.invariants.after_close(self.step_index)  # 3.6 : I1, I2, I6, I7
        self._phase(Phase.MEASURE)  # couche NTA, I3–I5 : L5
        self._phase(Phase.COLLECT)  # observation : L5
        self.step_index += 1

    def run(self) -> RunResult:
        """Exécute ``horizon_months`` pas."""
        start = time.perf_counter()
        for _ in range(self.config.horizon_months):
            self.step()
        duration = time.perf_counter() - start
        return RunResult(self.run_id, "completed", None, duration, self.step_index)
