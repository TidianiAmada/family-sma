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
   ``resolve_together``, commun aux deux esprits, lance ensemble toutes les délibérations de la
   sous-phase (``Mind.deliberate`` est une coroutine) et rend leurs plans dans l'ordre des
   requêtes ; le modèle l'attend dans sa boucle d'événements, une seule pour tout le run
   (J96). La concurrence des appels au modèle de langage sera bornée par le client (T-122).
   Le témoin, qui n'attend rien, délibère dans l'ordre des requêtes (J95 (1), T-123) ;
3. **Adoption** : dans l'ordre de la détection, le plan est vérifié (domaine attendu, option
   de la liste présentée ; J88), son action remise à l'exécuteur par le point de décision, et
   le plan délibéré adopté **après** l'acceptation de son action. Un refus est une erreur dure
   en phase 1 (SM6.2).

Ce module est le seul, hors des esprits, qui appelle ``Mind.deliberate`` (règle dure 2,
``tests/architecture/test_minds.py``) ; le résolveur ne reçoit que des requêtes, sans la
personne, et n'appelle de l'esprit que ``deliberate`` (règle dure 7 ; même test).
"""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from family_abm.agents.household import DecisionPoint, HouseholdAgent, PlanKey
from family_abm.core.errors import DecisionError
from family_abm.core.types import HouseholdId
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Situation,
    TimeUseSituation,
)
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    DomainAction,
    EnrollmentAction,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world.triggers import Consultation, StandingPlan, detect


@dataclass(frozen=True, slots=True)
class DeliberationRequest:
    """Une délibération à résoudre : la clé du plan qu'elle remplace (décideur, domaine, membre
    concerné), la situation, construite sur les déclencheurs détectés et le plan en vigueur
    (SM6.3), et ``deliberate``, le ``Mind.deliberate`` du décideur, la seule chose que le
    résolveur appelle d'un esprit."""

    household_id: HouseholdId
    key: PlanKey
    deliberate: Callable[[Situation], Awaitable[Plan]]
    situation: Situation


type Resolver = Callable[[Sequence[DeliberationRequest]], Coroutine[Any, Any, Sequence[Plan]]]
"""Coroutine qui rend un plan par requête, dans l'ordre des requêtes ; un seul appel par
sous-phase, jamais vide. Le modèle l'attend dans sa boucle d'événements (J96)."""


async def resolve_together(requests: Sequence[DeliberationRequest]) -> list[Plan]:
    """Résolveur commun aux deux esprits (J95 (1)) : lance ensemble les délibérations de toutes
    les requêtes de la sous-phase, dans l'ordre des requêtes (foyers, puis points de décision du
    foyer), et rend leurs plans dans cet ordre, quel que soit l'ordre dans lequel elles
    finissent.

    Une délibération en échec n'interrompt pas les autres : toutes sont attendues, puis l'erreur
    de la première requête en échec, dans l'ordre des requêtes, remonte telle quelle, avec en
    notes celles des requêtes suivantes. L'erreur relevée ne dépend donc pas de l'ordre dans
    lequel les délibérations finissent, et aucune ne se prolonge dans la sous-phase suivante
    (J96). Les esprits ne tirent rien ici : la liste présentée est tirée à la détection, et la
    graine d'une requête au modèle de langage est tirée d'un générateur propre à la délibération
    (J95 (2), T-122) ; l'ordre des foyers ne change aucun tirage.

    Returns
    -------
    list[Plan]
        Un plan par requête, dans l'ordre des requêtes.

    Raises
    ------
    Exception
        L'erreur de la première délibération en échec, dans l'ordre des requêtes ; une note
        nomme cette délibération, et une note par autre délibération en échec.

    Référence : ODD v2 §3.2, SM6.3 ; J95 (1), J96.
    """
    outcomes = await asyncio.gather(
        *(request.deliberate(request.situation) for request in requests), return_exceptions=True
    )
    plans: list[Plan] = []
    failures: list[tuple[PlanKey, BaseException]] = []
    for request, outcome in zip(requests, outcomes, strict=True):
        if isinstance(outcome, BaseException):
            failures.append((request.key, outcome))
        else:
            plans.append(outcome)
    if failures:
        (first_key, first), *others = failures
        first.add_note(f"délibération en échec : {_named(first_key)}")
        for key, error in others:
            first.add_note(f"aussi en échec : {_named(key)} : {error!r}")
        raise first
    return plans


