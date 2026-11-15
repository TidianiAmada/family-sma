"""``HouseholdAgent`` — le foyer : membres, état, règles, arbitrage (02 §1, §4.6).

Le foyer arbitre une fois par pas, au Temps 2, entre les deux phases des personnes
(01 §4), puis exécute au Temps 3 les dépenses accordées au nom de chaque membre. Il tient
ses caches d'état à jour en s'abonnant au ``Ledger`` (seule source de vérité, règle 4) et
dispose de ses propres flux aléatoires (``streams``), dérivés de son indice : il produit la
même trajectoire qu'il soit simulé seul ou dans une population (01 §7).
"""

import math
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

import mesa

from family_abm.agents.allocation import AllocationInput, AllocationResult, allocate
from family_abm.agents.person import PersonAgent
from family_abm.agents.states import EconomicState, HouseholdState
from family_abm.config.schemas import EconomicParams, HouseholdRules, Needs
from family_abm.core.errors import ConfigError, LedgerError
from family_abm.core.rng import RngStreams
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    ActionKind,
    AllocationMode,
    Capability,
    DemandStatus,
    EmploymentStatus,
    HouseholdId,
    Money,
    NeedKind,
    PersonId,
    SchoolStatus,
    Step,
    Tier,
    q,
)
from family_abm.decision.engine import Allocation, Demand, DemandSet
from family_abm.economy import actions, credit, labor, prices, public
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.health import health

HOUSING_REF = "housing"  # ref des écritures de logement (engagement du foyer)


@dataclass(frozen=True, slots=True)
class MemberEvent:
    """Événement endogène d'un membre, inscrit au journal du modèle par l'ordonnanceur.

    Distinct de ``model.events.ModelEvent`` : ``agents`` ne peut pas importer ``model``
    (couches, 01 §3) ; l'ordonnanceur complète le pas et le foyer.
    """

    person_id: PersonId | None  # None : événement du foyer
    type: Literal[
        "arrears_start",
        "arrears_end",
        "credit_limit_hit",
        "job_loss",
        "job_found",
        "health_episode",
        "recovered",
        "school_enrolled",
        "school_completed",
        "school_dropout",
    ]  # types endogènes de 04 §2.7
    detail: Mapping[str, str] = field(default_factory=dict)


