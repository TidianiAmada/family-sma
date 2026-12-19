"""Satisficing paramétré du témoin ``RuleMind`` (ODD v1.0 SM6 ; v2 SM21 ; J70).

Un domaine de décision instancié (``DecisionProblem``) est résolu par ``satisfice`` avec le
profil effectif du décideur, tiré de son profil d'échafaudage (SM1) :

1. Ordre des candidats : statu quo en tête, puis, avec probabilité ι, l'option la plus
   gratifiante immédiatement, puis le reste du catalogue mélangé (J55 : l'impulsivité joue sur
   la recherche d'alternatives ; un agent à K = 1 reste à son statu quo).
2. Budget de recherche : ``K`` arrondi stochastiquement à chaque décision (SM1).
3. Évaluation sur les mois 0 … ⌊H⌋ et, si H n'est pas entier, sur le mois ⌊H⌋ + 1 avec un
   poids réduit à ``H − ⌊H⌋`` (J40) : ``v_c = Σ ω_h·c_h / Σ ω_h``, ``ω_0 = 1``,
   ``ω_h = β·δ^h`` (β = δ = 1 en V1, moyenne simple).
4. Arrêt : le premier candidat qui passe tous les critères (règle conjonctive).
5. Repli : le candidat évalué qui maximise le nombre de critères passés, puis les critères
   dans leur ordre de priorité (ordre lexicographique).

Chaque décision tire dans le générateur du décideur un mélange du catalogue, une uniforme pour
l'impulsivité et une pour l'arrondi de K, quel que soit le résultat (nombres aléatoires
communs). Le même moteur sert tous les domaines et tous les âges : le bébé est le cas K = 1,
H = 0. Il ne lit jamais l'affect (contrat C4).

Avant T-113, ce moteur était une implémentation de ``DecisionEngine``, point polymorphe de
l'ODD v1.0 ; le seul point polymorphe est désormais ``Mind.deliberate()`` (règle dure 2), et le
satisficing une fonction du témoin.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from family_abm.cognition.maturation import ProfileValues, stochastic_round
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain


@dataclass(frozen=True, slots=True)
class EffectiveCognitiveProfile:
    """Paramètres du satisficing pour une décision : le profil d'échafaudage à l'âge du
    décideur (V1). ``K`` reste réel : il est arrondi stochastiquement à chaque décision, dans le
    générateur du décideur (SM1)."""

    max_alternatives: float  # K̃
    planning_horizon: float  # H̃, mois, réel (J40)
    impulsivity: float  # ι
    present_bias: float = 1.0  # β, 1 en V1
    discount_factor: float = 1.0  # δ, 1 en V1

    @classmethod
    def from_profile(cls, profile: ProfileValues) -> "EffectiveCognitiveProfile":
        """Profil effectif de la V1 : le profil d'échafaudage à l'âge du décideur."""
        k, h, i = (profile[n] for n in ("max_alternatives", "planning_horizon", "impulsivity"))
        if k is None or h is None or i is None:
            raise DecisionError(f"profil de décision non défini à {profile.age_years:.2f} ans")
        return cls(max_alternatives=k, planning_horizon=h, impulsivity=i)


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
    les mois projetés 0 … n − 1, sous les anticipations du décideur. ``status_quo`` désigne
    une option par son étiquette ; ``most_gratifying`` les options également gratifiantes
    (toutes les déclinaisons de G5, par exemple) : la première dans l'ordre mélangé est retenue.
    """

    domain: DecisionDomain
    options: Sequence[T]  # ordre du catalogue
    label: Callable[[T], str]
    criteria: Sequence[Criterion]  # ordre de priorité
    evaluate: Callable[[T, int], Sequence[Sequence[float]]]
    most_gratifying: tuple[str, ...]
    status_quo: str | None = None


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
    k: int  # budget de recherche tiré pour cette décision


def month_weights(profile: EffectiveCognitiveProfile) -> list[float]:
    """Poids ``ω_h`` des mois projetés ; le dernier mois est pondéré par la partie
    fractionnaire de H (J40)."""
    horizon = profile.planning_horizon
    whole = math.floor(horizon)
    weights = [1.0] + [
        profile.present_bias * profile.discount_factor**h for h in range(1, whole + 1)
    ]
    fraction = horizon - whole
    if fraction > 0:
        weights.append(fraction * profile.present_bias * profile.discount_factor ** (whole + 1))
    return weights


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


def candidate_order[T](
    problem: DecisionProblem[T], impulsivity: float, rng: np.random.Generator
) -> list[T]:
    """Ordre d'évaluation : statu quo, puis, avec probabilité ι, la première option la plus
    gratifiante dans l'ordre mélangé, puis le reste du catalogue mélangé (J55)."""
    options = list(problem.options)
    ordered = [options[i] for i in rng.permutation(len(options))]
    impulsive = rng.random() < impulsivity
    if impulsive:
        _to_front(ordered, problem, problem.most_gratifying)
    if problem.status_quo is not None:
        _to_front(ordered, problem, (problem.status_quo,))
    return ordered


def _to_front[T](ordered: list[T], problem: DecisionProblem[T], labels: Sequence[str]) -> None:
    found = next((o for o in ordered if problem.label(o) in labels), None)
    if found is not None:
        ordered.remove(found)
        ordered.insert(0, found)


def satisfice[T](
    problem: DecisionProblem[T],
    profile: EffectiveCognitiveProfile,
    rng: np.random.Generator,
) -> Decision[T]:
    """Choisit une option du problème par satisficing, avec le profil effectif du décideur et
    ses propres tirages (aspirations fixes, anticipations naïves, β = δ = 1 en V1)."""
    if not problem.options:
        raise DecisionError(f"domaine {problem.domain} : aucune option")
    ordered = candidate_order(problem, profile.impulsivity, rng)
    k = min(len(ordered), max(1, stochastic_round(profile.max_alternatives, rng)))
    weights = month_weights(profile)
    criteria = problem.criteria
    evaluated: list[Evaluation] = []
    for option in ordered[:k]:
        values = aggregate(problem.evaluate(option, len(weights)), weights)
        passed = tuple(c.passes(v) for c, v in zip(criteria, values, strict=True))
        evaluated.append(Evaluation(problem.label(option), values, passed))
        if all(passed):
            return Decision(
                problem.domain, option, problem.label(option), "threshold", tuple(evaluated), k
            )

    def rank(index: int) -> tuple[int, tuple[float, ...]]:
        evaluation = evaluated[index]
        scores = tuple(c.score(v) for c, v in zip(criteria, evaluation.values, strict=True))
        return sum(evaluation.passed), scores

    best = max(range(len(evaluated)), key=rank)  # premier des ex aequo
    choice = ordered[best]
    return Decision(problem.domain, choice, problem.label(choice), "fallback", tuple(evaluated), k)
