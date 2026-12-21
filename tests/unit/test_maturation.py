"""Maturation cognitive : calendrier par ancres et arrondi stochastique (ODD SM1, D-02, D-03)."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.cognition.maturation import (
    ProfileSchedule,
    interpolate,
    stochastic_round,
)
from family_abm.config.schemas import (
    INITIALIZATION_PARAMETERS,
    MODEL_VERSIONS,
    SCAFFOLD_PARAMETERS,
    WITNESS_PREFERENCES,
    ModelVersion,
    ScheduledParameter,
    SimulationConfig,
)

K = ScheduledParameter(
    anchors=((0, 1), (3, 1), (6, 2), (12, 3), (15, 3), (18, 4), (25, 5), (60, 5)),
    integer=True,
    active_since="v1",
)
R = ScheduledParameter(anchors=((6, 1), (18, 2), (25, 3)), integer=True, active_since="v2")


@pytest.mark.parametrize(
    ("age", "expected"),
    [(0, 1), (3, 1), (4.5, 1.5), (6, 2), (9, 2.5), (16.5, 3.5), (25, 5), (40, 5), (90, 5)],
)
def test_linear_interpolation_between_anchors_constant_after_the_last(
    age: float, expected: float
) -> None:
    assert interpolate(K, age) == pytest.approx(expected)


def test_undefined_before_the_first_anchor() -> None:
    assert interpolate(R, 5.99) is None
    assert interpolate(R, 6) == 1


def test_single_anchor_is_constant() -> None:
    delta = ScheduledParameter(anchors=((0, 0.995),), active_since="v2")
    assert interpolate(delta, 0) == interpolate(delta, 70) == 0.995


def test_no_jump_at_anchor_ages() -> None:
    """Pas de discontinuité à âge fixe (D-02) : la valeur est continue de part et d'autre."""
    for age, _ in K.anchors[1:-1]:
        before, after = interpolate(K, age - 1e-9), interpolate(K, age + 1e-9)
        assert before is not None and after is not None
        assert after - before == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("value", [1.0, 1.25, 2.5, 4.9])
def test_stochastic_rounding_is_unbiased(value: float) -> None:
    rng = np.random.default_rng(0)
    draws = [stochastic_round(value, rng) for _ in range(40_000)]
    assert set(draws) <= {int(np.floor(value)), int(np.floor(value)) + 1}
    assert np.mean(draws) == pytest.approx(value, abs=0.01)


def test_stochastic_rounding_always_draws_once() -> None:
    """Un tirage par usage, même pour une valeur entière : le flux reste aligné."""
    rng, reference = np.random.default_rng(1), np.random.default_rng(1)
    stochastic_round(2.0, rng)
    reference.random()
    assert rng.random() == reference.random()


def test_expected_k_grows_continuously_with_age(baseline_config: SimulationConfig) -> None:
    schedule = ProfileSchedule(baseline_config.profile_schedule, "v1")
    ages = np.linspace(0, 30, 361)
    values = [schedule.at(age)["max_alternatives"] for age in ages]
    steps = np.diff(np.array(values, dtype=float))
    assert np.all(steps >= 0) and np.max(steps) < 0.05  # croissant, sans saut


def test_impulsivity_peaks_again_in_adolescence(baseline_config: SimulationConfig) -> None:
    schedule = ProfileSchedule(baseline_config.profile_schedule, "v1")
    assert schedule.at(15)["impulsivity"] > schedule.at(12)["impulsivity"]
    assert schedule.at(18)["impulsivity"] < schedule.at(15)["impulsivity"]


def test_layers_above_the_simulated_version_are_inactive(
    baseline_config: SimulationConfig,
) -> None:
    v1 = ProfileSchedule(baseline_config.profile_schedule, "v1").at(30)
    v2 = ProfileSchedule(baseline_config.profile_schedule, "v2").at(30)
    assert v1["memory_capacity"] is None and v1.inactive == {"memory_capacity"}
    assert v2["memory_capacity"] == 20 and v2.inactive == frozenset()


def test_draw_requires_an_integer_parameter_defined_at_that_age(
    baseline_config: SimulationConfig,
) -> None:
    rng = np.random.default_rng(0)
    v2 = ProfileSchedule(baseline_config.profile_schedule, "v2")
    assert v2.at(30).draw("max_alternatives", rng) == 5
    with pytest.raises(ValueError, match="entier"):
        v2.at(30).draw("impulsivity", rng)
    with pytest.raises(ValueError, match="pas défini"):
        v2.at(4).draw("reconsideration_period", rng)
    v1 = ProfileSchedule(baseline_config.profile_schedule, "v1")
    with pytest.raises(ValueError, match="couche inactive"):
        v1.at(30).draw("memory_capacity", rng)


# --- le YAML reproduit le tableau de l'ODD §2.3 (référence écrite à la main)

ODD_TABLE = {
    "max_alternatives": [1, 1, 2, 3, 3, 4, 5, 5],
    "planning_horizon": [0, 0, 1, 3, 3, 6, 12, 12],
    "aspiration_init": [1.0, 1.0, 0.95, 0.9, 0.9, 0.85, 0.8, 0.8],
    "impulsivity": [1.0, 0.9, 0.8, 0.6, 0.7, 0.5, 0.3, 0.3],
    "memory_capacity": [0, 2, 5, 10, 10, 15, 20, 20],
    "reconsideration_period": [None, None, 1, 1, 1, 2, 3, 3],
    "present_bias": [None, None, None, 0.7, 0.6, 0.75, 0.9, 0.9],
}
ODD_AGES = [0, 3, 6, 12, 15, 18, 25, 60]


