"""Esprit témoin ``RuleMind`` (ODD v2 SM21, SM13 ; J70 ; T-113).

Le témoin reprend le satisficing de l'ODD v1.0 (SM6) et le choix du gabarit par le chef (SM10)
derrière l'interface ``Mind.deliberate()`` : il reçoit une situation et rend une action typée.
Sa fidélité au moteur d'avant T-113 est prouvée par l'empreinte figée du run de référence
(``tests/regression/test_reference_run.py``) ; ces tests fixent l'interface et l'état propre
au témoin. Le témoin ne tient pas de journal : il inscrit une trace par délibération dans le
collecteur injecté à sa construction (J72 (2), T-115).
"""

from dataclasses import fields, replace
from decimal import Decimal
from types import MappingProxyType

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR, REFERENCE_STRUCTURES

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.baseline.satisficing import EffectiveCognitiveProfile, satisfice
from family_abm.cognition.maturation import ProfileSchedule
from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, MindKind, NeedKind, Sector, Status, q
from family_abm.minds.mind import AllocationSituation, DemandSituation, Mind
from family_abm.minds.traces import MindTrace
from family_abm.protocol.actions import AllocationAction, DemandAction, DemandLevel
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world import executor, projection
from family_abm.world.allocation import (
    DemandBasis,
    DemandRecord,
    FinancialConditions,
    HouseholdFinances,
)
from family_abm.world.ledger import Ledger
from family_abm.world.needs import level_menu
from family_abm.world.perception import AllocationView, Percept, RequestView

F, OTHER, HEALTH, EDUC = NeedKind.FOOD, NeedKind.OTHER, NeedKind.HEALTH, NeedKind.EDUCATION
REQUIRED = {F: q(30000), OTHER: q(10000), HEALTH: q(1000), EDUC: q(0)}
H, HEAD, MOTHER, CHILD = "h0000", "h0000-p0", "h0000-p1", "h0000-p4"
MEMBERS = (HEAD, MOTHER, CHILD)
ASPIRATION = dict.fromkeys(NeedKind, 0.8)
FIRST = (Trigger(kind=TriggerKind.NO_PLAN),)  # déclencheurs de la première délibération
# faits du monde remis dans les situations de test (J72 (4)), calculés comme par le monde
WORLD = load_config(CONFIG_DIR)
MENU = level_menu(REQUIRED, WORLD.needs)
CONDITIONS = FinancialConditions.from_finance(WORLD.economic_params.finance)


@pytest.fixture(scope="module")
def mind_settings(baseline_config: SimulationConfig) -> RuleMindSettings:
    return RuleMindSettings.from_config(baseline_config)


@pytest.fixture(scope="module")
def schedule(baseline_config: SimulationConfig) -> ProfileSchedule:
    return ProfileSchedule(baseline_config.profile_schedule, baseline_config.model.version)


def _mind(
    mind_settings: RuleMindSettings, seed: int = 0, traces: list[MindTrace] | None = None
) -> RuleMind:
    """Un témoin dont les traces vont dans ``traces`` (perdues si None)."""
    sink: list[MindTrace] = [] if traces is None else traces
    return RuleMind(
        rng=np.random.default_rng(seed),
        aspiration=ASPIRATION,
        settings=mind_settings,
        trace_sink=sink.append,
    )


def _evaluated(trace: MindTrace) -> list[tuple[str, tuple[float, ...], tuple[bool, ...]]]:
    """Candidats évalués d'une trace du témoin : étiquette, valeurs et critères passés."""
    return [(e["label"], e["values"], e["passed"]) for e in trace.detail["evaluated"]]


def _percept(
    person_id: str = HEAD, *, age: float = 48.0, ratio: float = 1.0, step: int = 0
) -> Percept:
    return Percept(
        step=step,
        person_id=person_id,
        age_years=age,
        is_head=person_id == HEAD,
        status=Status.EMPLOYED,
        sector=Sector.INFORMAL,
        educ_years=6.0,
        enrolled=False,
        health=1.0,
        sick=False,
        severity=0.0,
        work_capacity=1.0,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=ratio,
        requirements=REQUIRED,
        price_index=1.0,
        budget=q(200000),
        budget_tight=None,
        household_debt=q(0),
    )


def _demand(
    schedule: ProfileSchedule, *, ratio: float = 1.0, step: int = 0, age: float = 48.0
) -> DemandSituation:
    return DemandSituation(
        percept=_percept(age=age, ratio=ratio, step=step),
        scaffold=schedule.at(age),
        household_size=6,
        menu=MENU,
        triggers=FIRST,
        plan=None,
    )


