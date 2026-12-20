"""Exécuteur du monde (ODD v2 SM6.2, T-112) : revenu acquis puis encaissé (§3.3), pensions et
transferts, stocks d'ouverture, refus motivés, cibles, exécution de l'allocation, consommation
et clôture financière (SM9)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.baseline.templates import Template, TemplateKind
from family_abm.config.schemas import Finance, Needs, SimulationConfig
from family_abm.core.errors import AllocationError, LedgerError
from family_abm.core.types import DecisionDomain, NeedKind, q
from family_abm.protocol.actions import (
    AllocationAction,
    DemandAction,
    DemandLevel,
    EducationOwnTier,
    MemberGrant,
    ProrataStructure,
    RefusalCode,
    TieredStructure,
)
from family_abm.world import executor
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.allocation import (
    AllocationParams,
    AllocationPlan,
    DemandBasis,
    DemandRecord,
    HousingClaim,
    MemberDemand,
    MonthAllocation,
    member_demand,
)
from family_abm.world.executor import (
    accrue_labor_income,
    allocation_targets,
    check_allocation,
    encash,
    execute_allocate,
    execute_demand,
    pooled_share,
    post_opening_household,
)
from family_abm.world.ledger import Ledger

H, MOTHER = "h0001", "h0001-p1"
CASH = AccountId(AccountKind.CASH, H)
PURSE = AccountId(AccountKind.PURSE, MOTHER)
RECEIVABLE = AccountId(AccountKind.RECEIVABLE, MOTHER)


def test_accrued_income_waits_in_a_receivable_until_next_step() -> None:
    ledger = Ledger()
    accrue_labor_income(ledger, 0, H, MOTHER, q(76963))
    assert ledger.balance(RECEIVABLE) == q(76963) and ledger.balance(CASH) == 0
    encash(ledger, 1, H, MOTHER, 0.8)
    assert ledger.balance(RECEIVABLE) == 0
    assert ledger.balance(CASH) == q("61570.40") and ledger.balance(PURSE) == q("15392.60")
    assert {e.category for e in ledger.entries(1)} == {FlowCategory.ENCASHMENT}


@pytest.mark.parametrize(("pooling", "to_cash"), [(1.0, 100), (0.0, 0)])
def test_full_or_no_pooling_writes_a_single_entry(pooling: float, to_cash: int) -> None:
    ledger = Ledger()
    accrue_labor_income(ledger, 0, H, MOTHER, q(100))
    encash(ledger, 1, H, MOTHER, pooling)
    assert len(ledger.entries(1)) == 1
    assert ledger.balance(CASH) == q(to_cash) and ledger.balance(PURSE) == q(100 - to_cash)


def test_nothing_to_encash_writes_nothing() -> None:
    ledger = Ledger()
    encash(ledger, 1, H, MOTHER, 0.8)
    accrue_labor_income(ledger, 1, H, MOTHER, q(0))
    assert ledger.all_entries() == ()


@given(st.integers(1, 10**9), st.floats(0, 1, allow_nan=False))
def test_pooled_share_never_exceeds_the_amount(cents: int, pooling: float) -> None:
    amount = Decimal(cents).scaleb(-2)
    share = pooled_share(amount, pooling)
    assert Decimal(0) <= share <= amount
    assert share == share.quantize(Decimal("0.01"))


# --- pensions, transferts, ouverture


def test_pension_and_remittance_are_attributed_and_negative_amounts_fail() -> None:
    ledger = Ledger()
    executor.pay_pension(ledger, 0, H, MOTHER, q(500))
    executor.receive_remittance(ledger, 0, H, "h0001-p0", q(200))
    executor.pay_pension(ledger, 0, H, MOTHER, q(0))  # rien
    pension, remittance = ledger.entries(0)
    assert (pension.category, pension.beneficiary) == (FlowCategory.PUBLIC_CASH_TRANSFER, MOTHER)
    assert (remittance.category, remittance.beneficiary) == (
        FlowCategory.INTER_HOUSEHOLD_TRANSFER,
        "h0001-p0",
    )
    assert ledger.balance(CASH) == q(700)
    with pytest.raises(LedgerError, match="montant négatif"):
        executor.receive_remittance(ledger, 0, H, "h0001-p0", q(-1))


def test_opening_stocks_skip_zero_amounts() -> None:
    ledger = Ledger()
    post_opening_household(ledger, H, cash=q(100), assets=q(0), debt=q(50))
    executor.post_opening_personal_debt(ledger, H, MOTHER, q(0))
    executor.post_opening_receivable(ledger, H, MOTHER, q(30))
    categories = {e.category for e in ledger.all_entries()}
    assert categories == {FlowCategory.OPENING_BALANCE} and len(ledger.all_entries()) == 3
    assert ledger.balance(RECEIVABLE) == q(30)


# --- refus motivés (SM6.2)

HEAD, CHILD = "h0001-p0", "h0001-p4"
MEMBERS = (HEAD, CHILD)
DEMANDED = {
    HEAD: DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.NORM),
    CHILD: DemandAction(kind="demand", food=DemandLevel.ASP, other=DemandLevel.SUB),
}
TIERS = Template(TemplateKind.TIERS, "younger_first").structure()
SUB, NORM, ASP = DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP


def _allocate(
    *grants: tuple[str, DemandLevel, DemandLevel],
    structure: TieredStructure | ProrataStructure = TIERS,
) -> AllocationAction:
    return AllocationAction(
        kind="allocate",
        granted=tuple(MemberGrant(member=m, food=f, other=o) for m, f, o in grants),
        structure=structure,
    )


AS_DEMANDED = _allocate((HEAD, NORM, NORM), (CHILD, ASP, SUB))
Found = list[tuple[RefusalCode, tuple[str, ...]]]


def _refusals(action: AllocationAction, emitter: str = HEAD) -> Found:
    found = check_allocation(
        action, emitter=emitter, head_id=HEAD, members=MEMBERS, demanded=DEMANDED
    )
    assert all(r.domain is DecisionDomain.ALLOCATION for r in found)
    return [(r.code, r.members) for r in found]


def test_demand_levels_are_ordered_sub_norm_asp() -> None:
    """Le contrôle ``above_demand`` lit l'ordre de déclaration de ``DemandLevel``."""
    assert list(DemandLevel) == [SUB, NORM, ASP]


