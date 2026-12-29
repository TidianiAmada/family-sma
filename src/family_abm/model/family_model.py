"""``FamilyModel`` — le modèle Mesa et l'ordonnancement d'un pas (ODD §3.1, Annexe C).

Toute l'aléa passe par ``RngStreams`` (règle 8) : le générateur propre de Mesa est
initialisé avec la seed mais aucune logique n'y tire. La population existe dès la V1
(N ≥ 1, Annexe C) ; le foyer stylisé du §5.1 en est le cas N = 1.

Foyer stylisé et stocks initiaux au pas −1, puis, à chaque pas (lots L1 à L4b) :

- étape 0 : vieillissement et maturation, rentrée scolaire (T-108, J87), chocs d'emploi et de
  santé, encaissements, pensions, transferts reçus ;
- TEMPS 1 : perception, santé, puis usage du temps (T-106, J79), demande de consommation et
  soins (T-107, J80), décidés par l'esprit de chaque membre ;
- TEMPS 2 : action ``allocate`` de l'esprit du chef, contrôlée et exécutée par l'exécuteur du
  monde (T-112) ; le mois qui précède la rentrée, inscriptions décidées par le chef (J87) ;
- TEMPS 3 : travail, consommation, consommation publique en nature ``Cg``, mois d'inscription,
  bourse, finance du foyer ; à la clôture, invariants I1, I2, I6, I7 ; puis mesure NTA (SM14,
  SM15) et identités I3–I5 (T-105, J78).

Chaque sous-phase de décision (usage du temps, demande, soins, allocation, inscription) passe,
tous foyers confondus, par le cycle de délibération (``model/deliberation.py`` : détection,
résolution, adoption après acceptation ; T-128, J84) ; le résolveur se change à la construction
(``resolver``), et le cycle note chaque consultation pour la collecte (J83). Les délibérations
d'une sous-phase sont lancées ensemble (``Mind.deliberate`` est une coroutine, J95 (1)) et
attendues dans la boucle d'événements du modèle, ouverte à la première résolution et gardée
pour tout le run. ``run`` ferme le modèle, comme ``close`` ou la sortie d'un bloc ``with`` :
un modèle fermé ne fait plus de pas (J96).

Chaque personne reçoit son esprit à la construction : le témoin ``RuleMind`` (``baseline``, ODD
v2 SM21 ; J70), ou, pour un run de ``LLMMind`` (``mind``, phase 2), un ``LLMMind`` dont le repli
est le témoin de la personne (SM13 ; J99). Le témoin ne tire rien au hasard : le monde lui
présente ses options, tirées dans le flux ``attention`` de sa personne (SM13 ; J88). Un esprit
délibère quand le monde repère un déclencheur, et chaque mois en régime ``monthly``, celui du
run de référence (``deliberation.regime``, ODD v2 SM6.3 ; J71). Le modèle injecte dans chaque
esprit le collecteur de traces du run, et le vide à la collecte de chaque pas vers
l'observateur ``on_traces``, avec les plans adoptés au pas (``model/traces.py`` ; J72 (2)) et, si
la configuration le demande, la situation de chaque délibération, en JSON canonique (T-127, J86).
La mesure NTA du pas va de même à l'observateur ``on_measure`` (``model/nta_tables.py``).

``LLMMind`` reçoit un client d'inférence dont la graine de chaque requête est tirée dans les
flux de sa personne (J95 (2)). Tous les clients passent par le journal du run, que construit la
fabrique ``journal`` sur le collecteur des appels du modèle ; celui-ci est vidé à chaque pas
vers l'observateur ``on_calls`` (T-120, J93). Le journal est fermé à la fin du dernier pas de
l'horizon : en rejeu, une réponse enregistrée non lue est alors une erreur dure (J99).
"""

import asyncio
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from types import TracebackType
from typing import Any, Literal, Self

import mesa

