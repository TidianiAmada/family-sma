"""Configuration validée : chargement, bornes, surcharges, empreinte, provenance (ODD Annexe C)."""

import shutil
from pathlib import Path

import pydantic
import pytest

from family_abm.config.loader import (
    MISSING_DATA_MARKER,
    config_hash,
    is_illustrative,
    load_config,
    load_registry,
    read_raw_config,
)
from family_abm.config.nta import NTAConventions
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import ConfigError

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


@pytest.fixture
def config_copy(tmp_path: Path) -> Path:
    target = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, target)
    return target


# --- chargement


def test_baseline_config_loads(baseline_config: SimulationConfig) -> None:
    assert baseline_config.model.version == "v1"
    assert baseline_config.horizon_months == 240
    stylized = baseline_config.household.stylized
    assert stylized.head == "father" and len(stylized.members) == 6
    k = baseline_config.profile_schedule.max_alternatives
    assert k.integer and k.anchors[0] == (0, 1) and k.anchors[-1] == (60, 5)


def test_config_is_frozen(baseline_config: SimulationConfig) -> None:
    with pytest.raises(pydantic.ValidationError):
        baseline_config.horizon_months = 12  # type: ignore[misc]


def test_missing_file_is_refused(config_copy: Path) -> None:
    (config_copy / "household.yaml").unlink()
    with pytest.raises(ConfigError, match="household.yaml"):
        load_config(config_copy)


def test_simulation_root_key_named_after_another_file_is_refused(config_copy: Path) -> None:
    sim = config_copy / "simulation.yaml"
    sim.write_text(sim.read_text(encoding="utf-8") + "needs: {x: 1}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="needs"):
        load_config(config_copy)


# --- valeurs EHCVM manquantes (ODD §5.1, J36)


def test_todo_ehcvm_marker_is_refused_at_load() -> None:
    path = "household.stylized.initial_stocks.assets"
    with pytest.raises(ConfigError, match=MISSING_DATA_MARKER) as info:
        load_config(CONFIG_DIR, {path: MISSING_DATA_MARKER})
    assert "stylized.initial_stocks.assets" in str(info.value)


def test_todo_ehcvm_marker_is_refused_inside_a_list(config_copy: Path) -> None:
    path = config_copy / "household.yaml"
    text = path.read_text(encoding="utf-8").replace(
        "educ_years: 6,", f"educ_years: {MISSING_DATA_MARKER},"
    )
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="members.0.educ_years"):
        load_config(config_copy)


# --- bornes et références


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        ("profile_schedule.max_alternatives.anchors", [[0, 0], [10, 2]], "max_alternatives"),
        ("profile_schedule.impulsivity.anchors", [[0, 1.2]], "impulsivity"),
        ("profile_schedule.planning_horizon.anchors", [[5, 1], [3, 2]], "croissants"),
        ("profile_schedule.planning_horizon.anchors", [], "anchors"),
        ("profile_schedule.perception.budget_signal_age", 20, "budget_signal_age"),
        ("household.stylized.head", "uncle", "head"),
        ("household.stylized.members.0.pooling", 1.5, "pooling"),
        ("household.stylized.members.0.sector", "none", "sans secteur"),
        ("household.stylized.members.3.sector", "formal", "secteur"),
        ("horizon_months", 0, "horizon_months"),
    ],
)
def test_out_of_bounds_values_are_refused_with_path(
    path: str, value: object, fragment: str
) -> None:
    with pytest.raises(ConfigError, match=fragment) as info:
        load_config(CONFIG_DIR, {path: value})
    assert str(info.value).startswith("configuration invalide")


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"vat_by_need": {"food": 0.0}}, "besoins sans taux"),
        ({"housing_scale": ((4.0, 0.4), (20.0, 1.0))}, "dès l'âge 0"),
        ({"housing_scale": ((0.0, 0.0), (20.0, 1.0))}, "poids > 0"),
        ({"housing_vat": 1.5}, "housing_vat"),
    ],
)
def test_nta_conventions_are_complete_and_positive(
    baseline_config: SimulationConfig, changes: dict[str, object], fragment: str
) -> None:
    fields = baseline_config.nta.model_dump(exclude={"provenance_by_path"}) | changes
    with pytest.raises(pydantic.ValidationError, match=fragment):
        NTAConventions(**fields)


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        ("economic_params.time_use.hours.reduced", 1.0, "0 < reduced"),
        ("economic_params.time_use.hours.reduced", 0.0, "0 < reduced"),
        ("economic_params.time_use.hours.full", 0.4, "0 < reduced"),
        ("economic_params.time_use.hours.subsistence", 0.0, "subsistence"),
        ("economic_params.time_use.hours.light_work", 0.0, "light_work"),
        ("economic_params.time_use.subsistence_wage_ratio", 1.5, "subsistence_wage_ratio"),
    ],
)
def test_time_use_hours_keep_the_options_distinguishable(
    path: str, value: float, fragment: str
) -> None:
    """J79 : l'option courante se lit dans les heures ; des heures confondues la rendraient
    fausse (temps plein lu comme temps réduit, petit travail lu comme repos)."""
    with pytest.raises(ConfigError, match=fragment):
        load_config(CONFIG_DIR, {path: value})


