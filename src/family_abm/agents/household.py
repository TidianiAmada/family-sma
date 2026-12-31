"""``HouseholdAgent`` — collectif imposé : budget commun, actifs, dette (ODD §2.1, §2.4).

Il exécute pour ses membres les étapes de l'environnement (chocs d'emploi et de santé,
encaissements, pension, transferts reçus), la perception, la santé, l'usage du temps, la
demande et le recours aux soins du TEMPS 1, et le travail du TEMPS 3 ; les événements sont
rendus à l'ordonnanceur (``MemberEvent``).
Le budget (TEMPS 2, consommation et finance du TEMPS 3) est dans ``agents.budget``, la
scolarité (rentrée, inscription) dans ``agents.schooling``.

Le foyer porte les stocks ; la décision d'allocation est prise par l'esprit du chef de
ménage (SM6.1). Le foyer dispose de ses propres flux aléatoires, dérivés de son indice : il
produit la même trajectoire seul ou en population.

Le foyer n'écrit pas au Ledger : chaque écriture passe par l'exécuteur du monde
(``world.executor``, T-112). Il tient le plan en vigueur de chaque membre dans chaque domaine,
et pour les soins et l'inscription, de chaque décideur pour chaque membre concerné (J80, J87).
Il n'appelle pas les esprits :
pour chaque sous-phase de décision, il prépare ses points de décision (``DecisionPoint`` :
décideur, contexte, situation, exécution de l'action), que le cycle de délibération du modèle
(``model/deliberation.py``) détecte, résout et adopte (ODD v2 SM6.3 ; J71, T-128, J84).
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
    CareAction,
    CareOption,
    DemandAction,
    DemandLevel,
    DomainAction,
    TimeUseAction,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world import environment, executor, finance, health, needs, presentation
from family_abm.world.accounts import AccountKind
from family_abm.world.allocation import (
    AllocatedMonth,
    AllocationPlan,
    DemandBasis,
    DemandRecord,
    MemberDemand,
)
from family_abm.world.environment import Occupation
from family_abm.world.ledger import Ledger, LedgerEntry
from family_abm.world.perception import HouseholdView, Percept
from family_abm.world.triggers import MemberState, PlanContext, StandingPlan, TriggerSettings

ZERO = Decimal(0)
RECONSIDERATION = "reconsideration_period"  # R du profil d'échafaudage (ODD v2 §2.4, SM6.3)


# Construit la situation d'une délibération à partir de ses déclencheurs et du plan en vigueur,
# dans l'ordre des deux derniers champs des situations (SM13). Simple type d'appelable, pour que
# Mind reste la seule classe abstraite du dépôt (règle dure 2, tests/architecture/test_minds.py).
type SituationOf = Callable[[tuple[Trigger, ...], Plan | None], Situation]


class PlanKey(NamedTuple):
    """Clé d'un plan en vigueur : décideur, domaine, membre concerné. Le membre concerné est le
    décideur lui-même, sauf pour les soins d'un mineur (J80) et pour l'inscription (J87),
    décidés par le chef."""

    decider: PersonId
    domain: DecisionDomain
    member: PersonId


@dataclass(frozen=True, slots=True)
class DecisionPoint[A: DomainAction]:
    """Une consultation à faire dans une sous-phase de décision (ODD v2 SM6.3 ; T-128, J84).

    Le foyer la prépare ; le cycle de délibération (``model/deliberation.py``) détecte ses
    déclencheurs, fait délibérer le décideur s'il le faut, puis remet l'action à ``execute``.

    Attributes
    ----------
    decider
        Le membre pour son usage du temps et sa demande, le malade majeur ou le chef pour les
        soins, le chef pour l'allocation et l'inscription.
    expected
        Type d'action du domaine.
    context
        États des membres concernés au pas, retenus à l'adoption (``world.triggers``).
    situation_of
        Construit la situation à partir des déclencheurs détectés et du plan en vigueur,
        dans cet ordre ; appelé seulement si le décideur délibère (J72 (4)).
    step
        Pas courant.
    member
        Membre concerné : le décideur lui-même, le malade dont il décide les soins (J80), ou
        celui qu'il inscrit ou non (J87).
    execute
        Remet l'action à l'exécuteur et applique l'issue à l'état du foyer ; lève
        ``DecisionError`` (ou ``AllocationError``) si l'action est refusée, ce qui arrête le
        run en phase 1 (SM6.2).
    """

    decider: PersonAgent
    expected: type[A]
    context: PlanContext
    situation_of: SituationOf
    step: Step
    member: PersonId
    execute: Callable[[A], None]

    @property
    def key(self) -> PlanKey:
        """Clé du plan en vigueur que la consultation reprend ou remplace."""
        return PlanKey(self.decider.person_id, self.expected.domain, self.member)


def _demand_situation(
    household: "HouseholdAgent",
    person: PersonAgent,
    percept: Percept,
    needs_config: Needs,
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
) -> DemandSituation:
    """Situation de demande d'un membre qui délibère : la liste présentée et le menu chiffré de
    ses niveaux ne sont établis que dans ce cas, jamais quand le plan en vigueur s'applique
    (J72 (4)). Statu quo : les niveaux de sa dernière demande, ``norm`` avant la première."""
    last = household.last_action(DemandAction, person.person_id)
    presented = person.present(
        tuple(DemandLevel),
        status_quo=presentation.INITIAL_DEMAND if last is None else (last.food, last.other),
        most_gratifying=presentation.HIGHEST_DEMAND,
        step=percept.step,
        domain=DecisionDomain.DEMAND,
        member=person.person_id,
    )
    menu = needs.level_menu(percept.requirements, needs_config, presented.options)
    size = len(household.members)
    return DemandSituation(percept, person.horizon, presented, size, menu, triggers, plan)


def _time_use_situation(
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
    *,
    person: PersonAgent,
    percept: Percept,
    options: tuple[TimeUseOption, ...],
    params: EconomicParams,
    pooling: float,
    household_requirements: Money,
) -> TimeUseSituation:
    """Situation d'usage du temps d'un membre qui délibère : la liste présentée parmi ses
    ``options`` ouvertes, leur menu chiffré et sa santé de référence h*(a) ne sont établis que
    dans ce cas, jamais quand le plan en vigueur s'applique (J72 (4), J79). Options et revenus
    à la capacité de travail du pas, après la mise à jour de la santé (1.2). Statu quo :
    l'option que réalise l'occupation courante, un fait du monde (J79)."""
    occupation = occupation_of(person)
    current = environment.current_time_use(occupation, params.time_use)
    presented = person.present(
        options,
        status_quo=() if current is None else (current,),
        most_gratifying=presentation.LEAST_EFFORT,
        step=percept.step,
        domain=DecisionDomain.TIME_USE,
        member=person.person_id,
    )
    menu = environment.time_use_menu(
        occupation,
        presented.options,
        age_years=person.age_years,
        educ_years=person.econ.educ_years,
        sex=person.sex,
        work_capacity=person.phys.work_capacity,
        params=params,
    )
    reference = health.reference_health(person.age_years, params.health)
    return TimeUseSituation(
        percept,
        person.horizon,
        presented,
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
    household: "HouseholdAgent",
    decider: PersonAgent,
    percept: Percept,
    patient: Percept,
    record: DemandRecord,
    params: EconomicParams,
    needs_config: Needs,
) -> CareSituation:
    """Situation de soins d'un décideur pour un malade : la liste présentée et le menu chiffré
    des soins, calculé sur la demande du malade au pas et sur sa santé perçue au TEMPS 1.1, ne
    sont établis que dans ce cas, jamais quand le plan en vigueur s'applique (J72 (4), J80).
    Statu quo : la dernière décision de soins exécutée pour ce malade, quel que soit l'épisode
    ou le décideur (J88) ; aucun avant la première."""
    last = household.last_action(CareAction, patient.person_id)
    presented = decider.present(
        tuple(CareOption),
        status_quo=() if last is None else (last.option,),
        most_gratifying=presentation.TREATED,
        step=patient.step,
        domain=DecisionDomain.CARE,
        member=patient.person_id,
    )
    menu = health.care_menu(
        record,
        presented.options,
        health=patient.health,
        severity=patient.severity,
        status=patient.status,
        ration_ratio=patient.ration_ratio,
        params=params.health,
        needs=needs_config,
    )
    size = len(household.members)
    return CareSituation(percept, decider.horizon, presented, size, menu, triggers, plan)


def occupation_of(person: PersonAgent) -> Occupation:
    """Occupation courante d'un membre, lue dans son état économique."""
    econ = person.econ
    return Occupation(econ.status, econ.sector, econ.hours, econ.subsistence)


