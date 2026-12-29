"""Lot L4a dans le modèle : demandes, décision du chef, consommation, finance (SM6, SM10–SM12)."""

from collections.abc import Sequence
from dataclasses import fields
from decimal import Decimal
from typing import Any

import pytest
from tests.conftest import (
    CONFIG_DIR,
    observed_model,
    traces_of,
)

from family_abm.agents import budget
from family_abm.config.loader import load_config
from family_abm.config.schemas import DeliberationSettings, SimulationConfig
from family_abm.core.types import DecisionDomain, DeliberationRegime, NeedKind, Status, q
from family_abm.minds.mind import AllocationSituation
from family_abm.minds.traces import MindTrace
from family_abm.model.deliberation import DeliberationRequest, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.model.scheduler import Phase
from family_abm.protocol.actions import AllocationAction
from family_abm.protocol.plans import Plan
from family_abm.world import executor, finance, projection
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.executor import accrue_labor_income
from family_abm.world.perception import MemberView, OptionOutlook

LEVELS = {"sub", "norm", "asp"}


@pytest.fixture(scope="module")
def observed(baseline_config: SimulationConfig) -> tuple[FamilyModel, list[MindTrace]]:
    model, traces = observed_model(baseline_config.model_copy(update={"horizon_months": 36}))
    model.run()
    return model, traces


@pytest.fixture(scope="module")
def run(observed: tuple[FamilyModel, list[MindTrace]]) -> FamilyModel:
    return observed[0]


@pytest.fixture(scope="module")
def traces(observed: tuple[FamilyModel, list[MindTrace]]) -> list[MindTrace]:
    return observed[1]


def test_one_head_decision_per_step(run: FamilyModel, traces: list[MindTrace]) -> None:
    decisions = traces_of(traces, run.households[0].state.head_id, DecisionDomain.ALLOCATION)
    assert [d.step for d in decisions] == list(range(36))
    assert {d.reason for d in decisions} <= {"threshold", "fallback"}


def test_every_member_chose_a_demand_level(run: FamilyModel, traces: list[MindTrace]) -> None:
    for person in run.households[0].members:
        demands = traces_of(traces, person.person_id, DecisionDomain.DEMAND)
        assert [d.step for d in demands] == list(range(36))
        assert {d.label for d in demands} <= LEVELS
        assert 0.0 <= person.needs.ration_ratio <= 1.0


def test_allocation_is_spent_by_its_beneficiary(run: FamilyModel) -> None:
    """Le compte de passage est vidé à chaque pas ; chaque consommation a un besoin et un
    bénéficiaire titulaire du compte débité (SM11)."""
    household = run.households[0]
    for person in household.members:
        assert run.ledger.balance(AccountId(AccountKind.MEMBER, person.person_id)) == 0
    for entry in run.ledger.all_entries():
        if entry.category is FlowCategory.PRIVATE_CONSUMPTION:
            assert entry.need is not None and entry.beneficiary == entry.src.owner


def test_realized_consumption_and_satisfaction(run: FamilyModel) -> None:
    last = run.step_index - 1
    household = run.households[0]
    for person in household.members:
        consumed: dict[NeedKind, Decimal] = {}
        for e in run.ledger.entries(last, household.household_id):
            if e.category is FlowCategory.PRIVATE_CONSUMPTION and e.beneficiary == person.person_id:
                assert e.need is not None
                consumed[e.need] = consumed.get(e.need, q(0)) + e.amount
        assert person.needs.consumption == consumed
        assert person.percept is not None
        for need, required in person.percept.requirements.items():
            expected = (
                1.0 if required <= 0 else min(1.0, float(consumed.get(need, q(0)) / required))
            )
            assert person.needs.satisfaction[need] == expected


def test_opening_receivables_are_encashed_at_step_zero(baseline_config: SimulationConfig) -> None:
    """J53 : le revenu du mois −1 est encaissé au pas 0 ; il forme le premier Ȳ."""
    model = FamilyModel(baseline_config)
    household = model.households[0]
    expected = sum(
        (
            executor.pooled_share(p.econ.last_wage, household.state.pooling[p.person_id])
            for p in household.members
        ),
        q(0),
    )
    model.step()
    pooled = budget.pooled_income(household, 0)
    assert pooled >= expected > 0  # plus transferts éventuels
    fin = baseline_config.economic_params.finance
    assert household.state.credit_limit == finance.credit_limit(
        [pooled], fin.credit_multiple, fin.income_window
    )


