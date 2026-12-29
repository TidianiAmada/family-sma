"""Chaque invariant du Ledger détecte une faute injectée (ODD SM13 : I1, I2, I6, I7).

Les fautes sont injectées dans un vrai modèle, à l'annonce de la clôture du pas
(``Phase.CLOSE``). Le Ledger refusant les écritures fautives, l'injection passe par ses
attributs privés : c'est précisément ce que les invariants doivent attraper.
"""

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from tests.conftest import CONFIG_DIR, keep_time_use

from family_abm.config.loader import load_config
from family_abm.core.errors import InvariantViolation
from family_abm.core.types import NeedKind, q
from family_abm.minds.mind import Mind, Situation, TimeUseSituation
from family_abm.model.family_model import FamilyModel
from family_abm.model.scheduler import Phase
from family_abm.nta.invariants import InvariantChecker
from family_abm.protocol.plans import Plan
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.executor import accrue_labor_income
from family_abm.world.ledger import Ledger

K = AccountKind
H = "h0000"
FATHER, MOTHER, ELDEST = "h0000-p0", "h0000-p1", "h0000-p2"
CENT = Decimal("0.01")
CASH, ASSETS, DEBT = (AccountId(k, H) for k in (K.CASH, K.ASSETS, K.DEBT))
PURSE = AccountId(K.PURSE, MOTHER)
STUDY_DEBT = AccountId(K.PERSONAL_DEBT, ELDEST)
FINANCE, MARKET, LENDERS = (AccountId(k, None) for k in (K.FINANCE, K.MARKET, K.LENDERS))

type Injection = Callable[[FamilyModel], None]


def _model(on_phase: Callable[..., None] | None = None, **overrides: object) -> FamilyModel:
    return FamilyModel(load_config(CONFIG_DIR, dict(overrides)), on_phase=on_phase)


def _run_with(inject: Injection, step: int = 0) -> InvariantViolation:
    holder: list[FamilyModel] = []

    def on_phase(current: int, phase: Phase, _household: str | None) -> None:
        if current == step and phase is Phase.CLOSE:
            inject(holder[0])

    model = _model(on_phase)
    holder.append(model)
    with pytest.raises(InvariantViolation) as caught:
        for _ in range(step + 1):
            model.step()
    assert caught.value.step == step
    return caught.value


def _shift(ledger: Ledger, account: AccountId, amount: Decimal) -> None:
    ledger._balances[account] = ledger.balance(account) + amount


def _unchecked(model: FamilyModel) -> Ledger:
    """Ledger dont la validation est neutralisée : les soldes et les caches restent cohérents."""
    ledger = model.ledger
    ledger._validate = lambda *args: None  # type: ignore[method-assign]
    return ledger


# --- I1


@pytest.mark.parametrize("amount", [CENT, -CENT])
def test_i1_unbalanced_books(amount: Decimal) -> None:
    violation = _run_with(lambda m: _shift(m.ledger, FINANCE, amount))
    assert violation.inv_id == "I1" and "Σ soldes" in violation.detail
    assert "finance" in violation.detail  # le compte en écart est nommé


@pytest.mark.parametrize("account", [CASH, ASSETS, PURSE, STUDY_DEBT])
def test_i1_balance_without_entry(account: AccountId) -> None:
    def inject(model: FamilyModel) -> None:
        _shift(model.ledger, account, -CENT)
        _shift(model.ledger, MARKET, CENT)  # partie double préservée

    violation = _run_with(inject)
    assert violation.inv_id == "I1" and "variation" in violation.detail


@pytest.mark.parametrize("which", ["cash", "assets", "debt", "purse", "personal_debt"])
def test_i1_cache_out_of_sync(which: str) -> None:
    def inject(model: FamilyModel) -> None:
        household = model.households[0]
        if which in {"purse", "personal_debt"}:
            econ = household.member(ELDEST).econ
            setattr(econ, f"{which}_cached", getattr(econ, f"{which}_cached") + CENT)
        else:
            state = household.state
            setattr(state, f"{which}_cached", getattr(state, f"{which}_cached") + CENT)

    violation = _run_with(inject)
    assert violation.inv_id == "I1" and "cache" in violation.detail


def test_i1_entry_of_an_unknown_household() -> None:
    def inject(model: FamilyModel) -> None:
        model.ledger.post(
            0, "h0001", FINANCE, AccountId(K.CASH, "h0001"), q(1), FlowCategory.ASSET_INCOME
        )

    assert _run_with(inject).inv_id == "I1"


# --- I2


