"""Propriétés du Ledger et de ses invariants (ODD SM13) : pour toute séquence d'écritures
valides dans un vrai modèle, les contrôles de production I1, I2, I6 et I7 passent (aucun faux
positif), et les signes des comptes internes sont respectés.

Les comptes sont amplement approvisionnés au pas 0 : le seul refus légitime restant est un
remboursement au-delà de la dette. Tout autre refus fait échouer le test.
"""

from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import load_config
from family_abm.core.errors import LedgerError
from family_abm.core.types import NeedKind, q
from family_abm.economy.accounts import (
    ALLOWED,
    LIABILITY_ACCOUNTS,
    OWN_ACCOUNT_SOURCES,
    PERSON_ACCOUNTS,
    AccountId,
    AccountKind,
    FlowCategory,
    is_internal,
)
from family_abm.model.family_model import FamilyModel

K = AccountKind
H = "h0000"
PEOPLE = ("h0000-p0", "h0000-p1", "h0000-p2")
CATEGORIES = [c for c in FlowCategory if c is not FlowCategory.OPENING_BALANCE]
FUNDING = q(1_000_000_000)  # ≫ 60 écritures × 500 000 FCFA au plus
CONFIG = load_config(CONFIG_DIR, {"horizon_months": 1})


def _owners(kind: AccountKind) -> tuple[str | None, ...]:
    if kind in PERSON_ACCOUNTS:
        return PEOPLE
    return (H,) if is_internal(kind) else (None,)


@st.composite
def postings(draw: st.DrawFn) -> tuple[AccountId, AccountId, FlowCategory, Decimal, str]:
    category = draw(st.sampled_from(CATEGORIES))
    src_kind, dst_kind = draw(st.sampled_from(sorted(ALLOWED[category])))
    src = AccountId(src_kind, draw(st.sampled_from(_owners(src_kind))))
    dst = AccountId(dst_kind, draw(st.sampled_from(_owners(dst_kind))))
    cents = draw(st.integers(min_value=1, max_value=50_000_000))
    return src, dst, category, Decimal(cents).scaleb(-2), draw(st.sampled_from(PEOPLE))


def _funded_model() -> FamilyModel:
    model = FamilyModel(CONFIG)
    ledger, cash = model.ledger, AccountId(K.CASH, H)
    ledger.post(0, H, AccountId(K.FINANCE, None), cash, FUNDING * 6, FlowCategory.ASSET_INCOME)
    for person in PEOPLE:
        receivable = AccountId(K.RECEIVABLE, person)
        ledger.post(
            0, H, AccountId(K.EMPLOYERS, None), receivable, FUNDING * 2, FlowCategory.LABOR_INCOME
        )
        ledger.post(0, H, receivable, AccountId(K.PURSE, person), FUNDING, FlowCategory.ENCASHMENT)
        ledger.post(0, H, cash, AccountId(K.MEMBER, person), FUNDING, FlowCategory.ALLOCATION)
    ledger.post(0, H, cash, AccountId(K.ASSETS, H), FUNDING, FlowCategory.SAVING_DEPOSIT)
    # plafond fixé par le TEMPS 2 en production (I7 : pas d'emprunt sans plafond) ; ici non
    # contraignant, les séquences testées étant valides par construction
    model.households[0].state.credit_limit = FUNDING * 10**6
    return model


@settings(max_examples=200, deadline=None)
@given(st.lists(postings(), max_size=60))
def test_production_checks_accept_every_valid_sequence(
    sequence: list[tuple[AccountId, AccountId, FlowCategory, Decimal, str]],
) -> None:
    model = _funded_model()
    ledger = model.ledger
    for src, dst, category, amount, person in sequence:
        beneficiary = src.owner if src.kind in OWN_ACCOUNT_SOURCES else person
        try:
            ledger.post(
                0, H, src, dst, q(amount), category, need=NeedKind.FOOD, beneficiary=beneficiary
            )
        except LedgerError as exc:
            assert category is FlowCategory.DEBT_REPAYMENT and "dette" in str(exc), exc
    model.invariants.after_close(0)  # I1, I2, I6, I7 de production : aucune violation
    for account, balance in ledger.balances_snapshot().items():
        if account.kind in LIABILITY_ACCOUNTS:
            assert balance <= 0
        elif is_internal(account.kind):
            assert balance >= 0
