"""Domaines de décision du témoin : demande de consommation et allocation du chef (ODD v1.0
SM6, SM10 ; v2 SM21 ; J53)."""

from dataclasses import replace
from decimal import Decimal

import numpy as np
import pytest
from tests.conftest import REFERENCE_STRUCTURES

from family_abm.baseline import domains
from family_abm.baseline.satisficing import EffectiveCognitiveProfile, satisfice
from family_abm.config.schemas import HeadCriterion, Needs, SimulationConfig
from family_abm.core.types import NeedKind, Sector, Status, q
from family_abm.world.needs import level_menu
from family_abm.world.perception import MonthOutlook, OptionOutlook, Percept

F, OTHER, HEALTH = NeedKind.FOOD, NeedKind.OTHER, NeedKind.HEALTH
REQUIRED = {F: q(1000), OTHER: q(500), HEALTH: q(100)}
ASPIRATION = dict.fromkeys(NeedKind, 0.8)


@pytest.fixture(scope="module")
def needs(baseline_config: SimulationConfig) -> Needs:
    return baseline_config.needs


def _percept(
    *,
    age: float = 30.0,
    ratio: float = 1.0,
    budget: Decimal | None = None,
    tight: bool | None = None,
    sick: bool = False,
) -> Percept:
    return Percept(
        step=0,
        person_id="p",
        age_years=age,
        is_head=False,
        status=Status.EMPLOYED,
        sector=Sector.INFORMAL,
        educ_years=6.0,
        enrolled=False,
        health=1.0,
        sick=sick,
        severity=0.0,
        work_capacity=1.0,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=ratio,
        requirements=REQUIRED,
        price_index=1.0,
        budget=budget,
        budget_tight=tight,
        household_debt=None,
    )


def test_restraint_cap_by_perception() -> None:
    """J53 : adulte ⇒ θ × trésorerie / n ; signal « serré » ⇒ θ × Σ r_k ; « normal » ⇒ aucun."""
    assert domains.restraint_cap(_percept(budget=q(6000)), 1.5, 6) == q(1500)
    assert domains.restraint_cap(_percept(age=15, tight=True), 1.2, 6) == q(1920)
    assert domains.restraint_cap(_percept(age=15, tight=False), 1.2, 6) is None
    assert domains.restraint_cap(_percept(age=8), None, 6) is None


def _decide(
    needs: Needs,
    percept: Percept,
    restraint: float | None,
    k: float = 3.0,
    status_quo: str = "norm",
) -> str:
    problem = domains.demand_problem(
        percept,
        aspiration=ASPIRATION,
        restraint=restraint,
        n_members=6,
        menu=level_menu(percept.requirements, needs),
        status_quo=status_quo,
    )
    profile = EffectiveCognitiveProfile(max_alternatives=k, planning_horizon=0.0, impulsivity=0.0)
    return satisfice(problem, profile, np.random.default_rng(0)).label


def test_baby_demands_its_requirement(needs: Needs) -> None:
    """Le bébé (K = 1, statu quo « norm ») émet une demande égale à son exigence (SM6)."""
    assert _decide(needs, _percept(age=1.0), None, k=1.0) == "norm"


def test_anticipated_rationing_leads_to_over_demand(needs: Needs) -> None:
    """ρ̂ = 0,7 : « norm » donne 0,7 < A = 0,8 ; « asp » donne min(1, 0,84) ≥ 0,8 (SM6)."""
    assert _decide(needs, _percept(ratio=0.7), None, k=3.0) == "asp"


def test_restraint_holds_back_over_demand(needs: Needs) -> None:
    """ρ̂ = 0,9 : « asp » et « norm » passent les besoins ; plafond 1,7 × 6 000 / 6 = 1 700 :
    « asp » (1 900) échoue à la retenue, « norm » (1 600) passe."""
    rationed = _percept(ratio=0.9, budget=q(6000))
    assert _decide(needs, rationed, 1.7, k=3.0, status_quo="asp") == "norm"
    assert _decide(needs, rationed, None, k=3.0, status_quo="asp") == "asp"


def test_fallback_favours_needs_over_restraint(needs: Needs) -> None:
    """Aucun niveau ne passe tout : le repli retient le plus de critères passés (SM6, 5.)."""
    rationed = _percept(ratio=0.7, budget=q(6000))
    assert _decide(needs, rationed, 1.0, k=3.0) == "asp"


def _option(option_id: str, *months: MonthOutlook) -> OptionOutlook:
    return OptionOutlook(option_id, REFERENCE_STRUCTURES[option_id], months)


MONTH = MonthOutlook(
    vital={"head": 1.0, "child": 0.9},
    schooling=0.5,
    debt_to_income=0.25,
    head_needs={F: 0.6, OTHER: 1.0},
    reserve_months=1.5,
)


def _preferences(config: SimulationConfig, *order: HeadCriterion) -> domains.HeadPreferences:
    preferences = domains.HeadPreferences.from_settings(config.household.allocation)
    return replace(preferences, criteria_order=order) if order else preferences


def test_allocation_criteria_follow_the_configured_order(
    baseline_config: SimulationConfig,
) -> None:
    """Le témoin lit les projections de la situation : C1 est le membre le moins couvert, C4 la
    plus faible marge du chef sur ses aspirations (J85)."""
    preferences = _preferences(baseline_config)
    options = [_option(option_id, MONTH) for option_id in REFERENCE_STRUCTURES]
    problem = domains.allocation_problem(
        options,
        where="h0000-p0 au pas 0",
        head_aspiration=ASPIRATION,
        preferences=preferences,
        status_quo=None,
    )
    assert [c.name for c in problem.criteria] == list(preferences.criteria_order)
    assert [problem.label(o) for o in problem.options] == list(REFERENCE_STRUCTURES)
    assert problem.most_gratifying == ("G5/younger_first", "G5/eldest_first", "G5/proportional")
    values = problem.evaluate(problem.options[0], 1)[0]
    assert values == [0.9, 0.5, 0.25, pytest.approx(0.6 - 0.8), 1.5]
    order: tuple[HeadCriterion, ...] = ("debt", "vital", "schooling", "own_needs", "buffer")
    problem = domains.allocation_problem(
        options,
        where="h0000-p0 au pas 0",
        head_aspiration=ASPIRATION,
        preferences=_preferences(baseline_config, *order),
        status_quo=None,
    )
    assert [c.name for c in problem.criteria] == list(order)
    assert problem.evaluate(problem.options[0], 1)[0][:2] == [0.25, 0.9]


def test_criteria_without_object_are_satisfied(baseline_config: SimulationConfig) -> None:
    """Aucune demande vitale, aucune exigence du chef : C1 et C4 passent d'office."""
    month = replace(MONTH, vital={}, head_needs={})
    problem = domains.allocation_problem(
        [_option("G1/younger_first", month)],
        where="h0000-p0 au pas 0",
        head_aspiration=ASPIRATION,
        preferences=_preferences(
            baseline_config, "vital", "own_needs", "schooling", "debt", "buffer"
        ),
        status_quo=None,
    )
    vital, own, *_ = zip(problem.criteria, problem.evaluate(problem.options[0], 1)[0], strict=True)
    assert vital[0].passes(vital[1]) and own[0].passes(own[1])
