"""Moteur de décision de la V1 : satisficing paramétré (ODD SM6).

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

Chaque décision tire dans le flux du décideur un mélange du catalogue, une uniforme pour
l'impulsivité et une pour l'arrondi de K, quel que soit le résultat (nombres aléatoires
communs).
"""

import math
from collections.abc import Sequence

import numpy as np

from family_abm.cognition.maturation import stochastic_round
from family_abm.core.errors import DecisionError
from family_abm.decision.engine import (
    Decision,
    DecisionEngine,
    DecisionProblem,
    EffectiveCognitiveProfile,
    Evaluation,
)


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


class SatisficingEngine(DecisionEngine):
    """Satisficing de la V1 : aspirations fixes, anticipations naïves, β = δ = 1."""

    def decide[T](
        self,
        problem: DecisionProblem[T],
        profile: EffectiveCognitiveProfile,
        rng: np.random.Generator,
    ) -> Decision[T]:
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
        return Decision(
            problem.domain, choice, problem.label(choice), "fallback", tuple(evaluated), k
        )
