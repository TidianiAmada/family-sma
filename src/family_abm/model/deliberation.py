"""Cycle de délibération d'une sous-phase de décision : détection, résolution, adoption
(ODD v2 SM6.3, §3.2 ; J71, J81 ; T-128, J84).

Chaque sous-phase (usage du temps, demande, puis soins au TEMPS 1.5 ; allocation, puis, une fois
par an, inscription au TEMPS 2 ; J87) se déroule en trois temps, tous foyers confondus :

1. **Détection** : foyer par foyer, puis point de décision par point de décision dans l'ordre du
   foyer (``agents.household.DecisionPoint``), le monde détecte les déclencheurs
   (``world.triggers.detect``) et la consultation est notée (``Consultation``). Sans
   déclencheur, l'action du plan en vigueur est retenue ; sinon, une requête de délibération
   est formée (``DeliberationRequest``), avec sa situation ;
2. **Résolution** : le résolveur rend un plan par requête, en un seul appel pour toute la
   sous-phase, tous foyers confondus ; il n'est pas appelé s'il n'y a rien à délibérer.
   ``resolve_inline``, celui de la phase 1, fait délibérer chaque décideur, requête par requête,
   dans l'ordre ; l'envoi groupé à l'inférence viendra avec T-123 (question ouverte, J84 (5)) ;
3. **Adoption** : dans l'ordre de la détection, le plan est vérifié (domaine attendu), son
   action remise à l'exécuteur par le point de décision, et le plan délibéré adopté **après**
   l'acceptation de son action. Un refus est une erreur dure en phase 1 (SM6.2).

Ce module est le seul, hors des esprits, qui appelle ``Mind.deliberate`` (règle dure 2,
``tests/architecture/test_minds.py``) ; le résolveur ne reçoit que des requêtes, sans la
personne, et n'appelle de l'esprit que ``deliberate`` (règle dure 7 ; même test).
"""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from family_abm.agents.household import DecisionPoint, HouseholdAgent, PlanKey
from family_abm.core.errors import DecisionError
from family_abm.core.types import HouseholdId
from family_abm.minds.mind import Situation
from family_abm.protocol.actions import DomainAction
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world.triggers import Consultation, StandingPlan, delivered, detect


@dataclass(frozen=True, slots=True)
class DeliberationRequest:
    """Une délibération à résoudre : la clé du plan qu'elle remplace (décideur, domaine, membre
    concerné), la situation, construite sur les déclencheurs remis et le plan en vigueur
    (SM6.3), et ``deliberate``, le ``Mind.deliberate`` du décideur, la seule chose que le
    résolveur appelle d'un esprit."""

    household_id: HouseholdId
    key: PlanKey
    deliberate: Callable[[Situation], Plan]
    situation: Situation


type Resolver = Callable[[Sequence[DeliberationRequest]], Sequence[Plan]]
"""Rend un plan par requête, dans l'ordre des requêtes ; un seul appel par sous-phase, jamais
vide."""


def resolve_inline(requests: Sequence[DeliberationRequest]) -> list[Plan]:
    """Résolveur de la phase 1 : chaque décideur délibère sur sa situation, requête par
    requête, dans l'ordre des requêtes (foyers, puis points de décision du foyer). Chaque esprit
    tire dans son propre flux : l'ordre des foyers ne change aucun tirage."""
    return [request.deliberate(request.situation) for request in requests]


@dataclass(frozen=True, slots=True)
class _Detected[A: DomainAction]:
    """Un point de décision après la détection : son foyer, le plan en vigueur et les
    déclencheurs détectés ; il délibère s'il n'y a pas de plan en vigueur ou si un déclencheur
    au moins est présent."""

    household: HouseholdAgent
    point: DecisionPoint[A]
    standing: StandingPlan | None
    found: tuple[Trigger, ...]

    @property
    def deliberates(self) -> bool:
        return self.standing is None or bool(self.found)

    @property
    def current(self) -> Plan | None:
        """Le plan en vigueur, sans son échéance ni son contexte."""
        return None if self.standing is None else self.standing.plan


