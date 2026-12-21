"""Tests des types du noyau (02 §2–3)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.core.types import (
    MONEY_QUANTUM,
    NeedKind,
    RoleLabel,
    Status,
    household_of,
    make_household_id,
    make_person_id,
    q,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("1.005"), Decimal("1.00")),  # arrondi bancaire
        (Decimal("1.015"), Decimal("1.02")),
        ("2.5", Decimal("2.50")),
        (3, Decimal("3.00")),
        (0.1 + 0.2, Decimal("0.30")),
        (-1.236, Decimal("-1.24")),
    ],
)
def test_q_quantizes_half_even(value: Decimal | str | int | float, expected: Decimal) -> None:
    result = q(value)
    assert result == expected
    assert result.as_tuple().exponent == MONEY_QUANTUM.as_tuple().exponent


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "-inf", "abc"])
def test_q_refuses_non_finite(value: float | str) -> None:
    with pytest.raises(ValueError):
        q(value)


def test_identifiers_format() -> None:
    hid = make_household_id(7)
    assert hid == "h0007"
    assert make_person_id(hid, 3) == "h0007-p3"


@given(household=st.integers(min_value=0, max_value=10**6), person=st.integers(min_value=0))
def test_household_of_inverts_make_person_id(household: int, person: int) -> None:
    hid = make_household_id(household)
    assert household_of(make_person_id(hid, person)) == hid


@pytest.mark.parametrize("person_id", ["x-p", "h0000-p1-p2", "h0000", "h00-p1", "h0000-p", ""])
def test_household_of_refuses_malformed_identifiers(person_id: str) -> None:
    with pytest.raises(ValueError, match="identifiant de personne invalide"):
        household_of(person_id)


def test_identifiers_refuse_negative_index() -> None:
    with pytest.raises(ValueError):
        make_household_id(-1)
    with pytest.raises(ValueError):
        make_person_id("h0001", -1)


def test_role_labels_cover_the_stylized_household_and_others() -> None:
    assert {r.value for r in RoleLabel} == {
        "father",
        "mother",
        "eldest",
        "adolescent",
        "child",
        "baby",
        "other",
    }


def test_need_categories_follow_sm4() -> None:
    # ALIM, SANTÉ, EDUC, AUTRES ; le logement est une charge fixe du foyer, pas un besoin.
    assert [k.value for k in NeedKind] == ["food", "health", "education", "other"]


def test_eight_activity_statuses() -> None:
    assert len(Status) == 8


@pytest.mark.parametrize("value", [True, False, "1e30", 1e30])
def test_q_refuses_bool_and_out_of_precision(value: object) -> None:
    with pytest.raises(ValueError):
        q(value)  # type: ignore[arg-type]
