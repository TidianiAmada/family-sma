"""Esprit témoin ``RuleMind`` (ODD v2 SM21, SM13 ; J70 ; T-113).

Le témoin reprend le satisficing de l'ODD v1.0 (SM6) et le choix du gabarit par le chef (SM10)
derrière l'interface ``Mind.deliberate()`` : il reçoit une situation et rend une action typée.
Sa fidélité au moteur d'avant T-113 est prouvée par l'empreinte figée du run de référence
(``tests/regression/test_reference_run.py``) ; ces tests fixent l'interface et l'état propre
au témoin. Le témoin ne tient pas de journal : il inscrit une trace par délibération dans le
collecteur injecté à sa construction (J72 (2), T-115).
"""

import asyncio
from dataclasses import fields, replace
from decimal import Decimal
from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR, REFERENCE_STRUCTURES, shown

from family_abm.baseline import domains
from family_abm.baseline.rule_mind import RuleMind, RuleMindSettings
from family_abm.baseline.satisficing import satisfice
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
SUB, NORM, ASP = DemandLevel
LEVELS_SHOWN = (NORM, ASP, SUB)  # liste présentée par défaut, statu quo « norm » en tête
MENU = level_menu(REQUIRED, WORLD.needs, LEVELS_SHOWN)
HORIZON = 12.0  # H d'un adulte, en mois
OPTIONS_SHOWN = ("G1/younger_first", "G3", "G5/eldest_first", "G6/proportional")
CONDITIONS = FinancialConditions.from_finance(WORLD.economic_params.finance)


@pytest.fixture(scope="module")
def mind_settings(baseline_config: SimulationConfig) -> RuleMindSettings:
    return RuleMindSettings.from_config(baseline_config)


def _mind(mind_settings: RuleMindSettings, traces: list[MindTrace] | None = None) -> RuleMind:
    """Un témoin dont les traces vont dans ``traces`` (perdues si None)."""
    sink: list[MindTrace] = [] if traces is None else traces
    return RuleMind(
        aspiration=ASPIRATION,
        settings=mind_settings,
        trace_sink=sink.append,
    )


def _evaluated(trace: MindTrace) -> list[tuple[str, tuple[float, ...], tuple[bool, ...]]]:
    """Candidats évalués d'une trace du témoin : étiquette, valeurs et critères passés."""
    return [(e["label"], e["values"], e["passed"]) for e in trace.detail["evaluated"]]


def _criteria(trace: MindTrace) -> list[str]:
    """Noms des critères d'une trace du témoin, dans l'ordre de priorité."""
    return [criterion["name"] for criterion in trace.detail["criteria"]]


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
    *,
    ratio: float = 1.0,
    step: int = 0,
    age: float = 48.0,
    levels: tuple[DemandLevel, ...] = LEVELS_SHOWN,
) -> DemandSituation:
    return DemandSituation(
        percept=_percept(age=age, ratio=ratio, step=step),
        horizon=HORIZON,
        presented=shown(*levels, status_quo=levels[:1]),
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
        members=(),
    )
    percept = _percept(step=step)
    settings = WORLD.household.allocation
    return AllocationSituation(
        percept=percept,
        horizon=HORIZON,
        presented=shown(*OPTIONS_SHOWN),
        free_structure=False,
        view=view,
        conditions=conditions,
        outlooks=projection.option_outlooks(
            [
                next(option for option in settings.reference_options if option.id == option_id)
                for option_id in OPTIONS_SHOWN
            ],
            percept,
            view,
            conditions,
            months=13,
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
    mind_settings: RuleMindSettings,
) -> None:
    """SM21, J71 : le témoin délibère quand le monde le lui demande, sans lire les déclencheurs
    ni le plan en vigueur : même décision, quels qu'ils soient."""
    situation = _demand(ratio=0.7)
    first = asyncio.run(_mind(mind_settings).deliberate(situation))
    other = replace(
        situation,
        triggers=(
            Trigger(kind=TriggerKind.EXPIRED),
            Trigger(kind=TriggerKind.HEALTH, member=HEAD),
        ),
        plan=Plan(action=DemandAction(kind="demand", food=DemandLevel.ASP, other=DemandLevel.SUB)),
    )
    assert asyncio.run(_mind(mind_settings).deliberate(other)) == first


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
    des critères du chef, tolérance de dette, seuil du coussin ; retenue θ_ret, J88)."""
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
    assert [f.name for f in fields(RuleMindSettings)] == ["allocation", "restraint"]


def test_the_restraint_follows_the_age_of_the_decider(mind_settings: RuleMindSettings) -> None:
    """θ_ret est une préférence du témoin, lue dans le calendrier à l'âge de la perception
    (J88) ; avant 12 ans, il n'est pas défini et C_retenue ne figure pas dans les critères
    (J53)."""
    assert [mind_settings.restraint_at(age) for age in (11.9, 12.0, 15.0, 18.0, 48.0)] == [
        None,
        1.2,
        pytest.approx(1.35),
        1.5,
        1.5,
    ]
    names = []
    for age in (8.0, 48.0):
        traces: list[MindTrace] = []
        asyncio.run(_mind(mind_settings, traces).deliberate(_demand(age=age)))
        names.append(_criteria(traces[0]))
    assert names == [["need_food", "need_other"], ["need_food", "need_other", "restraint"]]


def test_the_demand_reads_the_level_menu_of_its_situation(mind_settings: RuleMindSettings) -> None:
    """Le témoin évalue chaque niveau avec la part de l'exigence que lui donne le menu de sa
    situation : un autre menu donne d'autres valeurs de critères."""
    situation = _demand(ratio=0.7)
    # seule la part de l'exigence change : les montants, qui ne servent qu'à la retenue (inactive
    # sans signal de trésorerie pour un adulte au budget large), restent ceux du monde
    richer = replace(
        situation.menu,
        factors=MappingProxyType({**situation.menu.factors, DemandLevel.ASP: 1.5}),
    )
    seen = []
    for menu in (situation.menu, richer):
        traces: list[MindTrace] = []
        asyncio.run(_mind(mind_settings, traces=traces).deliberate(replace(situation, menu=menu)))
        values = {label: v[0] for label, v, _ in _evaluated(traces[-1])}
        seen.append(values.get(DemandLevel.ASP.value))
    assert seen[0] == pytest.approx(0.7 * situation.menu.factors[DemandLevel.ASP])
    assert seen[1] == pytest.approx(1.0)  # min(1, 0,7 × 1,5)


