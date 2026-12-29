"""Interface des esprits : le seul point polymorphe du modèle, ``Mind.deliberate()`` (règle
dure 2 ; ODD v2 SM13, SM21 ; J70).

Un esprit est rattaché à une personne. Quand le monde repère un déclencheur (SM6.3), le cycle
de délibération (``model/deliberation.py``, T-128) remet à l'esprit une **situation** construite
par le monde, et l'esprit rend un **plan compilé** (``protocol.plans``, SM16) : une action typée
(``protocol.actions``), jamais un montant (règle dure 4), que le monde applique chaque mois
jusqu'au déclencheur suivant ; l'exécuteur la contrôle et la traduit à chaque application
(SM6.2). Ce que l'esprit retient (aspirations, puis mémoire) reste dans l'esprit : le monde ne
le lit pas (règle dure 7) ; le statu quo, lui, est un fait du monde, tenu par le foyer (J88) ;
ce qui explique une délibération part dans le collecteur de traces injecté à la construction
(``minds.traces``, J72 (2)).

Deux implémentations : le témoin ``RuleMind`` (``baseline``, phase 1) et ``LLMMind``
(``minds.llm_mind``, phase 2). ``deliberate`` est une coroutine (J95 (1)) : le cycle de
délibération lance ensemble les délibérations d'une sous-phase, et ``LLMMind`` y attend la
réponse du modèle de langage.
Ce module reste une feuille, sans dépendance vers l'une ou l'autre, pour que le témoin, les
esprits et l'inférence puissent tous l'importer (contrat C10).

Situations de la phase 1, une par domaine de décision qui a une action (SM6.1) :

- ``TimeUseSituation`` (TEMPS 1.5, avant la demande) : le menu chiffré de ses options
  (``world.environment.TimeUseMenu``), la part de son revenu mise en commun, la somme des
  exigences du foyer et sa santé de référence (J79) ;
- ``DemandSituation`` (TEMPS 1.5) : la taille du foyer et le menu chiffré des niveaux
  (``world.needs.LevelMenu``) ;
- ``CareSituation`` (TEMPS 1.5, après la demande) : la taille du foyer et le menu chiffré des
  soins d'un malade (``world.health.CareMenu``) : le malade lui-même s'il est majeur, un
  mineur dont le chef décide sinon (J80) ;
- ``AllocationSituation`` (TEMPS 2) : ce que le chef perçoit pour allouer
  (``world.perception.AllocationView``, dont l'état de chaque membre, J89), les conditions
  financières du monde (``world.allocation.FinancialConditions``) et la projection de chaque
  option de référence présentée, sur son horizon (``world.perception.OptionOutlook`` ; J85) ;
- ``EnrollmentSituation`` (fin du TEMPS 2, le mois qui précède la rentrée) : le menu chiffré
  de l'inscription d'un membre (``world.schooling.EnrollmentMenu`` ; J87).

Toutes portent :

- la perception du délibérant ;
- la **liste présentée** des options, statu quo en tête, dans l'ordre où le monde les présente
  (``world.presentation`` ; J88) : le menu et les projections y sont restreints, et l'esprit
  y choisit ;
- l'horizon de planification H du délibérant, en mois. Du profil d'échafaudage, seul H est
  remis : le monde a déjà appliqué K et ι à la liste, et il applique R à l'échéance du plan ;
  les redire à l'esprit les ferait compter deux fois ;
- les déclencheurs de la délibération, tels que le monde les a détectés (J71, J89), et le
  plan en vigueur du domaine ;
- le membre que la décision concerne (``member``) : le délibérant, sauf pour les soins d'un
  mineur (J80) et pour l'inscription (J87).

Aucune persona n'y figure : en phase 2, ``LLMMind`` n'a que le rôle générique de son message
système (J95 (3)). Les faits du monde passent par la situation, projections comprises, pour que
les deux esprits y aient le même accès ; seules les préférences du témoin restent dans sa
configuration (J72 (4), J85).

Une option de référence de l'allocation s'émet de la même façon par les deux esprits : sa
structure, et pour chaque membre les niveaux qu'il a demandés (``requested_grants`` ; bras A de
M2, J85 (5), J99).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from family_abm.core.types import DecisionDomain, Money, PersonId
from family_abm.protocol.actions import (
    CareOption,
    DemandLevel,
    EnrollmentOption,
    MemberGrant,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world.allocation import FinancialConditions
from family_abm.world.environment import TimeUseMenu
from family_abm.world.health import CareMenu
from family_abm.world.needs import LevelMenu
from family_abm.world.perception import AllocationView, OptionOutlook, Percept
from family_abm.world.presentation import Presentation
from family_abm.world.schooling import EnrollmentMenu


@dataclass(frozen=True, slots=True)
class TimeUseSituation:
    """Usage du temps d'un membre au TEMPS 1.5, avant sa demande (domaine ``time_use``)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.TIME_USE

    percept: Percept
    horizon: float  # H du membre, en mois (SM1, J40)
    presented: Presentation[TimeUseOption]  # options présentées, statu quo en tête (J88)
    menu: TimeUseMenu  # revenu anticipé de chaque option présentée (J72 (4), J79)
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
    horizon: float
    presented: Presentation[DemandLevel]
    household_size: int
    menu: LevelMenu  # ce que vaut chaque niveau présenté, calculé par le monde (J72 (4))
    triggers: tuple[Trigger, ...]  # motifs de la délibération, tels que détectés (SM6.3)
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
    horizon: float  # H du décideur
    presented: Presentation[CareOption]
    household_size: int
    menu: CareMenu  # le malade, sa santé, et ce que vaut chaque option présentée (J80)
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
    horizon: float
    presented: Presentation[str]  # identifiants des options de référence présentées
    free_structure: bool  # structure libre (bras B et C de M2) ; sinon une option présentée
    view: AllocationView
    conditions: FinancialConditions  # taux, m, ρ_x, s_res, coussin (J72 (4))
    outlooks: tuple[OptionOutlook, ...]  # projection de chaque option présentée (J85)
    triggers: tuple[Trigger, ...]  # l'état des membres nommés est dans la vue (J89)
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
    horizon: float  # H du chef
    presented: Presentation[EnrollmentOption]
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