from family_abm.agents import budget, schooling
from family_abm.agents.household import DecisionPoint, HouseholdAgent, MemberEvent, PlanKey
from family_abm.agents.person import PersonAgent
from family_abm.agents.states import EconomicState, HouseholdState, NeedsState, PhysicalState
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.schemas import MemberSpec, SimulationConfig, StylizedHousehold
from family_abm.core.errors import ConfigError, JournalError, RunStateError
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    HouseholdId,
    MindKind,
    Money,
    NeedKind,
    PersonId,
    Status,
    Step,
    make_household_id,
    make_person_id,
    make_run_id,
    q,
)
from family_abm.inference.client import InferenceClient, inference_seed
from family_abm.inference.journal import CallSink, Journal
from family_abm.minds.llm_mind import LLMMind
from family_abm.minds.mind import Mind
from family_abm.minds.situation_json import to_canonical_json
from family_abm.minds.traces import TraceSink
from family_abm.model import scheduler
from family_abm.model.deliberation import (
    DeliberationRequest,
    Resolver,
    resolve_together,
    run_subphase,
)
from family_abm.model.events import ModelEvent
from family_abm.model.llm_calls import CallCollector, CallObserver
from family_abm.model.nta_tables import MeasureObserver
from family_abm.model.scheduler import Phase
from family_abm.model.traces import StepTraces, TraceCollector, TraceObserver, adopted_plans
from family_abm.nta.accounts import HouseholdFacts
from family_abm.nta.invariants import InvariantChecker, check_nta
from family_abm.nta.measure import HouseholdMeasure, StepMeasure, measure_household
from family_abm.protocol.actions import DomainAction
from family_abm.protocol.plans import Plan
from family_abm.world import environment, executor, health, needs
from family_abm.world.ledger import Ledger, LedgerEntry
from family_abm.world.schooling import SchoolCalendar
from family_abm.world.triggers import Consultation, TriggerSettings

type PhaseObserver = Callable[[Step, Phase, HouseholdId | None], None]
"""Observateur de l'ordonnancement : (pas, étape, foyer ou None pour une étape globale)."""

STUDYING = frozenset({Status.PUPIL, Status.STUDENT, Status.STUDENT_WORKER})

type JournalFactory = Callable[[CallSink], Journal]
"""Fabrique du journal des appels d'un run de ``LLMMind``, sur le collecteur des appels du
modèle : ``Journal.recording`` sur un serveur, ou ``Journal.replaying`` sur les appels d'un run
enregistré (SM18 ; J93)."""


type RunStatus = Literal["completed", "failed"]
"""Issue d'un run (04 §2.1), partagée par ``run`` et le pilote ``model/runner.py``."""


