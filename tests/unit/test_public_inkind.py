"""Consommation publique en nature ``Cg`` (ODD v1.0 SM14, J78, J87) : montants par personne, puis
écriture de l'ÉTAT vers le MARCHÉ, au bénéfice de la personne, sans toucher au foyer."""

import pytest

from family_abm.config.schemas import PublicInKind
from family_abm.core.types import NeedKind, q
from family_abm.world import executor
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.environment import public_inkind
from family_abm.world.ledger import Ledger

PARAMS = PublicInKind(
    education_by_years=((0.0, 100.0), (6.0, 200.0), (13.0, 900.0)), health_per_capita=10.0
)
H, PUPIL = "h0001", "h0001-p3"


@pytest.mark.parametrize(
    ("educ_years", "education"),
    [(0.0, q(100)), (5.0, q(100)), (6.0, q(200)), (12.0, q(200)), (13.0, q(900)), (20.0, q(900))],
)
def test_education_follows_the_validated_years_when_enrolled(
    educ_years: float, education: object
) -> None:
    amounts = public_inkind(enrolled=True, educ_years=educ_years, params=PARAMS, price_index=1.0)
    assert amounts == {NeedKind.HEALTH: q(10), NeedKind.EDUCATION: education}


def test_without_enrolment_only_health_is_provided() -> None:
    assert public_inkind(enrolled=False, educ_years=6.0, params=PARAMS, price_index=1.0) == {
        NeedKind.HEALTH: q(10)
    }


def test_amounts_are_at_the_prices_of_the_step_to_the_cent() -> None:
    amounts = public_inkind(enrolled=True, educ_years=2.0, params=PARAMS, price_index=1.0333)
    assert amounts == {NeedKind.HEALTH: q("10.33"), NeedKind.EDUCATION: q("103.33")}


def test_public_services_go_from_the_state_to_the_market_for_the_person() -> None:
    ledger = Ledger()
    amounts = {NeedKind.EDUCATION: q(100), NeedKind.HEALTH: q(10), NeedKind.FOOD: q(0)}
    executor.provide_public_services(ledger, 0, H, PUPIL, amounts)
    entries = ledger.entries(0)
    assert [(e.need, e.amount) for e in entries] == [
        (NeedKind.HEALTH, q(10)),
        (NeedKind.EDUCATION, q(100)),
    ]  # ordre de NeedKind ; un montant nul n'écrit rien
    for entry in entries:
        assert (entry.src.kind, entry.dst.kind) == (AccountKind.STATE, AccountKind.MARKET)
        assert (entry.category, entry.beneficiary) == (FlowCategory.PUBLIC_INKIND, PUPIL)
    assert ledger.balance(AccountId(AccountKind.CASH, H)) == q(0)


def test_the_education_table_must_increase() -> None:
    with pytest.raises(ValueError, match="strictement croissantes"):
        PublicInKind(education_by_years=((0.0, 1.0), (6.0, 1.0), (6.0, 1.0)), health_per_capita=1.0)


def test_the_education_table_starts_at_zero_years() -> None:
    """Sans palier à 0, un élève de primaire n'aurait aucun coût public, sans erreur."""
    with pytest.raises(ValueError, match="premier palier à 6.0, attendu à 0"):
        PublicInKind(education_by_years=((6.0, 1.0), (13.0, 2.0)), health_per_capita=1.0)