def test_interest_due_and_cash_buffer_at_close(baseline_config: SimulationConfig) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    fin = baseline_config.economic_params.finance
    for _ in range(12):
        model.step()
        state = household.state
        buffer = q(model.reference_spending(household) * Decimal(repr(fin.cash_buffer_months)))
        assert state.cash_cached <= buffer
        interest = [
            e.amount
            for e in model.ledger.entries(model.step_index - 1, household.household_id)
            if e.category is FlowCategory.INTEREST_ACCRUED and e.src.kind is AccountKind.DEBT
        ]
        finances = executor.household_finances(
            model.ledger,
            model.step_index,
            household.household_id,
            arrears=state.arrears,
            credit_limit=state.credit_limit,
        )
        assert finances.interest_due == sum(interest, q(0))
        assert (finances.cash, finances.debt) == (state.cash_cached, state.debt_cached)
        assert 0 <= state.arrears <= state.debt_cached


def test_same_seed_same_decisions(baseline_config: SimulationConfig) -> None:
    config = baseline_config.model_copy(update={"horizon_months": 24})
    logs = []
    for _ in range(2):
        model, traces = observed_model(config)
        model.run()
        logs.append(traces)
    assert logs[0] and logs[0] == logs[1]


def test_cash_after_execution_is_the_planned_remainder(baseline_config: SimulationConfig) -> None:
    """Le plan exécuté est le mois 0 de la projection : la trésorerie après le TEMPS 2 vaut le
    reste prévu par le plan (J53 (e))."""
    holder: list[FamilyModel] = []
    seen: list[tuple[Decimal, Decimal]] = []

    def on_phase(step: int, phase: Phase, _h: str | None) -> None:
        household = holder[0].households[0]
        if phase is Phase.TIME3 and household.allocation is not None:
            seen.append((household.state.cash_cached, household.allocation.cash_left))

    model = FamilyModel(baseline_config, on_phase=on_phase)
    holder.append(model)
    for _ in range(12):
        model.step()
    assert len(seen) == 12 and all(cash == left for cash, left in seen)


def test_purse_tops_up_other_and_repays_study_debt(baseline_config: SimulationConfig) -> None:
    """J53 (11) : la bourse complète les AUTRES jusqu'à la demande, puis rembourse m_s."""
    holder: list[FamilyModel] = []

    def fund_purse(step: int, phase: Phase, _h: str | None) -> None:
        if step == 2 and phase is Phase.TIME2:  # un revenu encaissé à la bourse de l'aîné
            model = holder[0]
            eldest = model.households[0].members[2]
            accrue_labor_income(model.ledger, 2, "h0000", eldest.person_id, q(500000))
            model.ledger.post(
                2,
                "h0000",
                AccountId(AccountKind.RECEIVABLE, eldest.person_id),
                AccountId(AccountKind.PURSE, eldest.person_id),
                q(500000),
                FlowCategory.ENCASHMENT,
            )

    model = FamilyModel(baseline_config, on_phase=fund_purse)
    holder.append(model)
    household = model.households[0]
    eldest = household.members[2]
    model.step()
    model.step()
    debt_before = eldest.econ.personal_debt_cached
    model.step()  # pas 2 : foyer rationné
    entries = model.ledger.entries(2, household.household_id)
    purse = AccountId(AccountKind.PURSE, eldest.person_id)
    from_purse = [
        e for e in entries if e.src == purse and e.category is FlowCategory.PRIVATE_CONSUMPTION
    ]
    demand = next(d for d in household.demands if d.person_id == eldest.person_id)
    assert household.allocation is not None
    granted = household.allocation.grants.get(eldest.person_id, {})
    gap = demand.amounts[NeedKind.OTHER] - granted.get(NeedKind.OTHER, q(0))
    assert gap > 0  # foyer rationné : le complément est exercé
    assert sum((e.amount for e in from_purse), q(0)) == gap
    rate = Decimal(repr(baseline_config.economic_params.finance.student_min_repayment))
    study_debt = AccountId(AccountKind.PERSONAL_DEBT, eldest.person_id)
    repaid = [
        e.amount
        for e in entries
        if e.dst == study_debt and e.category is FlowCategory.DEBT_REPAYMENT
    ]
    assert repaid == [q(debt_before * rate)]


# --- projections des options de référence (T-125, J85)


