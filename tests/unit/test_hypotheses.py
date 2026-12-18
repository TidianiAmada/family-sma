"""Registre des hypothèses comportementales (C4, J59, J65 ; ODD v2 Annexe C)."""

import shutil
from pathlib import Path
from typing import Any

import pydantic
import pytest
import yaml

from family_abm.config.loader import (
    HYPOTHESES_FILE,
    active_hypotheses_hash,
    load_hypotheses,
)
from family_abm.config.schemas import HypothesisRegistry, HypothesisStatus
from family_abm.core.errors import ConfigError
from family_abm.core.types import DecisionDomain

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


@pytest.fixture
def config_copy(tmp_path: Path) -> Path:
    target = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, target)
    return target


def _raw() -> dict[str, Any]:
    content = yaml.safe_load((CONFIG_DIR / HYPOTHESES_FILE).read_text(encoding="utf-8"))
    assert isinstance(content, dict)
    return content


def _write(config_dir: Path, content: dict[str, Any]) -> None:
    (config_dir / HYPOTHESES_FILE).write_text(
        yaml.safe_dump(content, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def _verified(hypothesis: dict[str, Any]) -> dict[str, Any]:
    """Copie d'une hypothèse rendue activable : source vérifiée et localisée."""
    return {
        **hypothesis,
        "citation": {**hypothesis["citation"], "check": "verified", "location": "p. 99"},
        "status": "active",
    }


# --- registre livré


def test_registry_loads() -> None:
    registry = load_hypotheses(CONFIG_DIR)
    ids = [h.id for h in registry.hypotheses]
    assert 3 <= len(ids) <= 5
    assert len(set(ids)) == len(ids)


def test_initial_list_is_only_proposed() -> None:
    """Liste initiale à valider par l'auteur (Q6) : aucune hypothèse active."""
    registry = load_hypotheses(CONFIG_DIR)
    assert {h.status for h in registry.hypotheses} == {HypothesisStatus.PROPOSED}
    assert registry.active() == ()


def test_every_hypothesis_is_sourced_and_dated() -> None:
    for hypothesis in load_hypotheses(CONFIG_DIR).hypotheses:
        assert hypothesis.citation.reference.strip()
        assert hypothesis.decision is not None
        assert hypothesis.text == hypothesis.text.strip()


def test_registry_is_frozen() -> None:
    registry = load_hypotheses(CONFIG_DIR)
    with pytest.raises(pydantic.ValidationError):
        registry.hypotheses[0].status = HypothesisStatus.ACTIVE  # type: ignore[misc]


# --- refus au chargement


def test_missing_file_is_refused(config_copy: Path) -> None:
    (config_copy / HYPOTHESES_FILE).unlink()
    with pytest.raises(ConfigError, match=HYPOTHESES_FILE):
        load_hypotheses(config_copy)


def test_duplicate_ids_are_refused(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"].append(dict(raw["hypotheses"][0]))
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="doublons"):
        load_hypotheses(config_copy)


def test_unknown_key_is_refused(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0]["role"] = "father"
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="role"):
        load_hypotheses(config_copy)


def test_role_in_scope_is_refused(config_copy: Path) -> None:
    """La portée ne connaît que des domaines et des âges, jamais un rôle (règle dure 1)."""
    raw = _raw()
    raw["hypotheses"][0]["scope"]["roles"] = ["mother"]
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="roles"):
        load_hypotheses(config_copy)


@pytest.mark.parametrize("bad_id", ["H1", "h-01", "H-", "HYP-01"])
def test_malformed_id_is_refused(config_copy: Path, bad_id: str) -> None:
    raw = _raw()
    raw["hypotheses"][0]["id"] = bad_id
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="id"):
        load_hypotheses(config_copy)


def test_empty_text_is_refused(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0]["text"] = "   "
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="text"):
        load_hypotheses(config_copy)


def test_unknown_pattern_is_refused(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0]["patterns"] = ["P12"]
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="patterns"):
        load_hypotheses(config_copy)


def test_inverted_age_bounds_are_refused(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0]["scope"] = {"domains": ["*"], "min_age_years": 30, "max_age_years": 12}
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="âge"):
        load_hypotheses(config_copy)