@dataclass(frozen=True, slots=True)
class RunResult:
    """Issue de ``FamilyModel.run`` : toujours ``completed``, sans ``failure``, puisqu'une
    erreur y est relevée telle quelle ; ``status`` et ``failure`` gardent la forme de 04 §2.1."""

    run_id: str
    status: RunStatus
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
        on_traces: TraceObserver | None = None,
        on_measure: MeasureObserver | None = None,
        resolver: Resolver = resolve_together,
        mind: MindKind = MindKind.RULE,
        journal: JournalFactory | None = None,
        on_calls: CallObserver | None = None,
    ) -> None:
        super().__init__(rng=config.seed)
        self.config = config
        self.run_id = run_id if run_id is not None else make_run_id()
        self.streams = RngStreams(config.seed)  # « rng » est réservé par Mesa
        self.ledger = Ledger()
        self.schedule_of_profiles = ProfileSchedule(config.profile_schedule, config.model.version)
        if config.model.version != "v1":  # V2/V3 : esprits des phases suivantes
            raise ConfigError(f"esprit de la version {config.model.version} non disponible")
        self._mind_settings = RuleMindSettings.from_config(config)
        self._trigger_settings = TriggerSettings.from_config(config)  # SM6.3, J71
        self._school_calendar = SchoolCalendar.from_config(config)  # rentrée (J87)
        self.step_index: Step = 0
        self.events: list[ModelEvent] = []
        self._on_phase = on_phase
        self._on_traces = on_traces
        self._on_measure = on_measure
        self._measured: StepMeasure | None = None  # mesure du pas en cours, remise à la collecte
        self._resolver = resolver  # résolution des délibérations de chaque sous-phase (J84)
        self._runner: asyncio.Runner | None = None  # boucle du run, à la 1re résolution (J96)
        self._closed = False  # fermé : plus aucun pas (J96)
        self._consultations: list[Consultation] = []  # consultations du pas en cours (J83)
        # situations remises au pas en cours, en JSON canonique ; None si personne ne les lit (J86)
        keeps_situations = on_traces is not None and config.output.collect.situations
        self._situations: dict[PlanKey, str] | None = {} if keeps_situations else None
        self._trace_collector = TraceCollector()  # injecté dans chaque esprit (J72 (2))
        self.mind_kind = mind
        self._call_collector = CallCollector()  # injecté dans le journal (J93)
        self._on_calls = on_calls
        self._journal = _open_journal(config, mind, journal, self._call_collector.record)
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
            trigger_settings=self._trigger_settings,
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
        """Stocks à t = 0 (ODD §5.1), au pas −1 : trésorerie = ``cash_months`` mois de
        dépenses de référence, actifs, dette, dettes d'études."""
        stocks = stylized.initial_stocks
        cash = q(self.reference_spending(household) * Decimal(repr(stocks.cash_months)))
        executor.post_opening_household(
            self.ledger,
            household.household_id,
            cash=cash,
            assets=q(stocks.assets),
            debt=q(stocks.debt),
        )
        for member in stylized.members:
            executor.post_opening_personal_debt(
                self.ledger, household.household_id, ids[member.key], q(member.personal_debt)
            )
        for person in household.members:  # revenu du mois −1, encaissé au pas 0 (J53)
            econ = person.econ
            opening_income = environment.labour_income(
                econ.last_wage, 1.0, person.phys.work_capacity
            )
            executor.post_opening_receivable(
                self.ledger, household.household_id, person.person_id, opening_income
            )

    def reference_spending(self, household: HouseholdAgent) -> Money:
        """Dépense mensuelle de référence du foyer aux prix de base (SM4, J50 (9))."""
        params = self.config.economic_params
        price = environment.price_index(params)
        return needs.reference_spending(
            params.housing_cost,
            (
                household.requirements_of(person, self.config.needs, params, price)
                for person in household.members
            ),
            price,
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
        # A₀ lu à part, jamais remis aux esprits dans une situation (J72 (5))
        aspiration = self.schedule_of_profiles.initial_aspiration(age_months / MONTHS_PER_YEAR)
        if aspiration is None:
            raise ConfigError(f"{household_id}, {member.key} : A₀ non défini à {member.age} ans")
        enrolled = member.status in STUDYING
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
                enrolled=enrolled,
                attended_months=self._school_calendar.months_already_attended if enrolled else 0,
                hours=member.hours,
                last_wage=self._initial_wage(member, age_months / MONTHS_PER_YEAR),
            ),
            phys=self._initial_health(age_months / MONTHS_PER_YEAR),  # personne malade
            needs=NeedsState(),
            mind=self._mind(member.key, aspiration, streams),
        )

    def _mind(self, key: str, aspiration: float, streams: RngStreams) -> Mind:
        """Esprit d'une personne : le témoin ; dans un run de ``LLMMind``, pour un membre que
        ``household.stylized.llm_members`` désigne par sa clé ``key``, ``LLMMind`` avec le
        témoin pour repli et un client dont les graines sont tirées dans les flux de la
        personne. La désignation se fait par identifiant, jamais par rôle (règle dure 1).

        Référence : ODD v2 SM13, *Esprit par membre* ; J95 (2), J99, J101 (1)."""

        def witness(sink: TraceSink) -> RuleMind:
            return RuleMind(  # A_k = A₀(âge initial), fixes en V1 (J41) ; témoin (SM21)
                aspiration=dict.fromkeys(NeedKind, aspiration),
                settings=self._mind_settings,
                trace_sink=sink,
            )

        llm = key in self.config.household.stylized.llm_members
        if self.mind_kind is MindKind.RULE or not llm:
            return witness(self._trace_collector.record)
        assert self._journal is not None  # ouvert à la construction (_open_journal)
        seed_of = partial(inference_seed, streams)
        return LLMMind(
            client=InferenceClient(self.config.inference, self._journal, seed_of),
            templates=self.config.prompts,
            fallback=witness,
            trace_sink=self._trace_collector.record,
        )

    def _initial_wage(self, member: MemberSpec, age: float) -> Money:
        """Dernier salaire ``w × heures`` d'un membre occupé à t = 0, base de sa pension s'il
        part à la retraite avant d'avoir travaillé dans la simulation (J50) ; 0 sinon."""
        if not environment.holds_job(
            environment.Occupation(member.status, member.sector, member.hours, False)
        ):
            return q(0)
        params = self.config.economic_params
        wage = environment.monthly_wage(age, member.educ_years, member.sex, member.sector, params)
        return environment.labour_income(wage, member.hours, 1.0)

    def _initial_health(self, age: float) -> PhysicalState:
        """``h₀ = h*(âge)`` et ``wc = h × g(a)`` (§5.1, SM3)."""
        params = self.config.economic_params.health
        level = health.reference_health(age, params)
        return PhysicalState(health=level, work_capacity=health.work_capacity(level, age, params))

    # --- ordonnancement (ODD §3.1)

    def _phase(self, phase: Phase, household_id: HouseholdId | None = None) -> None:
        if self._on_phase is not None:
            self._on_phase(self.step_index, phase, household_id)

    def step(self) -> None:
        """Un pas mensuel : étape 0 → TEMPS 1 → TEMPS 2 → TEMPS 3 → clôture → mesure → collecte.
        Les traces du pas sont collectées même si le pas échoue : ce sont elles qui expliquent
        l'échec, et elles ne doivent pas passer au pas suivant."""
        step = self.step_index
        if self._closed:
            raise RunStateError(f"pas {step} : modèle fermé, il ne fait plus de pas (J96)")
        try:
            self._advance(step)
        finally:
            self._collect(step)
        if step + 1 == self.config.horizon_months:
            self._close_journal(step)
        self.step_index += 1

    def _close_journal(self, step: Step) -> None:
        """Fin du dernier pas de l'horizon, après sa collecte : le journal est fermé, et en
        rejeu une réponse enregistrée non lue est une erreur dure (``JournalError``), qui fait
        échouer ce pas (SM18, J99). Un run arrêté plus tôt ne le vérifie pas."""
        journal, self._journal = self._journal, None
        if journal is None:
            return
        try:
            journal.close()
        except JournalError as error:
            raise JournalError(f"pas {step}, fermeture du journal : {error}") from error

    def _advance(self, step: Step) -> None:
        """Le pas ``step``, de l'étape 0 à la mesure, puis l'annonce de la collecte."""
        config = self.config
        params = config.economic_params
        price = environment.price_index(params)  # partie globale de l'étape 0 (prix, scénarios)
        for household in self.households:
            self._phase(Phase.ENVIRONMENT, household.household_id)
            scheduler.grow_older(household)  # 0.1
            opening = self._school_calendar.opens(step)
            self._log(household, schooling.update_schooling(household, params, opening=opening))
            self._log(household, household.draw_shocks(params))  # 0.2
            household.encash_receivables(step)  # 0.3
            self._log(household, household.receive_transfers(step, params))
        for household in self.households:
            self._phase(Phase.TIME1, household.household_id)
            household.perceive(
                step, params, config.needs, config.profile_schedule.perception, price
            )
            # 1.2 : dépenses du pas précédent, à ses prix ; constants jusqu'aux scénarios (L6)
            self._log(household, household.update_health(params, config.needs, price))
        # 1.5 : usage du temps, demande, puis soins, chaque sous-phase tous foyers confondus
        self._run_subphase(lambda h: h.time_use_points(params))  # avant la demande (J79)
        self._run_subphase(lambda h: h.demand_points(config.needs))
        self._run_subphase(lambda h: h.care_points(params, config.needs))  # après (J80)
        # dépense de référence du pas, aux prix de base : coussin du chef et de la clôture
        reference = {h.household_id: self.reference_spending(h) for h in self.households}
        self._allocate(step, price, reference)
        if self._school_calendar.decides(step):  # après 2.5 : inscriptions (J87)
            self._run_subphase(
                lambda h: schooling.enrollment_points(h, step, params, config.needs, price)
            )
        for household in self.households:
            self._phase(Phase.TIME3, household.household_id)
            household.work(step, params)  # 3.1–3.2
            budget.consume(household, step, params)  # 3.1
            household.use_public_services(step, params, price)  # 3.1 : Cg (SM14)
            schooling.attend(household)  # 3.1 : mois d'inscription (SM11)
            budget.close_finance(household, step, params, reference[household.household_id])
        for household in self.households:
            self._phase(Phase.CLOSE, household.household_id)  # 3.6
        self.invariants.after_close(self.step_index)  # 3.6 : I1, I2, I6, I7
        self._phase(Phase.MEASURE)  # 3.7 : couche NTA (SM14, SM15), I3–I5
        self._measure(step)
        self._phase(Phase.COLLECT)  # observation : traces et mesure remises par step()

    def _allocate(self, step: Step, price: float, reference: Mapping[HouseholdId, Money]) -> None:
        """TEMPS 2 : allocation du chef, tous foyers confondus."""
        for household in self.households:
            self._phase(Phase.TIME2, household.household_id)
        allocation = self.config.household.allocation
        self._run_subphase(
            lambda h: (
                budget.allocation_point(
                    h,
                    step,
                    self.config.economic_params,
                    self.config.needs,
                    settings=allocation,
                    price_index=price,
                    reference_spending=reference[h.household_id],
                ),
            )
        )

    def _run_subphase[A: DomainAction](
        self, points_of: Callable[[HouseholdAgent], Sequence[DecisionPoint[A]]]
    ) -> None:
        """Une sous-phase de décision par le cycle de délibération, tous foyers confondus ; ses
        consultations sont gardées pour la collecte du pas (SM6.3 ; J83, J84)."""
        run_subphase(self.households, points_of, self._resolve, self._consultations.append)

    def _resolve(self, requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        """Résolution d'une sous-phase : le résolveur du run, attendu dans la boucle d'événements
        du modèle, ouverte à la première résolution (J96). Si la configuration le demande,
        chaque situation est d'abord écrite en JSON canonique, telle que l'esprit va la recevoir
        (J86)."""
        if self._situations is not None:
            for request in requests:
                self._situations[request.key] = to_canonical_json(request.situation)
        if _event_loop_running():  # avant de créer la coroutine du résolveur
            raise RunStateError(
                f"pas {self.step_index}, domaine {requests[0].key.domain.value} : le modèle ne"
                " fait pas de pas depuis une boucle d'événements en cours ; passer par la"
                " commande run (J96)"
            )
        if self._runner is None:  # sans toucher à la boucle courante du processus
            self._runner = asyncio.Runner(loop_factory=asyncio.new_event_loop)
        mark = len(self._trace_collector)
        try:
            return self._runner.run(self._resolver(requests))
        finally:  # traces dans l'ordre des requêtes, même en échec (J96 ⚑ (c))
            self._trace_collector.order_since(mark, [request.key for request in requests])

    def close(self) -> None:
        """Ferme le modèle : sa boucle d'événements, s'il en a ouvert une, et tout pas ultérieur
        (``RunStateError``). Sans effet sur un modèle déjà fermé.

        Référence : ODD v2 §3.2, Annexe B ; J96.
        """
        self._closed = True
        runner, self._runner = self._runner, None
        if runner is not None:
            runner.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _measure(self, step: Step) -> None:
        """Mesure NTA du pas, foyer par foyer, à partir des écritures du pas, puis I3–I5 aux
        pas vérifiés. La mesure est gardée pour la collecte avant les contrôles : elle est
        remise même si I3–I5 échouent, puisque c'est elle qui explique l'échec (J76 (3)). Sans
        observateur ni vérification au pas, rien n'est calculé."""
        checked = self.invariants.is_checked(step)
        if self._on_measure is None and not checked:
            return
        grouped: dict[HouseholdId, list[LedgerEntry]] = {}
        for entry in self.ledger.entries(step):
            grouped.setdefault(entry.household_id, []).append(entry)
        measured: list[tuple[HouseholdMeasure, list[LedgerEntry]]] = []
        for household in self.households:
            own = grouped.get(household.household_id, [])
            facts = HouseholdFacts(
                household.household_id,
                household.state.head_id,
                {person.person_id: person.age_years for person in household.members},
            )
            measured.append((measure_household(step, facts, own, self.config.nta), own))
        self._measured = StepMeasure(step, tuple(measure for measure, _ in measured))
        if checked:
            for measure, own in measured:
                check_nta(step, measure, own)

    def _collect(self, step: Step) -> None:
        """Collecte du pas : vide le collecteur de traces et les consultations notées par le
        cycle de délibération, et y joint les plans adoptés au pas et, si la configuration le
        demande, les situations remises (J86) ; l'observateur les reçoit s'il existe, sinon rien
        n'est gardé (J72 (2), J83, J84)."""
        traces = self._trace_collector.drain()
        calls = self._call_collector.drain()
        consultations, self._consultations = tuple(self._consultations), []
        situations = self._situations
        if situations is not None:
            self._situations = {}
        if self._on_traces is not None:
            plans = adopted_plans(self.households, step)
            self._on_traces(StepTraces(step, traces, plans, consultations, situations))
        measured, self._measured = self._measured, None
        if self._on_measure is not None and measured is not None:
            self._on_measure(measured)
        if self._on_calls is not None and calls:  # en dernier : son erreur n'en cache aucune
            self._on_calls(calls)

    def _log(self, household: HouseholdAgent, events: list[MemberEvent]) -> None:
        self.events.extend(
            ModelEvent(
                step=self.step_index,
                type=event.type,
                household_id=household.household_id,
                person_id=event.person_id,
                detail=event.detail,
            )
            for event in events
        )

    def run(self) -> RunResult:
        """Exécute ``horizon_months`` pas, en mémoire : l'entrée des tests et des analyses, qui
        n'écrit aucune sortie et relève toute erreur. Le run avec ses tables et ``run.json`` est
        celui du pilote ``model/runner.py`` (T-118, J83). Le modèle est fermé à la fin, même
        en échec (J96)."""
        start = time.perf_counter()
        try:
            for _ in range(self.config.horizon_months):
                self.step()
        finally:
            self.close()
        duration = time.perf_counter() - start
        return RunResult(self.run_id, "completed", None, duration, self.step_index)


def _event_loop_running() -> bool:
    """Vrai si une boucle d'événements tourne déjà dans ce fil (notebook, test asynchrone)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


def _open_journal(
    config: SimulationConfig, mind: MindKind, journal: JournalFactory | None, sink: CallSink
) -> Journal | None:
    """Journal des appels d'un run de ``LLMMind`` ; None pour le témoin.

    Raises
    ------
    ConfigError
        Témoin avec un journal, ``LLMMind`` sans journal, ou ``LLMMind`` hors du bras A de M2.

    Référence : ODD v2 SM13, SM18 (Run) ; J99.
    """
    check_mind_journal(mind, has_journal=journal is not None)
    if journal is None:
        return None
    check_llm_config(config)
    return journal(sink)


def check_mind_journal(mind: MindKind, *, has_journal: bool) -> None:
    """Refuse (``ConfigError``) un journal des appels pour le témoin, ou ``LLMMind`` sans
    journal (J99).

    Référence : ODD v2 SM18 (Run)."""
    if mind is MindKind.RULE and has_journal:
        raise ConfigError("esprit rule : aucun journal des appels au modèle de langage (J99)")
    if mind is MindKind.LLM and not has_journal:
        raise ConfigError("esprit llm : un journal des appels, en record ou en replay (J99)")


def check_llm_config(config: SimulationConfig) -> None:
    """Refuse (``ConfigError``) une configuration que ``LLMMind`` ne joue pas : les bras B et C
    de M2 (``household.allocation.choice_set: free``), tant que l'auteur n'a pas choisi le bras
    principal (choix de l'auteur, J99 (2) ; J92 ⚑ (b)).

    Référence : ODD v2 §1.4, SM13."""
    if config.household.allocation.choice_set != "reference":
        raise ConfigError(
            "esprit llm : bras A de M2 seulement (household.allocation.choice_set: reference),"
            " tant que l'auteur n'a pas choisi le bras principal (J99 (2), J92 ⚑ (b))"
        )
