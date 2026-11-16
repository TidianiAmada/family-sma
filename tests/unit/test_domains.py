"""Domaines de décision : demande de consommation et allocation du chef (SM6, SM10 ; J53)."""

from decimal import Decimal

import numpy as np
import pytest

from family_abm.config.schemas import Needs, SimulationConfig
from family_abm.core.types import NeedKind, Sector, Status, q
from family_abm.decision import domains
from family_abm.decision.domains import DemandLevel
from family_abm.decision.engine import EffectiveCognitiveProfile
from family_abm.decision.perception import Percept
from family_abm.decision.satisficing import SatisficingEngine
from family_abm.economy import allocation
from family_abm.economy.allocation import MemberDemand, Outlook, TemplateParams

F, OTHER, HEALTH = NeedKind.FOOD, NeedKind.OTHER, NeedKind.HEALTH
REQUIRED = {F: q(1000), OTHER: q(500), HEALTH: q(100)}
ASPIRATION = dict.fromkeys(NeedKind, 0.8)
ENGINE = SatisficingEngine()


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


def test_levels_scale_food_and_other_only(needs: Needs) -> None:
    assert domains.demand_amounts(DemandLevel.SUB, REQUIRED, needs) == {
        F: q(600),
        OTHER: q(300),
        HEALTH: q(100),
    }
    assert domains.demand_amounts(DemandLevel.ASP, REQUIRED, needs)[F] == q(1200)


def test_vital_part_is_subsistence_food_and_care_when_sick(needs: Needs) -> None:
    amounts = domains.demand_amounts(DemandLevel.NORM, REQUIRED, needs)
    assert domains.vital_part(amounts, REQUIRED, sick=False, config=needs) == {F: q(600)}
    sick = domains.vital_part(amounts, REQUIRED, sick=True, config=needs)
    assert sick == {F: q(600), HEALTH: q(100)}
    sub = domains.demand_amounts(DemandLevel.SUB, REQUIRED, needs)
    assert domains.vital_part(sub, REQUIRED, sick=False, config=needs)[F] == q(600)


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
        config=needs,
        status_quo=status_quo,
    )
    profile = EffectiveCognitiveProfile(max_alternatives=k, planning_horizon=0.0, impulsivity=0.0)
    return ENGINE.decide(problem, profile, np.random.default_rng(0)).label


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


def _outlook() -> Outlook:
    return Outlook(
        cash=q(5000),
        assets=q(0),
        debt=q(0),
        arrears=q(0),
        interest_due=q(0),
        credit_limit=q(10000),
        income=q(4000),
        housing=q(0),
        reference_spending=q(3000),
        debt_rate=0.01,
        asset_rate=0.0,
        min_repayment=0.05,
        cash_buffer_months=1.0,
    )


def test_allocation_criteria_follow_the_configured_order(
    baseline_config: SimulationConfig,
) -> None:
    settings = baseline_config.household.allocation
    demands = [MemberDemand("head", 40, REQUIRED, {F: q(600)})]
    problem = domains.allocation_problem(
        allocation.catalogue(settings.education_priorities),
        demands,
        outlook=_outlook(),
        params=TemplateParams(0.05, 0.1),
        head_id="head",
        head_requirements=REQUIRED,
        head_aspiration=ASPIRATION,
        settings=settings,
        status_quo=None,
    )
    assert [c.name for c in problem.criteria] == list(settings.criteria_order)
    assert problem.most_gratifying == (
        "G5/younger_first",
        "G5/eldest_first",
        "G5/proportional",
    )
    vital, schooling, debt, own, buffer = problem.evaluate(problem.options[0], 1)[0]
    assert (vital, schooling, debt, own) == (1.0, 1.0, 0.0, pytest.approx(0.2))
    assert buffer == pytest.approx((5000 - 1600) / 3000)
    reordered = settings.model_copy(
        update={"criteria_order": ("debt", "vital", "schooling", "own_needs", "buffer")}
    )
    problem = domains.allocation_problem(
        allocation.catalogue(settings.education_priorities),
        demands,
        outlook=_outlook(),
        params=TemplateParams(0.05, 0.1),
        head_id="head",
        head_requirements=REQUIRED,
        head_aspiration=ASPIRATION,
        settings=reordered,
        status_quo=None,
    )
    assert [c.name for c in problem.criteria][:2] == ["debt", "vital"]