class HouseholdAgent(mesa.Agent):
    """Un foyer : collecte les demandes du Temps 1 et rend les allocations du Temps 2."""

    def __init__(
        self,
        model: mesa.Model,
        *,
        household_id: HouseholdId,
        index: int,
        rules: HouseholdRules,
        economic: EconomicParams,
        needs: Needs,
        state: HouseholdState,
        streams: RngStreams,
        ledger: Ledger,
    ) -> None:
        super().__init__(model)
        self.household_id = household_id
        self.index = index
        self.rules = rules
        self.economic = economic
        self.needs_config = needs
        self._price_index: dict[Step, Decimal] = {}  # P_t par pas (cache)
        self._reference_spending: Money | None = None  # dépense du pas 0 (10 §4)
        # income_total des 12 derniers pas (plafond de crédit, 10 §8.1)
        self.income_history: deque[Money] = deque(maxlen=MONTHS_PER_YEAR)
        # résultat de l'allocation : housing_paid et montants accordés, exécutés au Temps 3
        self.last_result: AllocationResult | None = None
        # entrée de l'allocation du pas (engagements dus : logement, échéance minimale)
        self.last_input: AllocationInput | None = None
        # consommation privée du foyer des 12 derniers pas (spend_avg_12m, 10 §4)
        self.consumption_history: deque[Money] = deque(maxlen=MONTHS_PER_YEAR)
        self.state = state
        self.streams = streams
        self.ledger = ledger
        self.members: list[PersonAgent] = []
        self.member_keys: dict[str, PersonId] = {}  # clé de configuration → identifiant
        self.demand_sets: dict[PersonId, DemandSet] = {}
        self.allocations: dict[PersonId, tuple[Allocation, ...]] = {}
        ledger.subscribe(self._sync_caches)

    def add_member(self, person: PersonAgent, member_key: str) -> None:
        """Ajoute un membre ; ``member_key`` est sa clé dans ``baseline_household``."""
        self.members.append(person)
        self.member_keys[member_key] = person.person_id

    def member(self, person_id: PersonId) -> PersonAgent:
        for person in self.members:
            if person.person_id == person_id:
                return person
        raise KeyError(f"{person_id} n'est pas membre de {self.household_id}")

    def account(self, kind: AccountKind) -> AccountId:
        """Compte du foyer (pot, épargne, prêt)."""
        return AccountId(kind, self.household_id)

    # --- Temps 1 → Temps 2

    def start_step(self) -> None:
        """Vide les demandes, les allocations et le résultat du pas précédent."""
        self.demand_sets = {}
        self.allocations = {}
        self.last_result = None
        self.last_input = None

    def price_ratio(self, step: Step) -> Decimal:
        """``P_t / P_t−1`` (1 au pas 0) : ramène aux prix du mois un montant du mois passé."""
        if step == 0:
            return Decimal(1)
        return self.price_index(step) / self.price_index(step - 1)

    def price_index(self, step: Step) -> Decimal:
        """``P_t`` du pas, calculé une fois (chocs de prix : T-015)."""
        if step not in self._price_index:
            self._price_index[step] = prices.price_index(step, self.economic)
        return self._price_index[step]

    def start_of_month(self, step: Step) -> list[MemberEvent]:
        """Début du Temps 1 : santé (10 §5) puis scolarité liée à l'âge (10 §6).

        Différés : l'abandon scolaire après refus des frais et ``refused_edu_months`` suivent
        l'exécution des allocations (T-011, 10 §9) ; ``health.care_paid_by = gov`` et les
        chocs de prix sont branchés avec les scénarios (T-015).
        """
        p_t = self.price_index(step)
        events: list[MemberEvent] = []
        for person in self.members:
            events.extend(self._update_health(person, p_t))
            events.extend(self._update_school(person))
        return events

    def _update_health(self, person: PersonAgent, p_t: Decimal) -> list[MemberEvent]:
        economic = self.economic
        phys = person.phys
        update = health.update_health(
            health.HealthState(
                health=phys.health,
                sick=phys.sick,
                cared=phys.cared,
                episode_months=phys.episode_months,
                health_pre_episode=phys.health_pre_episode,
                care_need=phys.care_need,
                labor_capacity=phys.labor_capacity,
            ),
            age_years=person.age_years,
            cfg=economic.health,
            episode_cost=economic.consumption_requirements.health.episode_cost,
            price_index=p_t,
            draw=health.draw_health(person.streams["health"], economic.health),
        )
        new = update.state
        phys.health, phys.sick, phys.cared = new.health, new.sick, new.cared
        phys.episode_months = new.episode_months
        phys.health_pre_episode = new.health_pre_episode
        phys.care_need, phys.labor_capacity = new.care_need, new.labor_capacity
        if update.event == "health_episode":
            detail = {"severity": repr(update.severity)}
            return [MemberEvent(person.person_id, "health_episode", detail)]
        if update.event == "recovered":
            return [MemberEvent(person.person_id, "recovered")]
        return []

    def _update_school(self, person: PersonAgent) -> list[MemberEvent]:
        before = person.school_status
        after = actions.school_status_by_age(before, person.age_years, self.economic.schooling)
        person.school_status = after
        if after is before:
            return []
        if after is SchoolStatus.ENROLLED:
            return [MemberEvent(person.person_id, "school_enrolled")]
        return [MemberEvent(person.person_id, "school_completed")]

    def requirements(self, person: PersonAgent, step: Step) -> dict[NeedKind, Money]:
        """Exigences r_k·P_t de la personne, restreintes à ses besoins actifs (10 §4)."""
        required = self._all_requirements(person, step)
        return {need: r for need, r in required.items() if need in person.needs.active}

    def _all_requirements(self, person: PersonAgent, step: Step) -> dict[NeedKind, Money]:
        return actions.monthly_requirements(
            person.age_years,
            school_enrolled=person.school_status is SchoolStatus.ENROLLED,
            price_index=self.price_index(step),
            requirements=self.economic.consumption_requirements,
        )

    def equivalence_size(self) -> float:
        """Taille du foyer en équivalents-adultes, échelle OCDE modifiée (10 §4)."""
        weights = actions.equivalence_weights(
            {p.person_id: p.age_years for p in self.members},
            self.state.head_id,
            self.economic.housing.equivalence_weights,
        )
        return math.fsum(weights.values())

    def housing_shares(self, step: Step) -> dict[PersonId, Money]:
        """Parts du coût du logement × P_t selon l'échelle OCDE modifiée (10 §4, §9)."""
        housing = self.economic.housing
        cost = q(Decimal(repr(housing.monthly_cost_household)) * self.price_index(step))
        weights = actions.equivalence_weights(
            {p.person_id: p.age_years for p in self.members},
            self.state.head_id,
            housing.equivalence_weights,
        )
        return actions.housing_shares(cost, weights)

    def initial_spending(self) -> Money:
        """Dépense mensuelle du pas 0 qui tient lieu de ``spend_avg_12m`` : logement +
        Σ (alimentation + soins de routine + frais d'éducation si inscrit), à P_0 (10 §4).

        Calculée une fois, sur le foyer initial, puis conservée.
        """
        if self._reference_spending is not None:
            return self._reference_spending
        total = sum(self.housing_shares(0).values(), Decimal(0))
        for person in self.members:  # « r_edu si inscrit » : sans filtre par besoin actif
            total += sum(self._all_requirements(person, 0).values(), Decimal(0))
        self._reference_spending = total
        return total

    def spend_avg(self) -> Money:
        """``spend_avg_12m`` : moyenne des consommations privées du foyer sur les 12 derniers
        pas disponibles ; avant le premier Temps 3, la dépense initiale (10 §4)."""
        history = self.consumption_history
        if not history:
            return self.initial_spending()
        return q(sum(history, Decimal(0)) / len(history))

    def savings_target(self) -> Money:
        """Cible d'épargne du foyer : ``target_buffer_months × spend_avg_12m``."""
        months = Decimal(repr(self.rules.savings.target_buffer_months))
        return q(months * self.spend_avg())

    def security_level(self) -> float | None:
        """Niveau courant du besoin SECURITY, commun au foyer (None si aucun membre ne l'a)."""
        for person in self.members:
            if NeedKind.SECURITY in person.needs.level:
                return person.needs.level[NeedKind.SECURITY]
        return None

    def init_security_level(self) -> None:
        """Niveau initial du besoin SECURITY = ``sat_security,0`` (10 §4), commun au foyer."""
        sat = actions.security_satisfaction(
            self.ledger.balance(self.account(AccountKind.HOUSEHOLD_SAVINGS)),
            self.initial_spending(),
            self.rules.savings.target_buffer_months,
        )
        for person in self.members:
            if NeedKind.SECURITY in person.needs.active:
                person.needs.level[NeedKind.SECURITY] = sat

    def submit(self, demand_set: DemandSet) -> None:
        self.demand_sets[demand_set.person_id] = demand_set

    def run_time2(self, step: Step) -> list[MemberEvent]:
        """Temps 2 (10 §8.1) : emploi et revenus, puis mise en commun, puis arbitrage.

        1. transitions d'emploi, ``LABOR_INCOME``, ``TAX`` ; 3. intérêts ; 3c. ``POOLING`` ;
        4. plafond de crédit ; 5. engagements ; 6. ``allocate()`` ; 7. écritures de
        financement ; 8. allocations notifiées, arriérés. Transferts publics (2) : T-015.
        """
        net_income, events = self.pay_labor_income(step)
        # 2. transferts publics en espèces : T-015
        accrued = self.accrue_interest(step)
        self.pool_income(step, net_income)
        events.extend(self.arbitrate(step, accrued))
        self.income_history.append(self.income_total(step))
        return events

    def pay_labor_income(self, step: Step) -> tuple[dict[PersonId, Money], list[MemberEvent]]:
        """Transitions d'emploi du mois, puis versement du revenu brut et de l'impôt (10 §3).

        Rend le revenu net d'impôt de chaque personne payée et les événements d'emploi.
        """
        economic = self.economic
        w_t = prices.wage_index(step, economic)
        volatility = economic.income_shocks.informal.volatility
        net_income: dict[PersonId, Money] = {}
        events: list[MemberEvent] = []
        for person in self.members:
            econ = person.econ
            can_work = Capability.WORK in person.profile.capabilities
            draw = labor.draw_employment(person.streams["employment"])
            multiplier = labor.income_multiplier(person.streams["income_shocks"], volatility)
            before = econ.employment
            after = labor.next_employment(
                before,
                last_sector=econ.last_sector,
                school_status=person.school_status,
                age_years=person.age_years,
                can_work=can_work,
                params=economic,
                draw=draw,
            )
            events.extend(_employment_events(person.person_id, before, after))
            _update_employment(econ, after)
            if after not in labor.EMPLOYED or not can_work:
                continue
            gross = labor.gross_labor_income(
                wage_monthly=econ.wage_monthly,
                wage_index=w_t,
                labor_supply=econ.labor_supply,
                labor_capacity=person.phys.labor_capacity,
                multiplier=labor.effective_multiplier(after, multiplier),
            )
            tax = labor.labor_tax(gross, after, economic.tax)
            actions.post_labor_income(
                self.ledger, step, self.household_id, person.person_id, gross, tax
            )
            net_income[person.person_id] = gross - tax
        return net_income, events

    def pool_income(self, step: Step, net_income: Mapping[PersonId, Money]) -> None:
        """Mise en commun : ``pooling_rate × (Yl − impôt)`` du portefeuille vers le pot."""
        for person_id, net in net_income.items():
            amount = labor.pooled_amount(net, self.member(person_id).econ.pooling_rate)
            actions.post_pooling(self.ledger, step, self.household_id, person_id, amount)

    def debt(self) -> Money:
        return -self.ledger.balance(self.account(AccountKind.HOUSEHOLD_LOAN))

    def accrue_interest(self, step: Step) -> Money:
        """Étape 3 : ``ASSET_INCOME`` sur l'épargne, ``INTEREST_ACCRUED`` sur la dette du pas
        précédent. Rend l'intérêt couru (base de l'échéance)."""
        rules = self.rules
        savings = self.ledger.balance(self.account(AccountKind.HOUSEHOLD_SAVINGS))
        asset_income = credit.monthly_interest(savings, rules.savings.annual_rate)
        accrued = credit.monthly_interest(self.debt(), rules.credit.annual_rate)
        credit.post_interest(self.ledger, step, self.household_id, asset_income, accrued)
        return accrued

    def arbitrate(self, step: Step, accrued: Money) -> list[MemberEvent]:
        """Étapes 4 à 8 : plafond, engagements, ``allocate()``, financement, notification."""
        self.last_input = self._allocation_input(step, accrued)
        result = allocate(self.last_input)
        credit.post_financing(
            self.ledger,
            step,
            self.household_id,
            withdrawal=result.withdrawal,
            borrowing=result.borrowing,
            repayment=result.repayment_paid,
            deposit=result.deposit,
        )
        self.last_result = result
        self._notify(result)
        return self._arrears_events(result)

    def _allocation_input(self, step: Step, accrued: Money) -> AllocationInput:
        """Étapes 4–5 : plafond de crédit (revenu du travail réalisé au pas 0, J18) et
        engagements (logement × P_t, échéance sur la dette du mois précédent + intérêts)."""
        rules = self.rules
        labor_income = sum(
            (
                e.amount
                for e in self.ledger.entries(step, self.household_id)
                if e.category is FlowCategory.LABOR_INCOME
            ),
            Decimal(0),
        )
        debt = self.debt()
        self.state.credit_limit = credit.credit_limit(
            rules.credit.limit_months_income, self.income_history, labor_income
        )
        return AllocationInput(
            demands=tuple(d for ds in self.demand_sets.values() for d in ds.demands),
            pot=self.ledger.balance(self.account(AccountKind.HOUSEHOLD_POT)),
            savings=self.ledger.balance(self.account(AccountKind.HOUSEHOLD_SAVINGS)),
            debt=debt,
            credit_limit=self.state.credit_limit,
            housing_shares=self.housing_shares(step),
            min_repayment=credit.minimum_repayment(
                rules.credit.min_repayment_share, debt - accrued, accrued
            ),
            weights=self.state.weights,
            mode=rules.allocation.mode,
            priority_order=self._priority_order(rules.allocation.unitary.priority_owner),
            borrow_for_tiers=frozenset(rules.credit.borrow_for_tiers),
        )

    def _notify(self, result: AllocationResult) -> None:
        """Étape 8 : allocations rangées par personne, dans l'ordre des identifiants."""
        owner = {d.demand_id: d.person_id for ds in self.demand_sets.values() for d in ds.demands}
        self.allocations = {person_id: () for person_id in self.demand_sets}
        for allocation in result.allocations:
            person_id = owner[allocation.demand_id]
            self.allocations[person_id] = (*self.allocations[person_id], allocation)

    def _priority_order(self, owner_key: str) -> tuple[NeedKind, ...] | None:
        """Mode unitaire : ``attended_needs`` du membre désigné (``priority_owner``)."""
        if self.rules.allocation.mode is not AllocationMode.UNITARY:
            return None
        person_id = self.member_keys.get(owner_key)
        if person_id is None:
            raise ConfigError(
                f"{self.household_id} : décideur unitaire {owner_key!r} absent du foyer"
            )
        return self.member(person_id).profile.attended_needs

    def _arrears_events(self, result: AllocationResult) -> list[MemberEvent]:
        events: list[MemberEvent] = []
        before = self.state.arrears_months
        self.state.arrears_months = before + 1 if result.arrears else 0
        if result.arrears and before == 0:
            events.append(MemberEvent(None, "arrears_start"))
        elif not result.arrears and before > 0:
            events.append(MemberEvent(None, "arrears_end"))
        if result.credit_limit_hit:
            events.append(MemberEvent(None, "credit_limit_hit"))
        return events

    def income_total(self, step: Step, entries: Sequence[LedgerEntry] | None = None) -> Money:
        """``income_total`` du pas (04 §2) : Yl + Ya⁺ + transferts reçus, lus au Ledger.

        ``entries`` : écritures du pas déjà filtrées sur ce foyer, pour éviter un nouveau
        parcours du journal (collecte en population).
        """
        if entries is None:
            entries = self.ledger.entries(step, self.household_id)
        received = {
            FlowCategory.LABOR_INCOME,
            FlowCategory.ASSET_INCOME,
            FlowCategory.PUBLIC_CASH_TRANSFER,
        }
        inflows = {AccountKind.PERSON_WALLET, AccountKind.HOUSEHOLD_POT}
        return sum(
            (
                e.amount
                for e in entries
                if e.category in received
                or (e.category is FlowCategory.INTER_HOUSEHOLD_TRANSFER and e.dst.kind in inflows)
            ),
            Decimal(0),
        )

    # --- Temps 3 (10 §9)

    def run_time3(self, step: Step) -> list[MemberEvent]:
        """Exécution : consommations payées par le pot (demandes accordées, logement),
        compléments depuis les portefeuilles, consommation publique en nature ; puis
        satisfactions, niveaux, soin d'épisode et scolarité dérivés des écritures du pas.

        L'argent de poche (``ALLOCATION_CASH``) n'est pas émis en V1 (10 §9).
        """
        demands = {d.demand_id: d for ds in self.demand_sets.values() for d in ds.demands}
        result = self.last_result
        if result is not None:
            self._pay_from_pot(step, demands, result)
            self._pay_complements(step, demands, result)
        self._pay_inkind(step)
        entries = self.ledger.entries(step, self.household_id)
        self.consumption_history.append(
            sum(
                (e.amount for e in entries if e.category is FlowCategory.PRIVATE_CONSUMPTION),
                Decimal(0),
            )
        )
        return self._update_needs(step, demands, result)

    def _pay_from_pot(
        self, step: Step, demands: Mapping[str, Demand], result: AllocationResult
    ) -> None:
        """Montants accordés (ordre ``demand_id``, épargne exclue : déjà déposée) puis
        logement effectivement payé, au bénéfice nominatif de chaque membre."""
        for allocation in result.allocations:
            demand = demands[allocation.demand_id]
            if demand.tier is Tier.SAVING or demand.need is None:
                continue
            actions.post_consumption(
                self.ledger,
                step,
                self.household_id,
                payer=None,
                beneficiary=demand.person_id,
                need=demand.need,
                amount=allocation.granted,
                ref=demand.demand_id,
            )
        for person_id, paid in result.housing_paid.items():
            actions.post_consumption(
                self.ledger,
                step,
                self.household_id,
                payer=None,
                beneficiary=person_id,
                need=NeedKind.HOUSING,
                amount=paid,
                ref=HOUSING_REF,
            )

    def _pay_complements(
        self, step: Step, demands: Mapping[str, Demand], result: AllocationResult
    ) -> None:
        """Demandes partielles ou refusées (hors épargne) complétées depuis le portefeuille
        de la personne, par priorité croissante (10 §9)."""
        unmet: list[tuple[Demand, NeedKind, Money]] = []
        for allocation in result.allocations:
            demand = demands[allocation.demand_id]
            if allocation.status is not DemandStatus.GRANTED and demand.need is not None:
                unmet.append((demand, demand.need, allocation.granted))
        unmet.sort(key=lambda item: (item[0].person_id, item[0].priority, item[0].demand_id))
        for demand, need, granted in unmet:
            wallet = AccountId(AccountKind.PERSON_WALLET, demand.person_id)
            amount = actions.personal_complement(
                requested=demand.amount_requested,
                granted=granted,
                divisible=demand.divisible,
                wallet=self.ledger.balance(wallet),
            )
            actions.post_consumption(
                self.ledger,
                step,
                self.household_id,
                payer=demand.person_id,
                beneficiary=demand.person_id,
                need=need,
                amount=amount,
                ref=demand.demand_id,
            )

    def _pay_inkind(self, step: Step) -> None:
        """Cg : éducation des inscrits, soins de routine de tous (``inkind_by_age × P_t``)."""
        p_t = self.price_index(step)
        for person in self.members:
            amounts = public.inkind_amounts(
                person.age_years,
                enrolled=person.school_status is SchoolStatus.ENROLLED,
                inkind=self.economic.public.inkind_by_age,
                price_index=p_t,
            )
            public.post_inkind(self.ledger, step, self.household_id, person.person_id, amounts)

    def _update_needs(
        self, step: Step, demands: Mapping[str, Demand], result: AllocationResult | None
    ) -> list[MemberEvent]:
        """Dépenses privées du pas par personne et par besoin (lues au Ledger), puis
        satisfactions et niveaux lissés (10 §4), soin d'épisode et frais de scolarité."""
        spent: dict[PersonId, dict[NeedKind, Money]] = {p.person_id: {} for p in self.members}
        episode: dict[PersonId, Money] = {}
        for entry in self.ledger.entries(step, self.household_id):
            if entry.category is not FlowCategory.PRIVATE_CONSUMPTION:
                continue
            if entry.beneficiary is None or entry.need is None:  # refusé par le Ledger
                raise LedgerError(f"consommation sans bénéficiaire ni besoin : {entry}")
            by_need = spent[entry.beneficiary]
            by_need[entry.need] = by_need.get(entry.need, Decimal(0)) + entry.amount
            demand = demands.get(entry.ref or "")
            if demand is not None and demand.action is ActionKind.SEEK_CARE:
                episode[entry.beneficiary] = (
                    episode.get(entry.beneficiary, Decimal(0)) + entry.amount
                )
        housing_due = self.housing_shares(step)
        security = actions.security_satisfaction(
            self.ledger.balance(self.account(AccountKind.HOUSEHOLD_SAVINGS)),
            self.spend_avg(),
            self.rules.savings.target_buffer_months,
        )
        events: list[MemberEvent] = []
        for person in self.members:
            pid = person.person_id
            person.econ.spent_by_need = spent[pid]
            paid_episode = episode.get(pid, Decimal(0))
            if person.phys.sick and paid_episode > 0 and paid_episode >= person.phys.care_need:
                person.phys.cared = True
            required = self._all_requirements(person, step)
            events.extend(self._school_fees(person, spent[pid], required))
            values = actions.satisfactions(
                spent=spent[pid],
                paid_episode=paid_episode,
                required=required,
                housing_due=housing_due[pid],
                school_status=person.school_status,
                sick=person.phys.sick,
                cared=person.phys.cared,
                labor_supply=person.econ.labor_supply,
                fatigue=person.phys.fatigue,
                security=security,
                needs=self.needs_config,
            )
            sat = {need: values[need] for need in person.needs.active}
            person.needs.satisfaction = sat
            for need, value in sat.items():
                rho = self.needs_config.spec(need).persistence
                person.needs.level[need] = actions.smooth_level(
                    person.needs.level[need], value, rho
                )
        return events

    def _school_fees(
        self,
        person: PersonAgent,
        spent: Mapping[NeedKind, Money],
        required: Mapping[NeedKind, Money],
    ) -> list[MemberEvent]:
        """Seuls les refus comptent (J21) : frais demandés et payés en entier (pot ou
        portefeuille) ⇒ compteur à 0 ; demandés et non payés ⇒ +1 ; non demandés ⇒
        inchangé. Abandon après ``drop_after_refused_months`` refus consécutifs (10 §6)."""
        if person.school_status is not SchoolStatus.ENROLLED:
            return []
        fee = required.get(NeedKind.EDUCATION, Decimal(0))
        demand_set = self.demand_sets.get(person.person_id)
        demanded = demand_set is not None and any(
            d.need is NeedKind.EDUCATION for d in demand_set.demands
        )
        paid = spent.get(NeedKind.EDUCATION, Decimal(0)) >= fee if demanded else None
        status, months = actions.school_status_after_fees(
            person.school_status,
            person.refused_edu_months,
            paid=paid,
            schooling=self.economic.schooling,
        )
        person.school_status, person.refused_edu_months = status, months
        if status is SchoolStatus.DROPPED_OUT:
            return [
                MemberEvent(person.person_id, "school_dropout", {"refused_months": str(months)})
            ]
        return []

    # --- caches du Ledger

    def _sync_caches(self, entry: LedgerEntry) -> None:
        if entry.household_id != self.household_id:
            return
        for account in (entry.src, entry.dst):
            balance = self.ledger.balance(account)
            if account.kind is AccountKind.PERSON_WALLET and account.owner is not None:
                self.member(account.owner).econ.wallet_cached = balance
            elif account.kind is AccountKind.HOUSEHOLD_POT:
                self.state.cached_pot = balance
            elif account.kind is AccountKind.HOUSEHOLD_SAVINGS:
                self.state.cached_savings = balance
            elif account.kind is AccountKind.HOUSEHOLD_LOAN:
                self.state.cached_loan = balance


def _employment_events(
    person_id: PersonId, before: EmploymentStatus, after: EmploymentStatus
) -> list[MemberEvent]:
    if before in labor.EMPLOYED and after is EmploymentStatus.UNEMPLOYED:
        return [MemberEvent(person_id, "job_loss", {"sector": before.value})]
    if before is EmploymentStatus.UNEMPLOYED and after in labor.EMPLOYED:
        return [MemberEvent(person_id, "job_found", {"sector": after.value})]
    return []


def _update_employment(econ: EconomicState, status: EmploymentStatus) -> None:
    spell = labor.update_spell(
        status,
        months_employed=econ.months_employed,
        months_unemployed=econ.months_unemployed,
        last_sector=econ.last_sector,
    )
    econ.employment = status
    econ.labor_supply = spell.labor_supply
    econ.months_employed = spell.months_employed
    econ.months_unemployed = spell.months_unemployed
    econ.last_sector = spell.last_sector
