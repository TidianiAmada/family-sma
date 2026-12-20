"""Environnement économique : équation de gains, transitions d'emploi, pension, transferts (SM2)."""

import math
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.config.schemas import EconomicParams, SimulationConfig
from family_abm.core.types import Sector, Sex, Status
from family_abm.world import environment
from family_abm.world.environment import EmploymentChange, EmploymentDraw, TransferDraw

STAY = EmploymentDraw(transition=0.999, sector=0.5)  # aucune transition ne survient
ALWAYS = EmploymentDraw(transition=0.0, sector=0.0)  # toute transition survient ; secteur informel


@pytest.fixture(scope="module")
def params(baseline_config: SimulationConfig) -> EconomicParams:
    return baseline_config.economic_params


def test_experience_starts_after_schooling() -> None:
    assert environment.experience(48, 6, 6) == 36
    assert environment.experience(15, 13, 6) == 0  # jamais négative


def test_monthly_wage_follows_the_earnings_equation(params: EconomicParams) -> None:
    # père du §5.1 : 48 ans, 6 ans d'études, homme, informel ; exp = 36 (valeurs à la main)
    log_wage = 10.6 + 0.08 * 6 + 0.04 * 36 - 0.0006 * 36**2 - 0.5
    wage = environment.monthly_wage(48, 6, Sex.MALE, Sector.INFORMAL, params)
    assert wage == pytest.approx(Decimal(repr(math.exp(log_wage))), abs=Decimal("0.01"))
    assert wage == wage.quantize(Decimal("0.01"))


def test_women_and_informal_workers_earn_less_at_equal_profile(params: EconomicParams) -> None:
    def wage(sex: Sex, sector: Sector) -> Decimal:
        return environment.monthly_wage(40, 10, sex, sector, params)

    assert wage(Sex.FEMALE, Sector.FORMAL) < wage(Sex.MALE, Sector.FORMAL)
    assert wage(Sex.MALE, Sector.INFORMAL) < wage(Sex.MALE, Sector.FORMAL)


def test_wage_without_sector_is_an_error(params: EconomicParams) -> None:
    with pytest.raises(ValueError, match="sans secteur"):
        environment.monthly_wage(30, 6, Sex.MALE, Sector.NONE, params)


def test_labour_income_is_wage_times_hours_times_capacity() -> None:
    assert environment.labour_income(Decimal("100000.00"), 0.5, 0.8) == Decimal("40000.00")
    assert environment.labour_income(Decimal("100000.00"), 1.0, 0.0) == Decimal("0.00")


def test_employment_group_lookup(params: EconomicParams) -> None:
    group = environment.employment_group(Sex.FEMALE, 42, 3, params)
    assert (group.sex, group.employment_rate, group.informal_share) == (Sex.FEMALE, 0.5, 0.97)
    with pytest.raises(ValueError, match="aucun groupe"):
        environment.employment_group(Sex.MALE, 10, 2, params)


def test_finding_probability_is_the_stationary_flow(params: EconomicParams) -> None:
    group = environment.employment_group(Sex.MALE, 30, 13, params)  # e = 0,80, informel 0,70
    loss = 0.70 * 0.010 + 0.30 * 0.004
    assert environment.finding_probability(group, params) == pytest.approx(loss * 0.8 / 0.2)


def _next(
    params: EconomicParams,
    status: Status,
    sector: Sector,
    *,
    age_years: float = 30.0,
    searching: bool = True,
    draw: EmploymentDraw = STAY,
) -> EmploymentChange:
    return environment.next_employment(
        status,
        sector,
        sex=Sex.MALE,
        age_years=age_years,
        educ_years=13.0,
        searching=searching,
        params=params,
        draw=draw,
    )


def test_formal_worker_retires_at_legal_age(params: EconomicParams) -> None:
    change = _next(params, Status.EMPLOYED, Sector.FORMAL, age_years=60.0)
    assert (change.status, change.sector, change.event) == (
        Status.RETIRED,
        Sector.FORMAL,
        "retirement",
    )
    change = _next(params, Status.EMPLOYED, Sector.FORMAL, age_years=59.99)
    assert change.event is None


def test_informal_worker_does_not_retire_automatically(params: EconomicParams) -> None:
    change = _next(params, Status.EMPLOYED, Sector.INFORMAL, age_years=70.0)
    assert (change.status, change.event) == (Status.EMPLOYED, None)