@pytest.mark.parametrize(
    "domains",
    [[], ["*", "allocation"], ["Allocation"], ["alloc ation"], ["budget"], ["father"]],
)
def test_malformed_domains_are_refused(config_copy: Path, domains: list[str]) -> None:
    """Portée fermée sur les domaines du langage d'actions (J65 (4), J67) : un nom inconnu,
    un nom de rôle compris, est refusé."""
    raw = _raw()
    raw["hypotheses"][0]["scope"]["domains"] = domains
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="domains"):
        load_hypotheses(config_copy)


def test_every_decision_domain_is_accepted_in_scope(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0]["scope"]["domains"] = [d.value for d in DecisionDomain]
    _write(config_copy, raw)
    scope = load_hypotheses(config_copy).hypotheses[0].scope
    assert scope.domains == tuple(d.value for d in DecisionDomain)


def test_active_hypothesis_needs_verified_source(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0] = {**_verified(raw["hypotheses"][0])}
    raw["hypotheses"][0]["citation"]["check"] = "to_verify"
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="vérifiée"):
        load_hypotheses(config_copy)


def test_active_hypothesis_needs_location(config_copy: Path) -> None:
    raw = _raw()
    raw["hypotheses"][0] = {**_verified(raw["hypotheses"][0])}
    raw["hypotheses"][0]["citation"]["location"] = None
    _write(config_copy, raw)
    with pytest.raises(ConfigError, match="localis"):
        load_hypotheses(config_copy)


def test_unquoted_yaml_date_is_accepted(config_copy: Path) -> None:
    path = config_copy / HYPOTHESES_FILE
    text = path.read_text(encoding="utf-8").replace('"2026-12-18"', "2026-12-18")
    path.write_text(text, encoding="utf-8")
    registry = load_hypotheses(config_copy)
    assert all(h.status_date.isoformat() == "2026-12-18" for h in registry.hypotheses)


# --- hypothèses actives et empreinte


def _registry_with_active(texts: dict[str, str]) -> HypothesisRegistry:
    raw = _raw()
    hypotheses = []
    for hypothesis in raw["hypotheses"]:
        if hypothesis["id"] in texts:
            hypothesis = {**_verified(hypothesis), "text": texts[hypothesis["id"]]}
        hypotheses.append(hypothesis)
    raw["hypotheses"] = hypotheses
    return HypothesisRegistry.model_validate({**raw})


def test_active_lists_only_active_hypotheses_in_registry_order() -> None:
    registry = _registry_with_active({"H-03": "Texte trois.", "H-01": "Texte un."})
    assert [h.id for h in registry.active()] == ["H-01", "H-03"]


def test_hash_is_stable_and_ignores_non_active_hypotheses() -> None:
    a = _registry_with_active({"H-01": "Texte un."})
    raw = _raw()
    raw["hypotheses"][1]["text"] = "Un autre texte pour une hypothèse seulement proposée."
    raw["hypotheses"][0] = {**_verified(raw["hypotheses"][0]), "text": "Texte un."}
    b = HypothesisRegistry.model_validate(raw)
    assert active_hypotheses_hash(a) == active_hypotheses_hash(a)
    assert active_hypotheses_hash(a) == active_hypotheses_hash(b)


def test_hash_changes_with_active_text_or_scope() -> None:
    base = _registry_with_active({"H-01": "Texte un."})
    other_text = _registry_with_active({"H-01": "Texte un, reformulé."})
    raw = base.model_dump(mode="json")
    raw["hypotheses"][0]["scope"]["min_age_years"] = 18
    other_scope = HypothesisRegistry.model_validate(raw)
    assert active_hypotheses_hash(base) != active_hypotheses_hash(other_text)
    assert active_hypotheses_hash(base) != active_hypotheses_hash(other_scope)


def test_hash_of_registry_without_active_hypothesis_is_defined() -> None:
    registry = load_hypotheses(CONFIG_DIR)
    digest = active_hypotheses_hash(registry)
    assert len(digest) == 64 and int(digest, 16) >= 0
