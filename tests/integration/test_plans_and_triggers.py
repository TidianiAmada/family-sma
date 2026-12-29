"""Plans compilés appliqués par le monde jusqu'au prochain déclencheur (ODD v2 SM6.3, SM13,
SM16 ; J71 ; T-114).

Critères d'acceptation :
- régime ``on_trigger`` : un esprit n'est appelé qu'à un déclencheur ; entre deux délibérations,
  le monde applique l'action du plan adopté en dernier, et seulement elle ;
- l'échéance suit R du profil d'échafaudage : 3 mois à 42 et 48 ans (R exact) ; le bébé, sans
  R avant 6 ans, délibère chaque mois, sans tirage (⚑ J71) ;
- un membre qui change de niveau demandé fait délibérer le chef (``demand``), si bien qu'un plan
  d'allocation appliqué sans délibération reste recevable ;
- R est tiré dans le flux ``plans`` : les tirages des esprits (flux ``cognition``) ne bougent
  pas ; même graine, même trajectoire ; le témoin va au bout des 240 mois sans refus, et son
  statu quo est toujours l'action de son plan en vigueur.
"""

import asyncio
import hashlib
from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import cycle, pairwise

import pytest
from tests.conftest import (
    REFERENCE_STRUCTURES,
    keep_enrollment,
    keep_time_use,
    observed_model,
    seek_care,
    traces_of,
)

from family_abm.agents.household import DecisionPoint, PlanKey
from family_abm.baseline.rule_mind import RuleMind
from family_abm.config.schemas import DeliberationSettings, SimulationConfig
from family_abm.core.types import DecisionDomain, DeliberationRegime, PersonId, Status
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.model.deliberation import DeliberationRequest, resolve_together, run_subphase
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    AllocationAction,
    AnyAction,
    DemandAction,
    DemandLevel,
    MemberGrant,
)
from family_abm.protocol.plans import Plan, Trigger, TriggerKind

G1 = REFERENCE_STRUCTURES["G1/younger_first"]
SUB, NORM, ASP = DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP
EXPIRED = Trigger(kind=TriggerKind.EXPIRED)
FATHER, MOTHER, CHILD, BABY = 0, 1, 4, 5  # positions dans le foyer stylisé (§5.1)
ADULTS = (FATHER, MOTHER)  # R = 3 exactement à 42 et 48 ans
STEPS = 24


def _own(person: PersonId, domain: DecisionDomain) -> PlanKey:
    """Clé du plan en vigueur d'un membre pour une décision qui le concerne lui-même (J80)."""
    return PlanKey(person, domain, person)


def _regime(config: SimulationConfig, regime: DeliberationRegime) -> SimulationConfig:
    return config.model_copy(update={"deliberation": DeliberationSettings(regime=regime)})


@pytest.fixture(scope="module")
def on_trigger(baseline_config: SimulationConfig) -> SimulationConfig:
    return _regime(baseline_config, DeliberationRegime.ON_TRIGGER)


class ScriptedMind(Mind):
    """Esprit scripté sans tirage ; garde les situations reçues."""

    def __init__(self, respond: Callable[[Situation], AnyAction]) -> None:
        self._respond = respond
        self.seen: list[Situation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        self.seen.append(situation)
        return Plan(action=self._respond(situation))


def _changing() -> Callable[[Situation], AnyAction]:
    """Un autre niveau de demande à chaque délibération (norm, sub, asp, norm…), le suivant du
    cycle parmi les niveaux présentés autres que le statu quo (J88) : l'action exécutée dit de
    quelle délibération vient le plan appliqué ; un bébé, à qui seul son statu quo est présenté,
    le garde. Allocation G1 accordant à chacun le niveau qu'il demande."""
    levels = cycle([NORM, SUB, ASP])

    def respond(situation: Situation) -> AnyAction:
        if isinstance(situation, TimeUseSituation):
            return keep_time_use(situation)
        if isinstance(situation, DemandSituation):
            shown = situation.presented
            others = [o for o in shown.options if o not in shown.status_quo]
            level = next(levels) if others else shown.options[0]
            while others and level not in others:
                level = next(levels)
            return DemandAction(kind="demand", food=level, other=level)
        if isinstance(situation, CareSituation):
            return seek_care(situation)
        if isinstance(situation, EnrollmentSituation):
            return keep_enrollment(situation)
        grants = tuple(
            MemberGrant(member=r.person_id, food=r.action.food, other=r.action.other)
            for r in situation.view.requests
        )
        return AllocationAction(kind="allocate", granted=grants, structure=G1)

    return respond


def _scripted_run(
    config: SimulationConfig,
) -> tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]]:
    """``STEPS`` pas avec des esprits ``_changing`` ; rend aussi, pour chaque pas, les actions
    ``demand`` exécutées, dans l'ordre du foyer."""
    model = FamilyModel(config)
    household = model.households[0]
    minds = [ScriptedMind(_changing()) for _ in household.members]
    for person, mind in zip(household.members, minds, strict=True):
        person.mind = mind
    executed: list[tuple[AnyAction, ...]] = []
    for _ in range(STEPS):
        model.step()
        executed.append(tuple(request.action for request in household.requests))
    model.close()  # fixture de module : boucle d'événements fermée ici (J96)
    return model, minds, executed


