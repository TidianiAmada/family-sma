"""``HouseholdAgent`` — collectif imposé : budget commun, actifs, dette (ODD §2.1, §2.4).

Il exécute pour ses membres les étapes de l'environnement (chocs d'emploi et de santé,
encaissements, pension, transferts reçus), la perception, la santé et la demande du TEMPS 1,
et le travail du TEMPS 3 ; les événements sont rendus à l'ordonnanceur (``MemberEvent``).
Le budget (TEMPS 2, consommation et finance du TEMPS 3) est dans ``agents.budget``.

Le foyer porte les stocks ; la décision d'allocation est prise par l'esprit du chef de
ménage (SM6.1). Le foyer dispose de ses propres flux aléatoires, dérivés de son indice : il
produit la même trajectoire seul ou en population.

Le foyer n'écrit pas au Ledger : chaque écriture passe par l'exécuteur du monde
(``world.executor``, T-112). Les esprits des membres rendent des plans compilés
(``protocol.plans``) par ``Mind.deliberate()``, seul point polymorphe (règle dure 2 ; J70). Le
foyer tient le plan en vigueur de chaque membre dans chaque domaine : il en reprend l'action
sans appeler l'esprit tant qu'aucun déclencheur n'est présent (``world.triggers``, ODD v2
SM6.3 ; J71).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial

import mesa

from family_abm.agents.person import PersonAgent
from family_abm.agents.states import HouseholdState
from family_abm.config.schemas import EconomicParams, Needs, PerceptionAges
from family_abm.core.errors import AllocationError, DecisionError
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    DecisionDomain,
    DeliberationRegime,
    HouseholdId,
    MemberEventType,
    Money,
    NeedKind,
    PersonId,
    Sector,
    Status,
    Step,
)
from family_abm.minds.mind import DemandSituation, Situation
from family_abm.protocol.actions import AllocationAction, DemandAction
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world import environment, executor, finance, health, needs
from family_abm.world.accounts import AccountKind
from family_abm.world.allocation import AllocationPlan, DemandBasis, DemandRecord, MemberDemand
from family_abm.world.ledger import Ledger, LedgerEntry
from family_abm.world.perception import HouseholdView, Percept
from family_abm.world.triggers import (
    MemberState,
    PlanContext,
    StandingPlan,
    TriggerSettings,
    delivered,
    detect,
)

WORKING = frozenset({Status.EMPLOYED, Status.STUDENT_WORKER})
ZERO = Decimal(0)
RECONSIDERATION = "reconsideration_period"  # R du profil d'échafaudage (ODD v2 §2.4, SM6.3)


# Construit la situation d'une délibération à partir de ses déclencheurs et du plan en vigueur,
# dans l'ordre des deux derniers champs des situations (SM13). Simple type d'appelable, pour que
# Mind reste la seule classe abstraite du dépôt (règle dure 2, tests/architecture/test_minds.py).
type SituationOf = Callable[[tuple[Trigger, ...], Plan | None], Situation]


def _demand_situation(
    person: PersonAgent,
    percept: Percept,
    size: int,
    needs_config: Needs,
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
) -> DemandSituation:
    """Situation de demande d'un membre qui délibère : le menu chiffré des niveaux n'est calculé
    que dans ce cas, jamais quand le plan en vigueur s'applique (J72 (4))."""
    menu = needs.level_menu(percept.requirements, needs_config)
    return DemandSituation(percept, person.profile, size, menu, triggers, plan)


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
        trigger_settings: TriggerSettings,
    ) -> None:
        super().__init__(model)
        self.household_id = household_id
        self.index = index
        self.state = state
        self.streams = streams
        self.ledger = ledger
        self.trigger_settings = trigger_settings
        self.members: list[PersonAgent] = []
        # demandes du TEMPS 1.5 du pas courant, dans l'ordre des membres (SM6.1)
        self.requests: list[DemandRecord] = []
        self.allocation: AllocationPlan | None = None  # allocation calculée au TEMPS 2
        # plans compilés en vigueur, par membre et par domaine (ODD v2 §2.5, SM6.3)
        self.standing_plans: dict[tuple[PersonId, DecisionDomain], StandingPlan] = {}
        ledger.subscribe(household_id, self._sync_caches)

    @property
    def demands(self) -> tuple[MemberDemand, ...]:
        """Montants demandés au pas courant, dans l'ordre des membres."""
        return tuple(request.demand for request in self.requests)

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

    def use_public_services(self, step: Step, params: EconomicParams, price_index: float) -> None:
        """3.1 : consommation publique en nature ``Cg`` de chaque membre, dans l'ordre des
        membres, écrite par l'exécuteur (SM14, J78) ; aucun compte du foyer n'est touché."""
        for person in self.members:
            amounts = environment.public_inkind(
                person.age_years,
                enrolled=person.econ.enrolled,
                params=params.public_inkind,
                price_index=price_index,
            )
            executor.provide_public_services(
                self.ledger, step, self.household_id, person.person_id, amounts
            )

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

    # --- plans compilés et déclencheurs (ODD v2 SM6.3, SM13 ; J71)

    def consult[A: (DemandAction, AllocationAction)](
        self,
        person: PersonAgent,
        expected: type[A],
        context: PlanContext,
        situation_of: SituationOf,
        step: Step,
    ) -> A:
        """Action à exécuter au pas dans le domaine de ``expected``.

        Sans déclencheur, c'est l'action du plan en vigueur, et l'esprit n'est pas appelé.
        Sinon, l'esprit délibère sur la situation (déclencheurs et plan en vigueur compris) et
        rend un plan, que le foyer adopte avec son contexte et son échéance.

        Parameters
        ----------
        person
            Le décideur : le membre pour sa demande, le chef pour l'allocation.
        expected
            Type d'action du domaine (``DemandAction`` ou ``AllocationAction``).
        context
            États des membres concernés au pas (``demand_context``, ``allocation_context``).
        situation_of
            Construit la situation à partir des déclencheurs remis au décideur
            (``world.triggers.delivered``) et du plan en vigueur, dans cet ordre, par exemple
            ``partial(DemandSituation, percept, profil, taille, menu)``. Le plan adopté garde
            les déclencheurs détectés.
        step
            Pas courant.

        Returns
        -------
        A
            L'action, que l'appelant remet à l'exécuteur (SM6.2).

        Raises
        ------
        DecisionError
            Plan d'un autre domaine que celui attendu (SM13), ou membres du contexte changés
            depuis l'adoption (D-24, ``world.triggers.detect``).

        Référence : ODD v2 SM6.3, SM13.
        """
        key = (person.person_id, expected.domain)
        standing = self.standing_plans.get(key)
        found = detect(standing, context, step)
        if standing is not None and not found:
            return self._action_of(standing.plan, expected, person, step)
        current = None if standing is None else standing.plan
        plan = person.mind.deliberate(situation_of(delivered(found, person.person_id), current))
        action = self._action_of(plan, expected, person, step)
        expires_at = self._expires_at(person, step)
        self.standing_plans[key] = StandingPlan(plan, step, expires_at, context, found)
        return action

    def _action_of[A: (DemandAction, AllocationAction)](
        self, plan: Plan, expected: type[A], person: PersonAgent, step: Step
    ) -> A:
        """L'action du plan, si le plan est du domaine attendu ; sinon ``DecisionError``."""
        action = plan.action
        if not isinstance(action, expected):
            raise DecisionError(
                f"{self.household_id} au pas {step} : {person.person_id} rend un plan du domaine"
                f" {plan.domain.value} au lieu du domaine {expected.domain.value}"
            )
        return action

    def _expires_at(self, person: PersonAgent, step: Step) -> Step:
        """Échéance d'un plan adopté au pas ``step`` : premier pas où il ne vaut plus.

        Pas suivant en régime ``monthly``, et en régime ``on_trigger`` si R n'est pas défini à
        l'âge de la personne (moins de 6 ans : réactif, ⚑ J71) ; rien n'est alors tiré. Sinon
        ``step + R``, R étant arrondi stochastiquement à l'adoption (D-03) dans le flux
        ``plans`` de la personne, et non dans son flux ``cognition``, réservé à son esprit. La
        configuration garantit que R est actif en régime ``on_trigger`` et vaut au moins un
        mois.

        Référence : ODD v2 SM6.3.
        """
        if self.trigger_settings.regime is DeliberationRegime.MONTHLY:
            return step + 1
        profile = person.profile
        if profile[RECONSIDERATION] is None:
            return step + 1
        return step + profile.draw(RECONSIDERATION, person.streams["plans"])

    def demand_context(self, percept: Percept) -> PlanContext:
        """Contexte d'un plan de demande : l'état du membre lui-même (SM6.3)."""
        return (MemberState.of(percept, self.trigger_settings.tight_coverage_threshold),)

    def allocation_context(self) -> PlanContext:
        """Contexte d'un plan d'allocation : l'état de chaque membre, dans l'ordre du foyer, et
        les niveaux qu'il demande au pas (SM6.3)."""
        threshold = self.trigger_settings.tight_coverage_threshold
        states = []
        for person, request in zip(self.members, self.requests, strict=True):
            percept = person.percept
            if percept is None or request.person_id != person.person_id:
                raise AllocationError(
                    f"{self.household_id} : demande de {request.person_id} sans perception de"
                    f" {person.person_id} au même rang (TEMPS 1.1, 1.5)"
                )
            states.append(MemberState.of(percept, threshold, request.action))
        return tuple(states)

    # --- TEMPS 1.5 : demande de consommation (SM6)

    def decide_demands(self, needs_config: Needs) -> None:
        """Chaque membre émet l'action ``demand`` de son plan en vigueur, ou délibère sur sa
        perception du TEMPS 1.1, son profil d'échafaudage et le menu chiffré des niveaux
        (``DemandSituation`` ; menu calculé seulement s'il délibère, J72 (4)) si un déclencheur
        est présent (SM6.3) ; l'exécuteur traduit l'action en montants (SM6.1,
        ``execute_demand``)."""
        self.requests = []
        self.allocation = None  # l'allocation du pas précédent ne vaut plus
        size = len(self.members)
        for person in self.members:
            percept = person.percept
            if percept is None:
                raise AllocationError(f"{person.person_id} décide sans perception (TEMPS 1.1)")
            action = self.consult(
                person,
                DemandAction,
                self.demand_context(percept),
                partial(_demand_situation, person, percept, size, needs_config),
                percept.step,
            )
            basis = DemandBasis(
                person.person_id, person.age_years, percept.requirements, percept.sick
            )
            self.requests.append(executor.execute_demand(action, basis, needs_config))
