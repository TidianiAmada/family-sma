"""Chaque invariant détecte une faute injectée (T-013, 10 §12, 90 §2.4).

Les fautes sont injectées dans un vrai modèle, au moment où l'ordonnanceur annonce une
phase (``on_phase``). Le ``Ledger`` refusant les écritures fautives, l'injection passe par
ses attributs privés : c'est précisément ce que les invariants doivent attraper.
"""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from tests.conftest import CONFIG_DIR, ScriptedEngine
from tests.integration.test_time3_execution import TRACE
from tests.unit.test_allocation import trace_demands

from family_abm.agents import household as household_module
from family_abm.agents.allocation import AllocationResult, allocate
from family_abm.config.loader import load_config
from family_abm.core.errors import InvariantViolation
from family_abm.core.rng import RngStreams
from family_abm.core.types import NeedKind, q
from family_abm.decision.engine import Demand, Percept
from family_abm.decision.satisficing import SatisficingEngine
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger
from family_abm.model import scheduler
from family_abm.model.family_model import FamilyModel, PhaseObserver
from family_abm.model.scheduler import Phase
from family_abm.nta.accounts import HouseholdComposition, NTAStepRecord, household_measure
from family_abm.nta.imputation import impute
from family_abm.nta.invariants import (
    InvariantChecker,
    check_inv_04,
    check_inv_05,
    check_inv_06,
)

D = Decimal
H = "h0000"
FATHER, MOTHER, CHILD = f"{H}-p0", f"{H}-p1", f"{H}-p4"
CENT = D("0.01")
TWO_CENTS = D("0.02")
POT = AccountId(AccountKind.HOUSEHOLD_POT, H)
SAVINGS = AccountId(AccountKind.HOUSEHOLD_SAVINGS, H)
LOAN = AccountId(AccountKind.HOUSEHOLD_LOAN, H)
WALLET = AccountId(AccountKind.PERSON_WALLET, FATHER)
BANK = AccountId(AccountKind.BANK, None)
GOV = AccountId(AccountKind.GOV, None)
MARKET = AccountId(AccountKind.MARKET, None)

type Injection = Callable[[FamilyModel], None]


def _script() -> ScriptedEngine:
    demands = trace_demands()

    def script(percept: Percept) -> tuple[Demand, ...]:
        if percept.step != 0:
            return ()
        return tuple(d for d in demands if d.person_id == percept.person_id)

    return ScriptedEngine(script)


def _run_with(injection: Injection, phase: Phase, step: int = 0) -> InvariantViolation:
    """Un pas avec la faute injectée à l'annonce de ``phase`` ; rend la violation levée."""
    holder: list[FamilyModel] = []

    def on_phase(current: int, announced: Phase, _household: str | None) -> None:
        if current == step and announced is phase:
            injection(holder[0])

    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script(), on_phase=on_phase)
    holder.append(model)
    with pytest.raises(InvariantViolation) as caught:
        for _ in range(step + 1):
            model.step()
    return caught.value


def _shift(ledger: Ledger, account: AccountId, amount: Decimal) -> None:
    ledger._balances[account] = ledger.balance(account) + amount


def _force(model: FamilyModel, src: AccountId, dst: AccountId, category: FlowCategory) -> None:
    """Écriture acceptée sans validation : les soldes et les caches restent cohérents."""
    ledger = model.ledger
    ledger._validate = lambda *args: None  # type: ignore[method-assign]
    is_asset = src.kind in (
        AccountKind.PERSON_WALLET,
        AccountKind.HOUSEHOLD_POT,
        AccountKind.HOUSEHOLD_SAVINGS,
    )
    amount = ledger.balance(src) + CENT if is_asset else CENT
    ledger.post(0, H, src, dst, amount, category)


@pytest.mark.parametrize("amount", [CENT, -CENT])
def test_inv_01_unbalanced_books(amount: Decimal) -> None:
    violation = _run_with(lambda m: _shift(m.ledger, BANK, amount), Phase.MEASURE)
    assert (violation.inv_id, violation.step) == ("INV-01", 0)
    assert "bank" in violation.detail and "household_pot" not in violation.detail


def _shift_cache(model: FamilyModel, account: AccountId, amount: Decimal) -> None:
    household = model.households[0]
    if account.kind is AccountKind.PERSON_WALLET:
        household.members[0].econ.wallet_cached += amount
    else:
        attribute = {POT: "cached_pot", SAVINGS: "cached_savings", LOAN: "cached_loan"}[account]
        setattr(household.state, attribute, getattr(household.state, attribute) + amount)