def _records(levels: dict[str, tuple[DemandLevel, DemandLevel]]) -> tuple[DemandRecord, ...]:
    ages = {HEAD: 48.0, MOTHER: 42.0, CHILD: 8.0}
    return tuple(
        executor.execute_demand(
            DemandAction(kind="demand", food=food, other=other),
            DemandBasis(pid, ages[pid], REQUIRED, False, 1.0),
            WORLD.needs,
        )
        for pid, (food, other) in levels.items()
    )


CASH = q(60000)  # trésorerie du foyer dans la situation d'allocation par défaut
HOUSING = q(20000)


def _finances(cash: Decimal = CASH) -> HouseholdFinances:
    return HouseholdFinances(
        cash=cash, assets=q(0), debt=q(0), arrears=q(0), interest_due=q(0), credit_limit=q(100000)
    )


def _allocation(
    schedule: ProfileSchedule,
    records: tuple[DemandRecord, ...],
    *,
    finances: HouseholdFinances | None = None,
    conditions: FinancialConditions = CONDITIONS,
    step: int = 0,
) -> AllocationSituation:
    view = AllocationView(
        finances=_finances() if finances is None else finances,
        income=q(80000),
        housing=HOUSING,
        reference_spending=q(70000),
        requests=tuple(RequestView.of(record) for record in records),
    )
    percept, scaffold = _percept(step=step), schedule.at(48.0)
    settings = WORLD.household.allocation
    return AllocationSituation(
        percept=percept,
        scaffold=scaffold,
        view=view,
        conditions=conditions,
        outlooks=projection.option_outlooks(
            settings.reference_options,
            percept,
            view,
            conditions,
            months=scaffold.projected_months,
            debt_income_months=settings.debt_income_months,
        ),
        triggers=FIRST,
        plan=None,
    )


# --- l'interface


def test_rule_mind_implements_the_single_polymorphic_point(
    mind_settings: RuleMindSettings,
) -> None:
    assert isinstance(_mind(mind_settings), Mind)


def test_situations_name_their_decision_domain() -> None:
    assert DemandSituation.domain is DecisionDomain.DEMAND
    assert AllocationSituation.domain is DecisionDomain.ALLOCATION


