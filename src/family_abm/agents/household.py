"""``HouseholdAgent`` — collectif imposé : budget commun, actifs, dette (ODD §2.1, §2.4).

Il exécute pour ses membres les étapes de l'environnement (chocs d'emploi et de santé,
encaissements, pension, transferts reçus), la perception, la santé, l'usage du temps, la
demande et le recours aux soins du TEMPS 1, et le travail du TEMPS 3 ; les événements sont
rendus à l'ordonnanceur (``MemberEvent``).
Le budget (TEMPS 2, consommation et finance du TEMPS 3) est dans ``agents.budget``.

Le foyer porte les stocks ; la décision d'allocation est prise par l'esprit du chef de
ménage (SM6.1). Le foyer dispose de ses propres flux aléatoires, dérivés de son indice : il
produit la même trajectoire seul ou en population.

Le foyer n'écrit pas au Ledger : chaque écriture passe par l'exécuteur du monde
(``world.executor``, T-112). Les esprits des membres rendent des plans compilés
(``protocol.plans``) par ``Mind.deliberate()``, seul point polymorphe (règle dure 2 ; J70). Le
foyer tient le plan en vigueur de chaque membre dans chaque domaine, et pour les soins, de
chaque décideur pour chaque malade (J80) : il en reprend l'action sans appeler l'esprit tant
qu'aucun déclencheur n'est présent (``world.triggers``, ODD v2 SM6.3 ; J71).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial
from typing import NamedTuple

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
    Status,
    Step,
)
from family_abm.minds.mind import CareSituation, DemandSituation, Situation, TimeUseSituation
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    TimeUseAction,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world import environment, executor, finance, health, needs
from family_abm.world.accounts import AccountKind
from family_abm.world.allocation import AllocationPlan, DemandBasis, DemandRecord, MemberDemand
from family_abm.world.environment import Occupation, TimeUseOutcome
from family_abm.world.ledger import Ledger, LedgerEntry
from family_abm.world.perception import HouseholdView, Percept
from family_abm.world.triggers import (
    Consultation,
    MemberState,
    PlanContext,
    StandingPlan,
    TriggerSettings,
    delivered,
    detect,
)

ZERO = Decimal(0)
RECONSIDERATION = "reconsideration_period"  # R du profil d'échafaudage (ODD v2 §2.4, SM6.3)


# Construit la situation d'une délibération à partir de ses déclencheurs et du plan en vigueur,
# dans l'ordre des deux derniers champs des situations (SM13). Simple type d'appelable, pour que
# Mind reste la seule classe abstraite du dépôt (règle dure 2, tests/architecture/test_minds.py).
type SituationOf = Callable[[tuple[Trigger, ...], Plan | None], Situation]


class PlanKey(NamedTuple):
    """Clé d'un plan en vigueur : décideur, domaine, membre concerné. Le membre concerné est le
    décideur lui-même, sauf pour les soins d'un mineur, décidés par le chef (J80)."""

    decider: PersonId
    domain: DecisionDomain
    member: PersonId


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


def _time_use_situation(
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
    *,
    person: PersonAgent,
    percept: Percept,
    params: EconomicParams,
    pooling: float,
    household_requirements: Money,
) -> TimeUseSituation:
    """Situation d'usage du temps d'un membre qui délibère : le menu chiffré de ses options
    et sa santé de référence h*(a) ne sont calculés que dans ce cas, jamais quand le plan en
    vigueur s'applique (J72 (4), J79). Options et revenus à la capacité de travail du pas,
    après la mise à jour de la santé (1.2)."""
    menu = environment.time_use_menu(
        occupation_of(person),
        age_years=person.age_years,
        educ_years=person.econ.educ_years,
        sex=person.sex,
        work_capacity=person.phys.work_capacity,
        params=params,
    )
    reference = health.reference_health(person.age_years, params.health)
    return TimeUseSituation(
        percept,
        person.profile,
        menu,
        pooling,
        household_requirements,
        reference,
        triggers,
        plan,
    )


