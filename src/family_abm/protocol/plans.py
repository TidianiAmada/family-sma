"""Plans compilés et déclencheurs : le contrat de la délibération espacée (ODD v2 SM6.3, SM16 ;
J71 ; T-114).

Une délibération produit un **plan compilé** (``Plan``), que le monde applique chaque mois,
sans rappeler l'esprit, jusqu'au prochain **déclencheur** (``Trigger``). En phase 1, un plan
porte une seule règle, inconditionnelle : l'action du domaine (``protocol.actions``), en
niveaux et en structure, jamais en montants (règle dure 4). Il ne porte ni date ni durée :
l'échéance et les déclencheurs sont des règles du monde (``world.triggers``), les mêmes pour
les deux esprits (règle dure 2).

Les déclencheurs vont du monde à l'esprit, comme les refus motivés : un motif fermé et le
membre en cause, sans texte, puisque le retour au modèle de langage est rédigé par les
gabarits de prompts (SM18 ; règle dure 3). Le délibérant reçoit les déclencheurs tels que le
monde les a détectés, et sa situation porte l'état de chaque membre qu'ils nomment (décision D3,
J82 ; J89).
"""

import json
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from family_abm.core.types import DecisionDomain
from family_abm.protocol.actions import Action, ActionModel, MemberRef, structural_schema


class Plan(ActionModel):
    """Plan compilé (SM16) : l'action que le monde applique chaque mois dans son domaine, tant
    que le plan est en vigueur (SM6.3). Immuable et strict, comme les actions."""

    action: Action

    @property
    def domain(self) -> DecisionDomain:
        """Domaine de décision du plan : celui de son action."""
        return self.action.domain


class TriggerKind(StrEnum):
    """Motif d'une délibération (SM6.3), détecté par le monde, dans l'ordre où il les rapporte."""

    NO_PLAN = "no_plan"  # aucun plan en vigueur dans le domaine (première décision)
    EXPIRED = "expired"  # échéance du plan atteinte (régime de délibération)
    HEALTH = "health"  # état de maladie d'un membre différent de celui de l'adoption
    STATUS = "status"  # statut d'activité d'un membre différent (emploi, retraite)
    COVERAGE = "coverage"  # part servie d'un membre passée de l'autre côté du seuil de SM5
    DEMAND = "demand"  # niveaux demandés par un membre différents (allocation seulement)
    OPTIONS = "options"  # options d'usage du temps ouvertes différentes (usage du temps, J79)


MEMBER_TRIGGERS = frozenset(
    {
        TriggerKind.HEALTH,
        TriggerKind.STATUS,
        TriggerKind.COVERAGE,
        TriggerKind.DEMAND,
        TriggerKind.OPTIONS,
    }
)
"""Déclencheurs qui portent sur l'état d'un membre, et le nomment."""


class Trigger(BaseModel):
    """Déclencheur d'une délibération : un motif fermé et, s'il porte sur l'état d'un membre,
    ce membre."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: TriggerKind
    member: MemberRef | None = None

    @model_validator(mode="after")
    def _member_named_when_relevant(self) -> Self:
        if (self.kind in MEMBER_TRIGGERS) != (self.member is not None):
            raise ValueError(f"déclencheur {self.kind.value!r} : membre {self.member!r} incohérent")
        return self


def parse_plan(payload: str | bytes) -> Plan:
    """Lit un plan en JSON (seule lecture d'une charge externe, comme ``parse_action``) ; lève
    ``pydantic.ValidationError`` s'il est invalide."""
    return Plan.model_validate_json(payload)


def plan_json_schema() -> dict[str, Any]:
    """Schéma JSON structurel d'un plan, sans titre ni description (SM16)."""
    structural: dict[str, Any] = structural_schema(Plan.model_json_schema())
    return structural


def render_plan_schema() -> str:
    """Texte canonique du schéma des plans, exporté dans ``docs/schemas/plans.schema.json``
    (``scripts/export_schemas.py``)."""
    return json.dumps(plan_json_schema(), ensure_ascii=False, indent=2) + "\n"
