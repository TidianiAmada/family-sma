"""Consommation publique en nature ``Cg`` (ODD v1.0 SM14, J78) : montants par personne, puis
écriture de l'ÉTAT vers le MARCHÉ, au bénéfice de la personne, sans toucher au foyer."""

import pytest

from family_abm.config.schemas import PublicInKind
from family_abm.core.types import NeedKind, q
from family_abm.world import executor
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.environment import public_inkind
from family_abm.world.ledger import Ledger

PARAMS = PublicInKind(
    education_by_age=((6.0, 100.0), (12.0, 200.0), (19.0, 900.0)), health_per_capita=10.0
)
H, PUPIL = "h0001", "h0001-p3"


@pytest.mark.parametrize(
    ("age", "education"),
    [(5.9, q(0)), (6.0, q(100)), (11.9, q(100)), (12.0, q(200)), (18.5, q(200)), (19.0, q(900))],
)
def test_education_follows_the_level_of_the_age_when_enrolled(
    age: float, education: object
) -> None:
    amounts = public_inkind(age, enrolled=True, params=PARAMS, price_index=1.0)
    assert amounts == {NeedKind.HEALTH: q(10), NeedKind.EDUCATION: education}


def test_without_enrolment_only_health_is_provided() -> None:
    assert public_inkind(40.0, enrolled=False, params=PARAMS, price_index=1.0) == {
        NeedKind.HEALTH: q(10)
    }


def test_amounts_are_at_the_prices_of_the_step_to_the_cent() -> None:
    amounts = public_inkind(8.0, enrolled=True, params=PARAMS, price_index=1.0333)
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
        PublicInKind(education_by_age=((12.0, 1.0), (6.0, 1.0)), health_per_capita=1.0)
