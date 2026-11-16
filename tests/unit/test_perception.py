"""Perception bornée par l'âge et le rôle de chef (SM5)."""

from decimal import Decimal

import pytest

from family_abm.config.schemas import PerceptionAges, SimulationConfig
from family_abm.decision.perception import HouseholdView, household_signals

CASH, DEBT = Decimal("50000.00"), Decimal("10000.00")


@pytest.fixture(scope="module")
def ages(baseline_config: SimulationConfig) -> PerceptionAges:
    return baseline_config.profile_schedule.perception


def _view(coverage: float = 1.0) -> HouseholdView:
    return HouseholdView(cash=CASH, debt=DEBT, mean_coverage=coverage, head_id="h")


def test_young_children_perceive_nothing_of_the_budget(ages: PerceptionAges) -> None:
    assert household_signals(11.9, False, _view(0.1), ages) == (None, None, None)


def test_adolescents_get_a_tight_or_normal_signal(ages: PerceptionAges) -> None:
    assert household_signals(15, False, _view(0.89), ages) == (None, True, None)
    assert household_signals(15, False, _view(0.9), ages) == (None, False, None)


def test_adults_see_exact_budget_and_debt(ages: PerceptionAges) -> None:
    assert household_signals(18, False, _view(), ages) == (CASH, None, DEBT)


def test_head_sees_budget_and_debt_whatever_the_age(ages: PerceptionAges) -> None:
    assert household_signals(15, True, _view(), ages) == (CASH, None, DEBT)
