"""Présentation des options d'une décision, la même pour les deux esprits (ODD v2 SM13 ;
v1.0 SM1, SM6 ; J55, J82 (2), J88).

Le modèle suppose (v1.0 SM6, J55) qu'un décideur n'examine pas toutes ses options : il en
examine K, à partir de son statu quo, et son impulsivité ι lui fait regarder tôt la plus
gratifiante. Cette attention limitée suit l'âge (profil d'échafaudage). Le monde l'applique avant
la délibération (``present``) et remet à l'esprit la **liste présentée**, dans l'ordre où le
monde la présente (celui où le témoin l'examine) ; menus et projections de la situation sont
restreints à cette liste, et l'esprit y choisit. Le témoin et ``LLMMind`` reçoivent ainsi la même
liste sous les mêmes bornes ; ils ne font pas le même usage de son ordre, et les préférences du
témoin restent propres à lui (ODD v2 SM13, §1.4 ; ⚑ J88 (a)).

Ce que le monde tient pour l'option **la plus gratifiante immédiatement**, celle de plus forte
consommation ou de moindre effort au pas (v1.0 SM6), est défini ici, domaine par domaine.

Fonctions pures : les tirages viennent du générateur reçu, celui de la délibération dans le
flux ``attention`` du décideur. Les valeurs K et ι viennent de l'orchestrateur : le monde
n'importe pas le calendrier d'échafaudage (contrat C6).
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass

import numpy as np

from family_abm.core.errors import DecisionError
from family_abm.core.rng import stochastic_round
from family_abm.protocol.actions import (
    CareOption,
    DemandLevel,
    EducationOwnTier,
    EnrollmentOption,
    ProrataStructure,
    TieredStructure,
    TimeUseOption,
)

INITIAL_DEMAND = (DemandLevel.NORM,)
"""Statu quo d'un membre avant sa première demande : son exigence (v1.0 SM6)."""

LEAST_EFFORT = frozenset({TimeUseOption.REST, TimeUseOption.INACTIVE, TimeUseOption.STUDY})
"""Usage du temps : sans travail ni recherche (J79)."""
HIGHEST_DEMAND = frozenset({DemandLevel.ASP})
"""Demande : le niveau le plus élevé."""
TREATED = frozenset({CareOption.SEEK})
"""Soins : se soigner, la plus forte consommation (J80)."""
AT_SCHOOL = frozenset({EnrollmentOption.ENROLL})
"""Inscription : inscrire, la plus forte consommation (J87)."""


def borrows_for_education(structure: TieredStructure | ProrataStructure) -> bool:
    """Allocation : toute structure qui emprunte pour l'éducation, la plus forte consommation au
    pas (J55), lue dans la structure et non dans son identifiant ; dans la configuration de
    référence, celles de G5.

    Référence : ODD v2 SM13 ; v1.0 SM10 ; J55, J88.
    """
    return (
        isinstance(structure, TieredStructure)
        and isinstance(structure.education, EducationOwnTier)
        and structure.education.borrow
    )


@dataclass(frozen=True, slots=True)
class Attention:
    """Bornes de l'attention d'un décideur à son âge (profil d'échafaudage, SM1)."""

    max_alternatives: float  # K̃ ≥ 1, réel : arrondi stochastiquement à chaque délibération
    impulsivity: float  # ι ∈ [0, 1]


@dataclass(frozen=True, slots=True)
class Presentation[T]:
    """Options présentées à un décideur, dans l'ordre où elles s'examinent, et parmi elles son
    statu quo : vide s'il n'en a pas ou s'il n'est plus ouvert ; deux niveaux si la dernière
    demande en portait deux différents (ALIM, AUTRES)."""

    options: tuple[T, ...]
    status_quo: tuple[T, ...]


def present[T](
    catalogue: Sequence[T],
    *,
    status_quo: Collection[T],
    most_gratifying: Collection[T],
    attention: Attention,
    rng: np.random.Generator,
) -> Presentation[T]:
    """Liste présentée à un décideur pour une délibération.

    Parameters
    ----------
    catalogue
        Options ouvertes au décideur, distinctes, dans l'ordre du catalogue du domaine.
    status_quo
        Ce que le décideur fait déjà : l'état du monde ou la dernière action exécutée du
        domaine pour le membre concerné ; une valeur absente du catalogue est ignorée.
    most_gratifying
        Options tenues pour les plus gratifiantes immédiatement.
    attention
        K̃ et ι du décideur à son âge.
    rng
        Générateur de la délibération (flux ``attention``). Trois tirages, quel que soit le
        résultat : un mélange du catalogue, une uniforme pour ι, une pour l'arrondi de K.

    Returns
    -------
    Presentation[T]
        Le statu quo ; puis, avec la probabilité ι, l'option la plus gratifiante, la première
        dans l'ordre mélangé s'il y en a plusieurs ; si c'est le statu quo, aucune autre
        n'avance (comme l'ordre des candidats de la v1.0, J55 ; ⚑ J88 (g)) ; puis le reste du
        catalogue mélangé. Coupée à K options, le statu quo comptant pour une, même s'il en
        réunit deux (une demande de deux niveaux) : à K = 1, la liste se réduit au statu quo.

    Raises
    ------
    DecisionError
        Catalogue vide : le décideur n'avait pas à délibérer.

    Référence : ODD v2 SM13 ; v1.0 SM1, SM6 ; J55, J88.
    """
    if not catalogue:
        raise DecisionError("présentation sans option ouverte")
    mixed = [catalogue[i] for i in rng.permutation(len(catalogue))]
    impulsive = rng.random() < attention.impulsivity
    examined = max(1, stochastic_round(attention.max_alternatives, rng))
    current = tuple(dict.fromkeys(option for option in status_quo if option in catalogue))
    if impulsive:
        tempting = next((option for option in mixed if option in most_gratifying), None)
        if tempting is not None:
            mixed.remove(tempting)
            mixed.insert(0, tempting)
    others = [option for option in mixed if option not in current]
    room = examined - 1 if current else examined
    return Presentation((*current, *others[:room]), current)
