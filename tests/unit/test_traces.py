"""Traces des esprits et tables ``mind_traces`` et ``plans`` (ODD v2 SM13 ; J72 (2) ; T-115).

Critères d'acceptation :
- un esprit inscrit ses traces dans le collecteur injecté ; le collecteur les rend dans l'ordre
  et se vide à chaque pas : rien ne s'accumule ;
- une trace devient une ligne de ``mind_traces``, un plan adopté au pas une ligne de ``plans``,
  aux colonnes exactes des schémas de ``io/parquet.py`` ;
- les colonnes JSON sont du JSON strict : les flottants non finis y sont écrits en texte.
"""

import json
import math
from dataclasses import FrozenInstanceError, replace
from types import MappingProxyType

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.agents.household import PlanKey
from family_abm.core.errors import OutputError
from family_abm.core.types import DecisionDomain, MindKind
from family_abm.io.parquet import SCHEMAS, to_json
from family_abm.minds.traces import MindTrace
from family_abm.model.traces import (
    AdoptedPlan,
    StepTraces,
    TraceCollector,
    plan_rows,
    trace_rows,
)
from family_abm.protocol.actions import DemandAction, DemandLevel
from family_abm.protocol.plans import Plan, Trigger, TriggerKind

RUN = "run-test"
P0, P1 = "h0000-p0", "h0000-p1"


def _trace(person: str = P0, step: int = 0, label: str = "norm") -> MindTrace:
    return MindTrace(
        step=step,
        person_id=person,
        domain=DecisionDomain.DEMAND,
        member=person,
        mind_kind=MindKind.RULE,
        label=label,
        reason="threshold",
        detail={"horizon": 12.0, "evaluated": ({"label": label, "values": (0.9, math.inf)},)},
    )


def test_the_fields_of_a_trace_are_frozen() -> None:
    """Les champs sont figés ; ``detail`` n'est en lecture seule que par son type."""
    trace = _trace()
    with pytest.raises(FrozenInstanceError):
        trace.label = "asp"  # type: ignore[misc]


def test_the_collector_returns_the_traces_in_order_and_empties() -> None:
    collector = TraceCollector()
    first, second = _trace(P0), _trace(P1, label="asp")
    collector.record(first)
    collector.record(second)
    assert collector.drain() == (first, second)
    assert collector.drain() == ()


def test_a_trace_becomes_a_row_of_mind_traces() -> None:
    rows = trace_rows(RUN, StepTraces(step=0, traces=(_trace(),), plans=(), consultations=()))
    assert [set(row) for row in rows] == [set(SCHEMAS["mind_traces"].names)]
    (row,) = rows
    assert (row["run_id"], row["step"], row["person_id"]) == (RUN, 0, P0)
    assert (row["domain"], row["mind"], row["label"], row["reason"]) == (
        "demand",
        "rule",
        "norm",
        "threshold",
    )
    assert json.loads(str(row["detail"])) == {
        "horizon": 12.0,
        "evaluated": [{"label": "norm", "values": [0.9, "inf"]}],
    }
    assert row["member"] == P0
    assert row["situation"] is None  # non demandée


def test_a_trace_row_carries_the_situation_of_its_deliberation() -> None:
    """T-127 : la situation est jointe par décideur, domaine et membre concerné ; une délibération
    sans situation, alors qu'elles sont demandées, est une erreur."""
    trace = replace(_trace(P0, label="seek"), domain=DecisionDomain.CARE, member=P1)
    own = PlanKey(P0, DecisionDomain.CARE, P0)
    minor = PlanKey(P0, DecisionDomain.CARE, P1)
    step = StepTraces(0, (trace,), (), (), {own: '{"du":"chef"}', minor: '{"du":"mineur"}'})
    (row,) = trace_rows(RUN, step)
    assert row["situation"] == '{"du":"mineur"}'
    with pytest.raises(OutputError, match="pas 0 : pas de situation"):
        trace_rows(RUN, replace(step, situations={own: "{}"}))


def test_a_care_trace_names_the_minor_the_head_decides_for() -> None:
    """J80 : le chef décide des soins d'un mineur ; la ligne nomme le délibérant et le membre
    concerné, par lesquels elle se joint à la ligne de ``plans``."""
    trace = replace(_trace(P0, label="seek"), domain=DecisionDomain.CARE, member=P1)
    (row,) = trace_rows(RUN, StepTraces(step=0, traces=(trace,), plans=(), consultations=()))
    assert (row["person_id"], row["domain"], row["member"], row["label"]) == (
        P0,
        "care",
        P1,
        "seek",
    )


def test_a_plan_adopted_at_the_step_becomes_a_row_of_plans() -> None:
    plan = Plan(action=DemandAction(kind="demand", food=DemandLevel.ASP, other=DemandLevel.NORM))
    adopted = AdoptedPlan(
        household_id="h0000",
        person_id=P1,
        domain=DecisionDomain.DEMAND,
        member=P1,
        adopted_at=5,
        expires_at=8,
        plan=plan,
        triggers=(Trigger(kind=TriggerKind.EXPIRED), Trigger(kind=TriggerKind.HEALTH, member=P1)),
    )
    rows = plan_rows(RUN, StepTraces(step=5, traces=(), plans=(adopted,), consultations=()))
    assert [set(row) for row in rows] == [set(SCHEMAS["plans"].names)]
    (row,) = rows
    assert (row["step"], row["household_id"], row["person_id"], row["domain"]) == (
        5,
        "h0000",
        P1,
        "demand",
    )
    assert (row["member"], row["expires_at"]) == (P1, 8)
    assert Plan.model_validate_json(str(row["plan"])) == plan
    assert json.loads(str(row["triggers"])) == [
        {"kind": "expired", "member": None},
        {"kind": "health", "member": P1},
    ]


def test_json_columns_hold_strict_json() -> None:
    """Pas de ``Infinity`` ni de ``NaN`` : un lecteur JSON strict (DuckDB) doit pouvoir lire la
    colonne ; les mappings en lecture seule et les tuples deviennent objets et tableaux."""
    value = MappingProxyType({"a": (math.inf, -math.inf, math.nan, 1.5), "b": None, "c": True})
    text = to_json(value)
    assert "Infinity" not in text and "NaN" not in text
    assert json.loads(text) == {"a": ["inf", "-inf", "nan", 1.5], "b": None, "c": True}
    with pytest.raises(OutputError, match=r"table t : valeur non sérialisable .*object.* /d/0"):
        to_json({"d": (object(),)}, where="table t")
    with pytest.raises(OutputError, match="clé non textuelle 1"):
        to_json({1: "un"})


JSON_SCALARS = st.none() | st.booleans() | st.integers() | st.floats() | st.text()
JSON_VALUES = st.recursive(
    JSON_SCALARS,
    lambda inner: st.lists(inner).map(tuple) | st.dictionaries(st.text(), inner),
    max_leaves=20,
)


def _normalized(value: object) -> object:
    """Ce que la colonne JSON rend : tableaux en listes, flottants non finis en texte."""
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if isinstance(value, tuple):
        return [_normalized(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalized(item) for key, item in value.items()}
    return value


@given(JSON_VALUES)
def test_json_columns_read_back_as_the_normalized_value(value: object) -> None:
    text = to_json(value)
    assert json.loads(text) == _normalized(value)
