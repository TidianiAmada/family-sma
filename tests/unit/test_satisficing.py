"""Satisficing paramétré du témoin ``RuleMind`` (ODD v1.0 SM6 ; v2 SM21)."""

from collections.abc import Sequence

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.baseline.satisficing import (
    Criterion,
    DecisionProblem,
    EffectiveCognitiveProfile,
    aggregate,
    candidate_order,
    month_weights,
    satisfice,
)
from family_abm.cognition.maturation import ProfileValues
from family_abm.core.types import DecisionDomain

OPTIONS = ("a", "b", "c", "d")


def _problem(
    scores: dict[str, Sequence[float]],
    *,
    criteria: Sequence[Criterion] = (Criterion("c1", 0.5), Criterion("c2", 0.5)),
    status_quo: str | None = None,
    gratifying: tuple[str, ...] = ("d",),
    calls: list[str] | None = None,
) -> DecisionProblem[str]:
    def evaluate(option: str, months: int) -> list[Sequence[float]]:
        if calls is not None:
            calls.append(option)
        return [scores[option]] * months

    return DecisionProblem(
        domain=DecisionDomain.DEMAND,
        options=OPTIONS,
        label=str,
        criteria=criteria,
        evaluate=evaluate,
        most_gratifying=gratifying,
        status_quo=status_quo,
    )


def _profile(k: float = 4.0, h: float = 0.0, iota: float = 0.0) -> EffectiveCognitiveProfile:
    return EffectiveCognitiveProfile(max_alternatives=k, planning_horizon=h, impulsivity=iota)


FAILING = dict.fromkeys(OPTIONS, (0.0, 0.0))


def test_reactive_agent_evaluates_one_option_only() -> None:
    """K = 1, H = 0 : stimulus-réponse ; le statu quo est retenu même s'il échoue."""
    calls: list[str] = []
    decision = satisfice(
        _problem(FAILING, status_quo="b", calls=calls), _profile(k=1.0), np.random.default_rng(0)
    )
    assert (decision.label, decision.reason, calls) == ("b", "fallback", ["b"])


def test_impulsive_agent_puts_most_gratifying_right_after_status_quo() -> None:
    """J55 : l'impulsivité joue sur la recherche d'alternatives ; à K = 1, le statu quo tient."""
    rng = np.random.default_rng(0)
    assert satisfice(_problem(FAILING), _profile(k=1.0, iota=1.0), rng).label == "d"
    calls: list[str] = []
    decision = satisfice(
        _problem(FAILING, status_quo="b", calls=calls), _profile(k=2.0, iota=1.0), rng
    )
    assert calls == ["b", "d"] and decision.k == 2
    held = satisfice(_problem(FAILING, status_quo="b"), _profile(k=1.0, iota=1.0), rng)
    assert held.label == "b"


def test_equally_gratifying_options_follow_the_mixed_order() -> None:
    """Parmi des options également gratifiantes, la première dans l'ordre mélangé est prise :
    aucune n'est favorisée par sa place dans le catalogue (J55)."""
    seen = set()
    for seed in range(40):
        problem = _problem(FAILING, gratifying=("c", "d"))
        decision = satisfice(problem, _profile(k=1.0, iota=1.0), np.random.default_rng(seed))
        seen.add(decision.label)
    assert seen == {"c", "d"}


def test_first_satisfying_candidate_stops_the_search() -> None:
    scores = {**FAILING, "b": (0.6, 0.6), "c": (0.9, 0.9)}
    calls: list[str] = []
    order = candidate_order(_problem(scores), 0.0, np.random.default_rng(3))
    decision = satisfice(_problem(scores, calls=calls), _profile(), np.random.default_rng(3))
    first = next(o for o in order if o in {"b", "c"})
    assert decision.label == first and decision.reason == "threshold"
    assert calls == order[: order.index(first) + 1]


def test_rule_is_conjunctive() -> None:
    scores = {"a": (1.0, 0.4), "b": (0.4, 1.0), "c": (0.5, 0.5), "d": (0.0, 0.0)}
    decision = satisfice(_problem(scores), _profile(), np.random.default_rng(1))
    assert decision.label == "c"