def test_the_allocation_reads_the_projections_of_its_situation(
    mind_settings: RuleMindSettings,
) -> None:
    """Le monde projette sous ses conditions financières : d'autres taux et un autre
    remboursement minimal donnent à la même première option examinée d'autres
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
    base = _allocation(records, finances=indebted)
    situations = (
        base,
        replace(base, conditions=harsher),
        _allocation(records, finances=indebted, conditions=harsher),
    )
    decided: list[MindTrace] = []
    for situation in situations:
        asyncio.run(_mind(mind_settings, traces=decided).deliberate(situation))
    reference, same_projections, projected = decided
    assert same_projections == reference
    (label, values, _), (other_label, other_values, _) = (
        _evaluated(trace)[0] for trace in (reference, projected)
    )
    assert label == other_label and values != other_values


# --- traces (J72 (2), T-115)


def test_each_deliberation_leaves_one_trace(mind_settings: RuleMindSettings) -> None:
    """La trace nomme le pas, la personne de la perception, le domaine, l'esprit, l'option
    retenue et sa raison ; son détail porte ce qui explique la décision (SM6 v1.0, 6.)."""
    traces: list[MindTrace] = []
    plan = asyncio.run(_mind(mind_settings, traces=traces).deliberate(_demand(ratio=0.7, step=4)))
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
    assert set(trace.detail) == {"presented", "status_quo", "horizon", "criteria", "evaluated"}


def test_the_witness_keeps_only_its_aspirations(mind_settings: RuleMindSettings) -> None:
    """J72 (2), J88 : ni journal, ni statu quo, ni générateur ; rien ne change en lui d'une
    délibération à l'autre, et ses aspirations restent A₀(âge initial) (J41)."""
    mind = _mind(mind_settings)
    before = dict(vars(mind))
    for step in range(5):
        asyncio.run(mind.deliberate(_demand(ratio=0.5 + 0.1 * step, step=step)))
    assert vars(mind) == before
    assert {name for name in before if not name.startswith("_")} == {"aspiration"}
    assert mind.aspiration == ASPIRATION


def test_the_witness_examines_the_presented_list_in_its_order(
    mind_settings: RuleMindSettings,
) -> None:
    """J88 : le témoin n'examine que la liste de sa situation, dans l'ordre reçu. Ici, seul
    « asp » satisfait (0,7 × 1,2 ≥ 0,8) : présenté, il arrête la recherche ; absent, il n'est pas
    choisi, et le repli garde le statu quo."""
    assert WORLD.needs.aspiration_margin == pytest.approx(0.2)
    seen = []
    for levels in ((NORM, ASP, SUB), (NORM, SUB, ASP), (NORM, SUB)):
        traces: list[MindTrace] = []
        asyncio.run(_mind(mind_settings, traces).deliberate(_demand(ratio=0.7, levels=levels)))
        (trace,) = traces
        assert trace.detail["presented"] == tuple(level.value for level in levels)
        assert trace.detail["status_quo"] == ("norm",)
        seen.append((trace.label, trace.reason, [label for label, _, _ in _evaluated(trace)]))
    assert seen == [
        ("asp", "threshold", ["norm", "asp"]),
        ("asp", "threshold", ["norm", "sub", "asp"]),
        ("norm", "fallback", ["norm", "sub"]),
    ]