def test_job_loss_follows_sector_rate(params: EconomicParams) -> None:
    below = EmploymentDraw(transition=0.0099, sector=0.5)
    assert _next(params, Status.EMPLOYED, Sector.INFORMAL, draw=below).event == "job_loss"
    assert _next(params, Status.EMPLOYED, Sector.FORMAL, draw=below).event is None
    lost = _next(params, Status.EMPLOYED, Sector.INFORMAL, draw=ALWAYS)
    assert (lost.status, lost.sector) == (Status.UNEMPLOYED, Sector.NONE)


def test_student_worker_losing_job_returns_to_studies(params: EconomicParams) -> None:
    lost = _next(params, Status.STUDENT_WORKER, Sector.INFORMAL, draw=ALWAYS)
    assert (lost.status, lost.sector, lost.event) == (Status.STUDENT, Sector.NONE, "job_loss")


def test_searching_unemployed_finds_a_job_with_drawn_sector(params: EconomicParams) -> None:
    found = _next(params, Status.UNEMPLOYED, Sector.NONE, draw=ALWAYS)
    assert (found.status, found.sector, found.event) == (
        Status.EMPLOYED,
        Sector.INFORMAL,
        "job_found",
    )
    formal = _next(params, Status.UNEMPLOYED, Sector.NONE, draw=EmploymentDraw(0.0, 0.999))
    assert formal.sector is Sector.FORMAL
    assert _next(params, Status.UNEMPLOYED, Sector.NONE).event is None  # tirage au-dessus


@pytest.mark.parametrize(
    ("status", "kwargs"),
    [
        (Status.UNEMPLOYED, {"searching": False}),
        (Status.UNEMPLOYED, {"age_years": 14.9}),
        (Status.PUPIL, {}),
        (Status.STUDENT, {}),
        (Status.INACTIVE, {}),
        (Status.TOO_YOUNG, {"age_years": 1.0}),
        (Status.RETIRED, {"age_years": 65.0}),
        (Status.STUDENT_WORKER, {}),  # travail de subsistance : rien à perdre (J79)
    ],
)
def test_other_statuses_do_not_change_at_step_zero(
    params: EconomicParams, status: Status, kwargs: dict[str, Any]
) -> None:
    change = _next(params, status, Sector.NONE, draw=ALWAYS, **kwargs)
    assert (change.status, change.event) == (status, None)


def test_pension_is_a_share_of_last_wage(params: EconomicParams) -> None:
    assert environment.pension(Decimal("200000.00"), params) == Decimal("100000.00")


def test_remittance_occurs_with_monthly_probability(params: EconomicParams) -> None:
    assert environment.remittance(params, TransferDraw(occurs=0.3, amount=0.0)) == 0
    assert environment.remittance(params, TransferDraw(occurs=0.29, amount=0.0)) == Decimal(
        "10000.00"
    )


@pytest.mark.parametrize(
    ("draw", "amount"),
    [(0.0, "10000.00"), (0.49, "10000.00"), (0.5, "25000.00"), (0.99, "50000.00")],
)
def test_remittance_amount_follows_the_weights(
    params: EconomicParams, draw: float, amount: str
) -> None:
    assert environment.remittance(params, TransferDraw(occurs=0.0, amount=draw)) == Decimal(amount)


def test_prices_are_constant_in_baseline(params: EconomicParams) -> None:
    assert environment.price_index(params) == 1.0


@given(
    st.sampled_from(list(Sex)),
    st.floats(min_value=15, max_value=120.99, allow_nan=False),
    st.floats(min_value=0, max_value=20, allow_nan=False),
)
def test_every_working_age_person_has_one_group(
    params: EconomicParams, sex: Sex, age: float, educ: float
) -> None:
    matches = [
        g
        for g in params.labour.groups
        if g.sex is sex and g.age[0] <= age < g.age[1] and g.educ_years[0] <= educ < g.educ_years[1]
    ]
    assert len(matches) == 1
    assert environment.employment_group(sex, age, educ, params) is matches[0]


@pytest.mark.parametrize(("p_monthly", "paid"), [(0.0, False), (1.0, True)])
def test_remittance_extreme_probabilities(
    params: EconomicParams, p_monthly: float, paid: bool
) -> None:
    remittances = params.remittances.model_copy(update={"p_monthly": p_monthly})
    variant = params.model_copy(update={"remittances": remittances})
    for occurs in (0.0, 0.5, 0.999999):
        amount = environment.remittance(variant, TransferDraw(occurs=occurs, amount=0.5))
        assert (amount > 0) is paid
