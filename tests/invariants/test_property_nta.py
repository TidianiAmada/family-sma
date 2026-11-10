"""Identités NTA sur des flux de foyers aléatoires (10 §16, INV-04/05/06/11) — hypothesis."""

from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from family_abm.core.types import MONEY_QUANTUM, NeedKind, q
from family_abm.economy.accounts import OPENING_STEP, AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger
from family_abm.nta.accounts import HouseholdComposition, household_measure
from family_abm.nta.imputation import impute

H = "h0000"
PEOPLE = tuple(f"{H}-p{i}" for i in range(4))
FUNDS = q(100_000_000)
K = AccountKind
FC = FlowCategory
POT = AccountId(K.HOUSEHOLD_POT, H)
SAVINGS = AccountId(K.HOUSEHOLD_SAVINGS, H)
LOAN = AccountId(K.HOUSEHOLD_LOAN, H)
EMPLOYER, MARKET, GOV, BANK, OTHERS = (
    AccountId(kind, None) for kind in (K.EMPLOYER, K.MARKET, K.GOV, K.BANK, K.OTHER_HOUSEHOLDS)
)
OWNERSHIPS = [(1.0, 0.0), (0.5, 0.5), (0.25, 0.75), (0.3, 0.7)]


def wallet(index: int) -> AccountId:
    return AccountId(K.PERSON_WALLET, PEOPLE[index])


def flow(kind: int, person: int) -> tuple[AccountId, AccountId, FlowCategory]:
    me = wallet(person)
    return [
        (EMPLOYER, me, FC.LABOR_INCOME),
        (me, GOV, FC.TAX),
        (GOV, me, FC.PUBLIC_CASH_TRANSFER),
        (GOV, POT, FC.PUBLIC_CASH_TRANSFER),
        (GOV, MARKET, FC.PUBLIC_INKIND),
        (me, POT, FC.POOLING),
        (POT, me, FC.ALLOCATION_CASH),
        (POT, MARKET, FC.PRIVATE_CONSUMPTION),
        (me, MARKET, FC.PRIVATE_CONSUMPTION),
        (POT, SAVINGS, FC.SAVING_DEPOSIT),
        (SAVINGS, POT, FC.SAVING_WITHDRAWAL),
        (BANK, SAVINGS, FC.ASSET_INCOME),
        (LOAN, BANK, FC.INTEREST_ACCRUED),
        (LOAN, POT, FC.BORROWING),
        (POT, LOAN, FC.DEBT_REPAYMENT),
        (POT, OTHERS, FC.INTER_HOUSEHOLD_TRANSFER),
        (me, OTHERS, FC.INTER_HOUSEHOLD_TRANSFER),
        (OTHERS, POT, FC.INTER_HOUSEHOLD_TRANSFER),
        (OTHERS, me, FC.INTER_HOUSEHOLD_TRANSFER),
    ][kind]


OPERATIONS = st.lists(
    st.tuples(
        st.integers(min_value=0, max_value=18),
        st.integers(min_value=0, max_value=3),
        st.integers(min_value=0, max_value=3),
        st.integers(min_value=1, max_value=100_000_000),
    ),
    max_size=40,
)


@settings(max_examples=200, deadline=None)
@given(OPERATIONS, st.sampled_from(OWNERSHIPS), st.integers(min_value=0, max_value=3))
def test_identities_hold_for_random_flows(
    operations: list[tuple[int, int, int, int]],
    ownership: tuple[float, float],
    head: int,
) -> None:
    ledger = Ledger()
    ledger.post(OPENING_STEP, H, BANK, POT, FUNDS, FC.OPENING_BALANCE)
    ledger.post(OPENING_STEP, H, BANK, SAVINGS, FUNDS, FC.OPENING_BALANCE)
    ledger.post(OPENING_STEP, H, LOAN, BANK, FUNDS, FC.OPENING_BALANCE)
    opening = ledger.balances_snapshot()
    entries = [ledger.post(0, H, EMPLOYER, wallet(i), FUNDS, FC.LABOR_INCOME) for i in range(4)]
    for kind, person, beneficiary, cents in operations:
        src, dst, category = flow(kind, person)
        consumption = category in (FC.PRIVATE_CONSUMPTION, FC.PUBLIC_INKIND)
        entries.append(
            ledger.post(
                0,
                H,
                src,
                dst,
                q(Decimal(cents) * MONEY_QUANTUM),
                category,
                need=NeedKind.FOOD if consumption else None,
                beneficiary=PEOPLE[beneficiary] if consumption else None,
            )
        )
    composition = HouseholdComposition(
        household_id=H,
        members=PEOPLE,
        ownership={
            PEOPLE[0]: ownership[0],
            PEOPLE[1]: ownership[1],
            PEOPLE[2]: 0.0,
            PEOPLE[3]: 0.0,
        },
        head_id=PEOPLE[head],
        ages=dict.fromkeys(PEOPLE, 30.0),
    )
    records, matrix = household_measure(
        0, composition, entries, opening, ledger.balances_snapshot(), impute
    )
    epsilon = MONEY_QUANTUM
    assert all(abs(r.residual) <= epsilon for r in records)  # INV-04
    assert abs(sum(r.tau_net_behav for r in records)) <= epsilon  # INV-05
    assert all(amount > 0 and src != dst for (src, dst), amount in matrix.items())
    # INV-06 : la part en nature compense Cg et n'apparaît pas.
    cash_public = sum(r.tau_in_pub - r.cg - r.tau_out_pub for r in records)
    inter = sum(r.tau_in_inter - r.tau_out_inter for r in records)
    balance = sum(r.yl + r.ya - r.cf - r.s for r in records) + cash_public + inter
    assert abs(balance) <= epsilon
    assert abs(sum(r.tau_net_imputed for r in records)) <= epsilon  # INV-11
    assert all(r.tau_gap == r.tau_net_behav - r.tau_net_imputed for r in records)
    # Clôture budgétaire du chef : il finance les autres depuis son budget et les actifs du foyer.
    closing = ledger.balances_snapshot()
    assets = sum(
        closing.get(a, Decimal(0)) - opening.get(a, Decimal(0)) for a in (POT, SAVINGS, LOAN)
    )
    pot_cash = sum(
        e.amount for e in entries if e.category is FC.PUBLIC_CASH_TRANSFER and e.dst == POT
    )
    chief = records[head]
    head_wallet = wallet(head)
    head_cash = sum(
        e.amount for e in entries if e.category is FC.PUBLIC_CASH_TRANSFER and e.dst == head_wallet
    )
    expected = (
        chief.cf
        + closing.get(head_wallet, Decimal(0))
        - (chief.yl - chief.tau_out_pub + head_cash)
        + assets
        - pot_cash
        - sum(r.ya for r in records)
        - inter
    )
    assert abs(chief.tau_net_imputed - expected) <= epsilon