def _care_situation(
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
    *,
    decider: PersonAgent,
    percept: Percept,
    patient: Percept,
    record: DemandRecord,
    params: EconomicParams,
    needs_config: Needs,
    size: int,
) -> CareSituation:
    """Situation de soins d'un décideur pour un malade : le menu chiffré des soins, calculé
    sur la demande du malade au pas et sur sa santé perçue au TEMPS 1.1, ne l'est que dans ce
    cas, jamais quand le plan en vigueur s'applique (J72 (4), J80)."""
    menu = health.care_menu(
        record,
        health=patient.health,
        severity=patient.severity,
        params=params.health,
        needs=needs_config,
    )
    return CareSituation(percept, decider.profile, size, menu, triggers, plan)


def occupation_of(person: PersonAgent) -> Occupation:
    """Occupation courante d'un membre, lue dans son état économique."""
    econ = person.econ
    return Occupation(econ.status, econ.sector, econ.hours, econ.subsistence)


def _occupy(person: PersonAgent, outcome: TimeUseOutcome) -> None:
    """Applique l'issue d'une option d'usage du temps à l'état économique du membre : statut,
    secteur, heures, travail de subsistance et, pour un abandon, fin de l'inscription."""
    econ, result = person.econ, outcome.occupation
    econ.status, econ.sector = result.status, result.sector
    econ.hours, econ.subsistence = result.hours, result.subsistence
    if outcome.ends_enrollment:
        econ.enrolled = False