def test_fallback_is_lexicographic() -> None:
    criteria = (Criterion("c1", 0.5), Criterion("c2", 0.5), Criterion("c3", 0.5))
    scores = {
        "a": (0.6, 0.0, 0.0),  # 1 critère passé
        "b": (0.4, 0.9, 0.9),  # 2 critères passés, c1 = 0,4
        "c": (0.45, 0.6, 0.6),  # 2 critères passés, c1 = 0,45 : meilleur sur c1
        "d": (0.0, 0.0, 0.0),
    }
    decision = satisfice(_problem(scores, criteria=criteria), _profile(), np.random.default_rng(2))
    assert (decision.label, decision.reason) == ("c", "fallback")
    assert len(decision.evaluated) == 4


def test_at_most_criterion_prefers_lower_values() -> None:
    criteria = (Criterion("debt", 1.0, at_most=True),)
    scores = {"a": (3.0,), "b": (2.0,), "c": (5.0,), "d": (4.0,)}
    decision = satisfice(_problem(scores, criteria=criteria), _profile(), np.random.default_rng(0))
    assert (decision.label, decision.reason) == ("b", "fallback")
    assert Criterion("debt", 1.0, at_most=True).passes(1.0)


def test_real_horizon_weights_the_last_month() -> None:
    """J40 : H = 2,5 ⇒ mois 0, 1, 2 en entier, mois 3 pondéré par 0,5."""
    assert month_weights(_profile(h=2.5)) == [1.0, 1.0, 1.0, 0.5]
    assert month_weights(_profile(h=0.0)) == [1.0]
    assert aggregate([[1.0], [1.0], [1.0], [4.0]], [1.0, 1.0, 1.0, 0.5]) == (5.0 / 3.5,)


def test_horizon_changes_the_evaluation() -> None:
    """Un critère qui se dégrade au fil des mois échoue pour un décideur prévoyant."""

    def evaluate(option: str, months: int) -> list[Sequence[float]]:
        return [(1.0 - 0.2 * h,) for h in range(months)]

    problem = DecisionProblem(
        "test", ("a",), str, (Criterion("c", 0.75),), evaluate, most_gratifying=("a",)
    )
    rng = np.random.default_rng(0)
    assert satisfice(problem, _profile(h=0.0), rng).reason == "threshold"
    assert satisfice(problem, _profile(h=3.0), rng).reason == "fallback"  # moyenne 0,7


@given(st.integers(0, 2**32 - 1))
def test_number_of_draws_does_not_depend_on_the_outcome(seed: int) -> None:
    """Nombres aléatoires communs : l'état du flux après la décision ne dépend que du domaine."""
    passing = dict.fromkeys(OPTIONS, (1.0, 1.0))
    states = []
    for scores in (passing, FAILING):
        rng = np.random.default_rng(seed)
        satisfice(_problem(scores), _profile(k=2.5, iota=0.5), rng)
        states.append(rng.random())
    assert states[0] == states[1]


def test_search_budget_is_rounded_stochastically() -> None:
    rng = np.random.default_rng(7)
    counts = [
        len(satisfice(_problem(FAILING), _profile(k=2.5), rng).evaluated) for _ in range(4000)
    ]
    assert set(counts) == {2, 3}
    assert np.mean(counts) == pytest.approx(2.5, abs=0.05)


def test_profile_comes_from_the_maturation_schedule(baseline_config: object) -> None:
    from family_abm.cognition.maturation import ProfileSchedule
    from family_abm.config.schemas import SimulationConfig

    assert isinstance(baseline_config, SimulationConfig)
    schedule = ProfileSchedule(baseline_config.profile_schedule, "v1")
    baby = EffectiveCognitiveProfile.from_profile(schedule.at(0.0))
    assert (baby.max_alternatives, baby.planning_horizon, baby.impulsivity) == (1.0, 0.0, 1.0)


@given(st.floats(0.0, 24.0))
def test_the_world_projects_the_months_the_witness_weighs(horizon: float) -> None:
    """J85 : le monde projette autant de mois que le témoin en pondère (J40)."""
    profile = ProfileValues(30.0, {"planning_horizon": horizon}, frozenset(), frozenset())
    assert profile.projected_months == len(month_weights(_profile(h=horizon)))


def test_an_undefined_horizon_projects_nothing() -> None:
    profile = ProfileValues(1.0, {"planning_horizon": None}, frozenset(), frozenset())
    with pytest.raises(ValueError, match="planning_horizon"):
        _ = profile.projected_months
