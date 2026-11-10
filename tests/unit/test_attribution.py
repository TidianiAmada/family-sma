"""Règle d'attribution du pot commun et mesure NTA (T-012, 02 §9, 10 §11, §15)."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from tests.conftest import CONFIG_DIR, ScriptedEngine
from tests.integration.test_time3_execution import TRACE
from tests.unit.test_allocation import trace_demands

from family_abm.config.loader import load_config
from family_abm.core.errors import NTAError
from family_abm.core.types import NeedKind, q
from family_abm.decision.engine import Demand, Percept
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.model.family_model import FamilyModel
from family_abm.nta.accounts import (
    HouseholdComposition,
    NTACalculator,
    NTAStepRecord,
    household_measure,
)
from family_abm.nta.attribution import beneficiary_of, transfer_matrix, wallet_owner
from family_abm.nta.imputation import impute

D = Decimal
H = "h0000"
A, B, C = f"{H}-p0", f"{H}-p1", f"{H}-p2"
MEMBERS = [A, B, C]
OWNERS = {A: 0.5, B: 0.5, C: 0.0}
POT = AccountId(AccountKind.HOUSEHOLD_POT, H)
MARKET = AccountId(AccountKind.MARKET, None)


def wallet(person: str) -> AccountId:
    return AccountId(AccountKind.PERSON_WALLET, person)


def entry(
    src: AccountId, dst: AccountId, amount: int, category: FlowCategory, beneficiary: str | None
) -> LedgerEntry:
    need = NeedKind.FOOD if category is FlowCategory.PRIVATE_CONSUMPTION else None
    return LedgerEntry(0, 0, H, src, dst, q(amount), category, need, beneficiary)


def test_pooling_by_an_owner_keeps_its_own_share() -> None:
    entries = [entry(wallet(A), POT, 100, FlowCategory.POOLING, None)]
    assert transfer_matrix(entries, OWNERS, MEMBERS) == {(A, B): D(50)}


def test_pooling_by_a_non_owner_goes_entirely_to_the_owners() -> None:
    entries = [entry(wallet(C), POT, 100, FlowCategory.POOLING, None)]
    assert transfer_matrix(entries, OWNERS, MEMBERS) == {(C, A): D(50), (C, B): D(50)}


def test_pot_consumption_is_financed_by_the_other_owners() -> None:
    consumption = FlowCategory.PRIVATE_CONSUMPTION
    assert transfer_matrix([entry(POT, MARKET, 100, consumption, C)], OWNERS, MEMBERS) == {
        (A, C): D(50),
        (B, C): D(50),
    }
    assert transfer_matrix([entry(POT, MARKET, 100, consumption, A)], OWNERS, MEMBERS) == {
        (B, A): D(50)
    }


def test_allocation_cash_follows_the_pot_rule() -> None:
    entries = [entry(POT, wallet(C), 100, FlowCategory.ALLOCATION_CASH, None)]
    assert transfer_matrix(entries, OWNERS, MEMBERS) == {(A, C): D(50), (B, C): D(50)}


def test_wallet_consumption_for_someone_else_is_a_direct_transfer() -> None:
    consumption = FlowCategory.PRIVATE_CONSUMPTION
    assert transfer_matrix([entry(wallet(A), MARKET, 70, consumption, C)], OWNERS, MEMBERS) == {
        (A, C): D(70)
    }
    assert transfer_matrix([entry(wallet(A), MARKET, 70, consumption, A)], OWNERS, MEMBERS) == {}


def test_other_categories_are_not_intra_household_transfers() -> None:
    savings = AccountId(AccountKind.HOUSEHOLD_SAVINGS, H)
    gov = AccountId(AccountKind.GOV, None)
    entries = [
        entry(POT, savings, 100, FlowCategory.SAVING_DEPOSIT, None),
        entry(wallet(A), gov, 100, FlowCategory.TAX, None),
    ]
    assert transfer_matrix(entries, OWNERS, MEMBERS) == {}


def test_unknown_person_is_refused() -> None:
    stranger = "h0000-p9"
    entries = [entry(wallet(stranger), POT, 100, FlowCategory.POOLING, None)]
    with pytest.raises(NTAError, match=stranger):
        transfer_matrix(entries, OWNERS, MEMBERS)
    consumption = [entry(POT, MARKET, 100, FlowCategory.PRIVATE_CONSUMPTION, stranger)]
    with pytest.raises(NTAError, match=stranger):
        transfer_matrix(consumption, OWNERS, MEMBERS)
    with pytest.raises(NTAError, match=stranger):
        transfer_matrix([], {stranger: 1.0}, MEMBERS)


def test_malformed_accounts_and_entries_are_refused() -> None:
    with pytest.raises(NTAError, match="portefeuille"):
        wallet_owner(POT)
    with pytest.raises(NTAError, match="sans bénéficiaire"):
        beneficiary_of(entry(POT, MARKET, 100, FlowCategory.PRIVATE_CONSUMPTION, None))


COMPOSITION = HouseholdComposition(
    household_id=H,
    members=(A, B, C),
    ownership={A: 0.25, B: 0.75, C: 0.0},
    head_id=A,
    ages={A: 40.0, B: 38.0, C: 8.0},
)


def test_flows_absent_from_the_trace_land_in_their_columns() -> None:
    """Flux publics en espèces, intérêts et inter-ménages, ω = 0,25 / 0,75 (02 §9)."""
    gov, bank = AccountId(AccountKind.GOV, None), AccountId(AccountKind.BANK, None)
    others = AccountId(AccountKind.OTHER_HOUSEHOLDS, None)
    loan = AccountId(AccountKind.HOUSEHOLD_LOAN, H)
    ledger = Ledger()
    opening = ledger.balances_snapshot()
    fc = FlowCategory
    entries = [
        ledger.post(0, H, src, dst, q(amount), category)
        for src, dst, amount, category in (
            (gov, POT, 400, fc.PUBLIC_CASH_TRANSFER),
            (gov, wallet(C), 30, fc.PUBLIC_CASH_TRANSFER),
            (loan, bank, 80, fc.INTEREST_ACCRUED),
            (others, POT, 200, fc.INTER_HOUSEHOLD_TRANSFER),
            (POT, others, 40, fc.INTER_HOUSEHOLD_TRANSFER),
            (others, wallet(C), 11, fc.INTER_HOUSEHOLD_TRANSFER),
            (wallet(C), others, 5, fc.INTER_HOUSEHOLD_TRANSFER),
            (POT, wallet(A), 100, fc.ALLOCATION_CASH),
        )
    ]
    records, matrix = household_measure(
        0, COMPOSITION, entries, opening, ledger.balances_snapshot(), impute
    )
    columns = ("tau_in_pub", "tau_in_inter", "tau_out_inter", "ya", "s", "residual")
    expected = {
        "tau_in_pub": [100, 300, 30],
        "tau_in_inter": [50, 150, 11],
        "tau_out_inter": [10, 30, 5],
        "ya": [-20, -60, 0],
        "s": [195, 285, 36],
        "residual": [0, 0, 0],
    }
    assert {c: [getattr(r, c) for r in records] for c in columns} == expected
    assert matrix == {(B, A): D(75)}


def test_unplanned_category_is_refused() -> None:
    bank = AccountId(AccountKind.BANK, None)
    opening_entry = entry(bank, POT, 10, FlowCategory.OPENING_BALANCE, None)
    with pytest.raises(NTAError, match="non prévue"):
        household_measure(0, COMPOSITION, [opening_entry], {}, {}, impute)


def _fake_household(household_id: str) -> SimpleNamespace:
    person = SimpleNamespace(person_id=f"{household_id}-p0", age_years=30.0)
    state = SimpleNamespace(ownership={person.person_id: 1.0}, head_id=person.person_id)
    return SimpleNamespace(household_id=household_id, members=[person], state=state)


def test_each_household_only_sees_its_own_entries() -> None:
    ledger = Ledger()
    employer = AccountId(AccountKind.EMPLOYER, None)
    ledger.post(0, "h0000", employer, wallet("h0000-p0"), q(100), FlowCategory.LABOR_INCOME)
    ledger.post(0, "h0001", employer, wallet("h0001-p0"), q(50), FlowCategory.LABOR_INCOME)
    calculator = NTACalculator(ledger, [_fake_household("h0001")], impute)
    with pytest.raises(NTAError, match="h0000"):  # un foyer écrit mais non mesuré
        calculator.compute(0)
    both = [_fake_household("h0000"), _fake_household("h0001")]
    fresh = Ledger()
    calculator = NTACalculator(fresh, both, impute)
    fresh.post(0, "h0000", employer, wallet("h0000-p0"), q(100), FlowCategory.LABOR_INCOME)
    fresh.post(0, "h0001", employer, wallet("h0001-p0"), q(50), FlowCategory.LABOR_INCOME)
    records = calculator.compute(0)
    assert [(r.person_id, r.yl, r.s, r.residual) for r in records] == [
        ("h0000-p0", D(100), D(100), 0),
        ("h0001-p0", D(50), D(50), 0),
    ]


def trace_records() -> tuple[FamilyModel, dict[str, NTAStepRecord]]:
    demands = trace_demands()

    def script(percept: Percept) -> tuple[Demand, ...]:
        if percept.step != 0:
            return ()
        return tuple(d for d in demands if d.person_id == percept.person_id)

    model = FamilyModel(load_config(CONFIG_DIR, TRACE), ScriptedEngine(script))
    model.step()
    return model, {r.person_id: r for r in model.last_nta}


FIELDS = ("cf", "cg", "yl", "lcd", "tau_in_intra", "tau_out_intra")
FIELDS += ("tau_in_pub", "tau_out_pub", "ya", "s")  # colonnes de 10 §15


@pytest.mark.parametrize(
    ("person", "expected"),
    [
        (
            "h0000-p0",
            "67032.26 1000 250000 -181967.74 81516.13 249483.87 1000 25000 184.97 -9815.03",
        ),
        (
            "h0000-p1",
            "52516.13 1000 120000 -66483.87 138758.065 192241.935 1000 0 184.97 14184.97",
        ),
        ("h0000-p2", "92516.13 13000 0 105516.13 92516.13 0 13000 0 0 0"),
    ],
)
def test_trace_table_to_the_cent(person: str, expected: str) -> None:
    _, records = trace_records()
    obtained = {name: getattr(records[person], name) for name in FIELDS}
    assert obtained == dict(zip(FIELDS, map(D, expected.split()), strict=True))
    assert records[person].residual == 0


def test_trace_non_owner_transfers_and_household_identities() -> None:
    _, records = trace_records()
    received = {p: records[f"{H}-p{p}"].tau_in_intra for p in (2, 3, 4, 5)}
    assert received == {
        2: D("92516.13"),
        3: D("61516.13"),
        4: D("40709.68"),
        5: D("26709.67"),
    }
    assert sum(received.values()) == D("221451.61")
    rows = list(records.values())
    assert sum(r.tau_net_behav for r in rows) == 0  # INV-05
    assert records["h0000-p0"].tau_net_behav == D("-167967.74")
    assert records["h0000-p1"].tau_net_behav == D("-53483.87")
    saving = sum(r.s for r in rows)
    assert saving == D("4369.94")  # INV-06
    assert (
        sum(r.yl + r.ya - r.tau_out_pub - r.cf for r in rows) == saving
    )  # ΣYl + ΣYa + τ_pub,espèces − ΣCf


def test_trace_matrix_is_exposed_by_household() -> None:
    model, _ = trace_records()
    matrix = model.nta.last_transfers[H]
    assert matrix[("h0000-p0", "h0000-p1")] == D("112500") + D("26258.065")
    assert matrix[("h0000-p1", "h0000-p0")] == D("48000") + D("33516.13")


def test_measure_is_read_only() -> None:
    model, _ = trace_records()
    before = (len(model.ledger.all_entries()), model.ledger.balances_snapshot())
    NTACalculator(model.ledger, model.households, impute).compute(0)
    assert (len(model.ledger.all_entries()), model.ledger.balances_snapshot()) == before


def test_steps_must_be_measured_in_order() -> None:
    model, _ = trace_records()
    with pytest.raises(NTAError, match="pas 5"):
        model.nta.compute(5)