def test_duplicate_member_keys_are_refused() -> None:
    with pytest.raises(ConfigError, match="doublons"):
        load_config(CONFIG_DIR, {"household.stylized.members.1.key": "father"})


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        ("household.allocation.reference_options", [], "reference_options"),
        ("household.allocation.reference_options.3.id", "G3", "doublons"),
        # deux options de même structure compteraient deux fois dans la liste présentée (J88)
        ("household.allocation.reference_options.3.structure", {"tiering": "prorata"}, "doublons"),
        # ce qui suit la barre oblique est la priority du palier des études (J107 (1))
        ("household.allocation.reference_options.0.id", "G1/eldest", "barre oblique"),
        (
            "household.allocation.reference_options.0.structure",
            {"tiering": "prorata"},
            "barre oblique",
        ),
        ("household.allocation.reference_options.0.structure", {"tiering": "prorata", "x": 1}, "x"),
        ("household.allocation.choice_set", "libre", "choice_set"),
        ("situation.outlooks", "peut-être", "outlooks"),
    ],
)
def test_allocation_options_and_arms_are_checked_at_load(
    path: str, value: object, fragment: str
) -> None:
    """Options de référence et bras de M2 (J85) ; un champ inconnu d'une structure est refusé,
    comme dans l'action ``allocate``."""
    with pytest.raises(ConfigError, match=fragment):
        load_config(CONFIG_DIR, {path: value})


@pytest.mark.parametrize(
    ("choice_set", "outlooks"), [("reference", True), ("free", True), ("free", False)]
)
def test_the_three_arms_of_m2_load(choice_set: str, outlooks: bool) -> None:
    config = load_config(
        CONFIG_DIR,
        {"household.allocation.choice_set": choice_set, "situation.outlooks": outlooks},
    )
    assert (config.household.allocation.choice_set, config.situation.outlooks) == (
        choice_set,
        outlooks,
    )


def test_reference_options_without_their_outlooks_are_refused() -> None:
    """La quatrième combinaison n'est pas un bras de M2 (ODD v2 §1.4, J85)."""
    with pytest.raises(ConfigError, match="bras de M2"):
        load_config(
            CONFIG_DIR,
            {"household.allocation.choice_set": "reference", "situation.outlooks": False},
        )


def test_unknown_key_is_refused() -> None:
    with pytest.raises(ConfigError, match="typo"):
        load_config(CONFIG_DIR, {"household.typo": 1})


def test_invariants_cannot_be_disabled() -> None:
    with pytest.raises(ConfigError, match="invariants"):
        load_config(CONFIG_DIR, {"checks.invariants": False})


def test_sampling_below_one_requires_gate_v1(config_copy: Path, tmp_path: Path) -> None:
    gates = tmp_path / "GATES.md"
    with pytest.raises(ConfigError, match="porte V1"):
        load_config(config_copy, {"checks.invariant_run_sample_rate": 0.5}, gates_path=gates)
    gates.write_text("# Portes\ngate_v1: passed\n", encoding="utf-8")
    config = load_config(config_copy, {"checks.invariant_run_sample_rate": 0.5}, gates_path=gates)
    assert config.checks.invariant_run_sample_rate == 0.5


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("household.stylized.initial_stocks.assets", float("nan")),
        ("household.stylized.initial_stocks.debt", float("inf")),
        ("horizon_months", True),
        ("seed", "7"),
    ],
)
def test_non_finite_and_coerced_values_are_refused(path: str, value: object) -> None:
    with pytest.raises(ConfigError):
        load_config(CONFIG_DIR, {path: value})


# --- surcharges


def test_dotted_override_is_applied() -> None:
    config = load_config(CONFIG_DIR, {"household.stylized.initial_stocks.assets": 1000})
    assert config.household.stylized.initial_stocks.assets == 1000


def test_root_simulation_override_is_applied() -> None:
    assert load_config(CONFIG_DIR, {"model.version": "v2"}).model.version == "v2"


def test_wildcard_over_a_list() -> None:
    config = load_config(CONFIG_DIR, {"household.stylized.members.*.pooling": 0.5})
    assert {m.pooling for m in config.household.stylized.members} == {0.5}


