"""Interface du seul point polymorphe : ``decide(domaine, candidats, évaluer, critères,
seuils, profil_effectif, rng) → (choix, journal)`` (ODD SM6).

Un même moteur sert tous les domaines (demande de consommation, allocation du chef, puis
usage du temps et recours aux soins) et tous les âges : le bébé est le cas K = 1, H = 0. Le
polymorphisme porte sur le niveau cognitif (V1/V2/V3, SM20), jamais sur le type de membre.
Le moteur ne lit jamais l'affect : il reçoit un ``EffectiveCognitiveProfile`` (règle 7).
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from family_abm.cognition.maturation import ProfileValues
from family_abm.core.errors import DecisionError


@dataclass(frozen=True, slots=True)
class EffectiveCognitiveProfile:
    """Paramètres du moteur pour une décision : ``ProfileSchedule(âge)`` en V1 ; modulé par
    l'affect en V3 (SM17), en amont du moteur. ``K`` reste réel : il est arrondi
    stochastiquement à chaque décision, dans le flux ``cognition`` du décideur (SM1)."""

    max_alternatives: float  # K̃
    planning_horizon: float  # H̃, mois, réel (J40)
    impulsivity: float  # ι
    present_bias: float = 1.0  # β, 1 en V1
    discount_factor: float = 1.0  # δ, 1 en V1

    @classmethod
    def from_profile(cls, profile: ProfileValues) -> "EffectiveCognitiveProfile":
        """Profil effectif de la V1 : le calendrier de maturation à l'âge du décideur."""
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

    domain: str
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
    """Choix et journal : candidats évalués, valeurs des critères, raison (SM6, 6.)."""

    domain: str
    choice: T
    label: str
    reason: Literal["threshold", "fallback"]
    evaluated: tuple[Evaluation, ...]
    k: int  # budget de recherche tiré pour cette décision


class DecisionEngine(ABC):
    """Le seul point polymorphe du modèle : une implémentation par niveau cognitif."""

    @abstractmethod
    def decide[T](
        self,
        problem: DecisionProblem[T],
        profile: EffectiveCognitiveProfile,
        rng: np.random.Generator,
    ) -> Decision[T]:
        """Choisit une option du problème avec le profil effectif du décideur."""