def test_allocation_as_demanded_is_accepted() -> None:
    assert _refusals(AS_DEMANDED) == []


def test_only_the_head_allocates_and_nothing_else_is_checked() -> None:
    """Règle « chef arbitre » (SM7, Q4) : l'action, invalide par ailleurs (membre inconnu,
    membre absent, niveau au-dessus de la demande), n'est refusée que pour ce motif."""
    invalid = _allocate((CHILD, ASP, ASP), ("h0002-p0", SUB, SUB))
    assert _refusals(invalid, emitter=CHILD) == [(RefusalCode.NOT_AUTHORIZED, (CHILD,))]


def test_every_member_must_be_granted_once() -> None:
    action = _allocate((HEAD, NORM, NORM), ("h0002-p0", SUB, SUB))
    assert _refusals(action) == [
        (RefusalCode.MEMBER_UNKNOWN, ("h0002-p0",)),
        (RefusalCode.MEMBER_MISSING, (CHILD,)),
    ]


def test_granted_level_cannot_exceed_the_demanded_level() -> None:
    above = _allocate((HEAD, NORM, NORM), (CHILD, ASP, NORM))
    assert _refusals(above) == [(RefusalCode.ABOVE_DEMAND, (CHILD,))]
    assert _refusals(_allocate((HEAD, SUB, SUB), (CHILD, SUB, SUB))) == []


# --- cibles : montants des niveaux accordés (SM6.1)