@pytest.mark.parametrize("name", sorted(ODD_TABLE))
def test_anchors_match_the_odd_table(baseline_config: SimulationConfig, name: str) -> None:
    parameter = baseline_config.profile_schedule.parameters()[name]
    assert [interpolate(parameter, age) for age in ODD_AGES] == ODD_TABLE[name]


@pytest.mark.parametrize("name", sorted(set(ODD_TABLE) & SCAFFOLD_PARAMETERS))
def test_the_profile_follows_the_odd_table(baseline_config: SimulationConfig, name: str) -> None:
    schedule = ProfileSchedule(baseline_config.profile_schedule, "v3")
    assert [schedule.at(age)[name] for age in ODD_AGES] == ODD_TABLE[name]


@pytest.mark.parametrize("version", MODEL_VERSIONS)
def test_initial_aspiration_matches_the_odd_table(
    baseline_config: SimulationConfig, version: ModelVersion
) -> None:
    """A₀ se lit à part, dans toutes les versions : il ne sert qu'à l'initialisation (J41,
    J72 (5))."""
    schedule = ProfileSchedule(baseline_config.profile_schedule, version)
    expected = ODD_TABLE["aspiration_init"]
    assert [schedule.initial_aspiration(age) for age in ODD_AGES] == expected


def test_initial_aspiration_follows_the_activation_of_its_layer(
    baseline_config: SimulationConfig,
) -> None:
    """A₀ inactif dans la version simulée (cas que la configuration refuse) : non défini,
    comme un paramètre d'échafaudage inactif ; le modèle lèverait alors ``ConfigError`` à la
    construction d'une personne."""
    settings = baseline_config.profile_schedule
    later = settings.aspiration_init.model_copy(update={"active_since": "v2"})
    schedule = ProfileSchedule(settings.model_copy(update={"aspiration_init": later}), "v1")
    assert schedule.initial_aspiration(30) is None


def test_every_calendar_parameter_has_one_class(baseline_config: SimulationConfig) -> None:
    """Listes explicites (J72 (5), J88) : un paramètre ajouté au calendrier doit être classé, une
    seule fois : échafaudage des deux esprits, préférence du témoin ou initialisation."""
    names = sorted(baseline_config.profile_schedule.parameters())
    classes = (SCAFFOLD_PARAMETERS, WITNESS_PREFERENCES, INITIALIZATION_PARAMETERS)
    assert sorted(name for names_of in classes for name in names_of) == names
    assert {
        "restraint",
        "present_bias",
        "discount_factor",
        "stress_sensitivity",
    } == WITNESS_PREFERENCES


@pytest.mark.parametrize("version", MODEL_VERSIONS)
def test_the_profile_holds_only_the_scaffold_parameters(
    baseline_config: SimulationConfig, version: ModelVersion
) -> None:
    """Les couches inactives y figurent, à ``None`` ; ni A₀ ni les préférences du témoin (θ_ret)
    n'y figurent jamais (ODD v2 SM13, J88)."""
    profile = ProfileSchedule(baseline_config.profile_schedule, version).at(30)
    assert set(profile.values) == SCAFFOLD_PARAMETERS
    assert all(profile[name] is None for name in profile.inactive)
    for name in ("aspiration_init", "restraint"):
        with pytest.raises(KeyError):
            profile[name]


def test_equal_anchor_ages_are_refused() -> None:
    with pytest.raises(ValueError, match="croissants"):
        ScheduledParameter(anchors=((5, 1), (5, 2)), active_since="v1")


def test_rounding_zero_stays_zero() -> None:
    """Cas H̃ = 0 ou M̃ = 0 du bébé."""
    rng = np.random.default_rng(3)
    assert {stochastic_round(0.0, rng) for _ in range(100)} == {0}


ANCHOR_LISTS = st.lists(
    st.tuples(
        st.floats(min_value=0, max_value=80, allow_nan=False),
        st.floats(min_value=0, max_value=10, allow_nan=False),
    ),
    min_size=1,
    max_size=6,
    unique_by=lambda anchor: anchor[0],
).map(lambda anchors: tuple(sorted(anchors)))


@given(ANCHOR_LISTS, st.floats(min_value=0, max_value=100, allow_nan=False))
def test_interpolation_stays_between_neighbouring_anchors(
    anchors: tuple[tuple[float, float], ...], age: float
) -> None:
    parameter = ScheduledParameter(anchors=anchors, active_since="v1")
    value = interpolate(parameter, age)
    if age < anchors[0][0]:
        assert value is None
        return
    assert value is not None
    lower = max(a for a in anchors if a[0] <= age)
    upper = min((a for a in anchors if a[0] >= age), default=anchors[-1])
    low, high = sorted((lower[1], upper[1]))
    assert low - 1e-9 <= value <= high + 1e-9
    for anchor_age, anchor_value in anchors:
        assert interpolate(parameter, anchor_age) == pytest.approx(anchor_value)


@given(st.floats(min_value=0, max_value=50, allow_nan=False), st.integers(0, 2**32 - 1))
def test_stochastic_round_stays_in_floor_ceiling(value: float, seed: int) -> None:
    result = stochastic_round(value, np.random.default_rng(seed))
    assert result in {int(np.floor(value)), int(np.ceil(value))}


def test_reconsideration_period_is_active_from_v1(baseline_config: SimulationConfig) -> None:
    """J71 : R fixe l'échéance des plans en régime on_trigger (ODD v2 §2.4, SM6.3) ; non défini
    avant 6 ans."""
    v1 = ProfileSchedule(baseline_config.profile_schedule, "v1")
    assert v1.at(48)["reconsideration_period"] == 3
    assert v1.at(4)["reconsideration_period"] is None
    assert v1.at(30).draw("reconsideration_period", np.random.default_rng(0)) == 3
