"""Règle d'imputation ONU, calculée en parallèle de la mesure comportementale (T-012, 10 §11.3)."""

from decimal import Decimal

import pytest
from tests.unit.test_attribution import trace_records

from family_abm.core.errors import NTAError
from family_abm.core.types import NeedKind, q
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.nta.accounts import HouseholdComposition, household_measure
from family_abm.nta.imputation import impute

D = Decimal
H = "h0000"
HEAD, CHILD = f"{H}-p0", f"{H}-p1"
MARKET = AccountId(AccountKind.MARKET, None)
POT = AccountId(AccountKind.HOUSEHOLD_POT, H)
GOV = AccountId(AccountKind.GOV, None)
EMPLOYER = AccountId(AccountKind.EMPLOYER, None)


def wallet(person: str) -> AccountId:
    return AccountId(AccountKind.PERSON_WALLET, person)


def test_trace_imputation_to_the_cent() -> None:
    _, records = trace_records()
    imputed = {p: r.tau_net_imputed for p, r in records.items()}
    assert imputed == {
        "h0000-p0": D("-177967.74"),
        "h0000-p1": D("-43483.87"),
        "h0000-p2": D("92516.13"),
        "h0000-p3": D("61516.13"),
        "h0000-p4": D("40709.68"),
        "h0000-p5": D("26709.67"),
    }
    assert sum(imputed.values()) == 0  # INV-11
    gaps = {p: r.tau_gap for p, r in records.items()}
    assert gaps["h0000-p0"] == D("10000.00")
    assert gaps["h0000-p1"] == D("-10000.00")
    assert all(gaps[f"{H}-p{i}"] == 0 for i in (2, 3, 4, 5))


def test_non_head_keeps_personal_saving_and_disposable_income() -> None:
    ledger = Ledger()
    entries = [
        ledger.post(0, H, EMPLOYER, wallet(CHILD), q(1000), FlowCategory.LABOR_INCOME),
        ledger.post(0, H, wallet(CHILD), GOV, q(100), FlowCategory.TAX),
        ledger.post(0, H, GOV, wallet(CHILD), q(50), FlowCategory.PUBLIC_CASH_TRANSFER),
        ledger.post(
            0,
            H,
            wallet(CHILD),
            MARKET,
            q(200),
            FlowCategory.PRIVATE_CONSUMPTION,
            need=NeedKind.FOOD,
            beneficiary=CHILD,
        ),
    ]
    delta = {HEAD: D(0), CHILD: D(750)}
    # 200 + 750 − (1000 − 100 + 50) = 0 : la personne se finance seule, rien n'est imputé.
    assert impute(entries, delta, [HEAD, CHILD], HEAD) == {HEAD: D(0), CHILD: D(0)}


def test_head_must_be_a_member() -> None:
    with pytest.raises(NTAError, match="h0000-p9"):
        impute([], {HEAD: D(0)}, [HEAD], "h0000-p9")


def test_malformed_entries_are_refused() -> None:
    no_beneficiary = LedgerEntry(
        3, 0, H, POT, MARKET, q(10), FlowCategory.PRIVATE_CONSUMPTION, NeedKind.FOOD, None
    )
    with pytest.raises(NTAError, match="sans bénéficiaire"):
        impute([no_beneficiary], {HEAD: D(0)}, [HEAD], HEAD)
    stranger = LedgerEntry(4, 0, H, EMPLOYER, wallet(CHILD), q(10), FlowCategory.LABOR_INCOME)
    with pytest.raises(NTAError, match=CHILD):
        impute([stranger], {HEAD: D(0)}, [HEAD], HEAD)


def test_sole_owner_head_with_sole_income_matches_behavioural_measure() -> None:
    """Fiche 5 (TEST) : ω_head = 1 et seul le chef a un revenu ⇒ les deux mesures coïncident."""
    ledger = Ledger()
    opening = ledger.balances_snapshot()
    entries = [
        ledger.post(0, H, EMPLOYER, wallet(HEAD), q(1000), FlowCategory.LABOR_INCOME),
        ledger.post(0, H, wallet(HEAD), POT, q(800), FlowCategory.POOLING),
        ledger.post(
            0,
            H,
            POT,
            MARKET,
            q(300),
            FlowCategory.PRIVATE_CONSUMPTION,
            need=NeedKind.FOOD,
            beneficiary=CHILD,
        ),
        ledger.post(
            0,
            H,
            POT,
            MARKET,
            q(400),
            FlowCategory.PRIVATE_CONSUMPTION,
            need=NeedKind.FOOD,
            beneficiary=HEAD,
        ),
    ]
    composition = HouseholdComposition(
        household_id=H,
        members=(HEAD, CHILD),
        ownership={HEAD: 1.0, CHILD: 0.0},
        head_id=HEAD,
        ages={HEAD: 40.0, CHILD: 5.0},
    )
    records, _ = household_measure(
        0, composition, entries, opening, ledger.balances_snapshot(), impute
    )
    assert [r.tau_gap for r in records] == [0, 0]
    assert [r.tau_net_behav for r in records] == [D(-300), D(300)]
    assert all(r.residual == 0 for r in records)
