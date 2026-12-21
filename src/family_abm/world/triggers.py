"""Déclencheurs de délibération et plans en vigueur (ODD v2 SM6.3 ; J71 ; T-114).

Le monde applique le plan compilé d'un esprit (``protocol.plans.Plan``) chaque mois, sans
rappeler l'esprit, jusqu'au prochain déclencheur. Ce module dit quand délibérer, par des
fonctions pures, sans tirage ni écriture :

- ``MemberState`` : ce que le monde retient d'un membre et qui fait délibérer de nouveau s'il
  change. Ce sont l'état de maladie et sa gravité, le statut d'activité, la couverture serrée
  (part servie du pas précédent sous le seuil de SM5), pour l'allocation, les niveaux demandés
  au pas et, pour l'usage du temps, les options ouvertes au membre. Tous sont lus dans la
  perception du TEMPS 1.1, dans les demandes du pas et dans les règles d'usage du temps du
  monde, jamais dans un esprit (règle dure 7) ;
- ``StandingPlan`` : le plan en vigueur d'un membre dans un domaine, avec son pas d'adoption,
  son échéance, son contexte et les déclencheurs qui l'ont fait adopter ;
- ``detect`` : les déclencheurs présents, dans l'ordre de SM6.3 ;
- ``delivered`` : ceux que le délibérant reçoit dans sa situation, selon sa vue (J72 (3) ;
  pour les soins d'un mineur, J80) ;
- ``Consultation`` : une consultation d'un décideur et les déclencheurs détectés, notée par
  le cycle de délibération pour le compte des délibérations du run (T-118, T-128 ; J83, J84).

La même règle vaut pour les deux esprits (règle dure 2). L'échéance d'un plan est fixée à son
adoption par l'orchestrateur du foyer (``HouseholdAgent``), qui tire la période de
reconsidération R du profil d'échafaudage : le monde n'importe pas ce calendrier (contrat C6).
"""

from dataclasses import dataclass

from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, DeliberationRegime, PersonId, Status, Step
from family_abm.protocol.actions import DemandAction, TimeUseOption
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world.perception import Percept

NO_PLAN = Trigger(kind=TriggerKind.NO_PLAN)
EXPIRED = Trigger(kind=TriggerKind.EXPIRED)
OUTSIDE_THE_VIEW = frozenset({TriggerKind.HEALTH, TriggerKind.STATUS})
"""Causes qu'un délibérant ne perçoit pas chez un autre membre : la vue du chef exclut la base
des demandes (exigences, maladie ; J70 (5), confirmé par J72 (3)), sauf la maladie du mineur
dont il décide les soins (J80). Règle de perception des phases 1 à 3, que remplacera la table
« qui perçoit quoi » de la phase 4, en configuration (SM5)."""


@dataclass(frozen=True, slots=True)
class TriggerSettings:
    """Réglages des déclencheurs : régime du run et seuil de couverture serrée (SM5)."""

    regime: DeliberationRegime
    tight_coverage_threshold: float

    @classmethod
    def from_config(cls, config: SimulationConfig) -> "TriggerSettings":
        """Régime ``deliberation.regime`` ; seuil ``profile_schedule.perception``, celui du
        signal « serré » de SM5, appliqué ici à la part servie de chaque membre (J71 (C))."""
        return cls(
            config.deliberation.regime,
            config.profile_schedule.perception.tight_coverage_threshold,
        )


@dataclass(frozen=True, slots=True)
class MemberState:
    """État d'un membre qui, s'il diffère de celui de l'adoption, fait délibérer (SM6.3)."""

    person_id: PersonId
    sick: bool
    severity: float  # gravité de l'épisode en cours ; change au début et à la fin d'un épisode
    status: Status
    coverage_tight: bool  # part servie du pas précédent sous le seuil de couverture serrée
    demand: DemandAction | None = None  # niveaux demandés au pas (allocation, soins)
    # options ouvertes au pas, dans l'ordre du catalogue (contexte de l'usage du temps, J79)
    options: tuple[TimeUseOption, ...] | None = None

    @classmethod
    def of(
        cls,
        percept: Percept,
        threshold: float,
        demand: DemandAction | None = None,
        options: tuple[TimeUseOption, ...] | None = None,
    ) -> "MemberState":
        """État lu dans la perception du TEMPS 1.1 ; ``demand`` : action du pas, pour
        l'allocation et les soins ; ``options`` : options d'usage du temps ouvertes au pas."""
        return cls(
            percept.person_id,
            percept.sick,
            percept.severity,
            percept.status,
            percept.ration_ratio < threshold,
            demand,
            options,
        )


type PlanContext = tuple[MemberState, ...]
"""Membres concernés par un plan, dans l'ordre du foyer : le membre lui-même pour son usage du
temps et sa demande, le malade pour les soins (J80), le membre à inscrire (J87), tous les
membres pour l'allocation du chef."""


@dataclass(frozen=True, slots=True)
class StandingPlan:
    """Plan en vigueur d'un membre dans un domaine : copie, côté monde, de ce que l'esprit a
    émis, et non un état de l'esprit (§2.5)."""

    plan: Plan
    adopted_at: Step
    expires_at: Step  # premier pas où le plan ne vaut plus, sans nouveau motif
    context: PlanContext  # états à l'adoption
    triggers: tuple[Trigger, ...]  # motifs de la délibération qui l'a produit