INTERNAL = [WALLET, POT, SAVINGS, LOAN]


@pytest.mark.parametrize("amount", [CENT, -CENT])
@pytest.mark.parametrize("account", INTERNAL)
def test_inv_02_balance_without_entry(account: AccountId, amount: Decimal) -> None:
    def inject(model: FamilyModel) -> None:
        _shift(model.ledger, account, amount)
        _shift(model.ledger, MARKET, -amount)  # la double entrée reste vraie
        _shift_cache(model, account, amount)  # le cache suit : seule la variation est fausse

    violation = _run_with(inject, Phase.MEASURE)
    assert (violation.inv_id, violation.household_id) == ("INV-02", H)
    assert "variation" in violation.detail and account.kind.value in violation.detail


@pytest.mark.parametrize("amount", [CENT, -CENT])
@pytest.mark.parametrize("account", INTERNAL)
def test_inv_02_cache_out_of_sync(account: AccountId, amount: Decimal) -> None:
    violation = _run_with(lambda m: _shift_cache(m, account, amount), Phase.MEASURE)
    assert violation.inv_id == "INV-02" and "cache" in violation.detail


def test_inv_02_covers_the_cache_of_every_member() -> None:
    def inject(model: FamilyModel) -> None:
        model.households[0].members[-1].econ.wallet_cached += CENT

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-02" and f"{H}-p5" in violation.detail


@pytest.mark.parametrize(
    "kind",
    [AccountKind.HOUSEHOLD_POT, AccountKind.HOUSEHOLD_SAVINGS, AccountKind.HOUSEHOLD_LOAN],
)
def test_inv_02_entry_on_another_household_account(kind: AccountKind) -> None:
    def inject(model: FamilyModel) -> None:
        model.ledger._validate = lambda *args: None  # type: ignore[method-assign]
        model.ledger.post(0, H, GOV, AccountId(kind, "h0001"), q(1), FlowCategory.TAX)

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-02" and "hors du foyer" in violation.detail


def test_inv_02_entries_of_an_unknown_household() -> None:
    stranger = AccountId(AccountKind.PERSON_WALLET, "h0001-p0")
    employer = AccountId(AccountKind.EMPLOYER, None)

    def inject(model: FamilyModel) -> None:
        model.ledger.post(0, "h0001", employer, stranger, q(1), FlowCategory.LABOR_INCOME)

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-02" and "h0001" in violation.detail


def test_inv_02_entry_on_a_foreign_wallet() -> None:
    stranger = AccountId(AccountKind.PERSON_WALLET, f"{H}-p9")
    employer = AccountId(AccountKind.EMPLOYER, None)

    def inject(model: FamilyModel) -> None:
        model.ledger._subscribers.clear()  # le cache d'un inconnu n'existe pas
        model.ledger.post(0, H, employer, stranger, q(1), FlowCategory.LABOR_INCOME)

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-02" and "hors du foyer" in violation.detail


@pytest.mark.parametrize("account", [WALLET, POT, SAVINGS])
def test_inv_03_negative_asset(account: AccountId) -> None:
    violation = _run_with(lambda m: _force(m, account, MARKET, FlowCategory.TAX), Phase.MEASURE)
    assert violation.inv_id == "INV-03" and account.kind.value in violation.detail


def test_inv_03_positive_loan() -> None:
    violation = _run_with(lambda m: _force(m, GOV, LOAN, FlowCategory.TAX), Phase.MEASURE)
    assert violation.inv_id == "INV-03" and "household_loan" in violation.detail


def _record_with_wrong_shares() -> list[NTAStepRecord]:
    ledger = Ledger()
    opening = ledger.balances_snapshot()
    employer = AccountId(AccountKind.EMPLOYER, None)
    entries = [
        ledger.post(0, H, employer, WALLET, q(1000), FlowCategory.LABOR_INCOME),
        ledger.post(0, H, WALLET, POT, q(1000), FlowCategory.POOLING),
    ]
    composition = HouseholdComposition(
        household_id=H,
        members=(FATHER, MOTHER),
        ownership={FATHER: 0.6, MOTHER: 0.5},  # Σω ≠ 1
        head_id=FATHER,
        ages={FATHER: 40.0, MOTHER: 38.0},
    )
    records, _ = household_measure(
        0, composition, entries, opening, ledger.balances_snapshot(), impute
    )
    return records


