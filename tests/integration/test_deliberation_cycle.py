"""Cycle de délibération : détection, résolution, adoption (ODD v2 SM6.3 ; T-128, J84).

Critères d'acceptation :
- un résolveur scripté reçoit, pour un pas donné, toutes les requêtes d'une sous-phase en un seul
  appel, tous foyers confondus, dans l'ordre des foyers puis de leurs points de décision ; une
  sous-phase sans délibération ne l'appelle pas ;
- un plan n'est adopté qu'après l'acceptation de son action : un plan refusé ne reste pas en
  vigueur, ceux acceptés avant lui si ;
- le résolveur rend exactement un plan par requête ; une requête restée sans plan est une
  erreur, même si un plan est en vigueur ;
- les consultations sont notées à la détection : une sous-phase dont la résolution échoue garde
  les siennes, et les sous-phases suivantes n'en ont pas ;
- les foyers sont indépendants : simulés côte à côte, chacun garde la trajectoire qu'il a seul.

Les empreintes du run de référence, en régimes ``monthly`` et ``on_trigger``, vérifient en
plus que le découpage ne change pas la trajectoire (``tests/regression``).
"""

from collections.abc import Sequence
from typing import Any

import pytest

from family_abm.config.schemas import DeliberationSettings, SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, DeliberationRegime, make_household_id
from family_abm.minds.traces import MindTrace
from family_abm.model.deliberation import DeliberationRequest, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.model.traces import StepTraces
from family_abm.nta.invariants import InvariantChecker
from family_abm.protocol.actions import Refusal, RefusalCode
from family_abm.protocol.plans import Plan
from family_abm.world import executor
from family_abm.world.schooling import SchoolCalendar

SUBPHASES = [
    DecisionDomain.TIME_USE,
    DecisionDomain.DEMAND,
    DecisionDomain.CARE,
    DecisionDomain.ALLOCATION,
    DecisionDomain.ENROLLMENT,
]


