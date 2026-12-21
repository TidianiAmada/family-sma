"""Langage d'actions (ODD v2 SM6, J67 ; T-111).

Critères d'acceptation :
- une action valide se lit depuis le JSON et redonne le même objet ;
- toute clé inconnue, valeur hors énumération, conversion de type ou discriminant absent est
  refusé ; une structure « prorata » ne porte aucune autre option ; l'emprunt pour l'éducation
  n'existe que si l'éducation a son palier propre ;
- le schéma JSON exporté ne contient aucun champ numérique (règle dure 4) ni texte en langage
  naturel (règle dure 3) ; il accepte toute action valide et refuse chaque cas invalide testé,
  sauf un membre accordé deux fois (contrainte entre éléments, vue par la seule validation) ;
- le fichier exporté ``docs/schemas/actions.schema.json`` suit le code ;
- les options de référence, gabarits G1–G6 de la v1.0, s'expriment toutes dans l'action
  ``allocate`` et suivent le tableau de l'ODD v2 SM6.1 (J67, J85).
"""

import json
import re
from pathlib import Path
from typing import Any, get_args

import pydantic
import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import REFERENCE_STRUCTURES, reference_structure

from family_abm.core.errors import ProtocolError
from family_abm.core.types import (
    PERSON_ID_PATTERN,
    DecisionDomain,
    EducationPriority,
    make_household_id,
    make_person_id,
)
from family_abm.protocol.actions import (
    ACTION_TYPES,
    AllocationAction,
    CareAction,
    CareOption,
    DemandAction,
    DemandLevel,
    DomainAction,
    EducationInRemainder,
    EducationOwnTier,
    EnrollmentAction,
    EnrollmentOption,
    MemberGrant,
    ProrataStructure,
    TieredStructure,
    TimeUseAction,
    TimeUseOption,
    action_json_schema,
    action_type,
    parse_action,
    render_action_schema,
)

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "docs" / "schemas" / "actions.schema.json"
PRIORITIES: tuple[EducationPriority, ...] = get_args(EducationPriority)

DEMAND = {"kind": "demand", "food": "norm", "other": "sub"}
TIME_USE = {"kind": "time_use", "option": "subsistence"}
CARE = {"kind": "care", "member": "h0000-p4", "option": "postpone"}
ENROLLMENT = {"kind": "enrollment", "member": "h0000-p4", "option": "not_enroll"}
ALLOCATE = {
    "kind": "allocate",
    "granted": [
        {"member": "h0000-p0", "food": "norm", "other": "sub"},
        {"member": "h0000-p5", "food": "asp", "other": "norm"},
    ],
    "structure": {
        "tiering": "tiers",
        "education": {"placement": "own_tier", "priority": "younger_first", "borrow": False},
        "extra_repayment": False,
        "savings_reserve": True,
    },
}


def _with(base: dict[str, Any], path: tuple[str | int, ...], value: Any) -> dict[str, Any]:
    """Copie de ``base`` où la valeur au chemin ``path`` est remplacée."""
    copy = json.loads(json.dumps(base))
    node = copy
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return copy


# --- lecture des actions valides


def test_demand_action_is_read_from_json() -> None:
    action = parse_action(json.dumps(DEMAND))
    assert action == DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.SUB)
    assert action.domain is DecisionDomain.DEMAND


def test_time_use_action_is_read_from_json() -> None:
    action = parse_action(json.dumps(TIME_USE))
    assert action == TimeUseAction(kind="time_use", option=TimeUseOption.SUBSISTENCE)
    assert action.domain is DecisionDomain.TIME_USE


def test_care_action_is_read_from_json() -> None:
    action = parse_action(json.dumps(CARE))
    assert action == CareAction(kind="care", member="h0000-p4", option=CareOption.POSTPONE)
    assert action.domain is DecisionDomain.CARE


def test_enrollment_action_is_read_from_json() -> None:
    action = parse_action(json.dumps(ENROLLMENT))
    assert action == EnrollmentAction(
        kind="enrollment", member="h0000-p4", option=EnrollmentOption.NOT_ENROLL
    )
    assert action.domain is DecisionDomain.ENROLLMENT


def test_allocation_action_is_read_from_json() -> None:
    action = parse_action(json.dumps(ALLOCATE))
    assert isinstance(action, AllocationAction)
    assert action.domain is DecisionDomain.ALLOCATION
    assert [g.member for g in action.granted] == ["h0000-p0", "h0000-p5"]
    assert isinstance(action.structure, TieredStructure)
    assert action.structure.education == EducationOwnTier(
        placement="own_tier", priority="younger_first", borrow=False
    )


def test_prorata_structure_is_read_from_json() -> None:
    action = parse_action(json.dumps(_with(ALLOCATE, ("structure",), {"tiering": "prorata"})))
    assert isinstance(action, AllocationAction)
    assert action.structure == ProrataStructure(tiering="prorata")


