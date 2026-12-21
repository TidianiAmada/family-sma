"""Présentation des options, la même pour les deux esprits (ODD v2 SM13 ; J55, J88 ; T-124)."""

import math
from collections import Counter

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import REFERENCE_STRUCTURES

from family_abm.core.errors import DecisionError
from family_abm.protocol.actions import (
    CareOption,
    DemandLevel,
    EnrollmentOption,
    TimeUseOption,
)
from family_abm.world import presentation
from family_abm.world.presentation import Attention, Presentation, present

CATALOGUE = ("a", "b", "c", "d", "e")


def _present(
    k: float = 5.0,
    iota: float = 0.0,
    *,
    status_quo: tuple[str, ...] = (),
    gratifying: tuple[str, ...] = ("d",),
    seed: int = 0,
    catalogue: tuple[str, ...] = CATALOGUE,
) -> Presentation[str]:
    return present(
        catalogue,
        status_quo=status_quo,
        most_gratifying=gratifying,
        attention=Attention(k, iota),
        rng=np.random.default_rng(seed),
    )


def test_a_reactive_decider_sees_only_its_status_quo() -> None:
    """K = 1 : le statu quo seul, même pour un décideur toujours impulsif (J55)."""
    for iota in (0.0, 1.0):
        shown = _present(1.0, iota, status_quo=("b",))
        assert shown == Presentation(("b",), ("b",))


def test_without_status_quo_the_impulsive_decider_starts_with_the_most_gratifying() -> None:
    for seed in range(20):
        shown = _present(1.0, 1.0, seed=seed)
        assert shown == Presentation(("d",), ())


def test_the_most_gratifying_option_comes_right_after_the_status_quo() -> None:
    for seed in range(20):
        assert _present(2.0, 1.0, status_quo=("b",), seed=seed).options == ("b", "d")


def test_a_gratifying_status_quo_is_presented_once() -> None:
    for seed in range(20):
        shown = _present(5.0, 1.0, status_quo=("d",), seed=seed)
        assert shown.options[0] == "d" and sorted(shown.options) == sorted(CATALOGUE)


def test_a_tempting_status_quo_may_leave_the_other_gratifying_options_behind() -> None:
    """Règle de la v1.0 (J55), gardée telle quelle : l'impulsivité retient la première option la
    plus gratifiante de l'ordre mélangé ; si c'est le statu quo, aucune autre n'avance (⚑ J88
    (g)). Avec deux options gratifiantes, dont le statu quo, la seconde n'est donc pas
    toujours examinée juste après lui."""
    seconds = Counter(
        _present(2.0, 1.0, status_quo=("b",), gratifying=("b", "d"), seed=s).options[1]
        for s in range(200)
    )
    assert seconds["d"] < 200 and set(seconds) - {"d"}


def test_equally_gratifying_options_follow_the_mixed_order() -> None:
    """Aucune n'est favorisée par sa place dans le catalogue (J55)."""
    firsts = {_present(1.0, 1.0, gratifying=("c", "d"), seed=s).options for s in range(40)}
    assert firsts == {("c",), ("d",)}


def test_impulsivity_is_a_probability() -> None:
    """ι = 0,3 : l'option la plus gratifiante suit le statu quo avec la probabilité
    ι + (1 − ι)/4, le mélange pouvant aussi l'y placer."""
    draws = 4000
    second = Counter(_present(2.0, 0.3, status_quo=("b",), seed=s).options[1] for s in range(draws))
    assert second["d"] / draws == pytest.approx(0.3 + 0.7 / 4, abs=0.03)


def test_the_rest_of_the_catalogue_is_mixed() -> None:
    """Sans impulsivité, chaque option a la même chance d'être examinée."""
    draws = 4000
    second = Counter(_present(2.0, 0.0, status_quo=("b",), seed=s).options[1] for s in range(draws))
    assert set(second) == {"a", "c", "d", "e"}
    assert all(count / draws == pytest.approx(0.25, abs=0.03) for count in second.values())


