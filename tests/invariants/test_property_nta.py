"""Propriétés de la mesure NTA (ODD v1.0 SM13–SM15 ; J49, J78) : pour tout foyer de 1 à 6
membres, chef placé n'importe où, âges quelconques, et toute suite d'écritures valides d'un
pas, couvrant toutes les règles de ``RULES`` :

- I3, I4 et I5 bouclent à ``ε`` près ;
- la matrice des transferts intra-ménage n'a que des montants positifs, et aucun flux
  intra-ménage n'est négatif ;
- la consommation payée mesurée redonne celle du Ledger ;
- la réallocation par les actifs que la règle impute au chef, ``D − S``, égale la somme
  observée ``Σ (Ya − S)`` du foyer.

Les comptes sont amplement approvisionnés au pas 0 ; le pas mesuré est le pas 1, où un compte
de passage peut rendre plus qu'il n'a reçu au pas (J49). Le seul refus légitime du Ledger est
un remboursement au-delà de la dette.
"""

from decimal import Decimal, localcontext

from hypothesis import given, settings
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import load_config
from family_abm.core.errors import LedgerError
from family_abm.core.types import NTA_CONTEXT, NeedKind, PersonId, q
from family_abm.nta.accounts import BENEFICIARY_RULES, RULES, HouseholdFacts, household_accounts
from family_abm.nta.imputation import impute
from family_abm.nta.invariants import check_nta, tolerance
from family_abm.nta.measure import imputation_inputs, measure_household
from family_abm.world.accounts import (
    HOUSEHOLD_ACCOUNTS,
    LIABILITY_ACCOUNTS,
    NEED_REQUIRED_CATEGORIES,
    PERSON_ACCOUNTS,
    AccountId,
    AccountKind,
    FlowCategory,
)
from family_abm.world.ledger import Ledger, LedgerEntry

K = AccountKind
H = "h0001"
FUNDING = q(1_000_000_000)  # ≫ 40 écritures × 500 000 FCFA au plus
CONVENTIONS = load_config(CONFIG_DIR, {"horizon_months": 1}).nta
TRIPLES = sorted(RULES)
PAID = frozenset({FlowCategory.PRIVATE_CONSUMPTION, FlowCategory.HOUSING_CHARGE})
type Posting = tuple[AccountId, AccountId, FlowCategory, Decimal, NeedKind | None, str | None]


def _account(kind: AccountKind, owner: str | None) -> AccountId:
    return AccountId(kind, owner)


def _fund(ledger: Ledger, people: list[PersonId]) -> None:
    """Pas 0 : trésorerie, actifs, créances, bourses et comptes de passage approvisionnés."""
    cash = _account(K.CASH, H)
    total = FUNDING * (len(people) + 2)
    ledger.post(0, H, _account(K.FINANCE, None), cash, total, FlowCategory.ASSET_INCOME)
    ledger.post(0, H, cash, _account(K.ASSETS, H), FUNDING, FlowCategory.SAVING_DEPOSIT)
    for person in people:
        receivable = _account(K.RECEIVABLE, person)
        employers = _account(K.EMPLOYERS, None)
        ledger.post(0, H, employers, receivable, FUNDING * 2, FlowCategory.LABOR_INCOME)
        purse = _account(K.PURSE, person)
        ledger.post(0, H, receivable, purse, FUNDING, FlowCategory.ENCASHMENT)
        member = _account(K.MEMBER, person)
        ledger.post(0, H, cash, member, FUNDING, FlowCategory.ALLOCATION)


@st.composite
def households(draw: st.DrawFn) -> tuple[list[PersonId], PersonId, list[float]]:
    size = draw(st.integers(min_value=1, max_value=6))
    people = [f"{H}-p{i}" for i in range(size)]
    head = people[draw(st.integers(min_value=0, max_value=size - 1))]
    ages = draw(st.lists(st.floats(0.0, 95.0), min_size=size, max_size=size))
    return people, head, ages


@st.composite
def postings(draw: st.DrawFn, people: list[PersonId]) -> Posting:
    category, src_kind, dst_kind = draw(st.sampled_from(TRIPLES))

    def owner(kind: AccountKind) -> str | None:
        if kind in PERSON_ACCOUNTS:
            return draw(st.sampled_from(people))
        return H if kind in HOUSEHOLD_ACCOUNTS else None

    src, dst = _account(src_kind, owner(src_kind)), _account(dst_kind, owner(dst_kind))
    beneficiary = None
    if RULES[category, src_kind, dst_kind] in BENEFICIARY_RULES:
        # la consommation, toujours sur un compte personnel, bénéficie à son titulaire
        own = category is FlowCategory.PRIVATE_CONSUMPTION
        beneficiary = src.owner if own else draw(st.sampled_from(people))
    need = draw(st.sampled_from(list(NeedKind))) if category in NEED_REQUIRED_CATEGORIES else None
    cents = draw(st.integers(min_value=1, max_value=50_000_000))
    return src, dst, category, Decimal(cents).scaleb(-2), need, beneficiary


def _step(ledger: Ledger, steps: list[Posting]) -> list[LedgerEntry]:
    for src, dst, category, amount, need, beneficiary in steps:
        try:
            ledger.post(1, H, src, dst, amount, category, need=need, beneficiary=beneficiary)
        except LedgerError:
            if dst.kind not in LIABILITY_ACCOUNTS:  # remboursement au-delà de la dette
                raise
    return list(ledger.entries(1))


@settings(deadline=None)
@given(data=st.data(), household=households())
def test_the_measure_closes_for_any_valid_step(
    data: st.DataObject, household: tuple[list[PersonId], PersonId, list[float]]
) -> None:
    people, head, ages = household
    ledger = Ledger()
    _fund(ledger, people)
    steps = data.draw(st.lists(postings(people), min_size=1, max_size=40))
    entries = _step(ledger, steps)
    facts = HouseholdFacts(H, head, dict(zip(people, ages, strict=True)))

    measure = measure_household(1, facts, entries, CONVENTIONS)
    check_nta(1, measure, entries)  # I3, I4, I5
    assert all(amount > 0 for amount in measure.transfers.values())
    assert all(r.tau_in_intra >= 0 and r.tau_out_intra >= 0 for r in measure.records)

    with localcontext(NTA_CONTEXT):
        epsilon = tolerance(entries)
        paid = sum((e.amount for e in entries if e.category in PAID), Decimal(0))
        assert abs(sum((r.cf_paid for r in measure.records), Decimal(0)) - paid) <= epsilon
        accounts = household_accounts(1, facts, entries, CONVENTIONS)
        imputed = {t.person_id: t for t in impute(head, imputation_inputs(accounts))}
        observed = sum((p.ya - p.s for p in accounts.persons), Decimal(0))
        assert abs(imputed[head].asset_reallocation - observed) <= epsilon
