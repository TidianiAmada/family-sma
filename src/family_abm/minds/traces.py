"""Traces des esprits (ODD v2 SM13 ; J72 (2), option (b) de J70 (3)).

L'orchestrateur n'appelle sur un esprit que ``deliberate``, qui rend un plan et rien d'autre.
Ce qu'il faut pour expliquer une délibération passe par un collecteur injecté dans l'esprit à
sa construction : l'esprit y inscrit une trace (``MindTrace``) par délibération, et ne garde
lui-même que ce qui lui sert à décider. Le modèle construit le collecteur (``model/traces.py``)
et le vide à chaque pas vers les sorties ; seuls ``model/`` et ``io/`` le lisent, le monde et
les agents ne l'importent pas (règle dure 7 ; contrats C6, C13).

Module feuille : il n'importe que le noyau et, au besoin, le protocole (contrat C12), pour que
tout esprit, le témoin et l'inférence puissent l'importer.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from family_abm.core.types import DecisionDomain, MindKind, PersonId, Step

type JsonValue = (
    str | int | float | bool | None | tuple["JsonValue", ...] | Mapping[str, "JsonValue"]
)
"""Valeur du détail d'une trace, écrite telle quelle en JSON (colonne ``detail``)."""


@dataclass(frozen=True, slots=True)
class MindTrace:
    """Trace d'une délibération : de quoi l'expliquer sans lire l'esprit (SM13).

    Les champs communs aux deux esprits sont typés ; ``detail`` porte ce qui est propre à
    l'esprit : critères et candidats évalués pour le témoin (SM21), empreinte de l'appel au
    modèle de langage pour ``LLMMind`` (SM18). Les champs sont figés, mais ``detail`` n'est en
    lecture seule que par son type : une trace n'est pas hachable, et nul ne la modifie après
    l'avoir inscrite.
    """

    step: Step
    person_id: PersonId  # le délibérant
    domain: DecisionDomain
    member: PersonId  # membre concerné : le délibérant, sauf pour les soins d'un mineur (J80)
    mind_kind: MindKind  # colonne ``mind`` de la table
    label: str  # option retenue : niveau, option de référence, ou résumé du plan
    reason: str  # pourquoi cette option : pour le témoin, « threshold » ou « fallback »
    detail: Mapping[str, JsonValue]


type TraceSink = Callable[[MindTrace], None]
"""Où un esprit inscrit ses traces : la méthode ``record`` du collecteur du modèle. Simple type
d'appelable, pour que ``Mind`` reste la seule classe abstraite du dépôt (règle dure 2,
``tests/architecture/test_minds.py``)."""