def requested_grants(situation: AllocationSituation) -> tuple[MemberGrant, ...]:
    """Niveaux accordés avec une option de référence : à chaque membre, dans l'ordre de la vue,
    les niveaux qu'il a demandés, comme dans les projections (bras A de M2 ; J69 (3), J85 (5)).
    Une allocation ainsi émise est toujours recevable.

    Référence : ODD v2 SM13 (modules), SM16, SM21."""
    return tuple(
        MemberGrant(member=r.person_id, food=r.action.food, other=r.action.other)
        for r in situation.view.requests
    )


class Mind(ABC):
    """Esprit d'une personne : le seul point polymorphe du modèle (règle dure 2)."""

    @abstractmethod
    async def deliberate(self, situation: Situation) -> Plan:
        """Délibère sur la situation et rend un plan compilé.

        Coroutine, pour que le cycle de délibération lance ensemble les délibérations d'une
        sous-phase (J95 (1)) : ``LLMMind`` y attend la réponse du modèle de langage, le témoin
        rend son plan sans attendre.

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
            dure 4), choisie dans la liste présentée (``situation.presented``) ; seule la
            structure d'une allocation peut être libre (``free_structure``). Le monde applique
            le plan chaque mois jusqu'au déclencheur suivant (SM6.3) ; l'exécuteur contrôle et
            écrit son action à chaque application (SM6.2).

        Notes
        -----
        L'esprit n'écrit rien dans le monde ; le témoin ne tire rien, et ``LLMMind`` ne tirera
        que par la graine de chaque requête, issue du flux ``inference`` (règle dure 8). Un
        esprit qui rend un plan d'un autre domaine, ou une option hors de la liste présentée,
        fait lever ``DecisionError`` par l'orchestrateur.

        Référence : ODD v2 SM13, SM16.
        """