class _Resolver:
    """Résolveur scripté : garde les requêtes de chaque appel, puis fait délibérer en ligne."""

    def __init__(self) -> None:
        self.calls: list[list[DeliberationRequest]] = []

    async def __call__(self, requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        self.calls.append(list(requests))
        return await resolve_together(requests)


def _with_regime(config: SimulationConfig, regime: DeliberationRegime) -> SimulationConfig:
    return config.model_copy(update={"deliberation": DeliberationSettings(regime=regime)})


def _two_households(config: SimulationConfig, **options: Any) -> FamilyModel:
    """Le foyer stylisé, et un second foyer aux flux propres."""
    return _model_of(config, (0, 1), **options)


def _model_of(config: SimulationConfig, indices: Sequence[int], **options: Any) -> FamilyModel:
    """Un modèle des foyers ``indices``, le foyer 0 étant celui de la configuration ; le contrôle
    des invariants est refait après, pour que ses stocks d'ouverture soient ceux de ces foyers."""
    model = FamilyModel(config, **options)
    first = model.households[0]
    model.households[:] = [first if i == 0 else model._build_household(i) for i in indices]
    model.invariants = InvariantChecker(
        model.ledger,
        model.households,
        every_step=True,
        period=1,
        last_step=config.horizon_months - 1,
    )
    return model


def _domains(calls: list[list[DeliberationRequest]]) -> list[set[DecisionDomain]]:
    return [{request.key.domain for request in call} for call in calls]


def test_a_resolver_receives_each_subphase_in_one_call(baseline_config: SimulationConfig) -> None:
    resolver = _Resolver()
    model = _two_households(baseline_config, resolver=resolver)
    model.step()
    # pas 0, régime monthly : tout est délibéré ; aucun malade, donc pas d'appel pour les soins
    assert _domains(resolver.calls) == [
        {DecisionDomain.TIME_USE},
        {DecisionDomain.DEMAND},
        {DecisionDomain.ALLOCATION},
    ]
    members = [person.person_id for household in model.households for person in household.members]
    demands = [request.key.decider for request in resolver.calls[1]]
    assert demands == members  # foyers, puis membres du foyer
    allocations = [request.household_id for request in resolver.calls[2]]
    assert allocations == ["h0000", "h0001"]
    for call in resolver.calls:
        assert [r.household_id for r in call] == sorted(r.household_id for r in call)
        assert all(r.situation.domain is r.key.domain for r in call)
        assert all(r.situation.member == r.key.member for r in call)


def test_the_enrolments_of_all_households_come_in_one_call(
    baseline_config: SimulationConfig,
) -> None:
    """Le mois qui précède la rentrée, un seul appel porte les inscriptions des deux foyers,
    après celui des allocations : foyers, puis membres concernés du foyer (J87)."""
    resolver = _Resolver()
    model = _two_households(baseline_config, resolver=resolver)
    decides = SchoolCalendar.from_config(baseline_config).decides
    while not decides(model.step_index):
        model.step()
        assert {DecisionDomain.ENROLLMENT} not in _domains(resolver.calls)
        resolver.calls.clear()
    model.step()
    assert _domains(resolver.calls)[-2:] == [
        {DecisionDomain.ALLOCATION},
        {DecisionDomain.ENROLLMENT},
    ]
    requests = resolver.calls[-1]
    heads = {h.household_id: h.state.head_id for h in model.households}
    assert {r.household_id for r in requests} == set(heads)
    assert [r.key.member for r in requests] == sorted(r.key.member for r in requests)
    assert all(r.key.decider == heads[r.household_id] for r in requests)
    assert all(r.situation.member == r.key.member for r in requests)


def test_a_subphase_without_deliberation_does_not_call_the_resolver(
    baseline_config: SimulationConfig,
) -> None:
    """En régime ``on_trigger``, une sous-phase appelle le résolveur une fois si l'un de ses
    points au moins délibère, et jamais sinon, même si elle applique des plans en vigueur."""
    resolver = _Resolver()
    collected: list[StepTraces] = []
    model = _two_households(
        _with_regime(baseline_config, DeliberationRegime.ON_TRIGGER),
        resolver=resolver,
        on_traces=collected.append,
    )
    applied_only: set[DecisionDomain] = set()
    care_calls: list[list[DeliberationRequest]] = []
    for _ in range(12):
        model.step()
        calls, resolver.calls = resolver.calls, []
        consulted = {c.domain for c in collected[-1].consultations}
        deliberated = {c.domain for c in collected[-1].consultations if c.deliberated}
        assert all(calls)  # jamais un appel vide
        assert _domains(calls) == [{d} for d in SUBPHASES if d in deliberated]
        applied_only |= consulted - deliberated
        care_calls += [call for call in calls if call[0].key.domain is DecisionDomain.CARE]
    # le cas visé se présente : des sous-phases consultées dont aucun point ne délibère
    assert applied_only
    # les malades des deux foyers dans un même appel
    assert any(len({r.household_id for r in call}) == 2 for call in care_calls)


def _refusing(emitter: str) -> Any:
    execute = executor.execute_time_use

    def refuse(action: Any, **options: Any) -> executor.TimeUseExecution:
        if options["emitter"] != emitter:
            return execute(action, **options)
        refusal = Refusal(
            domain=DecisionDomain.TIME_USE, code=RefusalCode.NOT_AUTHORIZED, members=(emitter,)
        )
        return executor.TimeUseExecution((refusal,), None)

    return refuse


def test_a_plan_is_adopted_only_after_its_action_is_accepted(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    reference = FamilyModel(baseline_config)
    reference.step()
    plans = reference.households[0].standing_plans
    first, refused = [key.decider for key in plans if key.domain is DecisionDomain.TIME_USE][:2]
    model = FamilyModel(baseline_config)
    household = model.households[0]
    monkeypatch.setattr(executor, "execute_time_use", _refusing(refused))
    with pytest.raises(DecisionError, match=f"{refused} refusée"):
        model.step()
    assert {key.decider for key in household.standing_plans} == {first}


@pytest.mark.parametrize("excess", [-1, 1])
def test_the_resolver_returns_one_plan_per_request(
    baseline_config: SimulationConfig, excess: int
) -> None:
    async def miscounting(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        plans = await resolve_together(requests)
        return plans[:-1] if excess < 0 else [*plans, plans[-1]]

    model = FamilyModel(baseline_config, resolver=miscounting)
    with pytest.raises(DecisionError, match=r"time_use au pas 0 : .* plans pour"):
        model.step()


@pytest.mark.parametrize("regime", list(DeliberationRegime))
def test_a_request_left_without_a_plan_is_an_error(
    baseline_config: SimulationConfig, regime: DeliberationRegime
) -> None:
    """Un résolveur qui n'obtient pas de réponse ne fait pas appliquer l'ancien plan à la place
    de la délibération attendue."""
    silent = False

    async def failing(requests: Sequence[DeliberationRequest]) -> Any:
        return [None] * len(requests) if silent else await resolve_together(requests)

    model = FamilyModel(_with_regime(baseline_config, regime), resolver=failing)
    model.step()
    silent = True
    with pytest.raises(DecisionError, match="aucun plan de"):
        for _ in range(12):
            model.step()
            assert regime is DeliberationRegime.ON_TRIGGER  # monthly : dès le pas 1


def test_consultations_are_noted_at_detection(baseline_config: SimulationConfig) -> None:
    async def failing(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        if requests[0].key.domain is DecisionDomain.DEMAND:
            raise RuntimeError("résolution impossible")
        return await resolve_together(requests)

    collected: list[StepTraces] = []
    model = FamilyModel(baseline_config, resolver=failing, on_traces=collected.append)
    with pytest.raises(RuntimeError, match="résolution impossible"):
        model.step()
    (step,) = collected  # le pas en échec est collecté
    domains = [consultation.domain for consultation in step.consultations]
    assert set(domains) == {DecisionDomain.TIME_USE, DecisionDomain.DEMAND}
    assert domains.count(DecisionDomain.DEMAND) == len(model.households[0].members)
    assert {t.domain for t in step.traces} == {DecisionDomain.TIME_USE}  # demande non résolue


@pytest.mark.parametrize("regime", list(DeliberationRegime))
@pytest.mark.parametrize("index", [0, 1])
def test_households_keep_their_trajectory_side_by_side(
    baseline_config: SimulationConfig, index: int, regime: DeliberationRegime
) -> None:
    """Chaque foyer simulé avec l'autre a les écritures et les décisions qu'il a seul."""
    config = _with_regime(baseline_config, regime).model_copy(update={"horizon_months": 24})
    household_id = make_household_id(index)

    def run(indices: Sequence[int]) -> tuple[list[Any], list[MindTrace]]:
        collected: list[StepTraces] = []
        model = _model_of(config, indices, on_traces=collected.append)
        for _ in range(config.horizon_months):
            model.step()
        entries = [
            (e.step, e.src, e.dst, e.amount, e.category, e.need, e.beneficiary, e.initiator, e.ref)
            for e in model.ledger.all_entries()
            if e.household_id == household_id
        ]
        traces = [t for step in collected for t in step.traces]
        return entries, [t for t in traces if t.person_id.startswith(f"{household_id}-")]

    entries, traces = run((index,))
    assert entries and traces
    assert run((0, 1)) == (entries, traces)
