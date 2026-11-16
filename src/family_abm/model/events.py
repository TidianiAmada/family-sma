"""Journal des événements du modèle.

Les sous-modèles y inscriront leurs événements à partir du lot L3 : pertes et retours à
l'emploi, retraite, épisodes de santé (SM2, SM3), inscriptions (SM10), arriérés (SM12), et
les chocs des scénarios (L6). La maturation (SM1) n'en produit pas : elle est continue.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from family_abm.core.types import HouseholdId, PersonId, Step


@dataclass(frozen=True, slots=True)
class ModelEvent:
    step: Step
    type: str  # types endogènes (04 §2.7) puis types de scénario (03 §10)
    household_id: HouseholdId
    person_id: PersonId | None = None
    detail: Mapping[str, str] = field(default_factory=dict)
    origin: str = "endogenous"  # "endogenous" | "scenario" (04 §2.7)