def test_selection_override_touches_only_selected_parameters(
    baseline_config: SimulationConfig,
) -> None:
    path = "profile_schedule.{discount_factor,stress_sensitivity}.anchors"
    config = load_config(CONFIG_DIR, {path: [[0, 0.25]]})
    assert config.profile_schedule.discount_factor.anchors == ((0, 0.25),)
    assert config.profile_schedule.stress_sensitivity.anchors == ((0, 0.25),)
    unchanged = baseline_config.profile_schedule.present_bias
    assert config.profile_schedule.present_bias == unchanged


def test_override_layers_apply_in_order() -> None:
    path = "household.stylized.initial_stocks.debt"
    assert (
        load_config(CONFIG_DIR, [{path: 1}, {path: 2}]).household.stylized.initial_stocks.debt == 2
    )


@pytest.mark.parametrize(
    "path",
    ["household.nope.x", "unknown_namespace.x", "profile_schedule.{impulsivity,typo}.anchors"],
)
def test_override_on_unknown_path_is_refused(path: str) -> None:
    with pytest.raises(ConfigError, match="chemin"):
        load_config(CONFIG_DIR, {path: 1})


@pytest.mark.parametrize("layers", [["x"], [{1: 2}]])
def test_malformed_override_layers_are_refused(layers: list[object]) -> None:
    with pytest.raises(ConfigError, match="couche"):
        load_config(CONFIG_DIR, layers)  # type: ignore[arg-type]


def test_overrides_do_not_mutate_base_tree() -> None:
    before = read_raw_config(CONFIG_DIR)
    load_config(CONFIG_DIR, {"household.stylized.initial_stocks.debt": 1})
    assert read_raw_config(CONFIG_DIR) == before


# --- empreinte et provenance


def test_config_hash_is_stable() -> None:
    first, second = config_hash(load_config(CONFIG_DIR)), config_hash(load_config(CONFIG_DIR))
    assert first == second and len(first) == 64


def test_config_hash_changes_with_a_parameter() -> None:
    base = config_hash(load_config(CONFIG_DIR))
    changed = load_config(CONFIG_DIR, {"household.stylized.initial_stocks.debt": 1})
    assert config_hash(changed) != base


def test_config_hash_ignores_seed_output_dir_and_provenance() -> None:
    base = config_hash(load_config(CONFIG_DIR))
    for overrides in (
        {"seed": 7},
        {"output.dir": "elsewhere"},
        {"household.provenance": "DIRECT"},
        {"household.provenance_by_path": {}},
    ):
        assert config_hash(load_config(CONFIG_DIR, overrides)) == base, overrides


def test_config_hash_includes_data_source() -> None:
    base = config_hash(load_config(CONFIG_DIR))
    assert config_hash(load_config(CONFIG_DIR, {"data.source": "ehcvm"})) != base


def test_placeholder_values_make_the_config_illustrative() -> None:
    assert is_illustrative(load_config(CONFIG_DIR))


def test_config_without_placeholder_is_not_illustrative() -> None:
    direct = {
        "profile_schedule.*.provenance": "FIX_LIT",
        "economic_params.provenance": "DIRECT",
        "economic_params.provenance_by_path": {},
        "needs.provenance": "DIRECT",
        "needs.provenance_by_path": {},
        "household.provenance_by_path": {},
    }
    assert not is_illustrative(load_config(CONFIG_DIR, direct))


def test_a_single_value_placeholder_makes_the_config_illustrative() -> None:
    entry = {"provenance": "PLACEHOLDER", "source": "x"}
    overrides = {
        "profile_schedule.*.provenance": "FIX_LIT",
        "economic_params.provenance": "DIRECT",
        "economic_params.provenance_by_path": {},
        "needs.provenance": "DIRECT",
        "needs.provenance_by_path": {},
        "household.provenance_by_path": {"stylized.initial_stocks.debt": entry},
    }
    assert is_illustrative(load_config(CONFIG_DIR, overrides))


def test_every_sourced_value_cites_its_source(baseline_config: SimulationConfig) -> None:
    for entry in baseline_config.household.provenance_by_path.values():
        assert entry.source


def test_provenance_path_must_designate_a_parameter() -> None:
    entry = {"provenance": "DIRECT", "source": "x"}
    with pytest.raises(ConfigError, match="provenance_by_path"):
        load_config(CONFIG_DIR, {"household.provenance_by_path": {"stylized.typo": entry}})


@pytest.mark.parametrize("path", ["stylized.members", "stylized.members.*.pooling"])
def test_provenance_path_must_be_a_single_leaf(path: str) -> None:
    entry = {"provenance": "DIRECT", "source": "x"}
    with pytest.raises(ConfigError, match="valeur unique"):
        load_config(CONFIG_DIR, {"household.provenance_by_path": {path: entry}})


# --- registre


