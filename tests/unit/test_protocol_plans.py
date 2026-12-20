"""Plans compilés et déclencheurs : format du protocole (ODD v2 SM16, SM6.3 ; J71 ; T-114).

Critères d'acceptation :
- un plan porte une seule règle, l'action d'un domaine ; son domaine est celui de son action ;
- un plan valide se lit depuis le JSON et redonne le même objet ; clé inconnue, action
  invalide ou conversion de type sont refusées, comme pour les actions ;
- le schéma JSON du plan reprend les définitions des actions, sans champ numérique (règle
  dure 4) ni texte en langage naturel (règle dure 3) ; le fichier exporté
  ``docs/schemas/plans.schema.json`` suit le code ;
- un déclencheur nomme un membre si et seulement s'il porte sur l'état d'un membre.
"""

import json
from pathlib import Path
from typing import Any

import pydantic
import pytest

from family_abm.core.types import DecisionDomain
from family_abm.protocol.actions import (
    AllocationAction,
    DemandAction,
    DemandLevel,
    MemberGrant,
    ProrataStructure,
    action_json_schema,
)
from family_abm.protocol.plans import (
    MEMBER_TRIGGERS,
    Plan,
    Trigger,
    TriggerKind,
    parse_plan,
    plan_json_schema,
    render_plan_schema,
)

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "docs" / "schemas" / "plans.schema.json"
DEMAND = {"kind": "demand", "food": "norm", "other": "sub"}
ALLOCATE = {
    "kind": "allocate",
    "granted": [{"member": "h0000-p0", "food": "norm", "other": "sub"}],
    "structure": {"tiering": "prorata"},
}


def test_a_plan_carries_one_action_and_its_domain() -> None:
    demand = DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.SUB)
    grant = MemberGrant(member="h0000-p0", food=DemandLevel.NORM, other=DemandLevel.SUB)
    allocate = AllocationAction(
        kind="allocate", granted=(grant,), structure=ProrataStructure(tiering="prorata")
    )
    assert Plan(action=demand).domain is DecisionDomain.DEMAND
    assert Plan(action=allocate).domain is DecisionDomain.ALLOCATION
    assert set(Plan.model_fields) == {"action"}  # ni montant, ni date, ni durée (SM16)


@pytest.mark.parametrize("action", [DEMAND, ALLOCATE])
def test_a_valid_plan_round_trips_through_json(action: dict[str, Any]) -> None:
    payload = json.dumps({"action": action})
    plan = parse_plan(payload)
    assert parse_plan(plan.model_dump_json()) == plan
    assert plan.action.kind == action["kind"]


@pytest.mark.parametrize(
    "payload",
    [
        {},  # action absente
        {"action": DEMAND, "months": 3},  # clé inconnue : la durée n'appartient pas au plan
        {"action": {**DEMAND, "food": "plenty"}},  # valeur hors énumération
        {"action": {**DEMAND, "kind": "allocate"}},  # discriminant incohérent
        {"action": [DEMAND]},  # une seule règle en phase 1
        {"action": {**ALLOCATE, "structure": {"tiering": "prorata", "savings_reserve": True}}},
    ],
)
def test_invalid_plans_are_refused(payload: dict[str, Any]) -> None:
    with pytest.raises(pydantic.ValidationError):
        parse_plan(json.dumps(payload))


def test_a_plan_is_immutable() -> None:
    plan = parse_plan(json.dumps({"action": DEMAND}))
    with pytest.raises(pydantic.ValidationError):
        plan.action = plan.action  # type: ignore[misc]


def _nodes(node: Any) -> list[dict[str, Any]]:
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


def test_the_plan_schema_reuses_the_action_definitions() -> None:
    """Le schéma du plan est celui des actions sous la clé ``action`` : mêmes définitions,
    mêmes contrôles par le décodage contraint (SM18)."""
    schema = plan_json_schema()
    actions = action_json_schema()
    assert schema["$defs"] == actions["$defs"]
    assert schema["properties"]["action"] == {"oneOf": actions["oneOf"]}
    assert schema["required"] == ["action"] and schema["additionalProperties"] is False


def test_the_plan_schema_has_no_number_and_no_text() -> None:
    for node in _nodes(plan_json_schema()):
        assert node.get("type") in (None, "object", "array", "string", "boolean"), node
        assert not {"title", "description", "discriminator"} & set(node), node


def test_exported_plan_schema_file_follows_the_code() -> None:
    assert SCHEMA_FILE.read_text(encoding="utf-8") == render_plan_schema(), (
        "schéma exporté périmé : python scripts/export_schemas.py"
    )


# --- déclencheurs


@pytest.mark.parametrize("kind", list(TriggerKind))
def test_a_trigger_names_a_member_iff_it_is_about_a_member(kind: TriggerKind) -> None:
    if kind in MEMBER_TRIGGERS:
        assert Trigger(kind=kind, member="h0000-p2").member == "h0000-p2"
        with pytest.raises(pydantic.ValidationError, match="incohérent"):
            Trigger(kind=kind)
    else:
        assert Trigger(kind=kind).member is None
        with pytest.raises(pydantic.ValidationError, match="incohérent"):
            Trigger(kind=kind, member="h0000-p2")


def test_a_trigger_member_is_a_well_formed_identifier() -> None:
    with pytest.raises(pydantic.ValidationError):
        Trigger(kind=TriggerKind.HEALTH, member="father")


def test_the_trigger_vocabulary_is_closed() -> None:
    """SM6.3 : les déclencheurs de la phase 1, dans l'ordre où le monde les rapporte, puis le
    motif générique ``member``, sous lequel un délibérant reçoit la santé ou le statut d'un autre
    membre (J72 (3))."""
    assert [k.value for k in TriggerKind] == [
        "no_plan",
        "expired",
        "health",
        "status",
        "coverage",
        "demand",
        "options",
        "member",
    ]