# --- domaine « demande »


def test_demand_emits_the_chosen_level_for_food_and_other(mind_settings: RuleMindSettings) -> None:
    """J67 (2) : le témoin choisit un seul ℓ et l'émet pour ALIM et AUTRES."""
    plan = asyncio.run(_mind(mind_settings).deliberate(_demand(ratio=0.7)))
    assert plan.domain is DecisionDomain.DEMAND
    action = plan.action
    assert isinstance(action, DemandAction)
    assert action.food is action.other


def test_demand_is_the_satisficing_choice_of_odd_v1(mind_settings: RuleMindSettings) -> None:
    """Le témoin pose le problème de SM6 v1.0 sur la liste présentée et le résout par le
    satisficing : même choix que le moteur appelé directement."""
    situation = _demand(ratio=0.7)
    problem = domains.demand_problem(
        situation.percept,
        situation.presented.options,
        aspiration=ASPIRATION,
        restraint=1.5,
        n_members=situation.household_size,
        menu=situation.menu,
    )
    expected = satisfice(problem, HORIZON)
    traces: list[MindTrace] = []
    action = asyncio.run(_mind(mind_settings, traces=traces).deliberate(situation)).action
    assert isinstance(action, DemandAction)
    assert action.food.value == expected.label
    # la trace garde de quoi expliquer la décision (SM6 v1.0, 6. ; J72 (2))
    (trace,) = traces
    assert (trace.label, trace.reason) == (expected.label, expected.reason)
    assert _evaluated(trace) == [(e.label, e.values, e.passed) for e in expected.evaluated]
    assert trace.detail["criteria"] == tuple(
        {"name": c.name, "threshold": c.threshold, "at_most": c.at_most} for c in problem.criteria
    )
    assert trace.detail["horizon"] == HORIZON


@given(
    ratios=st.lists(st.floats(0.0, 1.0), min_size=1, max_size=8),
    levels=st.lists(st.sampled_from(list(DemandLevel)), min_size=1, max_size=3, unique=True),
)
@settings(max_examples=40, deadline=None)
def test_one_trace_follows_every_decision(
    mind_settings: RuleMindSettings, ratios: list[float], levels: list[DemandLevel]
) -> None:
    """Une trace par décision ; le choix est toujours dans la liste présentée, dont un début est
    évalué dans l'ordre ; même situation, même décision : le témoin ne tire rien (J88)."""
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, traces=traces)
    situations = [
        _demand(ratio=ratio, step=step, levels=tuple(levels)) for step, ratio in enumerate(ratios)
    ]
    plans = [asyncio.run(mind.deliberate(situation)) for situation in situations]
    assert [t.step for t in traces] == list(range(len(ratios)))
    labels = [level.value for level in levels]
    for trace in traces:
        examined = [label for label, _, _ in _evaluated(trace)]
        assert examined == labels[: len(examined)]
        assert trace.label in examined
    assert [asyncio.run(mind.deliberate(situation)) for situation in reversed(situations)] == plans[
        ::-1
    ]


def test_the_baby_keeps_its_status_quo(mind_settings: RuleMindSettings) -> None:
    """SM6 v1.0 : à K = 1, le bébé n'examine que son statu quo (« norm »)."""
    plan = asyncio.run(_mind(mind_settings).deliberate(_demand(ratio=0.5, age=1.0, levels=(NORM,))))
    assert plan == Plan(action=DemandAction(kind="demand", food=NORM, other=NORM))


# --- domaine « allocation »


def test_allocation_grants_each_member_the_level_it_demanded(
    mind_settings: RuleMindSettings,
) -> None:
    """SM21, J67 : le gabarit retenu est compilé dans l'action, avec pour chaque membre, dans
    l'ordre du foyer, le niveau qu'il a demandé."""
    records = _records({HEAD: (SUB, SUB), MOTHER: (NORM, NORM), CHILD: (ASP, ASP)})
    traces: list[MindTrace] = []
    mind = _mind(mind_settings, traces=traces)
    plan = asyncio.run(mind.deliberate(_allocation(records)))
    assert plan.domain is DecisionDomain.ALLOCATION
    action = plan.action
    assert isinstance(action, AllocationAction)
    assert [(g.member, g.food, g.other) for g in action.granted] == [
        (HEAD, SUB, SUB),
        (MOTHER, NORM, NORM),
        (CHILD, ASP, ASP),
    ]
    decision = traces[-1]
    assert decision.domain is DecisionDomain.ALLOCATION
    assert action.structure == REFERENCE_STRUCTURES[decision.label]
    assert decision.detail["presented"] == OPTIONS_SHOWN and decision.label in OPTIONS_SHOWN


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
    situation = _allocation(records, finances=finances)
    action = asyncio.run(_mind(mind_settings).deliberate(situation)).action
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