@pytest.fixture(scope="module")
def scripted(
    on_trigger: SimulationConfig,
) -> tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]]:
    return _scripted_run(on_trigger)


def _demands(mind: ScriptedMind) -> list[DemandSituation]:
    return [s for s in mind.seen if isinstance(s, DemandSituation)]


def test_between_triggers_the_world_applies_the_last_plan(
    scripted: tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]],
) -> None:
    _, minds, executed = scripted
    for position, mind in enumerate(minds):
        situations = _demands(mind)
        assert situations[0].triggers == (Trigger(kind=TriggerKind.NO_PLAN),)
        assert all(s.triggers for s in situations)  # jamais appelé sans motif
        called = [s.percept.step for s in situations]
        # chaque délibération change le niveau : l'action exécutée change exactement aux pas
        # où l'esprit a été appelé, et reste celle du dernier plan entre deux appels ; un bébé,
        # qui n'examine que son statu quo, le garde (J88)
        changed = [0] + [
            step
            for step in range(1, STEPS)
            if executed[step][position] != executed[step - 1][position]
        ]
        reactive = all(len(s.presented.options) == 1 for s in situations)
        assert changed == ([0] if reactive else called)
        assert reactive is (position == BABY)
    for position in ADULTS:  # délibérations espacées : le régime n'est pas mensuel
        assert len(_demands(minds[position])) < STEPS


@pytest.mark.parametrize("position", ADULTS)
def test_without_a_state_change_the_plan_lasts_r_months(
    scripted: tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]], position: int
) -> None:
    """À 42 et 48 ans, R vaut exactement 3 mois (ancres de §2.3) : une délibération vient soit
    de l'échéance, trois mois après la précédente, soit plus tôt d'un changement d'état."""
    _, minds, _ = scripted
    situations = _demands(minds[position])
    gaps = []
    for previous, situation in pairwise(situations):
        gap = situation.percept.step - previous.percept.step
        gaps.append(gap)
        assert 1 <= gap <= 3
        assert (EXPIRED in situation.triggers) == (gap == 3)
        if gap < 3:
            assert any(t.member is not None for t in situation.triggers)
    assert 3 in gaps  # l'échéance a bien servi
    assert STEPS - 1 - situations[-1].percept.step < 3  # le dernier plan n'est pas échu


def test_without_r_the_baby_deliberates_every_month(
    scripted: tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]],
) -> None:
    """R n'est pas défini avant 6 ans : le plan du bébé expire au pas suivant, comme en régime
    monthly, sans tirage (⚑ J71, Q-M)."""
    model, minds, _ = scripted
    household = model.households[0]
    standing = household.standing_plans[
        _own(household.members[BABY].person_id, DecisionDomain.DEMAND)
    ]
    assert standing.expires_at == standing.adopted_at + 1
    assert [s.percept.step for s in _demands(minds[BABY])] == list(range(STEPS))


def test_a_changed_demand_makes_the_head_deliberate(
    scripted: tuple[FamilyModel, list[ScriptedMind], list[tuple[AnyAction, ...]]],
) -> None:
    """Le chef délibère, avec le déclencheur ``demand`` du membre, dès qu'un membre a changé de
    niveau ; son allocation est toujours recevable (le run va au bout, alors qu'un plan
    accordant « norm » à une demande « sub » serait refusé)."""
    model, minds, executed = scripted
    members = [p.person_id for p in model.households[0].members]
    allocations = {
        s.percept.step: s for s in minds[FATHER].seen if isinstance(s, AllocationSituation)
    }
    for step in range(1, STEPS):
        moved = {
            members[i] for i in range(len(members)) if executed[step][i] != executed[step - 1][i]
        }
        if not moved:
            continue
        triggers = allocations[step].triggers
        assert {t.member for t in triggers if t.kind is TriggerKind.DEMAND} == moved
        plan = allocations[step].plan
        assert plan is not None and plan.domain is DecisionDomain.ALLOCATION