def _named(key: PlanKey) -> str:
    """Une délibération en clair : domaine, décideur, membre concerné."""
    return f"{key.domain.value} de {key.decider} pour {key.member}"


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
    resolve: Callable[[Sequence[DeliberationRequest]], Sequence[Plan]],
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
    resolve
        Rend un plan par requête : le modèle y attend son résolveur (``resolve_together`` par
        défaut) dans sa boucle d'événements (J96).
    note
        Reçoit chaque consultation à sa détection, dans l'ordre (compte des délibérations du
        run, J83) : une sous-phase interrompue garde les consultations déjà détectées.

    Raises
    ------
    DecisionError
        Le résolveur ne rend pas un plan par requête, un plan n'est pas du domaine attendu, ou
        son action n'est pas dans la liste présentée (SM13) ; ou ce que lève l'exécution d'une
        action refusée (SM6.2).

    Référence : ODD v2 SM6.3, §3.2 ; J84.
    """
    detected: list[_Detected[A]] = []
    for household in households:
        for point in points_of(household):
            item = _detect(household, point)
            note(_consultation(item))
            detected.append(item)
    requests = [_request(item) for item in detected if item.deliberates]
    plans = list(resolve(requests)) if requests else []
    if len(plans) != len(requests):
        raise DecisionError(
            f"domaine {requests[0].key.domain.value} au pas {detected[0].point.step} :"
            f" le résolveur rend {len(plans)} plans pour {len(requests)} requêtes"
        )
    resolved = iter(zip(requests, plans, strict=True))
    for item in detected:
        if item.deliberates:
            request, plan = next(resolved)
            _apply(item, plan, request.situation)
        else:
            _apply(item, item.current, None)


def _detect[A: DomainAction](household: HouseholdAgent, point: DecisionPoint[A]) -> _Detected[A]:
    standing = household.standing_plans.get(point.key)
    return _Detected(household, point, standing, detect(standing, point.context, point.step))


def _request[A: DomainAction](item: _Detected[A]) -> DeliberationRequest:
    """Requête d'un point qui délibère : situation sur les déclencheurs détectés, que le décideur
    reçoit tels quels (J89), et le plan en vigueur."""
    point = item.point
    return DeliberationRequest(
        item.household.household_id,
        point.key,
        point.decider.mind.deliberate,
        point.situation_of(item.found, item.current),
    )


def is_presented(situation: Situation, action: DomainAction) -> bool:
    """Vrai si l'action est choisie dans la liste présentée au délibérant (SM13 ; J88).

    Sont vérifiés : l'option d'un usage du temps, de soins ou d'une inscription ; les deux
    niveaux d'une demande ; la structure d'une allocation, sauf si elle est libre (bras B et C
    de M2). Une option que le monde autorise mais qui n'a pas été présentée est refusée :
    l'attention limitée s'impose ainsi de la même façon aux deux esprits, sauf la structure de
    l'allocation dans les bras B et C.

    Raises
    ------
    DecisionError
        Situation et action de deux domaines différents.
    """
    match situation, action:
        case TimeUseSituation(), TimeUseAction():
            return action.option in situation.presented.options
        case DemandSituation(), DemandAction():
            return {action.food, action.other} <= set(situation.presented.options)
        case CareSituation(), CareAction():
            return action.option in situation.presented.options
        case EnrollmentSituation(), EnrollmentAction():
            return action.option in situation.presented.options
        case AllocationSituation(), AllocationAction():
            offered = [outlook.structure for outlook in situation.outlooks]
            return situation.free_structure or action.structure in offered
        case _:
            raise DecisionError(
                f"situation du domaine {situation.domain.value} et action du domaine"
                f" {action.domain.value}"
            )


def _apply[A: DomainAction](
    item: _Detected[A], plan: Plan | None, situation: Situation | None
) -> None:
    """Action du plan (délibéré sur ``situation``, ou en vigueur si le point ne délibère pas),
    vérifiée et remise à l'exécuteur ; un plan délibéré est adopté après l'acceptation de son
    action. Une requête restée sans plan est une erreur : l'ancien plan ne s'applique jamais à
    sa place."""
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
    if situation is not None and not is_presented(situation, action):
        raise DecisionError(
            f"{household.household_id} au pas {point.step} : {point.decider.person_id} choisit"
            f" hors de la liste présentée ({', '.join(situation.presented.options)}) :"
            f" {action.model_dump_json()}"
        )
    point.execute(action)
    household.executed(point.key, action)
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