@dataclass(frozen=True, slots=True)
class Consultation:
    """Une consultation d'un décideur dans un domaine, pour un membre concerné (SM6.3) : une
    délibération si des déclencheurs sont détectés, sinon l'application du plan en vigueur, sans
    appel à l'esprit. Compte de l'orchestration, noté à la détection par le cycle de
    délibération (``model/deliberation.py``, T-128), et non un état de l'esprit ; il alimente
    le compte des délibérations du run (``run.json``, T-118, J83)."""

    decider: PersonId
    domain: DecisionDomain
    member: PersonId  # membre concerné : le décideur, le mineur soigné (J80) ou à inscrire (J87)
    triggers: tuple[TriggerKind, ...]  # motifs détectés, avant la remise selon la vue

    @property
    def deliberated(self) -> bool:
        """Vrai si l'esprit a délibéré : un déclencheur au moins (``no_plan`` sans plan)."""
        return bool(self.triggers)


def detect(standing: StandingPlan | None, context: PlanContext, step: Step) -> tuple[Trigger, ...]:
    """Déclencheurs présents au pas ``step`` dans un domaine.

    Parameters
    ----------
    standing
        Plan en vigueur du décideur dans le domaine ; None avant la première délibération.
    context
        États actuels des membres concernés, dans l'ordre du foyer (``MemberState``).
    step
        Pas courant.

    Returns
    -------
    tuple[Trigger, ...]
        Dans l'ordre de SM6.3 : ``no_plan`` (seul, sans plan), ``expired``, puis, membre par
        membre, ``health`` (maladie ou gravité), ``status``, ``coverage``, ``demand``,
        ``options``. Vide si le plan en vigueur s'applique sans délibération.

    Raises
    ------
    DecisionError
        Membres du contexte changés depuis l'adoption : cas non défini sous la cohorte fixe
        (D-24).

    Notes
    -----
    Le contexte compare deux états, pas des événements : une part servie restée basse ne fait
    pas délibérer chaque mois, puisque le plan a été adopté en la connaissant. Une option
    d'usage du temps fermée depuis l'adoption, sans changement de statut (capacité de travail
    passée sous le seuil du travail de subsistance), fait délibérer par ``options`` : le plan
    en vigueur n'est jamais repris sur une option que l'exécuteur refuserait (J79).

    Référence : ODD v2 SM6.3.
    """
    if standing is None:
        return (NO_PLAN,)
    before = tuple(member.person_id for member in standing.context)
    now = tuple(member.person_id for member in context)
    if before != now:
        raise DecisionError(
            f"au pas {step} : membres du contexte changés depuis l'adoption du plan au pas"
            f" {standing.adopted_at} ({before} → {now}), cas non défini (D-24)"
        )
    found: list[Trigger] = [EXPIRED] if step >= standing.expires_at else []
    for then, current in zip(standing.context, context, strict=True):
        changes = (
            (TriggerKind.HEALTH, (then.sick, then.severity) != (current.sick, current.severity)),
            (TriggerKind.STATUS, then.status is not current.status),
            (TriggerKind.COVERAGE, then.coverage_tight != current.coverage_tight),
            (TriggerKind.DEMAND, then.demand != current.demand),
            (TriggerKind.OPTIONS, then.options != current.options),
        )
        found.extend(
            Trigger(kind=kind, member=current.person_id) for kind, changed in changes if changed
        )
    return tuple(found)


def delivered(found: tuple[Trigger, ...], in_view: PersonId) -> tuple[Trigger, ...]:
    """Déclencheurs remis au délibérant dans sa situation.

    Parameters
    ----------
    found
        Déclencheurs détectés par le monde (``detect``), dans l'ordre de SM6.3.
    in_view
        Le membre dont la santé et le statut sont dans la vue du délibérant : le délibérant
        lui-même (pour son usage du temps, sa demande, ses soins, et pour le chef l'allocation),
        ou le membre dont le chef décide les soins (J80) ou l'inscription (J87).

    Returns
    -------
    tuple[Trigger, ...]
        ``found``, où la santé (``health``) et le statut (``status``) d'un autre membre que
        ``in_view`` sont remplacés par le motif générique ``member``, qui nomme le membre sans la
        cause, une seule fois par membre ; l'ordre est conservé et rien d'autre n'est retiré.
        Les déclencheurs de ``in_view``, l'échéance, la couverture serrée et la demande parviennent
        tels quels.

    Notes
    -----
    Le monde détecte toujours les sept déclencheurs, et le plan adopté garde ceux qui ont été
    détectés (``StandingPlan.triggers``) : seul ce qui est remis à l'esprit change. Sans effet
    sur le témoin, qui ne lit pas les déclencheurs (SM21).

    Référence : ODD v2 SM6.3 ; J72 (3), J80.
    """
    remitted: list[Trigger] = []
    for trigger in found:
        if trigger.kind in OUTSIDE_THE_VIEW and trigger.member != in_view:
            masked = Trigger(kind=TriggerKind.MEMBER, member=trigger.member)
            if masked not in remitted:
                remitted.append(masked)
            continue
        remitted.append(trigger)
    return tuple(remitted)