REQUIRED = {
    NeedKind.FOOD: q(1000),
    NeedKind.OTHER: q(500),
    NeedKind.EDUCATION: q(200),
    NeedKind.HEALTH: q(100),
}


def test_targets_follow_granted_levels_and_keep_the_vital(
    baseline_config: SimulationConfig,
) -> None:
    bases = [
        DemandBasis(HEAD, 48.0, REQUIRED, False, 1.0),
        DemandBasis(CHILD, 8.0, REQUIRED, True, 1.0),
    ]
    granted = _allocate((CHILD, SUB, SUB), (HEAD, NORM, NORM))
    head, child = allocation_targets(granted, bases, baseline_config.needs)  # ordre des bases
    assert head.person_id == HEAD and head.amounts[NeedKind.FOOD] == q(1000)
    assert child.amounts[NeedKind.FOOD] == q(600) and child.amounts[NeedKind.OTHER] == q(300)
    assert child.amounts[NeedKind.EDUCATION] == q(200)  # à hauteur de l'exigence
    # le vital est fixé par l'exigence, pas par le niveau accordé ; l'enfant malade y ajoute
    # la santé
    assert head.vital == {NeedKind.FOOD: q(600)}
    assert child.vital == {NeedKind.FOOD: q(600), NeedKind.HEALTH: q(100)}


# --- TEMPS 2 : execute_allocate

PARAMS = AllocationParams(0.05, 0.1, 0.05)
SMALL = {NeedKind.FOOD: q(300), NeedKind.OTHER: q(100)}


def _ledger(*, cash: int, assets: int, debt: int = 0) -> Ledger:
    ledger = Ledger()
    ledger.register_members(H, list(MEMBERS))
    post_opening_household(ledger, H, cash=q(cash), assets=q(assets), debt=q(debt))
    return ledger


BASES = {
    HEAD: DemandBasis(HEAD, 48.0, SMALL, False, 1.0),
    CHILD: DemandBasis(CHILD, 8.0, SMALL, False, 1.0),
}


def _requests(needs: Needs, *members: str) -> list[DemandRecord]:
    return [execute_demand(DEMANDED[m], BASES[m], needs) for m in members]


def _execute(
    ledger: Ledger,
    action: AllocationAction,
    needs: Needs,
    *,
    housing: int,
    credit_limit: int = 0,
    emitter: str = HEAD,
) -> executor.AllocationOutcome:
    finances = executor.household_finances(ledger, 0, H, arrears=q(0), credit_limit=q(credit_limit))
    return execute_allocate(
        ledger,
        0,
        H,
        action,
        emitter=emitter,
        head_id=HEAD,
        members=MEMBERS,
        requests=_requests(needs, *MEMBERS),
        finances=finances,
        housing=q(housing),
        needs=needs,
        params=PARAMS,
    )


# --- TEMPS 1.5 : execute_demand


def test_a_demand_is_translated_without_writing(baseline_config: SimulationConfig) -> None:
    needs = baseline_config.needs
    record = execute_demand(DEMANDED[CHILD], BASES[CHILD], needs)
    assert record.person_id == CHILD and record.action == DEMANDED[CHILD]
    assert record.demand == member_demand(BASES[CHILD], ASP, SUB, needs)


def test_the_demanded_levels_scale_the_amounts(baseline_config: SimulationConfig) -> None:
    needs = baseline_config.needs
    by_level = {
        level: execute_demand(
            DemandAction(kind="demand", food=level, other=level), BASES[HEAD], needs
        )
        for level in (SUB, NORM, ASP)
    }
    totals = [by_level[level].demand.total for level in (SUB, NORM, ASP)]
    assert totals[0] < totals[1] < totals[2]


def test_a_refused_action_writes_nothing(baseline_config: SimulationConfig) -> None:
    ledger = _ledger(cash=1000, assets=0)
    before = len(ledger.all_entries())
    outcome = _execute(ledger, AS_DEMANDED, baseline_config.needs, housing=100, emitter=CHILD)
    assert outcome.month is None and outcome.refusals[0].code is RefusalCode.NOT_AUTHORIZED
    assert len(ledger.all_entries()) == before