def test_actions_are_frozen() -> None:
    action = DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.NORM)
    with pytest.raises(pydantic.ValidationError):
        action.food = DemandLevel.ASP  # type: ignore[misc]


# --- refus : chaque cas est refusé par Pydantic et par le schéma exporté

INVALID = {
    "clé inconnue": _with(DEMAND, ("amount",), 1000),
    "niveau inconnu": _with(DEMAND, ("food",), "max"),
    "niveau numérique": _with(DEMAND, ("food",), 1.2),
    "discriminant absent": {"food": "norm", "other": "norm"},
    "action inconnue": _with(DEMAND, ("kind",), "borrow"),
    "besoin manquant": {"kind": "demand", "food": "norm"},
    "aucun membre": _with(ALLOCATE, ("granted",), []),
    "identifiant mal formé": _with(ALLOCATE, ("granted", 0, "member"), "p1"),
    "identifiant en chiffres arabes-indiens": _with(
        ALLOCATE, ("granted", 0, "member"), "h\u0660\u0660\u0660\u0660-p\u0660"
    ),
    "identifiant en chiffres pleine chasse": _with(
        ALLOCATE, ("granted", 0, "member"), "h\uff10000-p0"
    ),
    "identifiant suivi d'un saut de ligne": _with(ALLOCATE, ("granted", 0, "member"), "h0000-p0\n"),
    "booléen en texte": _with(ALLOCATE, ("structure", "savings_reserve"), "true"),
    "booléen en entier": _with(ALLOCATE, ("structure", "extra_repayment"), 0),
    "prorata avec option": _with(
        ALLOCATE, ("structure",), {"tiering": "prorata", "savings_reserve": True}
    ),
    "emprunt sans palier": _with(
        ALLOCATE, ("structure", "education"), {"placement": "in_remainder", "borrow": True}
    ),
    "priorité inconnue": _with(ALLOCATE, ("structure", "education", "priority"), "girls_first"),
    "palier inconnu": _with(ALLOCATE, ("structure", "tiering"), "lexicographic"),
    "montant accordé": _with(ALLOCATE, ("granted", 0, "food"), 25000),
    "option inconnue": _with(TIME_USE, ("option",), "migrate"),
    "heures demandées": _with(TIME_USE, ("hours",), 0.5),
    "option absente": {"kind": "time_use"},
    "soins sans malade": {"kind": "care", "option": "seek"},
    "malade mal formé": _with(CARE, ("member",), "père"),
    "option de soins inconnue": _with(CARE, ("option",), "pray"),
    "montant des soins": _with(CARE, ("amount",), 40000),
    "inscription sans membre": {"kind": "enrollment", "option": "enroll"},
    "option d'inscription inconnue": _with(ENROLLMENT, ("option",), "madrasa"),
    "frais d'inscription": _with(ENROLLMENT, ("cost",), 5045),
}


@pytest.mark.parametrize("payload", INVALID.values(), ids=INVALID.keys())
def test_invalid_actions_are_refused_by_pydantic_and_by_the_schema(
    payload: dict[str, Any],
) -> None:
    with pytest.raises(pydantic.ValidationError):
        parse_action(json.dumps(payload))
    assert not _conforms(payload, action_json_schema())


def test_member_granted_twice_is_refused() -> None:
    """Contrainte entre éléments, hors de portée du schéma : seule la validation la voit."""
    payload = _with(ALLOCATE, ("granted", 1, "member"), "h0000-p0")
    with pytest.raises(pydantic.ValidationError, match="plusieurs fois"):
        parse_action(json.dumps(payload))
    assert _conforms(payload, action_json_schema())  # écart connu, couvert par la validation


# --- schéma exporté