def test_i2_wealth_created_by_a_neutral_category() -> None:
    """Une écriture extérieure → trésorerie classée comme réallocation interne : les comptes
    sont cohérents (I1), mais le patrimoine change sans revenu."""
    inject: Injection = lambda m: _unchecked(m).post(  # noqa: E731
        0, H, FINANCE, CASH, q(1), FlowCategory.SAVING_WITHDRAWAL
    )
    violation = _run_with(inject)
    assert violation.inv_id == "I2" and "patrimoine" in violation.detail


def test_i2_wealth_lost_without_consumption() -> None:
    inject: Injection = lambda m: _unchecked(m).post(  # noqa: E731
        0, H, ASSETS, MARKET, q(1), FlowCategory.SAVING_DEPOSIT
    )
    assert _run_with(inject).inv_id == "I2"


# --- I6


@pytest.mark.parametrize("account", [DEBT, STUDY_DEBT])
def test_i6_debt_changed_by_a_non_debt_category(account: AccountId) -> None:
    """La dette change sans emprunt, intérêt ni remboursement : I1 et I2 tiennent."""
    inject: Injection = lambda m: _unchecked(m).post(  # noqa: E731
        0, H, account, LENDERS, q(1), FlowCategory.HOUSING_CHARGE
    )
    violation = _run_with(inject)
    assert violation.inv_id == "I6"
    inject_neutral: Injection = lambda m: _unchecked(m).post(  # noqa: E731
        0, H, account, CASH, q(1), FlowCategory.ALLOCATION
    )
    violation = _run_with(inject_neutral)
    assert violation.inv_id == "I6" and str(account.kind) in violation.detail


# --- I7


@pytest.mark.parametrize(
    ("account", "category"),
    [(PURSE, FlowCategory.PRIVATE_CONSUMPTION), (CASH, FlowCategory.HOUSING_CHARGE)],
)
def test_i7_negative_cash_or_purse_by_one_cent(account: AccountId, category: FlowCategory) -> None:
    def inject(model: FamilyModel) -> None:
        overdraft = model.ledger.balance(account) + CENT  # solde final : −0,01
        _unchecked(model).post(
            0, H, account, MARKET, overdraft, category, need=NeedKind.FOOD, beneficiary=MOTHER
        )

    violation = _run_with(inject)
    assert violation.inv_id == "I7" and "négatif" in violation.detail


def _borrow(model: FamilyModel, limit: Decimal, amount: Decimal, *, checked: bool = True) -> None:
    model.households[0].state.credit_limit = limit
    ledger = model.ledger if checked else _unchecked(model)
    ledger.post(0, H, DEBT, CASH, amount, FlowCategory.BORROWING)


def test_i7_borrowing_beyond_the_limit_by_one_cent() -> None:
    """J53 : dette d'ouverture − remboursements + emprunts ≤ L dès qu'il y a emprunt."""
    violation = _run_with(lambda m: _borrow(m, q(100), q("100.01"), checked=False))
    assert violation.inv_id == "I7" and "plafond" in violation.detail


def test_i7_borrowing_beyond_the_limit_then_repaid_is_caught() -> None:
    """J55 : la dette courante est contrôlée à chaque emprunt, dans l'ordre du Ledger ; un
    remboursement plus loin dans le pas ne l'efface pas."""

    def inject(model: FamilyModel) -> None:
        _borrow(model, q(100), q(1000000), checked=False)
        _unchecked(model).post(0, H, CASH, DEBT, q(1000000), FlowCategory.DEBT_REPAYMENT)

    violation = _run_with(inject)
    assert violation.inv_id == "I7" and "plafond" in violation.detail


def test_i7_borrowing_without_limit_is_caught() -> None:
    def inject(model: FamilyModel) -> None:
        model.households[0].state.credit_limit = None
        _unchecked(model).post(0, H, DEBT, CASH, q(1), FlowCategory.BORROWING)

    violation = _run_with(inject)
    assert violation.inv_id == "I7" and "sans plafond" in violation.detail


def test_i7_borrowing_up_to_the_limit_passes() -> None:
    model = _model(
        lambda step, phase, _h: _borrow(holder[0], q(100), q(100)) if phase is Phase.CLOSE else None
    )
    holder = [model]
    model.step()


def test_i7_falling_limit_without_borrowing_is_no_fault() -> None:
    """Un plafond qui baisse sous la dette (revenu en baisse) n'est pas une faute : seule la
    décision d'emprunter est bornée."""
    holder: list[FamilyModel] = []

    def on_phase(step: int, phase: Phase, _h: str | None) -> None:
        if phase is Phase.CLOSE:
            holder[0].ledger.post(0, H, DEBT, CASH, q(500), FlowCategory.BORROWING)
            holder[0].households[0].state.credit_limit = q(500)

    model = _model(on_phase, horizon_months=1)
    holder.append(model)
    model.step()  # emprunt au plafond
    holder.clear()
    model._on_phase = None
    model.households[0].state.credit_limit = q(0)
    model.step()  # TEMPS 2 recalcule L ; aucune faute sans nouvel emprunt au-delà