def test_inv_04_wrong_ownership_share_breaks_the_identity() -> None:
    with pytest.raises(InvariantViolation) as caught:
        check_inv_04(_record_with_wrong_shares())
    assert caught.value.inv_id == "INV-04"


def test_inv_04_residual_within_epsilon_passes() -> None:
    (record,) = _record_with_wrong_shares()[:1]
    check_inv_04([replace(record, residual=D("0.01"))])
    with pytest.raises(InvariantViolation):
        check_inv_04([replace(record, residual=D("0.011"))])


def _clean_records() -> list[NTAStepRecord]:
    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script())
    model.step()
    return model.last_nta


def test_inv_05_intra_household_transfers_must_cancel() -> None:
    records = _clean_records()
    check_inv_05(0, H, records)
    tampered = [replace(records[0], tau_in_intra=records[0].tau_in_intra + TWO_CENTS), *records[1:]]
    with pytest.raises(InvariantViolation) as caught:
        check_inv_05(0, H, tampered)
    assert caught.value.inv_id == "INV-05"


def test_inv_06_household_dissaving_equation() -> None:
    records = _clean_records()
    check_inv_06(0, H, records)
    tampered = [replace(records[0], s=records[0].s + TWO_CENTS), *records[1:]]
    with pytest.raises(InvariantViolation) as caught:
        check_inv_06(0, H, tampered)
    assert caught.value.inv_id == "INV-06"


@pytest.mark.parametrize(
    ("inv_id", "corrupt"),
    [
        ("INV-04", lambda r: replace(r, residual=r.residual + TWO_CENTS)),
        ("INV-05", lambda r: replace(r, tau_in_intra=r.tau_in_intra + TWO_CENTS)),
        ("INV-06", lambda r: replace(r, s=r.s + TWO_CENTS)),
    ],
)
def test_nta_identities_are_checked_during_the_step(
    inv_id: str, corrupt: Callable[[NTAStepRecord], NTAStepRecord]
) -> None:
    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script())
    real = model.nta.compute

    def corrupted(step: int) -> list[NTAStepRecord]:
        records = real(step)
        return [corrupt(records[0]), *records[1:]]

    model.nta.compute = corrupted  # type: ignore[method-assign]
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert caught.value.inv_id == inv_id


def test_inv_07_debt_changed_without_entry() -> None:
    violation = _run_with(lambda m: _shift(m.ledger, LOAN, -CENT), Phase.TIME2)
    assert violation.inv_id == "INV-07"


def test_inv_08_beneficiary_outside_the_household() -> None:
    def inject(model: FamilyModel) -> None:
        model.ledger.post(
            0,
            H,
            GOV,
            MARKET,
            q(1),
            FlowCategory.PUBLIC_INKIND,
            need=NeedKind.HEALTH,
            beneficiary=f"{H}-p9",  # format valide : Ledger.post l'accepte
        )

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-08" and f"{H}-p9" in violation.detail


def _granted_above_request(result: AllocationResult) -> AllocationResult:
    first = result.allocations[0]
    raised = replace(first, granted=first.granted + q(1))
    return replace(result, allocations=(raised, *result.allocations[1:]))


def _partial_indivisible(result: AllocationResult) -> AllocationResult:
    allocations = tuple(
        replace(a, granted=a.granted - q(1)) if a.demand_id.endswith("education") else a
        for a in result.allocations
    )
    return replace(result, allocations=allocations)


def _borrowing_above_margin(result: AllocationResult) -> AllocationResult:
    return replace(result, borrowing=result.borrowing + q(2_000_000))


def _uses_above_resources(result: AllocationResult) -> AllocationResult:
    person, paid = next(iter(result.housing_paid.items()))
    return replace(result, housing_paid={**result.housing_paid, person: paid + q(1_000_000)})