@pytest.mark.parametrize(
    ("position", "kind"),
    [
        (CHILD, TriggerKind.HEALTH),
        (CHILD, TriggerKind.STATUS),
        (FATHER, TriggerKind.HEALTH),
    ],
    ids=["santé d'un autre", "statut d'un autre", "sa santé"],
)
def test_the_head_receives_the_triggers_as_the_world_detects_them(
    on_trigger: SimulationConfig, position: int, kind: TriggerKind
) -> None:
    """Décision D3 (J82 ; J89) : la santé et le statut de chaque membre sont dans la vue du
    chef ; il reçoit leurs changements tels que le monde les détecte, et le plan adopté les
    garde."""
    model = FamilyModel(on_trigger)
    household = model.households[0]
    minds = [ScriptedMind(_changing()) for _ in household.members]
    for person, mind in zip(household.members, minds, strict=True):
        person.mind = mind
    model.step()  # pas 0 : plans adoptés ; R = 3 pour le chef, rien n'est échu au pas 1
    states = list(household.allocation_context())
    if kind is TriggerKind.HEALTH:
        states[position] = replace(states[position], sick=not states[position].sick, severity=0.5)
    else:
        moved = Status.RETIRED if states[position].status is not Status.RETIRED else Status.EMPLOYED
        states[position] = replace(states[position], status=moved)
    last = minds[FATHER].seen[-1]
    received: list[tuple[Trigger, ...]] = []

    def situation_of(triggers: tuple[Trigger, ...], plan: Plan | None) -> Situation:
        received.append(triggers)
        return replace(last, triggers=triggers, plan=plan)

    head = household.head
    point = DecisionPoint(
        head, AllocationAction, tuple(states), situation_of, 1, head.person_id, lambda _: None
    )
    run_subphase(
        [household],
        lambda _: (point,),
        lambda requests: asyncio.run(resolve_together(requests)),
        lambda _: None,
    )
    member = household.members[position].person_id
    assert received == [(Trigger(kind=kind, member=member),)]
    standing = household.standing_plans[_own(head.person_id, DecisionDomain.ALLOCATION)]
    assert standing.triggers == (Trigger(kind=kind, member=member),)


@pytest.mark.parametrize("regime", list(DeliberationRegime))
def test_every_member_a_trigger_names_is_in_the_situation(
    baseline_config: SimulationConfig, regime: DeliberationRegime
) -> None:
    """J89 : le délibérant reçoit les déclencheurs détectés, et sa situation porte l'état de
    chaque membre qu'ils nomment : hors allocation, le seul membre concerné (sa perception, ou le
    menu de soins du malade) ; dans l'allocation, un membre de la vue du chef."""
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=regime)}
    )
    seen: list[tuple[PlanKey, Situation]] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        seen.extend((request.key, request.situation) for request in requests)
        return await resolve_together(requests)

    model = FamilyModel(config, resolver=resolver)
    household = model.households[0]
    for person in household.members:
        person.mind = ScriptedMind(_changing())
    for _ in range(24):
        model.step()
    others = 0
    for key, situation in seen:
        named = {t.member for t in situation.triggers if t.member is not None}
        if isinstance(situation, AllocationSituation):
            assert named <= {m.person_id for m in situation.view.members}
            others += len(named - {key.decider})
        else:
            assert named <= {key.member}
            if isinstance(situation, CareSituation):
                assert situation.menu.patient == key.member
    assert others > 0  # le chef a reçu des déclencheurs nommant d'autres membres


# --- le témoin en régime on_trigger


def _ledger_digest(model: FamilyModel) -> str:
    rows = "\n".join(
        f"{e.step}|{e.src}|{e.dst}|{e.amount}|{e.category}" for e in model.ledger.all_entries()
    )
    return hashlib.sha256(rows.encode("utf-8")).hexdigest()


def _witness_run(config: SimulationConfig, steps: int) -> FamilyModel:
    model = FamilyModel(config)
    for _ in range(steps):
        model.step()
    return model


def test_same_seed_same_trajectory_on_trigger(on_trigger: SimulationConfig) -> None:
    """Règle dure 8 : le régime on_trigger reste déterministe à graine fixée."""
    assert _ledger_digest(_witness_run(on_trigger, STEPS)) == _ledger_digest(
        _witness_run(on_trigger, STEPS)
    )


def test_r_draws_leave_the_minds_draws_untouched(
    baseline_config: SimulationConfig, on_trigger: SimulationConfig
) -> None:
    """R est tiré dans le flux ``plans``, pas dans le flux ``cognition`` de l'esprit : l'enfant
    (R = 1, délibère chaque mois dans les deux régimes) prend aux pas 0 et 1 exactement les
    mêmes décisions, avec les mêmes tirages, en régime monthly et on_trigger."""
    journals = []
    for config in (baseline_config, on_trigger):
        model, traces = observed_model(config)
        for _ in range(2):
            model.step()
        child = model.households[0].members[CHILD]
        assert isinstance(child.mind, RuleMind)
        journals.append(traces_of(traces, child.person_id, DecisionDomain.DEMAND))
    assert [t.step for t in journals[0]] == [0, 1]
    assert journals[0] == journals[1]


def test_the_witness_runs_the_full_horizon_on_trigger(on_trigger: SimulationConfig) -> None:
    """240 mois sans refus ni violation d'invariant ; à chaque pas, le statu quo de demande de
    chaque témoin est le niveau de l'action de son plan en vigueur (SM21)."""
    model = FamilyModel(on_trigger)
    household = model.households[0]
    for _ in range(on_trigger.horizon_months):
        model.step()
        for person in household.members:
            standing = household.standing_plans[_own(person.person_id, DecisionDomain.DEMAND)]
            last = household.last_actions[DecisionDomain.DEMAND, person.person_id]
            assert isinstance(last, DemandAction) and last == standing.plan.action
    assert model.step_index == on_trigger.horizon_months
