"""``HouseholdAgent`` — collectif imposé : budget commun, actifs, dette (ODD §2.1, §2.4).

Il exécute pour ses membres les étapes de l'environnement (chocs d'emploi et de santé,
encaissements, pension, transferts reçus), la perception, la santé et la demande du TEMPS 1,
et le travail du TEMPS 3 ; les événements sont rendus à l'ordonnanceur (``MemberEvent``).
Le budget (TEMPS 2, consommation et finance du TEMPS 3) est dans ``agents.budget``.

Le foyer porte les stocks ; la décision d'allocation est prise par le chef de ménage avec
son propre moteur de décision (SM10). Le foyer dispose de ses propres flux aléatoires,
dérivés de son indice : il produit la même trajectoire seul ou en population.

Le foyer n'écrit pas au Ledger : chaque écriture passe par l'exécuteur du monde
(``world.executor``, T-112). Les membres émettent des actions typées (``protocol.actions``).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

import mesa

from family_abm.agents.person import PersonAgent
from family_abm.agents.states import HouseholdState
from family_abm.config.schemas import EconomicParams, Needs, PerceptionAges
from family_abm.core.errors import AllocationError
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    HouseholdId,
    MemberEventType,
    Money,
    NeedKind,
    PersonId,
    Sector,
    Status,
    Step,
)
from family_abm.decision import domains
from family_abm.decision.engine import DecisionEngine, EffectiveCognitiveProfile
from family_abm.protocol.actions import DemandAction, DemandLevel
from family_abm.world import environment, executor, finance, health, needs
from family_abm.world.accounts import AccountKind
from family_abm.world.allocation import AllocationPlan, DemandBasis, MemberDemand, member_demand
from family_abm.world.ledger import Ledger, LedgerEntry
from family_abm.world.perception import HouseholdView

WORKING = frozenset({Status.EMPLOYED, Status.STUDENT_WORKER})
ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class MemberEvent:
    """Événement d'un membre (ou du foyer si ``person_id`` est None), daté par l'ordonnanceur ;
    ``agents`` ne peut pas importer ``model`` (couches)."""

    person_id: PersonId | None
    type: MemberEventType
    detail: Mapping[str, str] = field(default_factory=dict)


class HouseholdAgent(mesa.Agent):
    """Un foyer : ses membres, son état, ses flux aléatoires, le Ledger commun."""

    def __init__(
        self,
        model: mesa.Model,
        *,
        household_id: HouseholdId,
        index: int,
        state: HouseholdState,
        streams: RngStreams,
        ledger: Ledger,
    ) -> None:
        super().__init__(model)
        self.household_id = household_id
        self.index = index
        self.state = state
        self.streams = streams
        self.ledger = ledger
        self.members: list[PersonAgent] = []
        self.demands: list[MemberDemand] = []  # demandes du TEMPS 1.5 du pas courant
        self.demand_actions: dict[PersonId, DemandAction] = {}  # actions de ces demandes
        self.bases: list[DemandBasis] = []  # ce qui les traduit en montants (SM6.1)
        self.plan: AllocationPlan | None = None  # allocation exécutée au TEMPS 2
        ledger.subscribe(household_id, self._sync_caches)

    def add_member(self, person: PersonAgent) -> None:
        self.members.append(person)

    def member(self, person_id: PersonId) -> PersonAgent:
        for person in self.members:
            if person.person_id == person_id:
                return person
        raise KeyError(f"{person_id} n'est pas membre de {self.household_id}")

    @property
    def head(self) -> PersonAgent:
        """Chef de ménage (convention NTA) : décide l'allocation (SM10)."""
        return self.member(self.state.head_id)

    def encash_receivables(self, step: Step) -> None:
        """Étape 0.3 : encaissement des revenus acquis au pas précédent (ODD §3.3, SM11)."""
        for person in self.members:
            executor.encash(
                self.ledger,
                step,
                self.household_id,
                person.person_id,
                self.state.pooling[person.person_id],
            )

    # --- caches du Ledger (règle 4), vérifiés par I1

    def _sync_caches(self, entry: LedgerEntry) -> None:
        """Met à jour les caches d'état touchés par une écriture de ce foyer."""
        for account in (entry.src, entry.dst):
            balance = self.ledger.balance(account)
            kind = account.kind
            if kind is AccountKind.CASH:
                self.state.cash_cached = balance
            elif kind is AccountKind.ASSETS:
                self.state.assets_cached = balance
            elif kind is AccountKind.DEBT:
                self.state.debt_cached = finance.owed(balance)
            elif kind is AccountKind.PURSE and account.owner is not None:
                self.member(account.owner).econ.purse_cached = balance
            elif kind is AccountKind.PERSONAL_DEBT and account.owner is not None:
                self.member(account.owner).econ.personal_debt_cached = finance.owed(balance)

    # --- étape 0 : environnement (ODD §3.1, SM2)

    def draw_shocks(self, params: EconomicParams) -> list[MemberEvent]:
        """0.2 : transitions d'emploi (flux ``labour``) et chocs de santé (flux ``health``).

        Chaque membre tire à chaque pas deux uniformes de chaque flux, quel que soit son
        statut (nombres aléatoires communs, J50 (5)).
        """
        events: list[MemberEvent] = []
        for person in self.members:
            events.extend(self._employment_shock(person, params))
            events.extend(self._health_shock(person, params))
        return events

    def _employment_shock(self, person: PersonAgent, params: EconomicParams) -> list[MemberEvent]:
        """Transition d'emploi du mois. Un chômeur est en recherche tant que la décision
        d'usage du temps n'existe pas (SM6, lot L4 ; J50 (1))."""
        econ = person.econ
        draws = person.streams["labour"].random(2)
        change = environment.next_employment(
            econ.status,
            econ.sector,
            sex=person.sex,
            age_years=person.age_years,
            educ_years=econ.educ_years,
            searching=econ.status is Status.UNEMPLOYED,
            params=params,
            draw=environment.EmploymentDraw(float(draws[0]), float(draws[1])),
        )
        if change.event is MemberEventType.RETIREMENT:
            econ.pension = environment.pension(econ.last_wage, params)
        econ.status, econ.sector = change.status, change.sector
        return [] if change.event is None else [MemberEvent(person.person_id, change.event)]

    def _health_shock(self, person: PersonAgent, params: EconomicParams) -> list[MemberEvent]:
        """Survenue éventuelle d'un épisode de maladie et sa gravité."""
        phys = person.phys
        draws = person.streams["health"].random(2)
        onset = health.draw_onset(
            phys.sick, person.age_years, params.health, float(draws[0]), float(draws[1])
        )
        phys.new_episode = onset is not None
        if onset is None:
            return []
        phys.sick, phys.severity = onset.sick, onset.severity
        detail = {"severity": repr(onset.severity)}
        return [MemberEvent(person.person_id, MemberEventType.HEALTH_EPISODE, detail)]

    def receive_transfers(self, step: Step, params: EconomicParams) -> list[MemberEvent]:
        """0.3 : pensions des retraités et transferts reçus d'autres ménages, versés à la
        trésorerie au pas où ils surviennent et attribués au retraité ou au chef (SM2, J47,
        J50 (7)). Un tirage du flux ``transfers`` du foyer par pas, versement ou non."""
        for person in self.members:
            if person.econ.status is Status.RETIRED:
                executor.pay_pension(
                    self.ledger, step, self.household_id, person.person_id, person.econ.pension
                )
        draws = self.streams["transfers"].random(2)
        amount = environment.remittance(
            params, environment.TransferDraw(float(draws[0]), float(draws[1]))
        )
        if amount <= 0:
            return []
        head_id = self.state.head_id
        executor.receive_remittance(self.ledger, step, self.household_id, head_id, amount)
        detail = {"amount": str(amount)}
        return [MemberEvent(self.state.head_id, MemberEventType.REMITTANCE, detail)]

    # --- TEMPS 1 : perception (SM5), puis santé (SM3)

    def requirements_of(
        self, person: PersonAgent, needs_config: Needs, params: EconomicParams, price_index: float
    ) -> dict[NeedKind, Money]:
        """Exigences ``r_k`` de la personne aux prix du pas (SM4)."""
        return needs.requirements(
            person.age_years,
            enrolled=person.econ.enrolled,
            educ_years=person.econ.educ_years,
            sick=person.phys.sick,
            severity=person.phys.severity,
            care_cost=params.health.care_cost,
            needs=needs_config,
            price_index=price_index,
        )

    def view(self) -> HouseholdView:
        """État du foyer vu par ses membres au TEMPS 1 (figé à la fin du pas précédent)."""
        coverage = [p.needs.ration_ratio for p in self.members]
        return HouseholdView(
            cash=self.state.cash_cached,
            debt=self.state.debt_cached,
            mean_coverage=sum(coverage) / len(coverage),
            head_id=self.state.head_id,
        )

    def perceive(
        self,
        step: Step,
        params: EconomicParams,
        needs_config: Needs,
        ages: PerceptionAges,
        price_index: float,
    ) -> None:
        """1.1 : perception de chaque membre sur l'état figé (TEMPS 1 synchrone, §3.2). Le
        ``Percept`` porte la santé d'avant la mise à jour 1.2."""
        view = self.view()
        for person in self.members:
            person.perceive(
                step,
                view,
                requirements=self.requirements_of(person, needs_config, params, price_index),
                price_index=price_index,
                ages=ages,
            )

    def update_health(
        self, params: EconomicParams, needs_config: Needs, spending_price_index: float
    ) -> list[MemberEvent]:
        """1.2 : santé et capacité de travail d'après les dépenses du pas précédent (SM3,
        J50 (3)). Soigné si la dépense de santé au-delà de la routine couvre
        ``c_care·severity``, les deux aux prix du pas de la dépense (J51). Un tirage
        ``health`` par membre et par pas."""
        events: list[MemberEvent] = []
        for person in self.members:
            phys = person.phys
            recovery = float(person.streams["health"].random())
            treated = health.is_treated(
                person.needs.consumption.get(NeedKind.HEALTH, ZERO),
                routine=needs.routine_health(person.age_years, needs_config, spending_price_index),
                severity=phys.severity,
                care_cost=params.health.care_cost,
                price_index=spending_price_index,
            )
            update = health.update_health(
                phys.health,
                sick=phys.sick,
                severity=phys.severity,
                new_episode=phys.new_episode,
                age_years=person.age_years,
                treated=treated,
                food_satisfaction=person.needs.satisfaction.get(NeedKind.FOOD),
                subsistence_share=needs_config.subsistence_share,
                params=params.health,
                recovery=recovery,
            )
            phys.health, phys.sick = update.health, update.sick
            if update.recovered:
                phys.severity = 0.0
                events.append(MemberEvent(person.person_id, MemberEventType.RECOVERED))
            phys.work_capacity = health.work_capacity(phys.health, person.age_years, params.health)
        return events

    # --- TEMPS 3 : travailler (SM11)

    def work(self, step: Step, params: EconomicParams) -> None:
        """3.1–3.2 : chaque membre occupé acquiert ``yl = w × heures × wc`` au pas t, encaissé
        au pas t+1 (§3.3). Les heures viennent de la décision d'usage du temps (lot L4)."""
        for person in self.members:
            econ = person.econ
            econ.yl = ZERO
            if econ.status not in WORKING or econ.sector is Sector.NONE:
                continue
            wage = environment.monthly_wage(
                person.age_years, econ.educ_years, person.sex, econ.sector, params
            )
            econ.last_wage = environment.labour_income(wage, econ.hours, 1.0)
            econ.yl = environment.labour_income(wage, econ.hours, person.phys.work_capacity)
            executor.accrue_labor_income(
                self.ledger, step, self.household_id, person.person_id, econ.yl
            )

    # --- TEMPS 1.5 : demande de consommation (SM6)

    def decide_demands(self, engine: DecisionEngine, needs_config: Needs) -> None:
        """Chaque membre choisit son niveau de demande avec son propre moteur, sur sa
        perception du TEMPS 1.1, et l'émet pour ALIM et AUTRES (action ``demand``, J67) ; le
        monde le traduit en montants (SM6.1). Le flux ``cognition`` de la personne porte les
        tirages."""
        self.demands, self.demand_actions, self.bases = [], {}, []
        self.plan = None  # l'allocation du pas précédent ne vaut plus
        for person in self.members:
            percept = person.percept
            if percept is None:
                raise AllocationError(f"{person.person_id} décide sans perception (TEMPS 1.1)")
            problem = domains.demand_problem(
                percept,
                aspiration=person.cog.aspiration,
                restraint=person.profile["restraint"],
                n_members=len(self.members),
                config=needs_config,
                status_quo=person.cog.last_choice.get("demand"),
            )
            decision = engine.decide(
                problem,
                EffectiveCognitiveProfile.from_profile(person.profile),
                person.streams["cognition"],
            )
            person.cog.last_choice["demand"] = decision.label
            level: DemandLevel = decision.choice
            action = DemandAction(kind="demand", food=level, other=level)
            basis = DemandBasis(
                person.person_id, person.age_years, percept.requirements, percept.sick
            )
            self.demand_actions[person.person_id] = action
            self.bases.append(basis)
            self.demands.append(member_demand(basis, action.food, action.other, needs_config))