def _household_requirements(percepts: list[Percept]) -> Money:
    """``D̄_foyer`` : somme des exigences de tous les membres aux prix du pas, lues dans leurs
    perceptions du TEMPS 1.1 (dénominateur de C_ration, SM21)."""
    return sum((sum(p.requirements.values(), ZERO) for p in percepts), ZERO)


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
        # plans compilés en vigueur, par décideur, domaine et membre concerné (§2.5, SM6.3)
        self.standing_plans: dict[PlanKey, StandingPlan] = {}
        # consultations depuis la dernière collecte : délibérations et plans appliqués (J83)
        self.consultations: list[Consultation] = []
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
        """Transition d'emploi du mois. Un chômeur cherche un emploi, qu'il travaille ou non à
        la subsistance, depuis sa dernière décision d'usage du temps (SM6 ; J79) ; un inactif
        ne cherche pas. Embauché, il travaille à plein temps dans l'emploi trouvé ; l'emploi
        perdu, il ne travaille plus, jusqu'à sa décision d'usage du temps du pas."""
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
        if change.event is MemberEventType.JOB_FOUND:
            econ.hours, econ.subsistence = params.time_use.hours.full, False
        elif change.event in (MemberEventType.JOB_LOSS, MemberEventType.RETIREMENT):
            econ.hours, econ.subsistence = 0.0, False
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
        """3.1–3.2 : chaque membre qui travaille acquiert ``yl = w × heures × wc`` au pas t,
        encaissé au pas t+1 (§3.3) ; ``w`` est le salaire de l'équation de gains de son secteur
        dans un emploi, ``w_sub`` dans un travail de subsistance (SM2, J79). Les heures viennent
        de la décision d'usage du temps du TEMPS 1.5. Le dernier salaire, base de la pension,
        n'est mis à jour que par un mois travaillé dans un emploi."""
        for person in self.members:
            econ = person.econ
            occupation = occupation_of(person)
            profile = {"age_years": person.age_years, "educ_years": econ.educ_years}
            # même fonction que le menu chiffré de la situation (J72 (4), J79)
            econ.yl = environment.earnings(
                occupation,
                **profile,
                sex=person.sex,
                work_capacity=person.phys.work_capacity,
                params=params,
            )
            if environment.holds_job(occupation) and econ.hours > 0:
                econ.last_wage = environment.earnings(
                    occupation, **profile, sex=person.sex, work_capacity=1.0, params=params
                )
            executor.accrue_labor_income(  # un revenu nul n'écrit rien
                self.ledger, step, self.household_id, person.person_id, econ.yl
            )

    # --- plans compilés et déclencheurs (ODD v2 SM6.3, SM13 ; J71)

    def consult[A: (TimeUseAction, DemandAction, CareAction, AllocationAction)](
        self,
        person: PersonAgent,
        expected: type[A],
        context: PlanContext,
        situation_of: SituationOf,
        step: Step,
        *,
        member: PersonId | None = None,
    ) -> A:
        """Action à exécuter au pas dans le domaine de ``expected``.

        Sans déclencheur, c'est l'action du plan en vigueur, et l'esprit n'est pas appelé.
        Sinon, l'esprit délibère sur la situation (déclencheurs et plan en vigueur compris) et
        rend un plan, que le foyer adopte avec son contexte et son échéance.

        Parameters
        ----------
        person
            Le décideur : le membre pour son usage du temps et sa demande, le malade majeur ou
            le chef pour les soins, le chef pour l'allocation.
        expected
            Type d'action du domaine (``TimeUseAction``, ``DemandAction``, ``CareAction`` ou
            ``AllocationAction``).
        context
            États des membres concernés au pas (``time_use_context``, ``demand_context``,
            ``care_context``, ``allocation_context``).
        situation_of
            Construit la situation à partir des déclencheurs remis au décideur
            (``world.triggers.delivered``) et du plan en vigueur, dans cet ordre, par exemple
            ``partial(DemandSituation, percept, profil, taille, menu)``. Le plan adopté garde
            les déclencheurs détectés.
        step
            Pas courant.
        member
            Membre concerné : le malade dont le décideur décide les soins (J80) ; par défaut, le
            décideur lui-même. Il complète la clé du plan en vigueur, et ses déclencheurs
            parviennent au décideur tels quels (``world.triggers.delivered``).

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
        concerned = person.person_id if member is None else member
        key = PlanKey(person.person_id, expected.domain, concerned)
        standing = self.standing_plans.get(key)
        found = detect(standing, context, step)
        self.consultations.append(
            Consultation(
                decider=key.decider,
                domain=key.domain,
                member=key.member,
                triggers=tuple(trigger.kind for trigger in found),
            )
        )
        if standing is not None and not found:
            return self._action_of(standing.plan, expected, person, step)
        current = None if standing is None else standing.plan
        plan = person.mind.deliberate(situation_of(delivered(found, concerned), current))
        action = self._action_of(plan, expected, person, step)
        expires_at = self._expires_at(person, step)
        self.standing_plans[key] = StandingPlan(plan, step, expires_at, context, found)
        return action

    def drain_consultations(self) -> tuple[Consultation, ...]:
        """Consultations depuis la dernière collecte, dans l'ordre ; la liste est vidée (J83)."""
        drained, self.consultations = tuple(self.consultations), []
        return drained

    def _action_of[A: (TimeUseAction, DemandAction, CareAction, AllocationAction)](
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

    def care_context(self, patient: Percept, record: DemandRecord) -> PlanContext:
        """Contexte d'un plan de soins : l'état du malade et les niveaux qu'il a demandés au pas,
        sur lesquels porte la retenue du témoin (SM6.3 ; J80)."""
        threshold = self.trigger_settings.tight_coverage_threshold
        return (MemberState.of(patient, threshold, record.action),)

    def time_use_context(self, percept: Percept, options: tuple[TimeUseOption, ...]) -> PlanContext:
        """Contexte d'un plan d'usage du temps : l'état du membre lui-même et les options qui
        lui sont ouvertes au pas (SM6.3 ; J79)."""
        threshold = self.trigger_settings.tight_coverage_threshold
        return (MemberState.of(percept, threshold, options=options),)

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

    # --- TEMPS 1.5 : usage du temps (SM6 ; J79), puis demande de consommation

    def decide_time_use(self, params: EconomicParams) -> None:
        """Chaque membre à qui son statut, son âge et sa capacité de travail ouvrent au moins
        une option émet l'action ``time_use`` de son plan en vigueur, ou délibère sur sa
        perception, son profil d'échafaudage et le menu chiffré de ses options
        (``TimeUseSituation``) si un déclencheur est présent (SM6.3). L'exécuteur contrôle
        l'option (refus : erreur dure en phase 1) et rend son issue, appliquée à l'état du
        membre : statut, secteur, heures, travail de subsistance et, pour un abandon, fin de
        l'inscription (SM6.1, SM6.2).

        Les options et le menu sont calculés sur la capacité de travail du pas, après la mise
        à jour de la santé (1.2), celle qui produit le revenu du TEMPS 3.1.

        Raises
        ------
        DecisionError
            Membre sans perception, ou action refusée par l'exécuteur.

        Référence : ODD v2 SM6.1, SM6.2, SM13, SM21 ; v1.0 SM6.
        """
        percepts = [self._perceived(person) for person in self.members]
        household_requirements = _household_requirements(percepts)
        for person, percept in zip(self.members, percepts, strict=True):
            occupation, capacity = occupation_of(person), person.phys.work_capacity
            options = environment.time_use_options(
                occupation, age_years=person.age_years, work_capacity=capacity, params=params
            )
            if not options:
                continue
            situation_of = partial(
                _time_use_situation,
                person=person,
                percept=percept,
                params=params,
                pooling=self.state.pooling[person.person_id],
                household_requirements=household_requirements,
            )
            action = self.consult(
                person,
                TimeUseAction,
                self.time_use_context(percept, options),
                situation_of,
                percept.step,
            )
            execution = executor.execute_time_use(
                action,
                emitter=person.person_id,
                occupation=occupation,
                age_years=person.age_years,
                work_capacity=capacity,
                params=params,
            )
            if execution.outcome is None:
                codes = ", ".join(refusal.code.value for refusal in execution.refusals)
                raise DecisionError(
                    f"{self.household_id} au pas {percept.step} : option"
                    f" {action.option.value} de {person.person_id} refusée ({codes}) ;"
                    f" options ouvertes : {', '.join(options)}"
                )
            _occupy(person, execution.outcome)

    def _perceived(self, person: PersonAgent) -> Percept:
        """Perception du TEMPS 1.1 d'un membre qui décide ; ``DecisionError`` s'il n'en a pas."""
        if person.percept is None:
            raise DecisionError(f"{person.person_id} décide sans perception (TEMPS 1.1)")
        return person.percept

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
                person.person_id,
                person.age_years,
                percept.requirements,
                percept.sick,
                percept.price_index,
            )
            self.requests.append(executor.execute_demand(action, basis, needs_config))

    # --- TEMPS 1.5, après la demande : recours aux soins (SM6 ; J80)

    def decide_care(self, params: EconomicParams, needs_config: Needs) -> None:
        """Pour chaque membre perçu malade au TEMPS 1.1, dans l'ordre du foyer, le décideur (le
        malade s'il a au moins ``health.care_decision_age`` ans, le chef sinon) émet l'action
        ``care`` de son plan de soins en vigueur pour ce malade, ou délibère sur sa perception,
        son profil d'échafaudage et le menu chiffré des soins du malade (``CareSituation``) si un
        déclencheur est présent (SM6.3). L'exécuteur contrôle l'action et rend la demande du
        malade selon la décision (refus : erreur dure en phase 1), qui remplace sa demande du
        pas (SM6.1, SM6.2). Les plans de soins d'un membre qui n'est plus perçu malade sont
        retirés : un plan de soins vaut pour l'épisode perçu, suite de pas où le membre est perçu
        malade. Un malade a au plus un plan de soins, celui
        de son décideur du pas : le plan du chef pour un mineur qui atteint
        ``care_decision_age`` en cours d'épisode est retiré.

        Le décideur est ``executor.care_decider``, et l'exécuteur lit les demandes du pas telles
        qu'avant toute décision de soins : chaque demande n'est remplacée qu'une fois, après la
        décision qui la concerne.

        Raises
        ------
        DecisionError
            Membre sans perception ou sans demande au même rang, plan de soins pour un autre
            malade que celui pour qui le décideur est consulté, ou action refusée.

        Référence : ODD v2 SM6.1, SM6.2, SM6.3, SM13, SM21 ; v1.0 SM6 ; J80.
        """
        decision_age = params.health.care_decision_age
        records = tuple(self.requests)  # demandes du pas avant les soins, lues par l'exécuteur
        for index, person in enumerate(self.members):
            patient = self._perceived(person)
            if not patient.sick:
                self._end_care_plans(person.person_id)
                continue
            record = self._care_request(records, index, person, patient.step)
            decider = self.member(
                executor.care_decider(
                    person.person_id,
                    record.basis.age_years,
                    head_id=self.state.head_id,
                    decision_age=decision_age,
                )
            )
            self._end_care_plans(person.person_id, keep=decider.person_id)
            action = self._care_action(decider, patient, record, params, needs_config)
            self.requests[index] = self._apply_care(
                action, decider, patient.step, records, decision_age, needs_config
            )

    def _care_request(
        self, records: tuple[DemandRecord, ...], index: int, person: PersonAgent, step: Step
    ) -> DemandRecord:
        """Demande du pas du membre de rang ``index`` (TEMPS 1.5) ; ``DecisionError`` si la
        demande de ce rang manque ou est celle d'un autre membre."""
        record = records[index] if index < len(records) else None
        if record is None or record.person_id != person.person_id:
            found = "aucune demande" if record is None else f"demande de {record.person_id}"
            raise DecisionError(
                f"{self.household_id} au pas {step} : {found} au rang de {person.person_id}"
                " (TEMPS 1.5)"
            )
        return record

    def _care_action(
        self,
        decider: PersonAgent,
        patient: Percept,
        record: DemandRecord,
        params: EconomicParams,
        needs_config: Needs,
    ) -> CareAction:
        """Action ``care`` du décideur pour le malade : celle de son plan de soins en vigueur,
        ou celle de sa délibération sur ``CareSituation`` (SM6.3) ; ``DecisionError`` si le plan
        porte sur un autre malade."""
        situation_of = partial(
            _care_situation,
            decider=decider,
            percept=self._perceived(decider),
            patient=patient,
            record=record,
            params=params,
            needs_config=needs_config,
            size=len(self.members),
        )
        action = self.consult(
            decider,
            CareAction,
            self.care_context(patient, record),
            situation_of,
            patient.step,
            member=patient.person_id,
        )
        if action.member != patient.person_id:
            raise DecisionError(
                f"{self.household_id} au pas {patient.step} : {decider.person_id} rend un"
                f" plan de soins pour {action.member} au lieu de {patient.person_id}"
            )
        return action

    def _apply_care(
        self,
        action: CareAction,
        decider: PersonAgent,
        step: Step,
        records: tuple[DemandRecord, ...],
        decision_age: float,
        needs_config: Needs,
    ) -> DemandRecord:
        """Demande du malade selon la décision de soins, contrôlée par l'exécuteur (SM6.2) ; un
        refus est une erreur dure en phase 1."""
        execution = executor.execute_care(
            action,
            emitter=decider.person_id,
            head_id=self.state.head_id,
            records=records,
            decision_age=decision_age,
            needs=needs_config,
        )
        if execution.record is None:
            codes = ", ".join(refusal.code.value for refusal in execution.refusals)
            raise DecisionError(
                f"{self.household_id} au pas {step} : soins {action.option.value} de"
                f" {action.member} par {decider.person_id} refusés ({codes})"
            )
        return execution.record

    def _end_care_plans(self, patient: PersonId, *, keep: PersonId | None = None) -> None:
        """Retire les plans de soins pour ``patient``, sauf celui du décideur ``keep`` (J80)."""
        ended = [
            key
            for key in self.standing_plans
            if key.domain is DecisionDomain.CARE and key.member == patient and key.decider != keep
        ]
        for key in ended:
            del self.standing_plans[key]
