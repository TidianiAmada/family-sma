"""Interface des esprits : le seul point polymorphe du modèle, ``Mind.deliberate()`` (règle
dure 2 ; ODD v2 SM13, SM21 ; J70).

Un esprit est rattaché à une personne. À chaque délibération, l'orchestrateur du foyer lui
remet une **situation** construite par le monde, et l'esprit rend une **action typée**
(``protocol.actions``), jamais un montant (règle dure 4) ; l'exécuteur du monde la contrôle et
la traduit (SM6.2). Ce que l'esprit retient (aspirations, statu quo, journal, puis mémoire et
plan) reste dans l'esprit : le monde ne le lit pas (règle dure 7).

Deux implémentations : le témoin ``RuleMind`` (``baseline``, phase 1) et ``LLMMind`` (phase 2).
Ce module reste une feuille, sans dépendance vers l'une ou l'autre, pour que le témoin, les
esprits et l'inférence puissent tous l'importer (contrat C10).

Situations de la phase 1, une par domaine de décision qui a une action (SM6.1) :

- ``DemandSituation`` (TEMPS 1.5) : la perception du membre, son profil d'échafaudage, la
  taille du foyer ;
- ``AllocationSituation`` (TEMPS 2) : la perception du chef, son profil d'échafaudage, et ce
  qu'il perçoit pour allouer (``world.perception.AllocationView``).

Persona, plan courant et déclencheur (SM13) s'ajoutent aux phases 1 (T-114) et 2.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from family_abm.cognition.maturation import ProfileValues
from family_abm.core.types import DecisionDomain
from family_abm.protocol.actions import AnyAction
from family_abm.world.perception import AllocationView, Percept


@dataclass(frozen=True, slots=True)
class DemandSituation:
    """Demande de consommation d'un membre au TEMPS 1.5 (domaine ``demand``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.DEMAND

    percept: Percept
    scaffold: ProfileValues  # profil d'échafaudage à l'âge du membre (SM1)
    household_size: int


@dataclass(frozen=True, slots=True)
class AllocationSituation:
    """Allocation du foyer par le chef au TEMPS 2 (domaine ``allocation``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.ALLOCATION

    percept: Percept
    scaffold: ProfileValues
    view: AllocationView


type Situation = DemandSituation | AllocationSituation
"""Une situation de délibération, quel que soit son domaine."""


class Mind(ABC):
    """Esprit d'une personne : le seul point polymorphe du modèle (règle dure 2)."""

    @abstractmethod
    def deliberate(self, situation: Situation) -> AnyAction:
        """Délibère sur la situation et rend une action typée.

        Parameters
        ----------
        situation
            Construite par le monde pour un domaine (``situation.domain``) ; en lecture seule.

        Returns
        -------
        AnyAction
            Une action du domaine de la situation (``demand`` ou ``allocate`` en phase 1), sans
            aucun montant (règle dure 4) ; l'exécuteur la contrôle et l'écrit (SM6.2).

        Notes
        -----
        L'esprit n'écrit rien dans le monde et ne tire que dans son propre générateur (règle
        dure 8). Il ne lit pas ``aspiration_init`` du profil d'échafaudage, qui ne sert qu'à
        l'initialisation (J41). Un esprit qui rend une action d'un autre domaine fait lever
        ``DecisionError`` par l'orchestrateur.

        Référence : ODD v2 SM13.
        """
