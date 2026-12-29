"""Résolution d'une sous-phase : les délibérations lancées ensemble (ODD v2 SM6.3, SM13 ; J95 (1) ;
T-123, J96).

Critères d'acceptation :
- ``Mind.deliberate`` est une coroutine, pour le témoin comme pour tout esprit ;
- le résolveur commun aux deux esprits lance ensemble toutes les délibérations d'une sous-phase :
  aucune ne finit avant que toutes aient commencé ;
- il rend un plan par requête, dans l'ordre des requêtes, quel que soit l'ordre dans lequel les
  délibérations finissent ;
- une délibération en échec n'interrompt pas les autres : toutes sont attendues, puis l'erreur
  de la première requête en échec, dans l'ordre des requêtes, remonte telle quelle, les autres
  en notes ; aucune tâche ne reste en attente (J96) ;
- le témoin, qui n'attend rien, délibère dans l'ordre des requêtes : ses traces gardent l'ordre
  de la phase 1 (les empreintes du run de référence le vérifient, ``tests/regression``) ;
- le modèle attend toutes les sous-phases d'un run dans une seule boucle d'événements ; ``run``
  (même en échec), ``close`` et la sortie d'un bloc ``with`` le ferment, et un modèle fermé ne
  fait plus de pas ; un pas qui fait délibérer, lancé depuis une boucle en cours, est refusé
  avant toute délibération (J96).
"""

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Sequence

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.agents.household import PlanKey
from family_abm.baseline.rule_mind import RuleMind
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError, RunStateError
from family_abm.core.types import DecisionDomain
from family_abm.minds.mind import Mind, Situation
from family_abm.model.deliberation import DeliberationRequest, Resolver, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import DemandAction, DemandLevel
from family_abm.protocol.plans import Plan

PLANS = [
    Plan(action=DemandAction(kind="demand", food=level, other=level))
    for level in (DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP)
]


def _request(index: int, deliberate: Callable[[Situation], Awaitable[Plan]]) -> DeliberationRequest:
    key = PlanKey(f"h0000-p{index}", DecisionDomain.DEMAND, f"h0000-p{index}")
    # le résolveur ne lit pas la situation : il la remet telle quelle à ``deliberate``
    return DeliberationRequest("h0000", key, deliberate, situation=None)  # type: ignore[arg-type]


def _resolve(requests: Sequence[DeliberationRequest]) -> list[Plan]:
    return asyncio.run(resolve_together(requests))


def test_deliberate_is_a_coroutine_for_every_mind() -> None:
    assert inspect.iscoroutinefunction(Mind.deliberate)
    assert inspect.iscoroutinefunction(RuleMind.deliberate)
    assert inspect.iscoroutinefunction(resolve_together)


def test_the_deliberations_of_a_subphase_are_launched_together() -> None:
    events: list[str] = []

    def deliberate_as(index: int) -> Callable[[Situation], Awaitable[Plan]]:
        async def deliberate(situation: Situation) -> Plan:
            events.append(f"début {index}")
            await asyncio.sleep(0)
            events.append(f"fin {index}")
            return PLANS[index]

        return deliberate

    plans = _resolve([_request(i, deliberate_as(i)) for i in range(3)])
    assert plans == PLANS
    assert events[:3] == ["début 0", "début 1", "début 2"]


def test_plans_come_back_in_the_order_of_the_requests() -> None:
    """La première requête finit la dernière : l'ordre des plans reste celui des requêtes."""
    finished: list[int] = []

    def deliberate_as(index: int) -> Callable[[Situation], Awaitable[Plan]]:
        async def deliberate(situation: Situation) -> Plan:
            for _ in range(len(PLANS) - index):
                await asyncio.sleep(0)
            finished.append(index)
            return PLANS[index]

        return deliberate

    assert _resolve([_request(i, deliberate_as(i)) for i in range(3)]) == PLANS
    assert finished == [2, 1, 0]


@given(st.lists(st.integers(min_value=0, max_value=5), min_size=1, max_size=8))
def test_plans_come_back_in_the_order_of_the_requests_whatever_the_waits(
    waits: list[int],
) -> None:
    """Chaque requête attend un nombre donné de tours de boucle : les plans reviennent dans
    l'ordre des requêtes, quel que soit l'ordre dans lequel elles finissent."""
    plans = [PLANS[index % len(PLANS)] for index in range(len(waits))]

    def deliberate_as(index: int) -> Callable[[Situation], Awaitable[Plan]]:
        async def deliberate(situation: Situation) -> Plan:
            for _ in range(waits[index]):
                await asyncio.sleep(0)
            return plans[index]

        return deliberate

    assert _resolve([_request(i, deliberate_as(i)) for i in range(len(waits))]) == plans