def _deposit_mismatch(result: AllocationResult) -> AllocationResult:
    return replace(result, deposit=result.deposit - q(1))


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        (_granted_above_request, "demandé"),
        (_partial_indivisible, "divisible : False"),
        (_borrowing_above_margin, "marge"),
        (_uses_above_resources, "ressources"),
        (_deposit_mismatch, "dépôt"),
    ],
)
def test_inv_09_incoherent_allocation(
    monkeypatch: pytest.MonkeyPatch,
    fault: Callable[[AllocationResult], AllocationResult],
    message: str,
) -> None:
    monkeypatch.setattr(household_module, "allocate", lambda inp: fault(allocate(inp)))
    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script())
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert caught.value.inv_id == "INV-09" and message in caught.value.detail


def test_inv_09_detects_unposted_financing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(household_module.credit, "post_financing", lambda *a, **k: None)
    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script())
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert caught.value.inv_id == "INV-09" and "écritures" in caught.value.detail


@pytest.mark.parametrize(
    "shares",
    [
        {FATHER: 0.6, MOTHER: 0.5},
        {FATHER: 1.5, MOTHER: -0.5},
    ],
)
def test_inv_10_ownership_shares(shares: dict[str, float]) -> None:
    def inject(model: FamilyModel) -> None:
        model.households[0].state.ownership.update(shares)

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-10"


@pytest.mark.parametrize("step", [0, 1])
def test_inv_09_time2_without_allocation(monkeypatch: pytest.MonkeyPatch, step: int) -> None:
    model = FamilyModel(load_config(CONFIG_DIR, TRACE), _script())
    for _ in range(step):
        model.step()
    monkeypatch.setattr(scheduler, "time2", lambda household, current: [])
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert caught.value.inv_id == "INV-09" and "sans allocation" in caught.value.detail


def test_inv_10_allocation_weights() -> None:
    def inject(model: FamilyModel) -> None:
        model.households[0].state.weights[FATHER] += 0.1

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-10" and "weights" in violation.detail


def test_inv_11_imputed_transfers_must_cancel() -> None:
    def inject(model: FamilyModel) -> None:
        def broken(*args: object) -> dict[str, Decimal]:
            return {p.person_id: D(1) for p in model.households[0].members}

        model.nta._imputer = broken

    violation = _run_with(inject, Phase.MEASURE)
    assert violation.inv_id == "INV-11"


def test_violation_stops_the_run_at_the_faulty_step() -> None:
    violation = _run_with(lambda m: _shift(m.ledger, BANK, TWO_CENTS), Phase.MEASURE, step=3)
    assert violation.step == 3


def test_healthy_run_has_no_violation() -> None:
    config = load_config(CONFIG_DIR, {"seed": 42})
    assert config.checks.invariant_run_sample_rate == 1
    model = FamilyModel(config, SatisficingEngine(config.needs))
    assert model.invariants.every_step
    model.run()


def _sampled_model(
    tmp_path: Path,
    rate: float,
    overrides: dict[str, object] | None = None,
    on_phase: PhaseObserver | None = None,
) -> FamilyModel:
    gates = tmp_path / "GATES.md"
    gates.write_text("gate_v1: passed\n", encoding="utf-8")
    settings = {"seed": 42, "checks.invariant_run_sample_rate": rate, **(overrides or {})}
    config = load_config(CONFIG_DIR, settings, gates_path=gates)
    return FamilyModel(config, SatisficingEngine(config.needs), on_phase=on_phase)


def test_unsampled_run_is_checked_every_period(tmp_path: Path) -> None:
    model = _sampled_model(tmp_path, 1e-9)
    assert not model.invariants.every_step
    period = model.config.checks.invariant_period_unsampled
    model.step()
    _shift(model.ledger, BANK, TWO_CENTS)  # faute après le pas 0, non vérifié
    for _ in range(period - 2):
        model.step()
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert (caught.value.inv_id, caught.value.step) == ("INV-01", period - 1)


def test_unsampled_run_is_checked_at_its_last_step(tmp_path: Path) -> None:
    model = _sampled_model(tmp_path, 1e-9, {"horizon_months": 6})
    model.step()
    _shift(model.ledger, BANK, TWO_CENTS)
    with pytest.raises(InvariantViolation) as caught:
        for _ in range(5):
            model.step()
    assert (caught.value.inv_id, caught.value.step) == ("INV-01", 5)


def _unsampled_fault(
    tmp_path: Path,
    phase: Phase,
    inject: Injection,
    checked_step: int = 11,
    overrides: dict[str, object] | None = None,
) -> InvariantViolation:
    holder: list[FamilyModel] = []

    def on_phase(step: int, announced: Phase, _household: str | None) -> None:
        if step == checked_step and announced is phase:
            inject(holder[0])

    model = _sampled_model(tmp_path, 1e-9, overrides, on_phase)
    holder.append(model)
    with pytest.raises(InvariantViolation) as caught:
        for _ in range(checked_step + 1):
            model.step()
    assert caught.value.step == checked_step
    return caught.value


