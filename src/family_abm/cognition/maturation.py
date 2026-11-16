"""Vieillissement et maturation cognitive (ODD SM1, §2.3, D-02, D-03).

Le profil cognitif n'est pas un profil fixe mais un **calendrier** : pour chaque paramètre,
des ancres ``(âge, valeur)`` interpolées linéairement, la valeur restant constante après la
dernière ancre. Avant la première ancre, le paramètre n'est pas défini à cet âge (« — » du
tableau de l'ODD) : ``None``. Les paramètres entiers sont arrondis **stochastiquement à
chaque usage** : ``⌊p̃⌋ + Bernoulli(p̃ − ⌊p̃⌋)``, dont l'espérance suit l'âge sans saut.

La maturation ne touche **jamais** au contenu cognitif (croyances, désirs, intentions,
mémoire, aspirations courantes) : le même agent garde son histoire en changeant de
capacités. Les transitions de statut liées à l'âge (inscription, entrée sur le marché du
travail, retraite) relèvent de SM2 et SM10.

Alternatives écartées (ODD SM1) : paliers par stade, qui créent une discontinuité de
comportement à âge fixe lue ensuite comme un âge de bascule du LCD ; apprentissage par
l'expérience ; recréation d'un agent à chaque stade.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise
from types import MappingProxyType

import numpy as np

from family_abm.config.schemas import (
    MODEL_VERSIONS,
    ModelVersion,
    ProfileScheduleSettings,
    ScheduledParameter,
)
from family_abm.core.types import MONTHS_PER_YEAR


def interpolate(parameter: ScheduledParameter, age_years: float) -> float | None:
    """Valeur réelle du paramètre à ``age_years`` ; ``None`` avant la première ancre."""
    anchors = parameter.anchors
    first_age, first_value = anchors[0]
    if age_years < first_age:
        return None
    for (low_age, low_value), (high_age, high_value) in pairwise(anchors):
        if age_years <= high_age:
            share = (age_years - low_age) / (high_age - low_age)
            return low_value + (high_value - low_value) * share
    return anchors[-1][1]


def stochastic_round(value: float, rng: np.random.Generator) -> int:
    """``⌊p̃⌋ + Bernoulli(p̃ − ⌊p̃⌋)`` : un tirage par appel, dans le flux ``cognition``.

    Un tirage est fait même quand la partie fractionnaire est nulle : le nombre de tirages
    ne dépend pas des valeurs du calendrier, si bien que faire varier une ancre (criblage de
    Morris) ne décale pas le flux des autres usages (J39 c).
    """
    whole = math.floor(value)
    return whole + int(rng.random() < value - whole)


@dataclass(frozen=True, slots=True, eq=False)
class ProfileValues:
    """Valeurs réelles du calendrier à un âge ; ``None`` : non défini à cet âge, ou couche
    inactive dans la version simulée (``inactive`` dit lequel des deux).

    A₀ (``aspiration_init``) n'y figure que pour l'initialisation : en cours de simulation,
    l'aspiration est un contenu cognitif (``CognitiveState.aspiration``), pas une capacité.
    """

    age_years: float
    values: Mapping[str, float | None]
    integer: frozenset[str]
    inactive: frozenset[str]

    def __getitem__(self, name: str) -> float | None:
        return self.values[name]

    def draw(self, name: str, rng: np.random.Generator) -> int:
        """Paramètre entier tiré pour un usage (D-03) ; erreur s'il n'est pas utilisable."""
        if name in self.inactive:
            raise ValueError(f"{name} appartient à une couche inactive dans cette version")
        if name not in self.integer:
            raise ValueError(f"{name} n'est pas un paramètre entier du calendrier (SM1)")
        value = self.values[name]
        if value is None:
            raise ValueError(f"{name} n'est pas défini à {self.age_years:.2f} ans")
        return stochastic_round(value, rng)


class ProfileSchedule:
    """Calendrier de maturation d'une configuration, restreint aux couches actives."""

    def __init__(self, settings: ProfileScheduleSettings, version: ModelVersion) -> None:
        level = MODEL_VERSIONS.index(version)
        self._parameters = MappingProxyType(
            {
                name: parameter
                for name, parameter in settings.parameters().items()
                if MODEL_VERSIONS.index(parameter.active_since) <= level
            }
        )
        self._integer = frozenset(
            name for name, parameter in self._parameters.items() if parameter.integer
        )
        self.names = tuple(sorted(settings.parameters()))
        self._inactive = frozenset(self.names) - self._parameters.keys()

    def at(self, age_years: float) -> ProfileValues:
        """Profil à ``age_years`` : interpolation de chaque paramètre actif."""
        values = {
            name: interpolate(self._parameters[name], age_years)
            if name in self._parameters
            else None
            for name in self.names
        }
        return ProfileValues(age_years, MappingProxyType(values), self._integer, self._inactive)


def age_years(age_months: int) -> float:
    """Âge en années à partir de l'âge en mois (``a = age_m / 12``)."""
    return age_months / MONTHS_PER_YEAR