# --- branchement


def test_healthy_run_checks_every_step() -> None:
    model = _model()
    assert model.invariants.every_step
    model.run()
    members = len(model.households[0].members)
    per_step = 3 + (1 + members) + 1  # I1, I2, I7 ; I6 par passif ; I1 global
    assert model.invariants.checks_passed == model.config.horizon_months * per_step


def test_unsampled_run_is_checked_periodically_and_at_its_last_step(tmp_path: Path) -> None:
    gates = tmp_path / "GATES.md"
    gates.write_text("gate_v1: passed\n", encoding="utf-8")
    config = load_config(
        CONFIG_DIR,
        {"checks.invariant_run_sample_rate": 1e-9, "horizon_months": 14},
        gates_path=gates,
    )
    model = FamilyModel(config)
    assert not model.invariants.every_step
    model.step()
    _shift(model.ledger, FINANCE, CENT)  # faute après le pas 0, non vérifié
    for _ in range(10):
        model.step()
    with pytest.raises(InvariantViolation) as caught:
        model.step()
    assert caught.value.step == 11


def test_checker_period_gate() -> None:
    checker = InvariantChecker(Ledger(), [], every_step=False, period=12, last_step=29)
    assert [s for s in range(30) if checker.is_checked(s)] == [11, 23, 29]


def test_income_accrued_at_t_is_encashed_at_t_plus_one() -> None:
    """Chaîne complète dans le modèle : acquis au TEMPS 3 du pas 0, encaissé à l'étape 0.3
    du pas 1 (part π de la mère à la trésorerie, reste à sa bourse) ; invariants verts."""
    holder: list[FamilyModel] = []

    def on_phase(step: int, phase: Phase, _household: str | None) -> None:
        if step == 0 and phase is Phase.TIME3:
            accrue_labor_income(holder[0].ledger, 0, H, MOTHER, q(1000))

    model = _model(on_phase)
    holder.append(model)
    model.step()
    wage = model.households[0].member(MOTHER).econ.yl  # salaire acquis au TEMPS 3 du pas 0
    mother_wage_pooled = (wage * Decimal("0.8")).quantize(CENT)
    mother_wage_kept = wage - mother_wage_pooled
    assert model.ledger.balance(AccountId(K.RECEIVABLE, MOTHER)) == q(1000) + wage
    model.step()
    encashed = [e for e in model.ledger.entries(1) if e.src == AccountId(K.RECEIVABLE, MOTHER)]
    assert {(e.dst.kind, e.amount) for e in encashed} == {  # π_m = 0,8 ; plus son salaire du pas 0
        (K.CASH, q(800) + mother_wage_pooled),
        (K.PURSE, q(200) + mother_wage_kept),
    }


def test_opening_stocks_are_posted_and_cached() -> None:
    model = _model()
    household = model.households[0]
    assert household.state.assets_cached == q(150000)
    assert household.member(ELDEST).econ.personal_debt_cached == q(300000)
    assert household.state.credit_limit is None and household.state.arrears == 0
    assert {e.category for e in model.ledger.entries(-1)} == {FlowCategory.OPENING_BALANCE}


def test_i1_entry_on_an_account_outside_the_household() -> None:
    stranger = AccountId(K.RECEIVABLE, "h0000-p9")

    def inject(model: FamilyModel) -> None:
        _unchecked(model).post(
            0, H, AccountId(K.EMPLOYERS, None), stranger, q(1), FlowCategory.LABOR_INCOME
        )

    violation = _run_with(inject)
    assert violation.inv_id == "I1" and "hors du foyer" in violation.detail


def test_ledger_is_exact_even_with_large_flows() -> None:
    """J46 : un centime de fuite est détecté quel que soit le volume des flux du pas."""

    def inject(model: FamilyModel) -> None:
        model.ledger.post(0, H, FINANCE, CASH, q(50_000_000), FlowCategory.ASSET_INCOME)
        _shift(model.ledger, FINANCE, CENT)

    assert _run_with(inject).inv_id == "I1"

    def create_wealth(model: FamilyModel) -> None:
        model.ledger.post(0, H, FINANCE, CASH, q(50_000_000), FlowCategory.ASSET_INCOME)
        _unchecked(model).post(0, H, FINANCE, CASH, CENT, FlowCategory.SAVING_WITHDRAWAL)

    assert _run_with(create_wealth).inv_id == "I2"


