"""Interface des esprits : le seul point polymorphe du modèle, ``Mind.deliberate()`` (règle
dure 2 ; ODD v2 SM13, SM21 ; J70).

Un esprit est rattaché à une personne. Quand le monde repère un déclencheur (SM6.3), le cycle
de délibération (``model/deliberation.py``, T-128) remet à l'esprit une **situation** construite
par le monde, et l'esprit rend un **plan compilé** (``protocol.plans``, SM16) : une action typée
(``protocol.actions``), jamais un montant (règle dure 4), que le monde applique chaque mois
jusqu'au déclencheur suivant ; l'exécuteur la contrôle et la traduit à chaque application
(SM6.2). Ce que l'esprit retient (aspirations, statu quo, puis mémoire) reste dans l'esprit :
le monde ne le lit pas (règle dure 7) ; ce qui explique une délibération part dans le
collecteur de traces injecté à la construction (``minds.traces``, J72 (2)).

Deux implémentations : le témoin ``RuleMind`` (``baseline``, phase 1) et ``LLMMind`` (phase 2).
Ce module reste une feuille, sans dépendance vers l'une ou l'autre, pour que le témoin, les
esprits et l'inférence puissent tous l'importer (contrat C10).

Situations de la phase 1, une par domaine de décision qui a une action (SM6.1) :

- ``TimeUseSituation`` (TEMPS 1.5, avant la demande) : la perception du membre, son profil
  d'échafaudage, le menu chiffré de ses options (``world.environment.TimeUseMenu``), la part de
  son revenu mise en commun, la somme des exigences du foyer et sa santé de référence (J79) ;
- ``DemandSituation`` (TEMPS 1.5) : la perception du membre, son profil d'échafaudage, la
  taille du foyer et le menu chiffré des niveaux (``world.needs.LevelMenu``) ;
- ``CareSituation`` (TEMPS 1.5, après la demande) : la perception du décideur, son profil
  d'échafaudage, la taille du foyer et le menu chiffré des soins d'un malade
  (``world.health.CareMenu``) : le malade lui-même s'il est majeur, un mineur dont le chef
  décide sinon (J80) ;
- ``AllocationSituation`` (TEMPS 2) : la perception du chef, son profil d'échafaudage, ce
  qu'il perçoit pour allouer (``world.perception.AllocationView``), les conditions
  financières du monde (``world.allocation.FinancialConditions``) et la projection de chaque
  option de référence sur son horizon (``world.perception.OptionOutlook`` ; J85) ;
- ``EnrollmentSituation`` (fin du TEMPS 2, le mois qui précède la rentrée) : la perception du
  chef, son profil d'échafaudage et le menu chiffré de l'inscription d'un membre
  (``world.schooling.EnrollmentMenu`` ; J87).

Toutes portent aussi les déclencheurs de la délibération, tels que le délibérant les
perçoit (``world.triggers.delivered``), et le plan en vigueur du domaine (J71) ; chacune dit
quel membre la décision concerne (``member``) : le délibérant, sauf pour les soins d'un
mineur (J80) et pour l'inscription (J87). La persona
s'ajoute en phase 2. Les faits du monde passent par la situation, projections comprises, pour
que les deux esprits y aient le même accès ; seules les préférences du témoin restent dans sa
configuration (J72 (4), J85).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from family_abm.cognition.maturation import ProfileValues
from family_abm.core.types import DecisionDomain, Money, PersonId
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world.allocation import FinancialConditions
from family_abm.world.environment import TimeUseMenu
from family_abm.world.health import CareMenu
from family_abm.world.needs import LevelMenu
from family_abm.world.perception import AllocationView, OptionOutlook, Percept
from family_abm.world.schooling import EnrollmentMenu


@dataclass(frozen=True, slots=True)
class TimeUseSituation:
    """Usage du temps d'un membre au TEMPS 1.5, avant sa demande (domaine ``time_use``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.TIME_USE

    percept: Percept
    scaffold: ProfileValues
    menu: TimeUseMenu  # options ouvertes et revenu anticipé de chacune (J72 (4), J79)
    pooling: float  # part de son revenu que le membre met en commun (état du foyer)
    household_requirements: Money  # somme des exigences des membres aux prix du pas (SM21)
    reference_health: float  # santé de référence h*(a) à l'âge du membre (SM3)
    triggers: tuple[Trigger, ...]
    plan: Plan | None

    @property
    def member(self) -> PersonId:
        """Membre concerné par la décision : le délibérant (J80)."""
        return self.percept.person_id