def test_the_witness_reads_neither_triggers_nor_the_plan_in_force(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM21, J71 : le témoin délibère quand le monde le lui demande, sans lire les déclencheurs
    ni le plan en vigueur ; même graine, même décision, quels qu'ils soient."""
    situation = _demand(schedule, ratio=0.7)
    first = _mind(mind_settings, seed=5).deliberate(situation)
    other = replace(
        situation,
        triggers=(
            Trigger(kind=TriggerKind.EXPIRED),
            Trigger(kind=TriggerKind.HEALTH, member=HEAD),
        ),
        plan=Plan(action=DemandAction(kind="demand", food=DemandLevel.ASP, other=DemandLevel.SUB)),
    )
    assert _mind(mind_settings, seed=5).deliberate(other) == first


# --- faits du monde et préférences (J72 (4))


@pytest.mark.parametrize(
    "arm", [{"household.allocation.choice_set": "reference"}, {"situation.outlooks": False}]
)
def test_the_witness_settings_hold_only_its_preferences(
    baseline_config: SimulationConfig, arm: dict[str, object]
) -> None:
    """Les faits du monde (φ_sub, α_asp, taux, m, ρ_x, s_res, coussin, options de référence et
    dénominateur de C3) et les bras de M2 ne sont pas lus à la construction du témoin : changés
    dans la configuration, ils laissent ses réglages identiques. Restent ses préférences (ordre
    des critères du chef, tolérance de dette, seuil du coussin).
    La liste des champs changera si J74 (3) classe θ_ret, β, δ ou ς parmi les préférences."""
    world_changed = load_config(
        CONFIG_DIR,
        {
            "needs.subsistence_share": 0.5,
            "needs.aspiration_margin": 0.4,
            "economic_params.finance.debt_rate": 0.05,
            "economic_params.finance.asset_rate": 0.01,
            "economic_params.finance.min_repayment": 0.2,
            "economic_params.finance.cash_buffer_months": 2.0,
            "economic_params.finance.extra_repayment_share": 0.3,
            "economic_params.finance.savings_reserve_share": 0.3,
            "household.allocation.reference_options": [
                {"id": "prorata", "structure": {"tiering": "prorata"}}
            ],
            "household.allocation.debt_income_months": 6,
        }
        | arm,
    )
    assert RuleMindSettings.from_config(world_changed) == RuleMindSettings.from_config(
        baseline_config
    )
    assert [f.name for f in fields(RuleMindSettings)] == ["allocation"]


def test_the_demand_reads_the_level_menu_of_its_situation(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le témoin évalue chaque niveau avec la part de l'exigence que lui donne le menu de sa
    situation : un autre menu, à graine égale, donne d'autres valeurs de critères."""
    situation = _demand(schedule, ratio=0.7)
    # seule la part de l'exigence change : les montants, qui ne servent qu'à la retenue (inactive
    # sans signal de trésorerie pour un adulte au budget large), restent ceux du monde
    richer = replace(
        situation.menu,
        factors=MappingProxyType({**situation.menu.factors, DemandLevel.ASP: 1.5}),
    )
    seen = []
    for menu in (situation.menu, richer):
        traces: list[MindTrace] = []
        _mind(mind_settings, seed=3, traces=traces).deliberate(replace(situation, menu=menu))
        values = {label: v[0] for label, v, _ in _evaluated(traces[-1])}
        seen.append(values.get(DemandLevel.ASP.value))
    assert seen[0] == pytest.approx(0.7 * situation.menu.factors[DemandLevel.ASP])
    assert seen[1] == pytest.approx(1.0)  # min(1, 0,7 × 1,5)


def test_the_allocation_reads_the_projections_of_its_situation(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le monde projette sous ses conditions financières : d'autres taux et un autre
    remboursement minimal, à graine égale, donnent à la même première option examinée d'autres
    valeurs de critères. Le témoin ne rejoue rien : les conditions seules, sans nouvelles
    projections, ne changent pas sa décision (J85)."""
    records = _records({pid: (DemandLevel.NORM, DemandLevel.NORM) for pid in MEMBERS})
    indebted = HouseholdFinances(
        cash=CASH,
        assets=q(0),
        debt=q(90000),
        arrears=q(0),
        interest_due=q(0),
        credit_limit=q(100000),
    )
    harsher = replace(
        CONDITIONS,
        debt_rate=0.2,
        params=replace(CONDITIONS.params, min_repayment=0.5),
    )
    base = _allocation(schedule, records, finances=indebted)
    situations = (
        base,
        replace(base, conditions=harsher),
        _allocation(schedule, records, finances=indebted, conditions=harsher),
    )
    decided: list[MindTrace] = []
    for situation in situations:
        _mind(mind_settings, seed=4, traces=decided).deliberate(situation)
    reference, same_projections, projected = decided
    assert same_projections == reference
    (label, values, _), (other_label, other_values, _) = (
        _evaluated(trace)[0] for trace in (reference, projected)
    )
    assert label == other_label and values != other_values


# --- traces (J72 (2), T-115)


def test_each_deliberation_leaves_one_trace(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """La trace nomme le pas, la personne de la perception, le domaine, l'esprit, l'option
    retenue et sa raison ; son détail porte ce qui explique la décision (SM6 v1.0, 6.)."""
    traces: list[MindTrace] = []
    plan = _mind(mind_settings, traces=traces).deliberate(_demand(schedule, ratio=0.7, step=4))
    (trace,) = traces
    assert isinstance(plan.action, DemandAction)
    assert (trace.step, trace.person_id, trace.domain, trace.mind_kind) == (
        4,
        HEAD,
        DecisionDomain.DEMAND,
        MindKind.RULE,
    )
    assert trace.label == plan.action.food.value
    assert trace.reason in {"threshold", "fallback"}
    assert set(trace.detail) == {"status_quo", "k", "profile", "criteria", "evaluated"}


def test_the_witness_keeps_only_what_serves_to_decide(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """J72 (2) : plus de journal ; le témoin garde ses aspirations et ses statu quo (par domaine,
    et par malade pour les soins, J80), et rien ne s'accumule en lui d'une délibération à
    l'autre."""
    mind = _mind(mind_settings)
    before = set(vars(mind))
    for step in range(3):
        mind.deliberate(_demand(schedule, ratio=0.6, step=step))
    assert set(vars(mind)) == before
    public = {name for name in before if not name.startswith("_")}
    assert public == {"aspiration", "status_quo", "care_status_quo"}


# --- domaine « demande »


def test_demand_emits_the_chosen_level_for_food_and_other(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """J67 (2) : le témoin choisit un seul ℓ et l'émet pour ALIM et AUTRES."""
    plan = _mind(mind_settings).deliberate(_demand(schedule, ratio=0.7))
    assert plan.domain is DecisionDomain.DEMAND
    action = plan.action
    assert isinstance(action, DemandAction)
    assert action.food is action.other


def test_demand_is_the_satisficing_choice_of_odd_v1(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le témoin pose le problème de SM6 v1.0 et le résout par le satisficing, avec ses propres
    tirages : même graine, même choix que le moteur appelé directement."""
    situation = _demand(schedule, ratio=0.7)
    problem = domains.demand_problem(
        situation.percept,
        aspiration=ASPIRATION,
        restraint=situation.scaffold["restraint"],
        n_members=situation.household_size,
        menu=situation.menu,
        status_quo="norm",
    )
    expected = satisfice(
        problem,
        EffectiveCognitiveProfile.from_profile(situation.scaffold),
        np.random.default_rng(3),
    )
    traces: list[MindTrace] = []
    action = _mind(mind_settings, seed=3, traces=traces).deliberate(situation).action
    assert isinstance(action, DemandAction)
    assert action.food.value == expected.label
    # la trace garde de quoi expliquer la décision (SM6 v1.0, 6. ; J72 (2))
    (trace,) = traces
    assert (trace.label, trace.reason, trace.detail["k"]) == (
        expected.label,
        expected.reason,
        expected.k,
    )
    assert _evaluated(trace) == [(e.label, e.values, e.passed) for e in expected.evaluated]
    assert trace.detail["criteria"] == tuple(
        {"name": c.name, "threshold": c.threshold, "at_most": c.at_most} for c in problem.criteria
    )
    assert trace.detail["status_quo"] == "norm"
    profile = EffectiveCognitiveProfile.from_profile(situation.scaffold)
    assert trace.detail["profile"] == {
        "max_alternatives": profile.max_alternatives,
        "planning_horizon": profile.planning_horizon,
        "impulsivity": profile.impulsivity,
        "present_bias": profile.present_bias,
        "discount_factor": profile.discount_factor,
    }


def test_the_last_choice_is_the_next_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM6 v1.0, 1. : le statu quo, évalué en premier, est l'option retenue au pas précédent."""
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, traces=traces)
    assert mind.status_quo[DecisionDomain.DEMAND] == "norm"
    first = mind.deliberate(_demand(schedule, ratio=0.7, step=0)).action
    assert isinstance(first, DemandAction)
    assert mind.status_quo[DecisionDomain.DEMAND] == first.food.value
    mind.deliberate(_demand(schedule, ratio=1.0, step=1))
    second = traces[-1]
    assert second.step == 1 and second.domain is DecisionDomain.DEMAND
    assert second.detail["status_quo"] == _evaluated(second)[0][0] == first.food.value


@given(ratios=st.lists(st.floats(0.0, 1.0), min_size=1, max_size=12), seed=st.integers(0, 2**16))
@settings(max_examples=40, deadline=None)
def test_one_trace_follows_every_decision(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule, ratios: list[float], seed: int
) -> None:
    """Une trace par décision ; le statu quo de chaque décision est le choix précédent, évalué
    en premier ; le statu quo final est le dernier choix."""
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, seed=seed, traces=traces)
    for step, ratio in enumerate(ratios):
        mind.deliberate(_demand(schedule, ratio=ratio, step=step))
    assert [t.step for t in traces] == list(range(len(ratios)))
    previous = ["norm", *(t.label for t in traces[:-1])]
    assert [t.detail["status_quo"] for t in traces] == previous
    assert [_evaluated(t)[0][0] for t in traces] == previous
    assert mind.status_quo[DecisionDomain.DEMAND] == traces[-1].label


def test_the_aspiration_stays_fixed(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """J41 : en V1, les aspirations du témoin restent A₀(âge initial)."""
    mind = _mind(mind_settings)
    for step in range(5):
        mind.deliberate(_demand(schedule, ratio=0.5 + 0.1 * step, step=step))
    assert mind.aspiration == ASPIRATION


def test_same_seed_same_decisions(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Règle dure 8 : les tirages du témoin ne viennent que de son générateur."""
    situations = [_demand(schedule, ratio=r, step=s) for s, r in enumerate((0.6, 0.9, 0.7, 1.0))]
    first, second = _mind(mind_settings, seed=11), _mind(mind_settings, seed=11)
    assert [first.deliberate(s) for s in situations] == [second.deliberate(s) for s in situations]


def test_the_baby_keeps_its_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM6 v1.0 : à K = 1, le bébé n'examine que son statu quo (« norm »)."""
    plan = _mind(mind_settings).deliberate(_demand(schedule, ratio=0.5, age=1.0))
    norm = DemandLevel.NORM
    assert plan == Plan(action=DemandAction(kind="demand", food=norm, other=norm))


# --- domaine « allocation »


def test_allocation_grants_each_member_the_level_it_demanded(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """SM21, J67 : le gabarit retenu est compilé dans l'action, avec pour chaque membre, dans
    l'ordre du foyer, le niveau qu'il a demandé."""
    sub, norm, asp = DemandLevel
    records = _records({HEAD: (sub, sub), MOTHER: (norm, norm), CHILD: (asp, asp)})
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, traces=traces)
    plan = mind.deliberate(_allocation(schedule, records))
    assert plan.domain is DecisionDomain.ALLOCATION
    action = plan.action
    assert isinstance(action, AllocationAction)
    assert [(g.member, g.food, g.other) for g in action.granted] == [
        (HEAD, sub, sub),
        (MOTHER, norm, norm),
        (CHILD, asp, asp),
    ]
    decision = traces[-1]
    assert decision.domain is DecisionDomain.ALLOCATION
    assert action.structure == REFERENCE_STRUCTURES[decision.label]
    assert mind.status_quo[DecisionDomain.ALLOCATION] == decision.label


def test_the_chosen_template_is_the_next_allocation_status_quo(
    mind_settings: RuleMindSettings, schedule: ProfileSchedule
) -> None:
    """Le chef part sans statu quo ; ensuite, le gabarit retenu est évalué en premier."""
    norm = DemandLevel.NORM
    records = _records(dict.fromkeys(MEMBERS, (norm, norm)))
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, traces=traces)
    assert mind.status_quo[DecisionDomain.ALLOCATION] is None
    for step in range(2):
        mind.deliberate(_allocation(schedule, records, step=step))
    first, second = traces
    assert first.detail["status_quo"] is None
    assert second.detail["status_quo"] == _evaluated(second)[0][0] == first.label


def test_the_head_sees_demands_without_their_basis(mind_settings: RuleMindSettings) -> None:
    """J70 : le chef voit les niveaux et les montants demandés, figés, pas la base (exigences,
    maladie) qui les a traduits."""
    norm = DemandLevel.NORM
    (record,) = _records({MOTHER: (norm, norm)})
    seen = RequestView.of(record)
    assert (seen.person_id, seen.action, seen.demand) == (MOTHER, record.action, record.demand)
    assert not hasattr(seen, "basis")
    with pytest.raises(TypeError):
        seen.demand.amounts[F] = q(1)  # type: ignore[index]


LEVELS = st.sampled_from(list(DemandLevel))


@given(
    levels=st.lists(st.tuples(LEVELS, LEVELS), min_size=3, max_size=3), cash=st.integers(0, 10**6)
)
@settings(max_examples=40, deadline=None)
def test_the_witness_action_is_always_executed(
    mind_settings: RuleMindSettings,
    schedule: ProfileSchedule,
    levels: list[tuple[DemandLevel, DemandLevel]],
    cash: int,
) -> None:
    """J69 (3) : le témoin émet toujours une action recevable ; l'exécuteur l'exécute et écrit
    le mois, sans refus."""
    records = _records(dict(zip(MEMBERS, levels, strict=True)))
    ledger = Ledger()
    ledger.register_members(H, list(MEMBERS))
    executor.post_opening_household(ledger, H, cash=q(cash), assets=q(0), debt=q(0))
    finances = executor.household_finances(ledger, 0, H, arrears=q(0), credit_limit=q(100000))
    situation = _allocation(schedule, records, finances=finances)
    action = _mind(mind_settings).deliberate(situation).action
    assert isinstance(action, AllocationAction)
    outcome = executor.execute_allocate(
        ledger,
        0,
        H,
        action,
        emitter=HEAD,
        head_id=HEAD,
        members=MEMBERS,
        requests=records,
        finances=finances,
        housing=HOUSING,
        needs=WORLD.needs,
        params=CONDITIONS.params,
    )
    assert outcome.refusals == () and outcome.month is not None
