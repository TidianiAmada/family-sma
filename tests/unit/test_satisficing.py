"""Satisficing paramétré du témoin ``RuleMind`` (ODD v1.0 SM6 ; v2 SM21 ; J88).

La liste d'options vient du monde, déjà ordonnée et coupée (``world.presentation``, testée dans
``test_presentation.py``) ; ces tests fixent ce que le témoin en fait.
"""

from collections.abc import Sequence

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.baseline.satisficing import (
    Criterion,
    DecisionProblem,
    aggregate,
    month_weights,
    satisfice,
)
from family_abm.cognition.maturation import ProfileValues
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain

OPTIONS = ("a", "b", "c", "d")


def _problem(
    scores: dict[str, Sequence[float]],
    *,
    options: Sequence[str] = OPTIONS,
    criteria: Sequence[Criterion] = (Criterion("c1", 0.5), Criterion("c2", 0.5)),
    calls: list[str] | None = None,
) -> DecisionProblem[str]:
    def evaluate(option: str, months: int) -> list[Sequence[float]]:
        if calls is not None:
            calls.append(option)
        return [scores[option]] * months

    return DecisionProblem(
        domain=DecisionDomain.DEMAND,
        options=options,
        label=str,
        criteria=criteria,
        evaluate=evaluate,
    )


FAILING = dict.fromkeys(OPTIONS, (0.0, 0.0))


def test_a_single_option_is_kept_even_if_it_fails() -> None:
    """K = 1, H = 0 : stimulus-réponse ; la seule option présentée, le statu quo, est retenue."""
    calls: list[str] = []
    decision = satisfice(_problem(FAILING, options=("b",), calls=calls), 0.0)
    assert (decision.label, decision.reason, calls) == ("b", "fallback", ["b"])


def test_a_problem_without_option_is_an_error() -> None:
    with pytest.raises(DecisionError, match="aucune option"):
        satisfice(_problem(FAILING, options=()), 0.0)


def test_the_first_satisfying_option_stops_the_search() -> None:
    """L'ordre de la liste décide entre deux options satisfaisantes ; les suivantes ne sont pas
    évaluées."""
    scores = {**FAILING, "b": (0.6, 0.6), "c": (0.9, 0.9)}
    for order, expected in ((("a", "b", "c", "d"), "b"), (("d", "c", "a", "b"), "c")):
        calls: list[str] = []
        decision = satisfice(_problem(scores, options=order, calls=calls), 0.0)
        assert (decision.label, decision.reason) == (expected, "threshold")
        assert calls == list(order[: order.index(expected) + 1])
        assert [e.label for e in decision.evaluated] == calls


def test_rule_is_conjunctive() -> None:
    scores = {"a": (1.0, 0.4), "b": (0.4, 1.0), "c": (0.5, 0.5), "d": (0.0, 0.0)}
    assert satisfice(_problem(scores), 0.0).label == "c"


def test_fallback_is_lexicographic() -> None:
    criteria = (Criterion("c1", 0.5), Criterion("c2", 0.5), Criterion("c3", 0.5))
    scores = {
        "a": (0.6, 0.0, 0.0),  # 1 critère passé
        "b": (0.4, 0.9, 0.9),  # 2 critères passés, c1 = 0,4
        "c": (0.45, 0.6, 0.6),  # 2 critères passés, c1 = 0,45 : meilleur sur c1
        "d": (0.0, 0.0, 0.0),
    }
    decision = satisfice(_problem(scores, criteria=criteria), 0.0)
    assert (decision.label, decision.reason) == ("c", "fallback")
    assert len(decision.evaluated) == 4


@given(st.permutations(OPTIONS))
def test_in_the_fallback_the_first_of_equals_wins(order: list[str]) -> None:
    """Ex aequo : la première de la liste, donc le statu quo, que le monde met en tête."""
    assert satisfice(_problem(FAILING, options=order), 0.0).label == order[0]


def test_at_most_criterion_prefers_lower_values() -> None:
    criteria = (Criterion("debt", 1.0, at_most=True),)
    scores = {"a": (3.0,), "b": (2.0,), "c": (5.0,), "d": (4.0,)}
    decision = satisfice(_problem(scores, criteria=criteria), 0.0)
    assert (decision.label, decision.reason) == ("b", "fallback")
    assert Criterion("debt", 1.0, at_most=True).passes(1.0)


def test_real_horizon_weights_the_last_month() -> None:
    """J40 : H = 2,5 ⇒ mois 0, 1, 2 en entier, mois 3 pondéré par 0,5."""
    assert month_weights(2.5) == [1.0, 1.0, 1.0, 0.5]
    assert month_weights(0.0) == [1.0]
    assert aggregate([[1.0], [1.0], [1.0], [4.0]], [1.0, 1.0, 1.0, 0.5]) == (5.0 / 3.5,)


def test_horizon_changes_the_evaluation() -> None:
    """Un critère qui se dégrade au fil des mois échoue pour un décideur prévoyant."""

    def evaluate(option: str, months: int) -> list[Sequence[float]]:
        return [(1.0 - 0.2 * h,) for h in range(months)]

    problem = DecisionProblem(DecisionDomain.DEMAND, ("a",), str, (Criterion("c", 0.75),), evaluate)
    assert satisfice(problem, 0.0).reason == "threshold"
    assert satisfice(problem, 3.0).reason == "fallback"  # moyenne 0,7


@given(st.floats(0.0, 24.0))
def test_the_world_projects_the_months_the_witness_weighs(horizon: float) -> None:
    """J85 : le monde projette autant de mois que le témoin en pondère (J40)."""
    profile = ProfileValues(30.0, {"planning_horizon": horizon}, frozenset(), frozenset())
    assert profile.projected_months == len(month_weights(horizon))


def test_an_undefined_horizon_projects_nothing() -> None:
    profile = ProfileValues(1.0, {"planning_horizon": None}, frozenset(), frozenset())
    with pytest.raises(ValueError, match="planning_horizon"):
        _ = profile.projected_months