def test_the_projection_of_the_chosen_option_is_what_the_month_executes(
    baseline_config: SimulationConfig,
) -> None:
    """Le mois 0 projeté de l'option retenue donne la part servie au chef et la dette de fin de
    mois que l'exécution du pas produit."""
    decided: list[tuple[AllocationSituation, Plan]] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        plans = await resolve_together(requests)
        for request, plan in zip(requests, plans, strict=True):
            if isinstance(request.situation, AllocationSituation):
                decided.append((request.situation, plan))
        return plans

    model = FamilyModel(baseline_config, resolver=resolver)
    household = model.households[0]
    options = {o.id for o in baseline_config.household.allocation.reference_options}
    indebted = 0
    for _ in range(36):
        model.step()
        situation, plan = decided.pop()
        presented = tuple(o.option_id for o in situation.outlooks)
        assert presented == situation.presented.options and set(presented) <= options
        assert isinstance(plan.action, AllocationAction) and household.allocation is not None
        chosen = next(o for o in situation.outlooks if o.structure == plan.action.structure)
        assert len(chosen.months) == household.head.profile.projected_months
        head, view = situation.percept, situation.view
        granted = household.allocation.grants.get(head.person_id, {})
        assert dict(chosen.months[0].head_needs) == {
            need: min(1.0, float(granted.get(need, q(0)) / required))
            for need, required in head.requirements.items()
            if required > 0
        }
        if view.income > 0:
            debt = household.state.debt_cached
            assert chosen.months[0].debt_to_income == float(debt / (12 * view.income))
            indebted += debt > 0
    assert indebted  # le cas d'une dette s'est présenté


def test_the_head_sees_housing_and_income_at_the_prices_of_the_step() -> None:
    """La vue du chef, dont partent les projections, porte le logement aux prix du pas, celui que
    l'exécuteur facture, et le revenu mis en commun relu dans le Ledger."""
    index = 1.5
    config = load_config(CONFIG_DIR, {"economic_params.prices.base_index": index})
    seen: list[AllocationSituation] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        seen.extend(r.situation for r in requests if isinstance(r.situation, AllocationSituation))
        return await resolve_together(requests)

    model = FamilyModel(config, resolver=resolver)
    household = model.households[0]
    for step in range(3):
        model.step()
        view = seen[step].view
        assert view.housing == q(config.economic_params.housing_cost * index)
        assert view.income == budget.pooled_income(household, step)


def test_the_head_sees_the_health_and_status_of_every_member(
    baseline_config: SimulationConfig,
) -> None:
    """Décision D3 (J82 ; J89) : la vue du chef porte, pour chaque membre et dans l'ordre du
    foyer, son état de maladie, sa gravité, son statut et la part servie de sa demande, tels que
    le membre les perçoit au TEMPS 1.1 ; ni son niveau de santé ni ses exigences."""
    type State = tuple[str, bool, float, Status, float]
    seen: list[tuple[tuple[MemberView, ...], tuple[State, ...]]] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        for request in requests:
            if isinstance(request.situation, AllocationSituation):
                perceived: list[State] = []
                for person in household.members:
                    p = person.percept
                    assert p is not None
                    perceived.append((p.person_id, p.sick, p.severity, p.status, p.ration_ratio))
                seen.append((request.situation.view.members, tuple(perceived)))
        return await resolve_together(requests)

    model = FamilyModel(baseline_config, resolver=resolver)
    household = model.households[0]
    for _ in range(24):
        model.step()
    assert len(seen) == 24
    for members, perceived in seen:
        assert [(m.person_id, m.sick, m.severity, m.status, m.ration_ratio) for m in members] == [
            *perceived
        ]
    assert any(m.sick and m.severity > 0 for members, _ in seen for m in members)
    assert any(m.ration_ratio < 1 for members, _ in seen for m in members)
    assert [field.name for field in fields(MemberView)] == [
        "person_id",
        "sick",
        "severity",
        "status",
        "ration_ratio",
    ]


def test_options_are_projected_only_when_the_head_deliberates(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0
    option_outlooks = projection.option_outlooks

    def counting(*args: Any, **options: Any) -> tuple[OptionOutlook, ...]:
        nonlocal calls
        calls += 1
        return option_outlooks(*args, **options)

    monkeypatch.setattr(projection, "option_outlooks", counting)
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=DeliberationRegime.ON_TRIGGER)}
    )
    model, traces = observed_model(config)
    for _ in range(24):
        model.step()
    head = model.households[0].state.head_id
    assert calls == len(traces_of(traces, head, DecisionDomain.ALLOCATION)) < 24


def test_the_arms_of_m2_leave_the_witness_unchanged() -> None:
    """``choice_set`` et ``situation.outlooks`` règlent ce que ``LLMMind`` reçoit (ODD v2 §1.4) :
    le témoin décide de même dans les trois bras."""
    runs = []
    for choice_set, outlooks in (("reference", True), ("free", True), ("free", False)):
        config = load_config(
            CONFIG_DIR,
            {
                "household.allocation.choice_set": choice_set,
                "situation.outlooks": outlooks,
                "horizon_months": 12,
            },
        )
        model, traces = observed_model(config)
        model.run()
        entries = [
            (e.step, e.src, e.dst, e.amount, e.category, e.need, e.beneficiary)
            for e in model.ledger.all_entries()
        ]
        runs.append((entries, traces))
    assert runs[0][0] and runs[0] == runs[1] == runs[2]
