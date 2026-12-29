"""Commande ``python -m family_abm run`` et pilote d'un run (04 §1–2.1 ; J34 ; T-118, J83).

Critères d'acceptation :
- un run écrit ``config.resolved.yaml`` (``output.dir`` surchargé par ``--out``), ``run.json``
  et les tables demandées par ``output.collect``, toutes fermées ; ``run.json`` porte les champs
  de 04 §2.1, ``git_dirty``, l'esprit, le régime, la durée par pas, les lignes écrites par table
  et le compte des consultations ;
- les tables redonnent le Ledger et les traces du modèle lancé directement ;
- le compte des délibérations de chaque domaine est le nombre de lignes de ``mind_traces`` ; en
  régime ``monthly``, aucun plan n'est appliqué sans délibération ; en ``on_trigger``, des plans
  le sont ;
- même graine, mêmes tables ; une plage de graines donne un run par graine, et la console
  rapporte les déclencheurs par type et les délibérations par foyer et par mois ;
- issue d'un run (J34) : une violation d'invariant est rapportée ``failed`` avec ses six champs,
  tables fermées, et la série continue (code 1) ; toute autre erreur, interruption comprise, et
  toute erreur à la construction du modèle sont consignées dans ``run.json`` puis relevées ; une
  erreur à la fermeture des tables va sous ``collector_error`` et est relevée après ``run.json`` ;
- ``decisions`` : ``sample`` n'écrit que les traces des premiers foyers, ``none`` aucune, et
  tout est compté ; ``ledger`` et ``nta`` se désactivent ;
- une commande ou une configuration invalide sort par ``argparse`` (code 2), avant tout run.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import duckdb
import pyarrow.parquet as pq
import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm.__main__ import main
from family_abm.agents.household import HouseholdAgent
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import ConfigError, DecisionError, InvariantViolation
from family_abm.core.types import DecisionDomain, DeliberationRegime
from family_abm.io.parquet import PARTIAL_SUFFIX, RUN_JSON, RUNS_DIR
from family_abm.model import runner
from family_abm.model.family_model import FamilyModel
from family_abm.model.nta_tables import NTATables
from family_abm.model.runner import output_tables, run_config, run_one

HORIZON = 12
RUN_JSON_FIELDS = {  # 04 §2.1
    "run_id",
    "created_at",
    "engine_version",
    "git_commit",
    "config_hash",
    "model_version",
    "scenario_id",
    "experiment_id",
    "factor_values",
    "seed",
    "n_households",
    "horizon_months",
    "data_source",
    "illustrative",
    "status",
    "failure",
    "duration_s",
    "invariant_checks",
}
FAILURE_FIELDS = {"type", "message", "inv_id", "step", "household_id", "detail"}  # J34


def _command(out: Path, *args: str, config: Path = CONFIG_DIR) -> int:
    return main(["run", "--config", str(config), "--out", str(out), *args])


def _runs(out: Path) -> list[Path]:
    return sorted((out / RUNS_DIR).iterdir())


def _run_json(run: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((run / RUN_JSON).read_text(encoding="utf-8"))
    return loaded


def _rows(run: Path, table: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = pq.read_table(run / f"{table}.parquet").to_pylist()
    return rows


def _without_run_id(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in row.items() if k != "run_id"} for row in rows]


def _closed(run: Path) -> bool:
    return not any(path.name.endswith(PARTIAL_SUFFIX) for path in run.iterdir())


def _collecting(config: SimulationConfig, **collect: object) -> SimulationConfig:
    settings = config.output.collect.model_copy(update=collect)
    output = config.output.model_copy(update={"collect": settings})
    return config.model_copy(update={"horizon_months": 3, "output": output})


@pytest.fixture(scope="module")
def monthly(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("monthly")
    assert _command(out, "--seed", "42", "--horizon", str(HORIZON)) == 0
    (run,) = _runs(out)
    return run


def test_a_run_writes_its_config_its_tables_and_run_json(
    monthly: Path, baseline_config: SimulationConfig
) -> None:
    tables = output_tables(baseline_config.output.collect)
    names = {path.name for path in monthly.iterdir()}
    assert names == {"config.resolved.yaml", RUN_JSON} | {f"{t}.parquet" for t in tables}
    assert _closed(monthly)
    resolved = yaml.safe_load((monthly / "config.resolved.yaml").read_text(encoding="utf-8"))
    assert Path(resolved["output"]["dir"]) == monthly.parent.parent  # --out
    meta = _run_json(monthly)
    assert meta.keys() >= RUN_JSON_FIELDS | {"git_dirty", "mind", "regime", "deliberation"}
    assert meta["git_dirty"] in (True, False, None)
    assert monthly.name == f"run_id={meta['run_id']}"
    assert (meta["status"], meta["failure"], meta["seed"], meta["n_steps"]) == (
        "completed",
        None,
        42,
        HORIZON,
    )
    assert (meta["scenario_id"], meta["mind"], meta["regime"]) == ("baseline", "rule", "monthly")
    assert (meta["horizon_months"], meta["n_households"]) == (HORIZON, 1)
    assert meta["step_duration_s"] == pytest.approx(meta["duration_s"] / HORIZON)
    assert meta["invariant_checks"] > 0
    for table in tables:
        assert meta["tables"][table] == pq.read_metadata(monthly / f"{table}.parquet").num_rows


def test_the_tables_hold_the_model_s_ledger_and_traces(
    monthly: Path, baseline_config: SimulationConfig
) -> None:
    config = baseline_config.model_copy(update={"horizon_months": HORIZON})
    traces: list[Any] = []
    model = FamilyModel(config, on_traces=lambda collected: traces.extend(collected.traces))
    model.run()
    ledger = _rows(monthly, "ledger")
    entries = model.ledger.all_entries()
    assert [(r["entry_id"], r["step"], r["category"]) for r in ledger] == [
        (e.entry_id, e.step, e.category.value) for e in entries
    ]
    assert [r["amount"] for r in ledger] == [float(e.amount) for e in entries]
    assert [
        (r["step"], r["person_id"], r["domain"], r["label"]) for r in _rows(monthly, "mind_traces")
    ] == [(t.step, t.person_id, t.domain.value, t.label) for t in traces]
    assert len(_rows(monthly, "events")) == len(model.events)


def test_monthly_deliberations_are_the_traces_and_no_plan_applies_alone(monthly: Path) -> None:
    meta = _run_json(monthly)
    traces = _rows(monthly, "mind_traces")
    for domain, count in meta["deliberation"].items():
        assert count["deliberations"] == sum(r["domain"] == domain for r in traces)
        assert count["consultations"] == count["deliberations"]
        assert count["plan_applications"] == 0
        assert sum(count["reasons"].values()) == count["deliberations"]  # une trace (J76, J99)
        assert set(count["reasons"]) <= {"threshold", "fallback"}
    assert set(meta["deliberation"]) <= {d.value for d in DecisionDomain}
    assert meta["inference"] is None


def test_on_trigger_some_plans_apply_without_deliberation(tmp_path: Path) -> None:
    assert _command(tmp_path, "--seed", "42", "--horizon", "24", "--regime", "on_trigger") == 0
    (run,) = _runs(tmp_path)
    meta = _run_json(run)
    assert meta["regime"] == DeliberationRegime.ON_TRIGGER.value
    traces = _rows(run, "mind_traces")
    for domain, count in meta["deliberation"].items():
        assert count["deliberations"] == sum(r["domain"] == domain for r in traces)
        assert count["plan_applications"] == count["consultations"] - count["deliberations"]
        assert sum(count["triggers"].values()) >= count["deliberations"]
    assert sum(c["plan_applications"] for c in meta["deliberation"].values()) > 0


def test_the_same_seed_gives_the_same_tables(tmp_path: Path, monthly: Path) -> None:
    assert _command(tmp_path, "--seed", "42", "--horizon", str(HORIZON)) == 0
    (again,) = _runs(tmp_path)
    for table in output_tables(SimulationConfig.model_validate(_resolved(monthly)).output.collect):
        assert _without_run_id(_rows(again, table)) == _without_run_id(_rows(monthly, table))
    assert _run_json(again)["deliberation"] == _run_json(monthly)["deliberation"]


def _resolved(run: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(
        (run / "config.resolved.yaml").read_text(encoding="utf-8")
    )
    return loaded


def test_a_seed_range_gives_one_run_per_seed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _command(tmp_path, "--seeds", "1000-1002", "--horizon", "2") == 0
    metas = [_run_json(run) for run in _runs(tmp_path)]
    assert sorted(meta["seed"] for meta in metas) == [1000, 1001, 1002]
    assert len({meta["config_hash"] for meta in metas}) == 1  # la graine n'en fait pas partie
    assert len({(meta["git_commit"], meta["git_dirty"]) for meta in metas}) == 1
    out = capsys.readouterr().out
    assert "série : 3 runs, 0 en échec" in out
    assert "déclencheurs : " in out and "no_plan" in out
    assert "délibérations par foyer et par mois : " in out


# --- issue d'un run (J34)


def _fail_at(step: int, error: BaseException, monkeypatch: pytest.MonkeyPatch) -> None:
    """Lève ``error`` en préparant les décisions de soins du pas ``step``."""
    care_points = HouseholdAgent.care_points

    def failing(self: HouseholdAgent, *args: Any) -> Any:
        if self.model.step_index == step:
            raise error
        return care_points(self, *args)

    monkeypatch.setattr(HouseholdAgent, "care_points", failing)


def test_an_invariant_violation_is_reported_failed_and_the_series_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    violation = InvariantViolation("I1", 1, "h0000", "écart injecté")
    _fail_at(1, violation, monkeypatch)
    assert _command(tmp_path, "--seeds", "1-2", "--horizon", "6") == 1
    runs = _runs(tmp_path)
    assert len(runs) == 2
    for run in runs:
        meta = _run_json(run)
        assert meta["status"] == "failed" and meta["n_steps"] == 1
        assert meta["failure"] == {
            "type": "InvariantViolation",
            "message": str(violation),
            "inv_id": "I1",
            "step": 1,
            "household_id": "h0000",
            "detail": "écart injecté",
            "collector_error": None,
        }
        assert _closed(run)
        assert {r["step"] for r in _rows(run, "mind_traces")} == {0, 1}  # pas fautif compris
        assert {r["step"] for r in _rows(run, "ledger")} == {-1, 0, 1}
    assert "série : 2 runs, 2 en échec" in capsys.readouterr().out


@pytest.mark.parametrize(
    "error",
    [DecisionError("décision impossible"), KeyError("défaut"), KeyboardInterrupt()],
    ids=type,
)
def test_other_errors_are_reported_then_raised_and_stop_the_series(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    _fail_at(0, error, monkeypatch)
    with pytest.raises(type(error)):
        _command(tmp_path, "--seeds", "1-2", "--horizon", "3")
    (run,) = _runs(tmp_path)  # la série s'arrête au premier run
    meta = _run_json(run)
    assert meta["status"] == "failed" and meta["failure"].keys() >= FAILURE_FIELDS
    assert (meta["failure"]["type"], meta["failure"]["step"]) == (type(error).__name__, 0)
    assert meta["failure"]["inv_id"] is None and _closed(run)


def test_an_error_while_building_the_model_is_reported_then_raised(
    tmp_path: Path, baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: Any, **kwargs: Any) -> FamilyModel:
        raise ConfigError("modèle impossible")

    monkeypatch.setattr(runner, "FamilyModel", broken)
    with pytest.raises(ConfigError, match="modèle impossible"):
        run_one(baseline_config, tmp_path)
    (run,) = _runs(tmp_path)
    meta = _run_json(run)
    assert (meta["status"], meta["failure"]["type"], meta["failure"]["step"]) == (
        "failed",
        "ConfigError",
        None,
    )
    assert (meta["n_steps"], meta["n_households"], meta["invariant_checks"]) == (0, None, None)
    assert _closed(run) and _rows(run, "events") == []


def test_an_error_while_closing_is_recorded_then_raised(
    tmp_path: Path, baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(self: NTATables) -> None:
        raise OSError("disque plein")

    monkeypatch.setattr(NTATables, "finish", full)
    config = baseline_config.model_copy(update={"horizon_months": 2})
    with pytest.raises(OSError, match="disque plein"):
        run_one(config, tmp_path / "alone")
    (run,) = _runs(tmp_path / "alone")
    failure = _run_json(run)["failure"]
    assert (failure["type"], failure["collector_error"]) == (None, "OSError: disque plein")
    assert _closed(run)
    # une erreur du run passe avant celle de la fermeture ; les deux sont consignées
    _fail_at(1, DecisionError("décision impossible"), monkeypatch)
    with pytest.raises(DecisionError):
        run_one(config, tmp_path / "both")
    (run,) = _runs(tmp_path / "both")
    failure = _run_json(run)["failure"]
    assert (failure["type"], failure["collector_error"]) == (
        "DecisionError",
        "OSError: disque plein",
    )


# --- collecte


def test_decisions_sample_and_none_write_fewer_traces_but_count_all(
    tmp_path: Path, baseline_config: SimulationConfig
) -> None:
    every = run_one(_collecting(baseline_config, decisions="all"), tmp_path)
    first = run_one(
        _collecting(baseline_config, decisions="sample", decisions_sample_households=1), tmp_path
    )
    nobody = run_one(
        _collecting(baseline_config, decisions="sample", decisions_sample_households=0), tmp_path
    )
    off = run_one(_collecting(baseline_config, decisions="none"), tmp_path)
    for table in ("mind_traces", "plans"):
        assert _rows(every.run_dir, table)  # le foyer stylisé délibère et adopte des plans
        assert _without_run_id(_rows(first.run_dir, table)) == _without_run_id(
            _rows(every.run_dir, table)
        )
        assert _rows(nobody.run_dir, table) == []
        assert not (off.run_dir / f"{table}.parquet").exists()
    for summary in (first, nobody, off):
        assert summary.deliberation == every.deliberation


def test_situations_are_written_when_asked(
    tmp_path: Path, baseline_config: SimulationConfig
) -> None:
    """T-127 : sans ``situations``, la colonne est vide ; avec, chaque ligne de ``mind_traces``
    porte la situation de sa délibération, que DuckDB relit en JSON strict, et rien d'autre ne
    change."""
    without = run_one(_collecting(baseline_config), tmp_path)
    kept = run_one(_collecting(baseline_config, situations=True), tmp_path)
    plain, full = (_without_run_id(_rows(s.run_dir, "mind_traces")) for s in (without, kept))
    assert {row["situation"] for row in plain} == {None}
    assert [row | {"situation": None} for row in full] == plain
    for row in full:
        situation = json.loads(row["situation"])
        assert situation["domain"] == row["domain"]
        assert situation["percept"]["person_id"] == row["person_id"]
        assert situation["percept"]["step"] == row["step"]
        presented = situation["presented"]
        assert presented["options"] and set(presented["status_quo"]) <= set(presented["options"])
        assert situation["horizon"] >= 0
    path = (kept.run_dir / "mind_traces.parquet").as_posix()
    with duckdb.connect() as connection:
        read = connection.execute(
            "SELECT count(*), bool_and(json_valid(situation)),"
            " count(json_extract_string(situation, '$.percept.person_id'))"
            f" FROM read_parquet('{path}')"
        ).fetchone()
    assert read == (len(full), True, len(full))
    for table in ("ledger", "plans"):
        assert _without_run_id(_rows(kept.run_dir, table)) == _without_run_id(
            _rows(without.run_dir, table)
        )


def test_situations_need_the_table_that_holds_them(baseline_config: SimulationConfig) -> None:
    collect = baseline_config.output.collect.model_copy(
        update={"situations": True, "decisions": "none"}
    )
    with pytest.raises(ConfigError, match="situations sans mind_traces"):
        output_tables(collect)


def test_ledger_and_nta_tables_can_be_left_out(
    tmp_path: Path, baseline_config: SimulationConfig
) -> None:
    summary = run_one(_collecting(baseline_config, ledger=False, nta=False), tmp_path)
    written = {path.name for path in summary.run_dir.glob("*.parquet")}
    assert written == {"events.parquet", "mind_traces.parquet", "plans.parquet"}
    assert set(_run_json(summary.run_dir)["tables"]) == {"events", "mind_traces", "plans"}


# --- commandes et configurations invalides


def test_unproduced_tables_and_unknown_scenarios_are_configuration_errors(
    tmp_path: Path, baseline_config: SimulationConfig
) -> None:
    collect = baseline_config.output.collect.model_copy(update={"person_steps": True})
    with pytest.raises(ConfigError, match="person_steps sans producteur"):
        output_tables(collect)
    none = baseline_config.output.collect.model_copy(update={"decisions": "none"})
    assert "mind_traces" not in output_tables(none) and "plans" not in output_tables(none)
    with pytest.raises(ConfigError, match="scénario inconnu"):
        run_config(CONFIG_DIR, scenario="maladie")
    with pytest.raises(ConfigError, match="scénario inconnu"):
        run_one(baseline_config, tmp_path, scenario="maladie")
    assert not (tmp_path / RUNS_DIR).exists()


def test_a_configuration_asking_for_an_unproduced_table_exits_through_argparse(
    tmp_path: Path,
) -> None:
    config = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config)
    simulation = config / "simulation.yaml"
    text = simulation.read_text(encoding="utf-8")
    assert text.count("person_steps: false") == 1
    simulation.write_text(text.replace("person_steps: false", "person_steps: true"), "utf-8")
    with pytest.raises(SystemExit) as exit_:
        _command(tmp_path / "out", "--seed", "1", config=config)
    assert exit_.value.code == 2
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "args",
    [
        ("--scenario", "maladie"),
        ("--seeds", "5-3"),
        ("--seeds", "5"),
        ("--seed", "-1"),
        ("--seed", "1", "--seeds", "1-2"),
        ("--mind", "llm"),
        ("--horizon", "0"),
    ],
    ids=str,
)
def test_an_invalid_command_exits_through_argparse(tmp_path: Path, args: tuple[str, ...]) -> None:
    with pytest.raises(SystemExit) as exit_:
        _command(tmp_path, *args)
    assert exit_.value.code == 2
    assert not (tmp_path / RUNS_DIR).exists()