@pytest.mark.parametrize(("arrears", "debt"), [(q(-1), q(0)), (q("100.01"), q(100))])
def test_i7_arrears_are_a_part_of_the_debt(arrears: Decimal, debt: Decimal) -> None:
    def inject(model: FamilyModel) -> None:
        if debt:
            model.ledger.post(0, H, DEBT, CASH, debt, FlowCategory.BORROWING)
        model.households[0].state.arrears = arrears

    violation = _run_with(inject)
    assert violation.inv_id == "I7" and "arriérés" in violation.detail


def test_healthy_step_with_debt_interest_repayment_and_transfers() -> None:
    """Un pas sain qui exerce tous les termes de I2 et I6 (aucune violation)."""

    def flows(model: FamilyModel) -> None:
        ledger = model.ledger
        ledger.post(0, H, DEBT, CASH, q(10000), FlowCategory.BORROWING)
        ledger.post(0, H, DEBT, LENDERS, q(150), FlowCategory.INTEREST_ACCRUED)
        ledger.post(0, H, CASH, DEBT, q(4000), FlowCategory.DEBT_REPAYMENT)
        ledger.post(0, H, STUDY_DEBT, LENDERS, q(900), FlowCategory.INTEREST_ACCRUED)
        ledger.post(
            0,
            H,
            AccountId(K.OTHER_HOUSEHOLDS, None),
            CASH,
            q(5000),
            FlowCategory.INTER_HOUSEHOLD_TRANSFER,
            beneficiary=FATHER,
        )
        ledger.post(
            0,
            H,
            AccountId(K.STATE, None),
            CASH,
            q(3000),
            FlowCategory.PUBLIC_CASH_TRANSFER,
            beneficiary=FATHER,
        )
        accrue_labor_income(ledger, 0, H, ELDEST, q(2000))
        ledger.post(
            0,
            H,
            AccountId(K.RECEIVABLE, ELDEST),
            AccountId(K.PURSE, ELDEST),
            q(2000),
            FlowCategory.ENCASHMENT,
        )
        ledger.post(
            0, H, AccountId(K.PURSE, ELDEST), STUDY_DEBT, q(1500), FlowCategory.DEBT_REPAYMENT
        )
        ledger.post(0, H, CASH, MARKET, q(1000), FlowCategory.HOUSING_CHARGE)

    holder: list[FamilyModel] = []
    before: dict[str, Decimal] = {}

    def on_phase(step: int, phase: Phase, _household: str | None) -> None:
        if step == 0 and phase is Phase.CLOSE:
            household = holder[0].households[0]
            before["debt"] = household.state.debt_cached
            before["study"] = household.member(ELDEST).econ.personal_debt_cached
            flows(holder[0])

    model = _model(on_phase)
    holder.append(model)
    model.step()  # I1, I2, I6, I7 vérifiés à la clôture : aucune violation
    household = model.households[0]
    assert household.state.debt_cached == before["debt"] + q(10000) + q(150) - q(4000)
    assert household.member(ELDEST).econ.personal_debt_cached == before["study"] + q(900) - q(1500)


class _Resting(Mind):
    """Garde l'occupation courante (sans heure : aucun salaire) et délègue le reste."""

    def __init__(self, inner: Mind) -> None:
        self._inner = inner

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, TimeUseSituation):
            return Plan(action=keep_time_use(situation))
        return await self._inner.deliberate(situation)


def test_unsampled_run_with_flows_on_unchecked_steps_has_no_false_alarm(tmp_path: Path) -> None:
    gates = tmp_path / "GATES.md"
    gates.write_text("gate_v1: passed\n", encoding="utf-8")
    config = load_config(
        CONFIG_DIR,
        {
            "checks.invariant_run_sample_rate": 1e-9,
            "horizon_months": 14,
            "household.stylized.members.1.hours": 0.0,  # sans salaire : flux injectés seuls
        },
        gates_path=gates,
    )
    holder: list[FamilyModel] = []

    def on_phase(step: int, phase: Phase, _household: str | None) -> None:
        if phase is Phase.TIME3:
            accrue_labor_income(holder[0].ledger, step, H, MOTHER, q(1000))

    model = FamilyModel(config, on_phase=on_phase)
    holder.append(model)
    mother = model.households[0].member(MOTHER)
    mother.mind = _Resting(mother.mind)  # au repos tout le run (J79)
    assert not model.invariants.every_step
    model.run()  # aucune fausse alerte malgré des flux à chaque pas non vérifié
    to_purse = [
        e.amount
        for e in model.ledger.all_entries()
        if e.dst == PURSE and e.category is FlowCategory.ENCASHMENT
    ]
    assert sum(to_purse, q(0)) == q(200 * 13)  # 13 encaissements des flux injectés
