"""Profils NTA par âge et matrice annuelle des transferts (T-012, 10 §11.4, 04 §2.9–2.10)."""

from decimal import Decimal

import pytest

from family_abm.nta.measure import NTAStepRecord
from family_abm.nta.profiles import annual_transfer_matrix, nta_age_profile

D = Decimal


def record(
    step: int, person: str, age: float, *, cf: int = 0, cg: int = 0, yl: int = 0
) -> NTAStepRecord:
    zero = D(0)
    return NTAStepRecord(
        step=step,
        household_id="h0000",
        person_id=person,
        age_years=age,
        c=D(cf + cg),
        cf=D(cf),
        cf_paid=D(cf),
        cg=D(cg),
        yl=D(yl),
        lcd=D(cf + cg - yl),
        tau_in_intra=D(10),
        tau_out_intra=D(4),
        tau_in_pub=D(3),
        tau_out_pub=D(1),
        tau_in_inter=zero,
        tau_out_inter=D(2),
        ya=D(7),
        s=D(5),
        residual=zero,
        residual_imputed=zero,
        tau_net_behav=D(6),
        tau_net_imputed=D(-6),
        tau_gap=D(12),
    )


def test_annual_mean_per_head_by_integer_age() -> None:
    rows = nta_age_profile(
        [
            record(2, "a", 6.0, cf=50),  # lignes volontairement non triées par âge
            record(0, "a", 5.0, cf=100, cg=10),
            record(1, "a", 5.92, cf=200, cg=20, yl=60),
            record(1, "b", 5.5, cf=300),
        ]
    )
    assert [r.age for r in rows] == [5, 6]
    five = rows[0]
    assert five.person_years == pytest.approx(3 / 12)
    assert five.values["lcd"] == pytest.approx((630 - 60) * 12 / 3)
    assert five.values["cf"] == pytest.approx(600 * 12 / 3)
    assert five.values["cg"] == pytest.approx(30 * 12 / 3)
    assert five.values["c"] == pytest.approx(630 * 12 / 3)
    assert five.values["tau_net_intra"] == pytest.approx(6 * 12)
    assert five.values["tau_net_pub"] == pytest.approx(2 * 12)
    assert five.values["tau_net_inter"] == pytest.approx(-2 * 12)
    assert five.values["ya_minus_s"] == pytest.approx(2 * 12)
    assert five.values["tau_net_imputed"] == pytest.approx(-6 * 12)


def test_normalization_divides_by_mean_labor_income_of_ages_30_to_49() -> None:
    rows = nta_age_profile(
        [
            record(0, "a", 30.0, cf=100, yl=100),
            record(0, "b", 49.9, cf=100, yl=300),
            record(1, "b", 49.9, cf=100, yl=300),  # chaque âge pèse une fois
            record(0, "c", 50.0, yl=9000),  # hors de la tranche
            record(0, "d", 29.0, yl=9000),  # hors de la tranche
        ]
    )
    reference = (100 * 12 + 300 * 12) / 2
    by_age = {r.age: r for r in rows}
    assert by_age[30].normalized["cf"] == pytest.approx(100 * 12 / reference)
    assert by_age[50].normalized["yl"] == pytest.approx(9000 * 12 / reference)


@pytest.mark.parametrize("age,yl", [(10.0, 500), (40.0, 0)])
def test_normalized_columns_are_null_without_reference(age: float, yl: int) -> None:
    (row,) = nta_age_profile([record(0, "a", age, cf=100, yl=yl)])
    assert set(row.normalized) == set(row.values)
    assert all(value is None for value in row.normalized.values())


def test_empty_profile() -> None:
    assert nta_age_profile([]) == []


def test_annual_matrix_sums_months_by_simulated_year() -> None:
    rows = annual_transfer_matrix(
        [
            (0, "h0000", {("a", "b"): D("1.5")}),
            (11, "h0000", {("a", "b"): D("2.5"), ("b", "a"): D(1)}),
            (12, "h0000", {("a", "b"): D(7)}),
        ]
    )
    assert [(r.year, r.household_id, r.src_person, r.dst_person, r.amount) for r in rows] == [
        (0, "h0000", "a", "b", 4.0),
        (0, "h0000", "b", "a", 1.0),
        (1, "h0000", "a", "b", 7.0),
    ]
