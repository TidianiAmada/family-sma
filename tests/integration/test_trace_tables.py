"""Tables ``mind_traces`` et ``plans`` d'un run (ODD v2 SM13 ; J71 (5), J72 (2) ; T-115).

Critères d'acceptation :
- le modèle vide le collecteur à chaque pas : chaque délibération donne une ligne de
  ``mind_traces``, chaque plan adopté au pas une ligne de ``plans``, avec ses déclencheurs ;
- les tables écrites redonnent les traces rendues en mémoire ;
- en régime ``on_trigger``, une ligne de ``plans`` par délibération, et seulement alors ;
- un pas qui échoue rend quand même ses traces, sans les reporter au pas suivant ;
- un run qui ne tient qu'une des deux tables n'écrit que celle-là ;
- une ligne se joint à sa trace par le pas, la personne, le domaine et le membre concerné
  (J80).
"""

import json
from collections.abc import Sequence
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from family_abm.agents.household import PlanKey
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, DeliberationRegime, make_run_id
from family_abm.io.parquet import RunWriter, to_json
from family_abm.minds.mind import Mind, Situation
from family_abm.model import family_model
from family_abm.model.deliberation import DeliberationRequest
from family_abm.model.family_model import FamilyModel
from family_abm.model.traces import StepTraces, tables_observer, trace_rows
from family_abm.protocol.plans import Plan

STEPS = 12
TABLES = ("mind_traces", "plans")


def _run(
    config: SimulationConfig, out: Path, tables: tuple[str, ...] = TABLES
) -> tuple[FamilyModel, list[StepTraces]]:
    """Run de ``STEPS`` pas, les traces écrites dans ``out`` et gardées en mémoire."""
    run_id = make_run_id()
    writer = RunWriter(out, tables)
    write = tables_observer(writer, run_id)
    seen: list[StepTraces] = []

    def observe(collected: StepTraces) -> None:
        seen.append(collected)
        write(collected)

    model = FamilyModel(config, run_id=run_id, on_traces=observe)
    for _ in range(STEPS):
        model.step()
    model.close()  # fixture de module : boucle d'événements fermée ici (J96)
    writer.close()
    return model, seen


@pytest.fixture(scope="module")
def monthly(
    baseline_config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory
) -> tuple[FamilyModel, list[StepTraces], Path]:
    out = tmp_path_factory.mktemp("monthly") / "run"
    model, seen = _run(baseline_config, out)
    return model, seen, out


def test_every_step_hands_over_its_traces_and_adopted_plans(
    monthly: tuple[FamilyModel, list[StepTraces], Path],
) -> None:
    """Régime ``monthly`` : à chaque pas, une trace et un plan par décision consultée, dont six
    demandes et une allocation."""
    _, seen, _ = monthly
    assert [s.step for s in seen] == list(range(STEPS))
    for collected in seen:
        assert len(collected.traces) == len(collected.plans)
        assert len(collected.traces) == len(collected.consultations)
        domains = [t.domain for t in collected.traces]
        assert domains.count(DecisionDomain.DEMAND) == 6
        assert domains.count(DecisionDomain.ALLOCATION) == 1
        assert {t.step for t in collected.traces} == {collected.step}
        assert {p.adopted_at for p in collected.plans} == {collected.step}
        assert {(t.person_id, t.domain, t.member) for t in collected.traces} == {
            (p.person_id, p.domain, p.member) for p in collected.plans
        }


def test_the_tables_hold_what_the_model_handed_over(
    monthly: tuple[FamilyModel, list[StepTraces], Path],
) -> None:
    model, seen, out = monthly
    traces = [t for s in seen for t in s.traces]
    table = pq.read_table(out / "mind_traces.parquet").to_pylist()
    assert len(table) == len(traces)
    for row, trace in zip(table, traces, strict=True):
        assert row["run_id"] == model.run_id
        assert (row["step"], row["person_id"], row["domain"], row["member"], row["mind"]) == (
            trace.step,
            trace.person_id,
            trace.domain.value,
            trace.member,
            trace.mind_kind.value,
        )
        assert (row["label"], row["reason"]) == (trace.label, trace.reason)
        assert json.loads(row["detail"]) == json.loads(to_json(trace.detail))
    plans = [p for s in seen for p in s.plans]
    rows = pq.read_table(out / "plans.parquet").to_pylist()
    assert len(rows) == len(plans)
    for row, adopted in zip(rows, plans, strict=True):
        assert (row["step"], row["person_id"], row["member"], row["expires_at"]) == (
            adopted.adopted_at,
            adopted.person_id,
            adopted.member,
            adopted.expires_at,
        )
        assert json.loads(row["triggers"]) == [t.model_dump(mode="json") for t in adopted.triggers]


