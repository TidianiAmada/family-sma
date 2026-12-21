"""Tests de RngStreams (01 §7, S4) : sous-flux nommés, stables et reproductibles."""

import zlib

import numpy as np
import pytest

from family_abm.core.rng import RngStreams
from family_abm.core.types import DecisionDomain

N_DRAWS = 50


def _draws(rng: RngStreams, name: str) -> np.ndarray:
    return rng[name].random(N_DRAWS)


def test_same_seed_same_draws() -> None:
    for name in RngStreams.NAMES:
        assert np.array_equal(_draws(RngStreams(42), name), _draws(RngStreams(42), name))


def test_different_seeds_differ() -> None:
    assert not np.array_equal(_draws(RngStreams(42), "labour"), _draws(RngStreams(43), "labour"))


def test_streams_are_distinct() -> None:
    rng = RngStreams(42)
    series = [tuple(_draws(rng, name)) for name in RngStreams.NAMES]
    assert len(set(series)) == len(RngStreams.NAMES)


def test_same_name_returns_same_generator() -> None:
    rng = RngStreams(42)
    assert rng["health"] is rng["health"]


def test_draws_in_one_stream_do_not_shift_another() -> None:
    reference = _draws(RngStreams(42), "labour")
    rng = RngStreams(42)
    rng["health"].random(1_000)
    assert np.array_equal(_draws(rng, "labour"), reference)


def test_adding_a_stream_does_not_perturb_existing_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    reference = {name: _draws(RngStreams(42), name) for name in RngStreams.NAMES}
    monkeypatch.setattr(RngStreams, "NAMES", ("a_new_stream", *RngStreams.NAMES))
    rng = RngStreams(42)
    rng["a_new_stream"].random(1_000)
    for name, expected in reference.items():
        assert np.array_equal(_draws(rng, name), expected)


def test_unknown_stream_is_refused() -> None:
    with pytest.raises(KeyError, match="unknown_stream"):
        RngStreams(42)["unknown_stream"]


def test_household_streams_reproducible_and_independent_of_population() -> None:
    root = RngStreams(42)
    alone = _draws(RngStreams(42).for_household(3), "health")
    # Dériver d'autres foyers avant (population plus grande) ne change rien.
    for index in range(10):
        root.for_household(index)["health"].random(5)
    assert np.array_equal(_draws(root.for_household(3), "health"), alone)


def test_household_streams_differ_between_households_and_from_root() -> None:
    root = RngStreams(42)
    h0 = _draws(root.for_household(0), "health")
    h1 = _draws(root.for_household(1), "health")
    assert not np.array_equal(h0, h1)
    assert not np.array_equal(h0, _draws(RngStreams(42), "health"))


def test_a_use_has_its_own_generator_whatever_was_drawn_before() -> None:
    """J88 : le générateur d'un usage ne dépend que du flux et de la clé, ni des usages
    précédents, ni des tirages déjà faits dans le flux."""
    alone = RngStreams(42).for_use("attention", 7, "care", "h0000-p4").random(N_DRAWS)
    busy = RngStreams(42)
    busy["attention"].random(1_000)
    for step in range(7):
        busy.for_use("attention", step, "care", "h0000-p4").random(3)
    again = busy.for_use("attention", 7, "care", "h0000-p4").random(N_DRAWS)
    assert np.array_equal(again, alone)


def test_uses_of_a_stream_are_distinct() -> None:
    """Le pas, le domaine, le membre, la graine et la personne changent chacun le générateur ;
    et un usage ne redonne pas les tirages du flux lui-même."""
    root = RngStreams(42)
    uses = [
        root.for_use("attention", 7, "care", "h0000-p4"),
        root.for_use("attention", 8, "care", "h0000-p4"),
        root.for_use("attention", 7, "demand", "h0000-p4"),
        root.for_use("attention", 7, "care", "h0000-p5"),
        RngStreams(43).for_use("attention", 7, "care", "h0000-p4"),
        root.for_household(0).for_use("attention", 7, "care", "h0000-p4"),
        root["attention"],
    ]
    assert len({tuple(rng.random(N_DRAWS)) for rng in uses}) == len(uses)


def test_a_use_of_an_unknown_stream_is_refused() -> None:
    with pytest.raises(KeyError, match="unknown_stream"):
        RngStreams(42).for_use("unknown_stream", 0)


@pytest.mark.parametrize(
    ("step", "labels", "error"),
    [
        (-1, ("care",), ValueError),  # pas négatif
        (2**32, ("care",), ValueError),  # deux mots : se confondrait avec (0, 1)
        (True, ("care",), TypeError),
        (7.0, ("care",), TypeError),
        (7, (5,), TypeError),  # un entier à la place d'un texte : se confondrait avec un CRC
    ],
)
def test_an_ambiguous_use_key_is_refused(
    step: object, labels: tuple[object, ...], error: type
) -> None:
    """Une clé d'usage n'a qu'une lecture : un pas d'un seul mot, puis des textes."""
    with pytest.raises(error, match="attention"):
        RngStreams(42).for_use("attention", step, *labels)  # type: ignore[arg-type]


def test_the_domains_have_distinct_use_keys() -> None:
    """Le domaine entre dans la clé par son CRC-32 : deux domaines ne partagent pas un
    générateur au même pas pour le même membre."""
    words = {zlib.crc32(domain.value.encode()) for domain in DecisionDomain}
    assert len(words) == len(DecisionDomain)


@pytest.mark.parametrize("seed", [-1, True])
def test_invalid_seed_is_refused(seed: int) -> None:
    with pytest.raises(ValueError):
        RngStreams(seed)


def test_stream_keys_do_not_collide() -> None:
    import zlib

    keys = {zlib.crc32(name.encode("utf-8")) for name in RngStreams.NAMES}
    assert len(keys) == len(RngStreams.NAMES)
