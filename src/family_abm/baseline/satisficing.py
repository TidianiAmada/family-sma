"""Satisficing paramétré du témoin ``RuleMind`` (ODD v1.0 SM6 ; v2 SM21 ; J70).

Un domaine de décision instancié (``DecisionProblem``) porte la liste d'options que le monde a
présentée au décideur, statu quo en tête, déjà ordonnée par son impulsivité ι et coupée à son
budget de recherche K (``world.presentation`` ; v1.0 SM6, 1. et 2. ; J88). ``satisfice`` la
parcourt dans l'ordre :

1. Évaluation sur les mois 0 … ⌊H⌋ et, si H n'est pas entier, sur le mois ⌊H⌋ + 1 avec un
   poids réduit à ``H − ⌊H⌋`` (J40) : ``v_c = Σ ω_h·c_h / Σ ω_h``, ``ω_0 = 1``,
   ``ω_h = β·δ^h`` ; en V1, β = δ = 1 (moyenne simple).
2. Arrêt : le premier candidat qui passe tous les critères (règle conjonctive).
3. Repli : le candidat évalué qui maximise le nombre de critères passés, puis les critères
   dans leur ordre de priorité (ordre lexicographique) ; à égalité, le premier de la liste, donc
   le statu quo s'il est parmi les ex aequo.

Le satisficing est déterministe : ses seuls tirages, ceux de la liste, sont faits par le monde.
Le même moteur sert tous les domaines et tous les âges : le bébé est le cas d'une seule option
présentée et d'un horizon nul. Il ne lit jamais l'affect (contrat C4).

Avant T-113, ce moteur était une implémentation de ``DecisionEngine``, point polymorphe de
l'ODD v1.0 ; le seul point polymorphe est désormais ``Mind.deliberate()`` (règle dure 2), et le
satisficing une fonction du témoin.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain


@dataclass(frozen=True, slots=True)
class Criterion:
    """Critère d'un domaine : passe si ``v ≥ seuil``, ou ``v ≤ seuil`` si ``at_most``."""

    name: str
    threshold: float
    at_most: bool = False

    def passes(self, value: float) -> bool:
        return value <= self.threshold if self.at_most else value >= self.threshold

    def score(self, value: float) -> float:
        """Valeur orientée « plus grand vaut mieux », pour le repli lexicographique."""
        return -value if self.at_most else value


@dataclass(frozen=True, slots=True)
class DecisionProblem[T]:
    """Un domaine de décision instancié pour un décideur et un pas.

    ``evaluate(option, n)`` rend les valeurs des critères (dans l'ordre de ``criteria``) pour
    les mois projetés 0 … n − 1, sous les anticipations du décideur.
    """

    domain: DecisionDomain
    options: Sequence[T]  # options présentées, dans l'ordre où elles s'examinent
    label: Callable[[T], str]
    criteria: Sequence[Criterion]  # ordre de priorité
    evaluate: Callable[[T, int], Sequence[Sequence[float]]]


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Un candidat évalué : valeurs agrégées des critères et critères passés."""

    label: str
    values: tuple[float, ...]
    passed: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class Decision[T]:
    """Choix et de quoi l'expliquer : candidats évalués, valeurs des critères, raison (SM6, 6.) ;
    le témoin en fait sa trace (``minds.traces``)."""

    domain: DecisionDomain
    choice: T
    label: str
    reason: Literal["threshold", "fallback"]
    evaluated: tuple[Evaluation, ...]


def month_weights(horizon: float) -> list[float]:
    """Poids ``ω_h`` des mois projetés sous un horizon H, en mois : 1 par mois entier (β = δ = 1
    en V1), et la partie fractionnaire de H pour le dernier (J40)."""
    whole = math.floor(horizon)
    fraction = horizon - whole
    return [1.0] * (1 + whole) + ([fraction] if fraction > 0 else [])


def aggregate(
    values_by_month: Sequence[Sequence[float]], weights: Sequence[float]
) -> tuple[float, ...]:
    """Moyenne pondérée de chaque critère sur les mois projetés."""
    if len(values_by_month) != len(weights):
        raise ValueError(
            f"{len(values_by_month)} mois évalués pour {len(weights)} poids de l'horizon"
        )
    weighted = [(w, month) for w, month in zip(weights, values_by_month, strict=True) if w > 0]
    total = sum(w for w, _ in weighted)  # un mois de poids nul est ignoré (0·∞ indéfini)
    return tuple(
        sum(w * month[c] for w, month in weighted) / total for c in range(len(values_by_month[0]))
    )


def satisfice[T](problem: DecisionProblem[T], horizon: float) -> Decision[T]:
    """Choisit une option du problème par satisficing, dans l'ordre de ses options, sur
    l'horizon H du décideur en mois (aspirations fixes, anticipations naïves, β = δ = 1 en
    V1).

    Raises
    ------
    DecisionError
        Problème sans option.

    Référence : ODD v1.0 SM6 ; v2 SM21.
    """
    if not problem.options:
        raise DecisionError(f"domaine {problem.domain} : aucune option")
    weights = month_weights(horizon)
    criteria = problem.criteria
    evaluated: list[Evaluation] = []
    for option in problem.options:
        values = aggregate(problem.evaluate(option, len(weights)), weights)
        passed = tuple(c.passes(v) for c, v in zip(criteria, values, strict=True))
        evaluated.append(Evaluation(problem.label(option), values, passed))
        if all(passed):
            return Decision(
                problem.domain, option, problem.label(option), "threshold", tuple(evaluated)
            )

    def rank(index: int) -> tuple[int, tuple[float, ...]]:
        evaluation = evaluated[index]
        scores = tuple(c.score(v) for c, v in zip(criteria, evaluation.values, strict=True))
        return sum(evaluation.passed), scores

    best = max(range(len(evaluated)), key=rank)  # premier des ex aequo
    choice = problem.options[best]
    return Decision(problem.domain, choice, problem.label(choice), "fallback", tuple(evaluated))