def test_on_trigger_a_plan_row_per_deliberation(
    baseline_config: SimulationConfig, tmp_path: Path
) -> None:
    """J71 (5) : la table ``plans`` est la seule trace des motifs d'une délibération ; en régime
    ``on_trigger``, un plan n'est adopté qu'à une délibération."""
    data = baseline_config.model_dump()
    data["deliberation"]["regime"] = DeliberationRegime.ON_TRIGGER.value
    config = SimulationConfig.model_validate(data)
    _, seen = _run(config, tmp_path / "run")
    for collected in seen:
        assert sorted((t.person_id, t.domain, t.member) for t in collected.traces) == sorted(
            (p.person_id, p.domain, p.member) for p in collected.plans
        )
    deliberated = sum(len(s.traces) for s in seen)
    assert 0 < deliberated < sum(len(s.consultations) for s in seen)  # des plans restent en vigueur


def test_a_writer_holding_one_table_writes_only_that_one(
    baseline_config: SimulationConfig, tmp_path: Path
) -> None:
    _, seen = _run(baseline_config, tmp_path / "run", tables=("plans",))
    assert not (tmp_path / "run" / "mind_traces.parquet").exists()
    rows = pq.read_table(tmp_path / "run" / "plans.parquet").num_rows
    assert rows == sum(len(s.plans) for s in seen) > 0


def _keeping_situations(config: SimulationConfig) -> SimulationConfig:
    collect = config.output.collect.model_copy(update={"situations": True})
    output = config.output.model_copy(update={"collect": collect})
    return config.model_copy(update={"output": output})


def test_each_step_hands_over_the_situations_of_its_own_deliberations(
    baseline_config: SimulationConfig,
) -> None:
    """T-127 : une situation par délibération du pas, aucune d'un pas précédent."""
    seen: list[StepTraces] = []
    data = _keeping_situations(baseline_config).model_dump()
    data["deliberation"]["regime"] = DeliberationRegime.ON_TRIGGER.value
    model = FamilyModel(SimulationConfig.model_validate(data), on_traces=seen.append)
    for _ in range(STEPS):
        model.step()
    for collected in seen:
        assert collected.situations is not None
        assert collected.situations.keys() == {
            (c.decider, c.domain, c.member) for c in collected.consultations if c.deliberated
        }
        assert {json.loads(s)["percept"]["step"] for s in collected.situations.values()} <= {
            collected.step
        }


def test_situations_are_written_before_anyone_deliberates(
    baseline_config: SimulationConfig,
) -> None:
    """Un résolveur qui échoue après la première requête : les situations de toute la sous-phase
    sont déjà écrites, et la trace inscrite a la sienne."""
    seen: list[StepTraces] = []
    asked: list[PlanKey] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> Sequence[Plan]:
        asked.extend(request.key for request in requests)
        await requests[0].deliberate(requests[0].situation)
        raise DecisionError("échec voulu")

    model = FamilyModel(
        _keeping_situations(baseline_config), on_traces=seen.append, resolver=resolver
    )
    with pytest.raises(DecisionError, match="échec voulu"):
        model.step()
    (collected,) = seen
    assert collected.situations is not None and len(asked) > 1
    assert list(collected.situations) == asked
    assert len(trace_rows(model.run_id, collected)) == 1


def test_no_situation_is_written_when_nobody_reads_it(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(situation: Situation) -> str:
        raise AssertionError("situation écrite pour personne")

    monkeypatch.setattr(family_model, "to_canonical_json", refused)
    FamilyModel(_keeping_situations(baseline_config)).step()  # sans observateur
    FamilyModel(baseline_config, on_traces=lambda collected: None).step()  # non demandées


class _Failing(Mind):
    """Esprit qui refuse de délibérer : le pas échoue au milieu du TEMPS 1.5."""

    async def deliberate(self, situation: Situation) -> Plan:
        raise DecisionError(f"échec voulu au pas {situation.percept.step}")


def test_a_failing_step_still_hands_over_its_traces(baseline_config: SimulationConfig) -> None:
    """Les traces du pas en échec, qui l'expliquent, sont rendues avec ce pas ; elles ne passent
    pas au pas suivant."""
    seen: list[StepTraces] = []
    model = FamilyModel(baseline_config, on_traces=seen.append)
    members = model.households[0].members
    members[-1].mind = _Failing()  # le dernier membre délibère après les cinq autres
    with pytest.raises(DecisionError):
        model.step()
    (collected,) = seen
    assert collected.step == 0 and model.step_index == 0
    # l'usage du temps des adultes (J79), puis la demande des cinq premiers membres
    adults = [p.person_id for p in members if p.age_years >= 18]
    expected = adults + [p.person_id for p in members[:-1]]
    assert [t.person_id for t in collected.traces] == expected