@pytest.mark.parametrize(
    "requested",
    [(HEAD,), (HEAD, CHILD, CHILD)],
    ids=["un membre sans demande", "une demande en double"],
)
def test_requests_must_match_the_household(
    baseline_config: SimulationConfig, requested: tuple[str, ...]
) -> None:
    ledger = _ledger(cash=1000, assets=0)
    needs = baseline_config.needs
    with pytest.raises(AllocationError, match="demandes"):
        execute_allocate(
            ledger,
            0,
            H,
            AS_DEMANDED,
            emitter=HEAD,
            head_id=HEAD,
            members=MEMBERS,
            requests=_requests(needs, *requested),
            finances=executor.household_finances(ledger, 0, H, arrears=q(0), credit_limit=q(0)),
            housing=q(0),
            needs=needs,
            params=PARAMS,
        )


def test_allocation_writes_housing_then_the_plan(baseline_config: SimulationConfig) -> None:
    """Trésorerie 100, actifs 1 000, logement 200 ; vitaux 180 et 180 (φ_sub·r_ALIM)."""
    ledger = _ledger(cash=100, assets=1000)
    outcome = _execute(ledger, AS_DEMANDED, baseline_config.needs, housing=200)
    assert outcome.refusals == ()
    categories = [e.category for e in ledger.entries(0)]
    assert categories == [
        FlowCategory.SAVING_WITHDRAWAL,  # F_house : 200 − 100 de trésorerie
        FlowCategory.HOUSING_CHARGE,
        FlowCategory.SAVING_WITHDRAWAL,  # le vital seul mobilise les actifs (J53)
        FlowCategory.ALLOCATION,
        FlowCategory.ALLOCATION,
    ]
    assert ledger.balance(CASH) == 0


def test_requests_are_matched_by_member_not_by_position(baseline_config: SimulationConfig) -> None:
    """J70 : l'exécuteur retrouve chaque demande par identifiant ; l'ordre des virements est
    celui de la composition du foyer."""
    needs = baseline_config.needs
    written = []
    for requested in (MEMBERS, MEMBERS[::-1]):
        ledger = _ledger(cash=5000, assets=0)
        finances = executor.household_finances(ledger, 0, H, arrears=q(0), credit_limit=q(0))
        outcome = execute_allocate(
            ledger,
            0,
            H,
            AS_DEMANDED,
            emitter=HEAD,
            head_id=HEAD,
            members=MEMBERS,
            requests=_requests(needs, *requested),
            finances=finances,
            housing=q(200),
            needs=needs,
            params=PARAMS,
        )
        assert outcome.month is not None
        written.append((outcome.month, ledger.entries(0)))
    assert written[0] == written[1]
    transfers = [e.dst.owner for e in written[0][1] if e.category is FlowCategory.ALLOCATION]
    assert transfers == list(MEMBERS)


def test_allocation_order_with_service_extra_repayment_and_reserve(
    baseline_config: SimulationConfig,
) -> None:
    """Trésorerie 2 000, dette 1 000, logement 200 : vital 360 → service 50 → supplémentaire
    0,05·950 = 47,50 → réserve 0,1·1 800 = 180 → reste 460 ; il reste 702,50."""
    ledger = _ledger(cash=2000, assets=0, debt=1000)
    combined = TieredStructure(
        tiering="tiers",
        education=EducationOwnTier(placement="own_tier", priority="younger_first", borrow=False),
        extra_repayment=True,
        savings_reserve=True,
    )
    action = _allocate((HEAD, NORM, NORM), (CHILD, ASP, SUB), structure=combined)
    outcome = _execute(ledger, action, baseline_config.needs, housing=200, credit_limit=5000)
    assert outcome.month is not None
    assert [(e.category, e.amount) for e in ledger.entries(0)] == [
        (FlowCategory.HOUSING_CHARGE, q(200)),
        (FlowCategory.DEBT_REPAYMENT, q("97.50")),  # service, puis supplémentaire
        (FlowCategory.ALLOCATION, q(400)),
        (FlowCategory.ALLOCATION, q(420)),
        (FlowCategory.SAVING_DEPOSIT, q(180)),
    ]
    assert ledger.balance(CASH) == q("702.50") == outcome.month.plan.cash_left