def test_registry_loads_and_paths_resolve(baseline_config: SimulationConfig) -> None:
    registry = load_registry(CONFIG_DIR, baseline_config)
    assert any(p.path == "profile_schedule.planning_horizon.anchors" for p in registry.parameters)


def test_registry_path_resolving_to_nothing_is_refused(config_copy: Path) -> None:
    registry = config_copy / "parameters_registry.yaml"
    registry.write_text(
        registry.read_text(encoding="utf-8")
        + "  - { path: household.stylized.typo, bounds: [0, 1], treatment: FIX, sa: true }\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="typo"):
        load_registry(config_copy, load_config(config_copy))


# --- propriétés du calendrier fixées par l'ODD (SM1, §2.3)


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        ("profile_schedule.planning_horizon.integer", True, "réel"),
        ("profile_schedule.max_alternatives.integer", False, "entier"),
        ("profile_schedule.impulsivity.integer", True, "réel"),
        ("profile_schedule.max_alternatives.anchors", [[3, 1], [60, 5]], "0 an"),
        ("profile_schedule.aspiration_init.anchors", [[1, 1.0]], "0 an"),
        ("profile_schedule.aspiration_init.active_since", "v2", "dès la v1"),
        ("profile_schedule.max_alternatives.active_since", "v2", "max_alternatives.*dès la v1"),
        ("profile_schedule.restraint.active_since", "v2", "restraint.*dès la v1"),
    ],
)
def test_schedule_properties_fixed_by_the_odd(path: str, value: object, fragment: str) -> None:
    with pytest.raises(ConfigError, match=fragment):
        load_config(CONFIG_DIR, {path: value})


def test_member_age_is_whole_years() -> None:
    with pytest.raises(ConfigError, match="age"):
        load_config(CONFIG_DIR, {"household.stylized.members.5.age": 1.04})


def test_hours_only_for_working_statuses() -> None:
    with pytest.raises(ConfigError, match="temps plein"):
        load_config(CONFIG_DIR, {"household.stylized.members.5.hours": 0.7})


def test_registry_scale_bounds_give_valid_configurations(
    baseline_config: SimulationConfig,
) -> None:
    """Un criblage de Morris aux bords du domaine doit charger (facteur sur les valeurs)."""
    registry = load_registry(CONFIG_DIR, baseline_config)
    for spec in registry.parameters:
        if spec.scale_bounds is None:
            for bound in spec.bounds or ():
                load_config(CONFIG_DIR, {spec.path: bound})
            continue
        name = spec.path.split(".")[1]
        anchors = getattr(baseline_config.profile_schedule, name).anchors
        for factor in spec.scale_bounds:
            scaled = [[age, value * factor] for age, value in anchors]
            load_config(CONFIG_DIR, {spec.path: scaled})


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        ("economic_params.labour.p_loss", {"formal": 0.004}, "informal"),
        ("economic_params.labour.groups.1.age", [16, 25], "âge"),  # tranches d'âge différentes
        ("economic_params.labour.groups.1.educ_years", [7, 21], "trou"),
        ("economic_params.labour.groups.0.age", [16, 25], "âge"),
        ("economic_params.health.severity.low", 0.0, "low"),
        ("economic_params.remittances.amounts", [[0, 1.0]], "montant"),
        ("needs.old_age", 10, "old_age"),
    ],
)
def test_l3_parameters_are_checked_at_load(path: str, value: object, fragment: str) -> None:
    """J50, J51 : groupes d'emploi qui couvrent la population en âge de travailler, taux de
    perte par secteur complets, gravité > 0, montants de transfert > 0, échelle continue."""
    with pytest.raises(ConfigError, match=fragment):
        load_config(CONFIG_DIR, {path: value})


@pytest.mark.parametrize(
    ("member", "changes"),
    [
        (2, {"educ_years": 12.0}),  # étudiant sans les années du supérieur
        (2, {"status": "student_worker", "sector": "informal", "educ_years": 11.0}),
        (3, {"educ_years": 13.0}),  # élève au niveau du supérieur
    ],
)
def test_studies_match_the_validated_years_at_start(
    member: int, changes: dict[str, object]
) -> None:
    """J87 : sans ce contrôle, la première rentrée changerait le statut sans événement."""
    prefix = f"household.stylized.members.{member}"
    with pytest.raises(ConfigError, match="années validées"):
        load_config(CONFIG_DIR, {f"{prefix}.{name}": value for name, value in changes.items()})


def test_retired_member_is_refused_at_start() -> None:
    """J51 : pension initiale inconnue avant la V3."""
    overrides = {
        "household.stylized.members.0.status": "retired",
        "household.stylized.members.0.hours": 0.0,
    }
    with pytest.raises(ConfigError, match="refusé à t = 0"):
        load_config(CONFIG_DIR, overrides)