def _nodes(node: Any) -> list[dict[str, Any]]:
    """Tous les nœuds-schémas, ``$defs`` compris."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        found.append(node)
        for key, value in node.items():
            children = value.values() if key in ("properties", "$defs") else [value]
            for child in children:
                found.extend(_nodes(child))
    elif isinstance(node, list):
        for item in node:
            found.extend(_nodes(item))
    return found


SUPPORTED_KEYWORDS = {
    "$defs",
    "$ref",
    "oneOf",
    "const",
    "enum",
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "minItems",
    "pattern",
}


def _conforms(value: Any, schema: dict[str, Any], defs: dict[str, Any] | None = None) -> bool:
    """Validateur JSON Schema réduit aux mots-clés ``SUPPORTED_KEYWORDS``."""
    defs = schema.get("$defs", {}) if defs is None else defs
    if "$ref" in schema:
        return _conforms(value, defs[schema["$ref"].removeprefix("#/$defs/")], defs)
    if "oneOf" in schema:
        return sum(_conforms(value, option, defs) for option in schema["oneOf"]) == 1
    if "const" in schema and value != schema["const"]:
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    match schema.get("type"):
        case "object":
            if not isinstance(value, dict):
                return False
            properties = schema.get("properties", {})
            if schema.get("additionalProperties") is False and set(value) - set(properties):
                return False
            if set(schema.get("required", ())) - set(value):
                return False
            return all(_conforms(v, properties[k], defs) for k, v in value.items())
        case "array":
            return (
                isinstance(value, list)
                and len(value) >= schema.get("minItems", 0)
                and all(_conforms(item, schema["items"], defs) for item in value)
            )
        case "string":
            return isinstance(value, str) and _matches(schema.get("pattern"), value)
        case "boolean":
            return isinstance(value, bool)
    raise AssertionError(f"nœud de schéma non prévu : {schema}")


def _matches(pattern: str | None, value: str) -> bool:
    """Motif au sens de JSON Schema (ECMA-262) pour un motif ancré : classes ASCII, et ``$``
    sans le saut de ligne final que ``re`` tolère."""
    if pattern is None:
        return True
    assert pattern.startswith("^") and pattern.endswith("$"), pattern
    core = pattern.removeprefix("^").removesuffix("$")
    return re.fullmatch(core, value, re.ASCII) is not None


def test_schema_uses_only_the_supported_keywords() -> None:
    """Sous-ensemble standard de JSON Schema, sans le mot-clé OpenAPI ``discriminator`` :
    c'est ce sous-ensemble que le décodage contraint du serveur devra accepter (phase 3)."""
    for domain in (None, DecisionDomain.DEMAND, DecisionDomain.ALLOCATION):
        for node in _nodes(action_json_schema(domain)):
            assert set(node) <= SUPPORTED_KEYWORDS, set(node) - SUPPORTED_KEYWORDS


def test_schema_has_no_numeric_field() -> None:
    """Règle dure 4 : aucune valeur numérique ; toute chaîne est fermée par une énumération,
    une constante ou un motif (identifiant de membre)."""
    for node in _nodes(action_json_schema()):
        kind = node.get("type")
        assert kind in (None, "object", "array", "string", "boolean"), node
        if kind == "string":
            assert {"enum", "const", "pattern"} & set(node), node


def test_schema_has_no_natural_language() -> None:
    """Règle dure 3 : ni titre ni description ; le sens des champs est donné par les gabarits
    de prompts (SM18)."""
    assert '"title"' not in render_action_schema()
    assert '"description"' not in render_action_schema()


def test_objects_are_closed_and_fully_required() -> None:
    for node in _nodes(action_json_schema()):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False, node
            assert set(node["required"]) == set(node["properties"]), node


def test_schema_enumerations_follow_the_code() -> None:
    defs = action_json_schema()["$defs"]
    assert defs["DemandLevel"]["enum"] == [level.value for level in DemandLevel]
    assert defs["TimeUseOption"]["enum"] == [option.value for option in TimeUseOption]
    priority = defs["EducationOwnTier"]["properties"]["priority"]
    assert priority["enum"] == list(PRIORITIES)


def test_domain_schema_is_the_schema_of_its_action() -> None:
    demand = action_json_schema(DecisionDomain.DEMAND)
    assert demand["properties"]["kind"] == {"const": "demand", "type": "string"}
    assert _conforms(DEMAND, demand)
    assert not _conforms(ALLOCATE, demand)


def test_exported_schema_file_follows_the_code() -> None:
    assert SCHEMA_FILE.read_text(encoding="utf-8") == render_action_schema(), (
        "schéma exporté périmé : python scripts/export_schemas.py"
    )


# --- domaines


def test_each_action_type_belongs_to_one_domain() -> None:
    domains = [action.domain for action in ACTION_TYPES]
    assert len(set(domains)) == len(domains)
    for action in ACTION_TYPES:
        assert issubclass(action, DomainAction)
        assert action_type(action.domain) is action


@pytest.mark.parametrize(
    "domain",
    [
        d
        for d in DecisionDomain
        if d
        not in (
            DecisionDomain.DEMAND,
            DecisionDomain.ALLOCATION,
            DecisionDomain.TIME_USE,
            DecisionDomain.CARE,
            DecisionDomain.ENROLLMENT,
        )
    ],
)
def test_domains_of_later_phases_have_no_action_yet(domain: DecisionDomain) -> None:
    with pytest.raises(ProtocolError, match="pas d'action"):
        action_type(domain)


@given(st.integers(0, 20_000), st.integers(0, 50))
def test_person_id_pattern_matches_generated_ids(household: int, person: int) -> None:
    person_id = make_person_id(make_household_id(household), person)
    assert re.fullmatch(PERSON_ID_PATTERN, person_id)