def occupy(person: PersonAgent, occupation: Occupation) -> None:
    """Applique une occupation à l'état économique d'un membre : statut, secteur, heures,
    travail de subsistance. L'inscription est réglée par l'appelant."""
    econ = person.econ
    econ.status, econ.sector = occupation.status, occupation.sector
    econ.hours, econ.subsistence = occupation.hours, occupation.subsistence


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
        # demandes du TEMPS 1.5, dans l'ordre des membres (SM6.1), après les décisions de soins ;
        # gardées jusqu'au TEMPS 1.5 du pas suivant : le TEMPS 1.2 de ce pas les lit pour les
        # soins (J108 (2))
        self.requests: list[DemandRecord] = []
        self.allocation: AllocationPlan | None = None  # allocation calculée au TEMPS 2
        self.allocated: AllocatedMonth | None = None  # ses entrées, rejouées pour l'inscription
        # plans compilés en vigueur, par décideur, domaine et membre concerné (§2.5, SM6.3)
        self.standing_plans: dict[PlanKey, StandingPlan] = {}
        # dernière action exécutée de chaque domaine pour chaque membre concerné, qui survit au
        # plan qui la portait : le statu quo de la demande, des soins et de l'allocation (SM13,
        # J88) ; celui de l'usage du temps et de l'inscription est l'état du membre
        self.last_actions: dict[tuple[DecisionDomain, PersonId], DomainAction] = {}
        ledger.subscribe(household_id, self._sync_caches)

    @property
    def demands(self) -> tuple[MemberDemand, ...]:
        """Montants demandés au dernier TEMPS 1.5, dans l'ordre des membres : ceux du pas
        précédent jusqu'au TEMPS 1.5 du pas courant."""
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
        la subsistance, depuis sa dernière décision d'usage du temps (SM6 ; J79) ou, sorti de
        l'école ou arrivé à l'âge de travailler, depuis l'étape 0.1 (J87) ; un inactif ne cherche
        pas. Embauché, il travaille à plein temps dans l'emploi trouvé ; l'emploi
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
                enrolled=person.econ.enrolled,
                educ_years=person.econ.educ_years,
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

    def update_health(self, params: EconomicParams, needs_config: Needs) -> list[MemberEvent]:
        """1.2 : santé et capacité de travail d'après les dépenses du pas précédent (SM3,
        J50 (3)). Soigné si, au pas de la dépense, le malade n'a pas reporté ses soins et que sa
        dépense de santé couvre sa demande SANTÉ de ce pas, à l'âge et aux prix de ce pas (J51,
        J108 (2)) : la demande lue est celle du pas précédent, que ``requests`` garde jusqu'au
        TEMPS 1.5 du pas courant. Un tirage ``health`` par membre et par pas.

        Raises
        ------
        DecisionError
            Malade évalué (épisode non nouveau) sans demande au pas précédent, alors que le
            foyer en a : au premier pas seulement, sans aucune demande, il est non soigné.

        Référence : ODD v1.0 SM3 ; J50 (3), J51, J108 (2).
        """
        last_requests = {request.person_id: request for request in self.requests}
        events: list[MemberEvent] = []
        for person in self.members:
            phys = person.phys
            recovery = float(person.streams["health"].random())
            request = last_requests.get(person.person_id)
            evaluated = phys.sick and not phys.new_episode
            if evaluated and request is None and last_requests:
                raise DecisionError(
                    f"{self.household_id} : {person.person_id}, malade, sans demande au pas"
                    " précédent (TEMPS 1.2, J108 (2))"
                )
            treated = health.is_treated(
                person.needs.consumption.get(NeedKind.HEALTH, ZERO), request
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

    def adopt(
        self, key: PlanKey, plan: Plan, step: Step, context: PlanContext, found: tuple[Trigger, ...]
    ) -> None:
        """Adopte le plan délibéré au pas ``step``, après l'acceptation de son action : il
        devient le plan en vigueur de ``key``, avec son échéance, le contexte de la consultation
        et les déclencheurs détectés (SM6.3 ; T-128, J84).

        Référence : ODD v2 SM6.3.
        """
        expires_at = self._expires_at(self.member(key.decider), step)
        self.standing_plans[key] = StandingPlan(plan, step, expires_at, context, found)

    def executed(self, key: PlanKey, action: DomainAction) -> None:
        """Retient l'action que l'exécuteur vient d'accepter, délibérée ou tirée du plan en
        vigueur, comme dernière action du domaine pour le membre concerné (SM13, J88)."""
        self.last_actions[key.domain, key.member] = action

    def last_action[A: DomainAction](self, kind: type[A], member: PersonId) -> A | None:
        """Dernière action exécutée du domaine de ``kind`` pour ``member`` ; None avant la
        première."""
        action = self.last_actions.get((kind.domain, member))
        return action if isinstance(action, kind) else None

    def _expires_at(self, person: PersonAgent, step: Step) -> Step:
        """Échéance d'un plan adopté au pas ``step`` : premier pas où il ne vaut plus.

        Pas suivant en régime ``monthly``, et en régime ``on_trigger`` si R n'est pas défini à
        l'âge de la personne (moins de 6 ans : réactif, ⚑ J71) ; rien n'est alors tiré. Sinon
        ``step + R``, R étant arrondi stochastiquement à l'adoption (D-03) dans le flux
        ``plans`` de la personne, et non dans son flux ``attention``, propre à la présentation
        des options. La configuration garantit que R est actif en régime ``on_trigger`` et vaut au
        moins un mois.

        Référence : ODD v2 SM6.3.
        """
        if self.trigger_settings.regime is DeliberationRegime.MONTHLY:
            return step + 1
        profile = person.profile
        if profile[RECONSIDERATION] is None:
            return step + 1
        return step + profile.draw(RECONSIDERATION, person.streams["plans"])

    def member_context(self, percept: Percept) -> PlanContext:
        """Contexte d'un plan de demande ou d'inscription : l'état du membre concerné (SM6.3)."""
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

    def time_use_points(self, params: EconomicParams) -> list[DecisionPoint[TimeUseAction]]:
        """Points de décision de l'usage du temps : un par membre à qui son statut, son âge et
        sa capacité de travail ouvrent au moins une option. S'il délibère, le membre le fait sur
        sa perception, son horizon, la liste de ses options présentée par le monde et leur
        menu chiffré (``TimeUseSituation``). L'exécuteur contrôle l'option (refus : erreur dure
        en phase 1) et rend son issue, appliquée à l'état du membre : statut, secteur, heures,
        travail de subsistance et, pour un abandon, fin de l'inscription (SM6.1, SM6.2).

        Les options et le menu sont calculés sur la capacité de travail du pas, après la mise
        à jour de la santé (1.2), celle qui produit le revenu du TEMPS 3.1.

        Raises
        ------
        DecisionError
            Membre sans perception ; à l'exécution, action refusée par l'exécuteur.

        Référence : ODD v2 SM6.1, SM6.2, SM6.3, SM13, SM21 ; v1.0 SM6.
        """
        percepts = [self.perceived(person) for person in self.members]
        household_requirements = _household_requirements(percepts)
        points: list[DecisionPoint[TimeUseAction]] = []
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
                options=options,
                params=params,
                pooling=self.state.pooling[person.person_id],
                household_requirements=household_requirements,
            )
            execute = partial(
                self._execute_time_use, person, percept.step, occupation, options, params
            )
            points.append(
                DecisionPoint(
                    person,
                    TimeUseAction,
                    self.time_use_context(percept, options),
                    situation_of,
                    percept.step,
                    person.person_id,
                    execute,
                )
            )
        return points

    def _execute_time_use(
        self,
        person: PersonAgent,
        step: Step,
        occupation: Occupation,
        options: tuple[TimeUseOption, ...],
        params: EconomicParams,
        action: TimeUseAction,
    ) -> None:
        """Option contrôlée par l'exécuteur et appliquée à l'état du membre (SM6.2)."""
        execution = executor.execute_time_use(
            action,
            emitter=person.person_id,
            occupation=occupation,
            age_years=person.age_years,
            work_capacity=person.phys.work_capacity,
            params=params,
        )
        if execution.outcome is None:
            codes = ", ".join(refusal.code.value for refusal in execution.refusals)
            raise DecisionError(
                f"{self.household_id} au pas {step} : option"
                f" {action.option.value} de {person.person_id} refusée ({codes}) ;"
                f" options ouvertes : {', '.join(options)}"
            )
        occupy(person, execution.outcome.occupation)
        if execution.outcome.ends_enrollment:
            person.econ.enrolled = False

    def perceived(self, person: PersonAgent) -> Percept:
        """Perception du TEMPS 1.1 d'un membre qui décide ; ``DecisionError`` s'il n'en a pas."""
        if person.percept is None:
            raise DecisionError(f"{person.person_id} décide sans perception (TEMPS 1.1)")
        return person.percept

    def demand_points(self, needs_config: Needs) -> list[DecisionPoint[DemandAction]]:
        """Points de décision de la demande : un par membre. S'il délibère, le membre le fait
        sur sa perception du TEMPS 1.1, son horizon, la liste présentée et le menu chiffré des
        niveaux (``DemandSituation`` ; menu calculé seulement s'il délibère, J72 (4)) ; l'exécuteur
        traduit l'action en montants (SM6.1, ``execute_demand``), et les demandes du pas sont
        rangées dans l'ordre des membres.

        Préparer ces points modifie l'état du foyer : les demandes et l'allocation du pas
        précédent sont effacées. À appeler une seule fois par pas, après la mise à jour de la
        santé du TEMPS 1.2, qui lit ces demandes (J108 (2)).

        Raises
        ------
        DecisionError
            Membre sans perception.

        Référence : ODD v2 SM6.1, SM6.3 ; v1.0 SM6.
        """
        self.requests = []
        self.allocation = self.allocated = None  # l'allocation du pas précédent ne vaut plus
        points: list[DecisionPoint[DemandAction]] = []
        for person in self.members:
            percept = self.perceived(person)
            points.append(
                DecisionPoint(
                    person,
                    DemandAction,
                    self.member_context(percept),
                    partial(_demand_situation, self, person, percept, needs_config),
                    percept.step,
                    person.person_id,
                    partial(self._execute_demand, person, percept, needs_config),
                )
            )
        return points

    def _execute_demand(
        self, person: PersonAgent, percept: Percept, needs_config: Needs, action: DemandAction
    ) -> None:
        """Montants de la demande du membre, rangée parmi les demandes du pas (SM6.1)."""
        basis = DemandBasis(
            person.person_id,
            person.age_years,
            percept.requirements,
            percept.sick,
            percept.price_index,
        )
        self.requests.append(executor.execute_demand(action, basis, needs_config))

    # --- TEMPS 1.5, après la demande : recours aux soins (SM6 ; J80)

    def care_points(
        self, params: EconomicParams, needs_config: Needs
    ) -> list[DecisionPoint[CareAction]]:
        """Points de décision des soins : un par membre perçu malade au TEMPS 1.1, dans l'ordre
        du foyer, pour son décideur (le malade s'il a au moins ``health.care_decision_age`` ans,
        le chef sinon, ``executor.care_decider``). S'il délibère, le décideur le fait sur sa
        perception, son horizon, la liste présentée et le menu chiffré des soins du malade
        (``CareSituation``). L'exécuteur contrôle l'action et rend la demande du malade selon
        la décision (refus : erreur dure en phase 1), qui remplace sa demande du pas (SM6.1,
        SM6.2). Les plans de soins d'un membre qui n'est plus perçu malade sont retirés : un
        plan de soins vaut pour l'épisode perçu, suite de pas où le membre est perçu malade. Un
        malade a au plus un plan de soins, celui de son décideur du pas : le plan du chef pour
        un mineur qui atteint ``care_decision_age`` en cours d'épisode est retiré.

        L'exécuteur lit les demandes du pas telles qu'avant toute décision de soins : chaque
        demande n'est remplacée qu'une fois, après la décision qui la concerne.

        Préparer ces points modifie l'état du foyer (plans de soins retirés) et fige les
        demandes du pas. À appeler une seule fois par pas, après l'exécution des demandes.

        Raises
        ------
        DecisionError
            Membre sans perception ou sans demande au même rang ; à l'exécution, plan de soins
            pour un autre malade que celui pour qui le décideur est consulté, ou action refusée.

        Référence : ODD v2 SM6.1, SM6.2, SM6.3, SM13, SM21 ; v1.0 SM6 ; J80.
        """
        decision_age = params.health.care_decision_age
        records = tuple(self.requests)  # demandes du pas avant les soins, lues par l'exécuteur
        points: list[DecisionPoint[CareAction]] = []
        for index, person in enumerate(self.members):
            patient = self.perceived(person)
            if not patient.sick:
                self.end_plans(DecisionDomain.CARE, person.person_id)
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
            self.end_plans(DecisionDomain.CARE, person.person_id, keep=decider.person_id)
            situation_of = partial(
                _care_situation,
                household=self,
                decider=decider,
                percept=self.perceived(decider),
                patient=patient,
                record=record,
                params=params,
                needs_config=needs_config,
            )
            execute = partial(
                self._execute_care, index, decider, patient, records, decision_age, needs_config
            )
            points.append(
                DecisionPoint(
                    decider,
                    CareAction,
                    self.care_context(patient, record),
                    situation_of,
                    patient.step,
                    patient.person_id,
                    execute,
                )
            )
        return points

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

    def _execute_care(
        self,
        index: int,
        decider: PersonAgent,
        patient: Percept,
        records: tuple[DemandRecord, ...],
        decision_age: float,
        needs_config: Needs,
        action: CareAction,
    ) -> None:
        """Demande du malade de rang ``index`` selon la décision de soins, contrôlée par
        l'exécuteur (SM6.2) ; ``DecisionError`` si l'action porte sur un autre malade ou si
        elle est refusée (erreur dure en phase 1)."""
        if action.member != patient.person_id:
            raise DecisionError(
                f"{self.household_id} au pas {patient.step} : {decider.person_id} rend un"
                f" plan de soins pour {action.member} au lieu de {patient.person_id}"
            )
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
                f"{self.household_id} au pas {patient.step} : soins {action.option.value} de"
                f" {action.member} par {decider.person_id} refusés ({codes})"
            )
        self.requests[index] = execution.record

    def end_plans(
        self, domain: DecisionDomain, member: PersonId, *, keep: PersonId | None = None
    ) -> None:
        """Retire les plans en vigueur du domaine pour ``member``, sauf celui du décideur
        ``keep`` (SM6.3 ; J80, J87)."""
        ended = [
            key
            for key in self.standing_plans
            if key.domain is domain and key.member == member and key.decider != keep
        ]
        for key in ended:
            del self.standing_plans[key]