def test_allocation_order_when_housing_and_vital_are_borrowed(
    baseline_config: SimulationConfig,
) -> None:
    """Ni trésorerie ni actifs : ``F_house`` puis le vital empruntés ; le service dû (5) reste
    impayé et passe en arriérés."""
    ledger = _ledger(cash=0, assets=0)
    outcome = _execute(ledger, AS_DEMANDED, baseline_config.needs, housing=100, credit_limit=5000)
    assert outcome.month is not None
    assert [(e.category, e.amount) for e in ledger.entries(0)] == [
        (FlowCategory.BORROWING, q(100)),
        (FlowCategory.HOUSING_CHARGE, q(100)),
        (FlowCategory.BORROWING, q(360)),
        (FlowCategory.ALLOCATION, q(180)),
        (FlowCategory.ALLOCATION, q(180)),
    ]
    assert outcome.month.arrears == q(5)


def _month(plan: AllocationPlan) -> MonthAllocation:
    return MonthAllocation(HousingClaim(q(0), q(0), q(0)), q(0), plan, q(0), q(0), q(0))


def test_shares_for_non_members_are_an_error() -> None:
    """Garde interne : un plan ne peut pas s'écarter du Ledger."""
    ledger = _ledger(cash=100, assets=0)
    plan = AllocationPlan(grants={"h0002-p0": {NeedKind.FOOD: q(10)}})
    with pytest.raises(AllocationError, match="non-membres"):
        executor._write_allocation(ledger, 0, H, _month(plan), list(MEMBERS))


# --- TEMPS 3 : consommation et clôture financière


def test_consumption_spends_grants_tops_up_from_purse_and_returns_the_rest() -> None:
    ledger = _ledger(cash=1000, assets=0)
    plan = AllocationPlan(grants={HEAD: {NeedKind.FOOD: q(300)}, CHILD: {}})
    executor._write_allocation(ledger, 0, H, _month(plan), list(MEMBERS))
    accrue_labor_income(ledger, 0, H, CHILD, q(50))
    encash(ledger, 0, H, CHILD, 0.0)  # 50 dans la bourse de l'enfant
    demands = [
        MemberDemand(HEAD, 48.0, {NeedKind.FOOD: q(300)}, {}),
        MemberDemand(CHILD, 8.0, {NeedKind.OTHER: q(80)}, {}),
    ]
    realised = executor.execute_consumption(ledger, 0, H, plan, demands, student_min_repayment=0.02)
    assert realised == {HEAD: {NeedKind.FOOD: q(300)}, CHILD: {NeedKind.OTHER: q(50)}}
    assert ledger.balance(AccountId(AccountKind.PURSE, CHILD)) == 0
    assert ledger.balance(AccountId(AccountKind.MEMBER, HEAD)) == 0
    assert ledger.balance(CASH) == q(700)


def test_close_finance_sweeps_only_cash_above_the_buffer(
    baseline_config: SimulationConfig,
) -> None:
    finance: Finance = baseline_config.economic_params.finance
    ledger = _ledger(cash=100, assets=0)
    executor.close_finance(ledger, 0, H, list(MEMBERS), finance=finance, reference_spending=q(500))
    assert len(ledger.entries(0)) == 0  # actifs et dettes nuls ; trésorerie sous le coussin
    executor.close_finance(ledger, 1, H, list(MEMBERS), finance=finance, reference_spending=q(10))
    buffer = q(Decimal(10) * Decimal(repr(finance.cash_buffer_months)))
    assert ledger.balance(CASH) == buffer