def test_unsampled_run_checks_time2_at_periodic_steps(tmp_path: Path) -> None:
    violation = _unsampled_fault(tmp_path, Phase.TIME2, lambda m: _shift(m.ledger, LOAN, -CENT))
    assert violation.inv_id == "INV-07"


def test_unsampled_run_checks_the_measure_at_periodic_steps(tmp_path: Path) -> None:
    def inject(model: FamilyModel) -> None:
        model.nta._imputer = lambda *args: {p.person_id: D(1) for p in model.households[0].members}

    assert _unsampled_fault(tmp_path, Phase.MEASURE, inject).inv_id == "INV-11"


def _break_imputer(model: FamilyModel) -> None:
    model.nta._imputer = lambda *args: {p.person_id: D(1) for p in model.households[0].members}


def test_unsampled_run_checks_every_moment_of_its_last_step(tmp_path: Path) -> None:
    short = {"horizon_months": 6}
    shift_loan: Injection = lambda m: _shift(m.ledger, LOAN, -CENT)  # noqa: E731
    time2 = _unsampled_fault(tmp_path, Phase.TIME2, shift_loan, 5, short)
    assert time2.inv_id == "INV-07"
    assert _unsampled_fault(tmp_path, Phase.MEASURE, _break_imputer, 5, short).inv_id == "INV-11"


def test_unchecked_step_raises_nothing(tmp_path: Path) -> None:
    holder: list[FamilyModel] = []

    def on_phase(step: int, announced: Phase, _household: str | None) -> None:
        if step == 0 and announced is Phase.TIME2:
            _shift(holder[0].ledger, LOAN, -CENT)
            _break_imputer(holder[0])

    model = _sampled_model(tmp_path, 1e-9, on_phase=on_phase)
    holder.append(model)
    model.step()


def test_healthy_unsampled_run_with_debt_has_no_false_alarm(tmp_path: Path) -> None:
    overrides = {
        "horizon_months": 24,
        "household_rules.baseline_household.initial_assets.loan": 100000,
    }
    model = _sampled_model(tmp_path, 1e-9, overrides)
    model.run()
    assert model.households[0].debt() > 0


def test_sampling_is_deterministic_and_follows_the_rate(tmp_path: Path) -> None:
    config = _sampled_model(tmp_path, 0.5).config

    def flags(rate: float) -> list[bool]:
        checks = config.checks.model_copy(update={"invariant_run_sample_rate": rate})
        seeded = (config.model_copy(update={"seed": s, "checks": checks}) for s in range(60))
        return [FamilyModel(c, ScriptedEngine(lambda p: ())).invariants.every_step for c in seeded]

    assert flags(0.5) == flags(0.5)
    assert 0 < sum(flags(0.1)) < sum(flags(0.9)) < 60


def test_sampling_does_not_change_the_trajectory(tmp_path: Path) -> None:
    sampled = _sampled_model(tmp_path, 1e-9)
    full = _sampled_model(tmp_path, 1.0)
    for _ in range(sampled.config.checks.invariant_period_unsampled + 1):
        sampled.step()
        full.step()
    assert sampled.ledger.all_entries() == full.ledger.all_entries()


def test_sampling_draw_does_not_touch_the_household_streams() -> None:
    config = load_config(CONFIG_DIR, {"seed": 42})
    model = FamilyModel(config, SatisficingEngine(config.needs))
    fresh = RngStreams(42).for_household(0)
    assert model.households[0].streams["scheduling"].random() == fresh["scheduling"].random()
    for position, member in enumerate(model.households[0].members):
        streams = fresh.for_member(position)
        for name in ("employment", "income_shocks", "health"):
            assert member.streams[name].random() == streams[name].random()


def test_checker_period_gate() -> None:
    def checker(every_step: bool) -> InvariantChecker:
        return InvariantChecker(Ledger(), [], every_step=every_step, period=12, last_step=29)

    assert [s for s in range(30) if checker(False).is_checked(s)] == [11, 23, 29]
    assert all(checker(True).is_checked(s) for s in range(30))