@given(st.one_of(st.text(), st.from_regex(r"h\d{4,6}-p\d{1,3}\n?", fullmatch=True)))
def test_member_identifier_is_read_alike_by_pydantic_and_by_the_schema(member: str) -> None:
    payload = _with(ALLOCATE, ("granted", 0, "member"), member)
    try:
        parse_action(json.dumps(payload))
        accepted = True
    except pydantic.ValidationError:
        accepted = False
    assert accepted == _conforms(payload, action_json_schema())


# --- propriété : toute action valide fait l'aller-retour et respecte le schéma

levels = st.sampled_from(DemandLevel)
member_ids = st.builds(
    make_person_id, st.builds(make_household_id, st.integers(0, 20_000)), st.integers(0, 12)
)
grants = st.builds(MemberGrant, member=member_ids, food=levels, other=levels)
education = st.one_of(
    st.builds(
        EducationOwnTier,
        placement=st.just("own_tier"),
        priority=st.sampled_from(PRIORITIES),
        borrow=st.booleans(),
    ),
    st.just(EducationInRemainder(placement="in_remainder")),
)
structures = st.one_of(
    st.builds(
        TieredStructure,
        tiering=st.just("tiers"),
        education=education,
        extra_repayment=st.booleans(),
        savings_reserve=st.booleans(),
    ),
    st.just(ProrataStructure(tiering="prorata")),
)
actions = st.one_of(
    st.builds(DemandAction, kind=st.just("demand"), food=levels, other=levels),
    st.builds(TimeUseAction, kind=st.just("time_use"), option=st.sampled_from(TimeUseOption)),
    st.builds(
        CareAction, kind=st.just("care"), member=member_ids, option=st.sampled_from(CareOption)
    ),
    st.builds(
        EnrollmentAction,
        kind=st.just("enrollment"),
        member=member_ids,
        option=st.sampled_from(EnrollmentOption),
    ),
    st.builds(
        AllocationAction,
        kind=st.just("allocate"),
        granted=st.lists(grants, min_size=1, max_size=8, unique_by=lambda g: g.member).map(tuple),
        structure=structures,
    ),
)


@given(actions)
def test_valid_actions_round_trip_and_conform_to_the_schema(
    action: DemandAction | AllocationAction | TimeUseAction | CareAction | EnrollmentAction,
) -> None:
    payload = action.model_dump_json()
    assert parse_action(payload) == action
    assert _conforms(json.loads(payload), action_json_schema())


# --- options de référence de la configuration (ODD v2 SM6.1, tableau des options)

COMPILED = {
    # gabarit : (palier, éducation dans le reste, emprunt pour l'éducation, remboursement
    # supplémentaire, réserve d'épargne) ; None : sans objet pour la structure « prorata »
    "G1": ("tiers", False, False, False, False),
    "G2": ("tiers", True, None, False, False),
    "G3": ("prorata", None, None, None, None),
    "G4": ("tiers", False, False, True, False),
    "G5": ("tiers", False, True, False, False),
    "G6": ("tiers", False, False, False, True),
}


def _summary(
    structure: TieredStructure | ProrataStructure,
) -> tuple[str, bool | None, bool | None, bool | None, bool | None]:
    if isinstance(structure, ProrataStructure):
        return ("prorata", None, None, None, None)
    rule = structure.education
    in_remainder = isinstance(rule, EducationInRemainder)
    borrow = None if isinstance(rule, EducationInRemainder) else rule.borrow
    return ("tiers", in_remainder, borrow, structure.extra_repayment, structure.savings_reserve)


def test_reference_options_are_fourteen_distinct_structures_in_order() -> None:
    """Une structure, une option : la priorité scolaire n'est déclinée que là où elle a un effet
    (choix de l'auteur, J88). L'ordre compte : le monde mélange le catalogue, et les empreintes en
    dépendent (J85)."""
    expected: list[str] = []
    for kind in COMPILED:
        expected += [kind] if kind in ("G2", "G3") else [f"{kind}/{p}" for p in PRIORITIES]
    assert list(REFERENCE_STRUCTURES) == expected
    assert len(expected) == len(set(REFERENCE_STRUCTURES.values())) == 14


@pytest.mark.parametrize("kind", list(COMPILED))
@pytest.mark.parametrize("priority", PRIORITIES)
def test_reference_options_follow_the_table_of_the_odd(
    kind: str, priority: EducationPriority
) -> None:
    structure = reference_structure(kind, priority)
    assert _summary(structure) == COMPILED[kind]
    if isinstance(structure, TieredStructure) and isinstance(structure.education, EducationOwnTier):
        assert structure.education.priority == priority
    grant = MemberGrant(member="h0000-p0", food=DemandLevel.NORM, other=DemandLevel.NORM)
    action = AllocationAction(kind="allocate", granted=(grant,), structure=structure)
    assert parse_action(action.model_dump_json()) == action