def test_the_search_budget_is_rounded_stochastically() -> None:
    """D-03 : K = 2,5 donne 2 ou 3 options, 2,5 en moyenne."""
    sizes = [len(_present(2.5, status_quo=("b",), seed=s).options) for s in range(4000)]
    assert set(sizes) == {2, 3}
    assert np.mean(sizes) == pytest.approx(2.5, abs=0.05)


def test_a_status_quo_of_two_levels_counts_for_one_option() -> None:
    """Dernière demande avec deux niveaux différents : les deux sont en tête et comptent pour
    une option de K, celle de ne rien changer."""
    shown = _present(1.0, status_quo=("e", "a"))
    assert shown == Presentation(("e", "a"), ("e", "a"))
    shown = _present(2.0, status_quo=("e", "a"))
    assert shown.options[:2] == ("e", "a") and len(shown.options) == 3


def test_a_status_quo_out_of_the_catalogue_is_ignored() -> None:
    """Option qui n'est plus ouverte, ou structure libre sans équivalent : pas de statu quo,
    et K options examinées."""
    shown = _present(2.0, status_quo=("z",))
    assert shown.status_quo == () and len(shown.options) == 2


def test_no_open_option_is_an_error() -> None:
    with pytest.raises(DecisionError, match="sans option ouverte"):
        _present(catalogue=())


@given(
    k=st.floats(1.0, 7.0),
    iota=st.floats(0.0, 1.0),
    status_quo=st.lists(st.sampled_from((*CATALOGUE, "z")), max_size=2).map(tuple),
    gratifying=st.lists(st.sampled_from(CATALOGUE), max_size=3).map(tuple),
    seed=st.integers(0, 2**32 - 1),
)
def test_a_presentation_is_a_bounded_list_without_duplicate(
    k: float, iota: float, status_quo: tuple[str, ...], gratifying: tuple[str, ...], seed: int
) -> None:
    shown = _present(k, iota, status_quo=status_quo, gratifying=gratifying, seed=seed)
    current = shown.status_quo
    assert set(shown.options) <= set(CATALOGUE)
    assert len(set(shown.options)) == len(shown.options)
    assert shown.options[: len(current)] == current
    assert set(current) == set(status_quo) & set(CATALOGUE)
    counted = len(shown.options) - max(0, len(current) - 1)  # le statu quo compte pour une
    others = len(CATALOGUE) - len(current) + (1 if current else 0)
    assert min(math.floor(k), others) <= counted <= min(math.ceil(k), others)


@given(st.integers(0, 2**32 - 1))
def test_the_number_of_draws_does_not_depend_on_the_outcome(seed: int) -> None:
    """Nombres aléatoires communs : l'état du générateur après la présentation ne dépend que de
    la taille du catalogue."""
    states = []
    for k, iota, status_quo in ((1.0, 0.0, ()), (4.5, 1.0, ("b",)), (2.5, 0.5, ("a", "e"))):
        rng = np.random.default_rng(seed)
        present(
            CATALOGUE,
            status_quo=status_quo,
            most_gratifying=("d",),
            attention=Attention(k, iota),
            rng=rng,
        )
        states.append(rng.random())
    assert len(set(states)) == 1


# --- ce que le monde tient pour le plus gratifiant (v1.0 SM6 ; J55, J79, J80, J87)


def test_the_most_gratifying_options_of_each_domain() -> None:
    assert {
        TimeUseOption.REST,
        TimeUseOption.INACTIVE,
        TimeUseOption.STUDY,
    } == presentation.LEAST_EFFORT
    assert {DemandLevel.ASP} == presentation.HIGHEST_DEMAND
    assert {CareOption.SEEK} == presentation.TREATED
    assert {EnrollmentOption.ENROLL} == presentation.AT_SCHOOL
    borrowing = [
        option_id
        for option_id, structure in REFERENCE_STRUCTURES.items()
        if presentation.borrows_for_education(structure)
    ]
    assert borrowing == ["G5/younger_first", "G5/eldest_first", "G5/proportional"]


def test_the_first_status_quo_of_the_demand_is_the_requirement() -> None:
    assert presentation.INITIAL_DEMAND == (DemandLevel.NORM,)