def test_an_error_in_one_deliberation_stops_the_subphase() -> None:
    async def fine(situation: Situation) -> Plan:
        return PLANS[0]

    async def failing(situation: Situation) -> Plan:
        raise DecisionError("plan d'un autre domaine")

    with pytest.raises(DecisionError, match="autre domaine"):
        _resolve([_request(0, fine), _request(1, failing), _request(2, fine)])


def test_every_deliberation_is_awaited_before_the_error_is_raised() -> None:
    """Une délibération sœur, plus lente que celle qui échoue, finit avant que l'erreur
    remonte : rien ne reste en attente pour la sous-phase suivante."""
    finished: list[str] = []
    pending: list[int] = []

    async def failing(situation: Situation) -> Plan:
        raise DecisionError("échec voulu")

    async def slow(situation: Situation) -> Plan:
        for _ in range(3):
            await asyncio.sleep(0)
        finished.append("lente")
        return PLANS[1]

    async def subphase() -> None:
        try:
            await resolve_together([_request(0, failing), _request(1, slow)])
        finally:
            pending.append(len(asyncio.all_tasks()) - 1)  # hors de la tâche courante

    with pytest.raises(DecisionError, match="échec voulu"):
        asyncio.run(subphase())
    assert finished == ["lente"]
    assert pending == [0]


def test_the_error_of_the_first_failing_request_is_raised_with_the_others_in_notes() -> None:
    """La requête 0 échoue la dernière : c'est pourtant son erreur qui remonte."""

    async def late_failure(situation: Situation) -> Plan:
        for _ in range(3):
            await asyncio.sleep(0)
        raise DecisionError("requête 0")

    async def early_failure(situation: Situation) -> Plan:
        raise ValueError("requête 1")

    with pytest.raises(DecisionError, match="requête 0") as raised:
        _resolve([_request(0, late_failure), _request(1, early_failure)])
    first, other = raised.value.__notes__
    assert first == "délibération en échec : demand de h0000-p0 pour h0000-p0"
    assert "demand de h0000-p1" in other and "requête 1" in other


def test_a_mind_that_does_not_wait_deliberates_in_the_order_of_the_requests() -> None:
    order: list[int] = []

    def deliberate_as(index: int) -> Callable[[Situation], Awaitable[Plan]]:
        async def deliberate(situation: Situation) -> Plan:
            order.append(index)
            return PLANS[index]

        return deliberate

    _resolve([_request(i, deliberate_as(i)) for i in range(3)])
    assert order == [0, 1, 2]


def _loop_recording(
    loops: list[asyncio.AbstractEventLoop],
) -> Resolver:
    async def resolver(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        loops.append(asyncio.get_running_loop())
        return await resolve_together(requests)

    return resolver


def test_the_model_waits_for_every_subphase_of_a_run_in_one_loop(
    baseline_config: SimulationConfig,
) -> None:
    loops: list[asyncio.AbstractEventLoop] = []
    config = baseline_config.model_copy(update={"horizon_months": 3})
    FamilyModel(config, resolver=_loop_recording(loops)).run()
    assert len(loops) > config.horizon_months  # plusieurs sous-phases par pas
    assert len(set(map(id, loops))) == 1
    assert loops[0].is_closed()  # fermée à la fin du run


def test_a_closed_model_takes_no_more_steps(baseline_config: SimulationConfig) -> None:
    loops: list[asyncio.AbstractEventLoop] = []
    model = FamilyModel(baseline_config, resolver=_loop_recording(loops))
    model.step()
    model.close()
    model.close()  # sans effet sur un modèle déjà fermé
    assert loops[-1].is_closed()
    with pytest.raises(RunStateError, match="pas 1 : modèle fermé"):
        model.step()
    assert model.step_index == 1


def test_leaving_a_with_block_closes_the_model(baseline_config: SimulationConfig) -> None:
    loops: list[asyncio.AbstractEventLoop] = []
    with FamilyModel(baseline_config, resolver=_loop_recording(loops)) as model:
        model.step()
        assert not loops[-1].is_closed()
    assert loops[-1].is_closed()


def test_run_closes_the_model_when_a_step_fails(baseline_config: SimulationConfig) -> None:
    loops: list[asyncio.AbstractEventLoop] = []

    async def failing(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        loops.append(asyncio.get_running_loop())
        raise DecisionError("échec voulu")

    model = FamilyModel(baseline_config, resolver=failing)
    with pytest.raises(DecisionError, match="échec voulu"):
        model.run()
    assert loops and loops[-1].is_closed()


def test_a_step_from_a_running_event_loop_is_refused_before_any_deliberation(
    baseline_config: SimulationConfig,
) -> None:
    called: list[int] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        called.append(len(requests))
        return await resolve_together(requests)

    model = FamilyModel(baseline_config, resolver=resolver)

    async def from_a_notebook() -> None:
        model.step()

    with pytest.raises(RunStateError, match="pas 0, domaine time_use : .* commande run"):
        asyncio.run(from_a_notebook())
    assert called == []