@dataclass(frozen=True, slots=True)
class DemandSituation:
    """Demande de consommation d'un membre au TEMPS 1.5 (domaine ``demand``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.DEMAND

    percept: Percept
    scaffold: ProfileValues  # profil d'échafaudage à l'âge du membre (SM1)
    household_size: int
    menu: LevelMenu  # ce que vaut chaque niveau, calculé par le monde (J72 (4))
    triggers: tuple[Trigger, ...]  # motifs de la délibération, tels que perçus (SM6.3)
    plan: Plan | None  # plan en vigueur du domaine ; None à la première délibération

    @property
    def member(self) -> PersonId:
        """Membre concerné par la décision : le délibérant (J80)."""
        return self.percept.person_id


@dataclass(frozen=True, slots=True)
class CareSituation:
    """Recours aux soins d'un malade au TEMPS 1.5, après sa demande (domaine ``care``) : le
    décideur est le malade s'il est majeur, le chef sinon (J80)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.CARE

    percept: Percept  # perception du décideur
    scaffold: ProfileValues  # profil d'échafaudage du décideur
    household_size: int
    menu: CareMenu  # le malade, sa santé, et ce que vaut chaque option (J72 (4), J80)
    triggers: tuple[Trigger, ...]  # ceux du malade, tels quels (J80)
    plan: Plan | None  # plan de soins en vigueur pour ce malade

    @property
    def member(self) -> PersonId:
        """Membre concerné par la décision : le malade (J80)."""
        return self.menu.patient


@dataclass(frozen=True, slots=True)
class AllocationSituation:
    """Allocation du foyer par le chef au TEMPS 2 (domaine ``allocation``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.ALLOCATION

    percept: Percept
    scaffold: ProfileValues
    view: AllocationView
    conditions: FinancialConditions  # taux, m, ρ_x, s_res, coussin (J72 (4))
    outlooks: tuple[OptionOutlook, ...]  # projection des options de référence (J85)
    triggers: tuple[Trigger, ...]  # sans la cause hors de la vue du chef (J72 (3))
    plan: Plan | None

    @property
    def member(self) -> PersonId:
        """Membre concerné par la décision : le délibérant (J80)."""
        return self.percept.person_id


@dataclass(frozen=True, slots=True)
class EnrollmentSituation:
    """Inscription d'un membre à la rentrée suivante, décidée par le chef à la fin du TEMPS 2 du
    mois qui la précède (domaine ``enrollment`` ; J87)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.ENROLLMENT

    percept: Percept  # perception du chef
    scaffold: ProfileValues  # profil d'échafaudage du chef
    menu: EnrollmentMenu  # le membre, les autres membres concernés, leurs frais et leur couverture
    triggers: tuple[Trigger, ...]
    plan: Plan | None  # toujours None : un plan d'inscription ne vaut que pour une rentrée

    @property
    def member(self) -> PersonId:
        """Membre concerné par la décision : celui que le chef inscrit ou non (J87)."""
        return self.menu.member


type Situation = (
    TimeUseSituation | DemandSituation | CareSituation | AllocationSituation | EnrollmentSituation
)
"""Une situation de délibération, quel que soit son domaine."""


class Mind(ABC):
    """Esprit d'une personne : le seul point polymorphe du modèle (règle dure 2)."""

    @abstractmethod
    def deliberate(self, situation: Situation) -> Plan:
        """Délibère sur la situation et rend un plan compilé.

        Parameters
        ----------
        situation
            Construite par le monde pour un domaine (``situation.domain``), avec les
            déclencheurs de la délibération et le plan en vigueur ; en lecture seule.

        Returns
        -------
        Plan
            Un plan dont l'action est du domaine de la situation (``time_use``, ``demand``,
            ``care``, ``allocate`` ou ``enrollment`` en phase 1), sans aucun montant (règle
            dure 4). Le monde l'applique chaque mois jusqu'au déclencheur suivant (SM6.3) ;
            l'exécuteur contrôle et écrit son action à chaque application (SM6.2).

        Notes
        -----
        L'esprit n'écrit rien dans le monde et ne tire que dans son propre générateur (règle
        dure 8). Le profil d'échafaudage de la situation ne porte que les paramètres
        d'échafaudage, sans A₀, qui ne sert qu'à l'initialisation (J41, J72 (5)). Un esprit
        qui rend un plan d'un autre domaine fait lever ``DecisionError`` par l'orchestrateur.

        Référence : ODD v2 SM13, SM16.
        """
