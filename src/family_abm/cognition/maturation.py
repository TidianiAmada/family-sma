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
from types import MappingProxyType

import numpy as np

from family_abm.config.schemas import (
    MODEL_VERSIONS,
    SCAFFOLD_PARAMETERS,
    ModelVersion,
    ProfileScheduleSettings,
    ScheduledParameter,
)
from family_abm.core.curves import piecewise_linear
from family_abm.core.types import MONTHS_PER_YEAR


def interpolate(parameter: ScheduledParameter, age_years: float) -> float | None:
    """Valeur réelle du paramètre à ``age_years`` ; ``None`` avant la première ancre."""
    return piecewise_linear(parameter.anchors, age_years)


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
    """Profil d'échafaudage à un âge : valeur réelle de chaque paramètre de
    ``SCAFFOLD_PARAMETERS`` ; ``None`` : non défini à cet âge, ou couche inactive dans la
    version simulée (``inactive`` dit lequel des deux).

    C'est le profil remis aux esprits dans leurs situations (ODD v2 SM13), et celui où le monde
    lit R pour l'échéance d'un plan (SM6.3). A₀
    (``aspiration_init``) n'y figure pas : il ne sert qu'à l'initialisation, et l'aspiration est
    ensuite un contenu de l'esprit, pas une capacité (J41, J70, J72 (5)).
    """

    age_years: float
    values: Mapping[str, float | None]
    integer: frozenset[str]
    inactive: frozenset[str]

    def __getitem__(self, name: str) -> float | None:
        return self.values[name]

    @property
    def projected_months(self) -> int:
        """Nombre de mois projetés par un décideur de cet âge : les mois 0 … ⌊H⌋, et le mois
        suivant si H n'est pas entier (J40)."""
        horizon = self.values["planning_horizon"]
        if horizon is None:
            raise ValueError(f"planning_horizon n'est pas défini à {self.age_years:.2f} ans")
        return 1 + math.ceil(horizon)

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
    """Calendrier de maturation d'une configuration : le profil d'échafaudage, restreint aux
    couches actives, et A₀, lu à part pour l'initialisation."""

    def __init__(self, settings: ProfileScheduleSettings, version: ModelVersion) -> None:
        level = MODEL_VERSIONS.index(version)
        parameters = settings.parameters()
        self.names = tuple(sorted(SCAFFOLD_PARAMETERS))  # ordre fixe, indépendant du hachage
        self._parameters = MappingProxyType(
            {
                name: parameters[name]
                for name in self.names
                if MODEL_VERSIONS.index(parameters[name].active_since) <= level
            }
        )
        self._integer = frozenset(
            name for name, parameter in self._parameters.items() if parameter.integer
        )
        self._inactive = frozenset(self.names).difference(self._parameters)
        aspiration = settings.aspiration_init
        active = MODEL_VERSIONS.index(aspiration.active_since) <= level
        self._aspiration_init = aspiration if active else None

    def initial_aspiration(self, age_years: float) -> float | None:
        """Aspiration initiale A₀ à un âge, pour initialiser les aspirations du témoin.

        Parameters
        ----------
        age_years
            Âge en années (réel).

        Returns
        -------
        float | None
            A₀, sans dimension (seuil de satisfaction des besoins) ; ``None`` avant la première
            ancre, ou si le paramètre est inactif dans la version simulée (cas refusé par la
            configuration, qui l'exige actif dès la v1).

        Notes
        -----
        A₀ ne sert qu'à l'initialisation (A_k = A₀(âge initial), fixes en V1) : il n'est
        jamais remis aux esprits dans une situation.

        Référence : ODD v1.0 §2.3, §5.1 ; ODD v2 §2.4, SM13 ; J41, J72 (5).
        """
        if self._aspiration_init is None:
            return None
        return interpolate(self._aspiration_init, age_years)

    def at(self, age_years: float) -> ProfileValues:
        """Profil d'échafaudage à ``age_years`` : interpolation de chaque paramètre actif."""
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
