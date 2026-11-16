"""Santé et capacité de travail (SM2 chocs, SM3 dynamique)."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.config.schemas import HealthParams, SimulationConfig
from family_abm.economy import health

ROOT = Path(__file__).resolve().parents[2]
SHARE = st.floats(min_value=0, max_value=1, allow_nan=False)


@pytest.fixture(scope="module")
def params(baseline_config: SimulationConfig) -> HealthParams:
    return baseline_config.economic_params.health


def _update(
    params: HealthParams,
    level: float,
    *,
    sick: bool = False,
    severity: float = 0.0,
    new_episode: bool = False,
    treated: bool = False,
    food_satisfaction: float | None = None,
    recovery: float = 0.999,
) -> health.HealthUpdate:
    return health.update_health(
        level,
        sick=sick,
        severity=severity,
        new_episode=new_episode,
        age_years=30.0,
        treated=treated,
        food_satisfaction=food_satisfaction,
        subsistence_share=0.6,
        params=params,
        recovery=recovery,
    )


def test_reference_health_declines_after_fifty(params: HealthParams) -> None:
    assert health.reference_health(40, params) == 1.0
    assert health.reference_health(70, params) == pytest.approx(0.8)
    assert health.reference_health(200, params) == 0.0


@pytest.mark.parametrize(
    ("age", "profile"), [(10, 0.0), (15, 0.5), (16.5, 0.75), (40, 1.0), (65, 0.65), (90, 0.3)]
)
def test_work_capacity_is_health_times_age_profile(
    params: HealthParams, age: float, profile: float
) -> None:
    assert health.work_capacity(0.8, age, params) == pytest.approx(0.8 * profile)


def test_onset_follows_age_probability_and_severity_range(params: HealthParams) -> None:
    assert health.draw_onset(False, 1.0, params, onset=0.06, severity=0.5) is None
    onset = health.draw_onset(False, 1.0, params, onset=0.0599, severity=0.5)
    assert onset is not None
    assert onset.sick and onset.severity == pytest.approx(0.5)  # 0,2 + 0,5 × 0,6
    assert health.draw_onset(False, 30.0, params, onset=0.0599, severity=0.5) is None  # 0,02
    assert health.draw_onset(True, 1.0, params, onset=0.0, severity=0.5) is None  # déjà malade


@given(SHARE)
def test_severity_stays_in_configured_range(params: HealthParams, severity: float) -> None:
    onset = health.draw_onset(False, 30.0, params, onset=0.0, severity=severity)
    assert onset is not None
    assert 0 < params.severity.low <= onset.severity <= params.severity.high


def test_care_is_spending_beyond_routine_at_current_prices(params: HealthParams) -> None:
    """J51 : soigné si x_SANTÉ − r_routine·P ≥ c_care·severity·P."""
    routine = Decimal("3000.00")
    needed = Decimal("20000.00")  # 40 000 × 0,5

    def treated(spent: Decimal, price: float = 1.0, routine_paid: Decimal = routine) -> bool:
        return health.is_treated(
            spent, routine=routine_paid, severity=0.5, care_cost=params.care_cost, price_index=price
        )

    assert treated(routine + needed)
    assert not treated(routine + needed - Decimal("0.01"))
    assert not treated(needed)  # la routine ne compte pas comme soin
    assert not treated(routine + needed, price=1.1, routine_paid=Decimal("3300.00"))
    assert treated(
        Decimal("3300.00") + Decimal("22000.00"), price=1.1, routine_paid=Decimal("3300.00")
    )


def test_healthy_person_converges_to_reference(params: HealthParams) -> None:
    update = _update(params, 0.5)
    assert update.health == pytest.approx(0.55)
    assert (update.sick, update.recovered) == (False, False)


def test_new_episode_is_not_evaluated_in_its_first_month(params: HealthParams) -> None:
    update = _update(params, 0.9, sick=True, severity=0.5, new_episode=True, recovery=0.0)
    assert update == health.HealthUpdate(0.9, True, False)


def test_treated_episode_heals_toward_reference(params: HealthParams) -> None:
    healed = _update(params, 0.6, sick=True, severity=0.5, treated=True, recovery=0.69)
    assert healed.health == pytest.approx(0.72)  # 0,6 + 0,3 × (1 − 0,6)
    assert (healed.sick, healed.recovered) == (False, True)
    still = _update(params, 0.6, sick=True, severity=0.5, treated=True, recovery=0.7)
    assert (still.sick, still.recovered) == (True, False)


def test_untreated_episode_degrades_health(params: HealthParams) -> None:
    update = _update(params, 0.6, sick=True, severity=0.5, recovery=0.29)
    assert update.health == pytest.approx(0.575)  # 0,6 − 0,05 × 0,5
    assert (update.sick, update.recovered) == (False, True)
    assert _update(params, 0.6, sick=True, severity=0.5, recovery=0.3).sick


def test_malnutrition_below_subsistence_degrades_health(params: HealthParams) -> None:
    assert _update(params, 1.0, food_satisfaction=0.6).health == 1.0
    assert _update(params, 1.0, food_satisfaction=0.2).health == pytest.approx(1.0 - 0.1 * 0.4)


def test_health_is_bounded(params: HealthParams) -> None:
    assert _update(params, 0.01, sick=True, severity=0.8, food_satisfaction=0.0).health == 0.0


def test_monthly_onset_probability_stays_below_ehcvm_morbidity(params: HealthParams) -> None:
    """J5, J38 (5) : un épisode coûteux est un sous-ensemble des maladies et blessures déclarées
    sur 30 jours ; la probabilité mensuelle de survenue ne dépasse cette part à aucun âge."""
    bound = json.loads(
        (ROOT / "data/processed/targets/ehcvm_morbidity_bound.json").read_text(encoding="utf-8")
    )["share_ill_or_injured_last_30_days"]
    assert max(p for _, p in params.p_sick_by_age) <= bound