def run_subphase[A: DomainAction](
    households: Iterable[HouseholdAgent],
    points_of: Callable[[HouseholdAgent], Sequence[DecisionPoint[A]]],
    resolver: Resolver,
    note: Callable[[Consultation], None],
) -> None:
    """Une sous-phase de décision, tous foyers confondus : détection, résolution, adoption.

    Parameters
    ----------
    households
        Les foyers, dans l'ordre du modèle.
    points_of
        Les points de décision d'un foyer pour la sous-phase, dans l'ordre du foyer (par
        exemple ``HouseholdAgent.demand_points``) ; appelé une fois par foyer, avant toute
        résolution.
    resolver
        Rend un plan par requête (``resolve_inline`` en phase 1).
    note
        Reçoit chaque consultation à sa détection, dans l'ordre (compte des délibérations du
        run, J83) : une sous-phase interrompue garde les consultations déjà détectées.

    Raises
    ------
    DecisionError
        Le résolveur ne rend pas un plan par requête, ou un plan n'est pas du domaine attendu
        (SM13) ; ou ce que lève l'exécution d'une action refusée (SM6.2).

    Référence : ODD v2 SM6.3, §3.2 ; J84.
    """
    detected: list[_Detected[A]] = []
    for household in households:
        for point in points_of(household):
            item = _detect(household, point)
            note(_consultation(item))
            detected.append(item)
    requests = [_request(item) for item in detected if item.deliberates]
    plans = list(resolver(requests)) if requests else []
    if len(plans) != len(requests):
        raise DecisionError(
            f"domaine {requests[0].key.domain.value} au pas {detected[0].point.step} :"
            f" le résolveur rend {len(plans)} plans pour {len(requests)} requêtes"
        )
    resolved = iter(plans)
    for item in detected:
        _apply(item, next(resolved) if item.deliberates else item.current)


def _detect[A: DomainAction](household: HouseholdAgent, point: DecisionPoint[A]) -> _Detected[A]:
    standing = household.standing_plans.get(point.key)
    return _Detected(household, point, standing, detect(standing, point.context, point.step))


def _request[A: DomainAction](item: _Detected[A]) -> DeliberationRequest:
    """Requête d'un point qui délibère : situation sur les déclencheurs remis au décideur selon
    sa vue (``delivered``) et le plan en vigueur."""
    point = item.point
    return DeliberationRequest(
        item.household.household_id,
        point.key,
        point.decider.mind.deliberate,
        point.situation_of(delivered(item.found, point.member), item.current),
    )


def _apply[A: DomainAction](item: _Detected[A], plan: Plan | None) -> None:
    """Action du plan (délibéré, ou en vigueur si le point ne délibère pas), vérifiée et remise
    à l'exécuteur ; un plan délibéré est adopté après l'acceptation de son action. Une requête
    restée sans plan est une erreur : l'ancien plan ne s'applique jamais à sa place."""
    point, household = item.point, item.household
    if plan is None:
        raise DecisionError(
            f"{household.household_id} au pas {point.step} : aucun plan de"
            f" {point.decider.person_id} pour {point.key}"
        )
    action = plan.action
    if not isinstance(action, point.expected):
        raise DecisionError(
            f"{household.household_id} au pas {point.step} : {point.decider.person_id} rend un"
            f" plan du domaine {plan.domain.value} au lieu du domaine"
            f" {point.expected.domain.value}"
        )
    point.execute(action)
    if item.deliberates:
        household.adopt(point.key, plan, point.step, point.context, item.found)


def _consultation[A: DomainAction](item: _Detected[A]) -> Consultation:
    key = item.point.key
    return Consultation(
        decider=key.decider,
        domain=key.domain,
        member=key.member,
        triggers=tuple(trigger.kind for trigger in item.found),
    )
