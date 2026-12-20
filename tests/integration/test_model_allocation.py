"""Lot L4a dans le modèle : demandes, décision du chef, consommation, finance (SM6, SM10–SM12)."""

from decimal import Decimal

import pytest
from tests.conftest import DELIBERATIONS_PER_STEP, observed_model, traces_of, without_care

from family_abm.agents import budget
from family_abm.agents.person import PersonAgent
from family_abm.baseline.rule_mind import RuleMind
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, NeedKind, q
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel
from family_abm.model.scheduler import Phase
from family_abm.world import executor, finance
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.executor import accrue_labor_income

LEVELS = {"sub", "norm", "asp"}


def _witness(person: PersonAgent) -> RuleMind:
    """L'esprit témoin de la personne : le test l'observe, le monde ne le lit pas."""
    assert isinstance(person.mind, RuleMind)
    return person.mind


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
    head = _witness(run.households[0].head)
    assert head.status_quo[DecisionDomain.ALLOCATION] == decisions[-1].label
    assert {d.reason for d in decisions} <= {"threshold", "fallback"}


def test_every_member_chose_a_demand_level(run: FamilyModel, traces: list[MindTrace]) -> None:
    for person in run.households[0].members:
        mind = _witness(person)
        demands = traces_of(traces, person.person_id, DecisionDomain.DEMAND)
        assert [d.step for d in demands] == list(range(36))
        assert mind.status_quo[DecisionDomain.DEMAND] in LEVELS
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
    assert len(without_care(logs[0])) == 24 * DELIBERATIONS_PER_STEP and logs[0] == logs[1]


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
