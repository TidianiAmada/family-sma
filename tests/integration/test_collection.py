"""Collecte et stockage : tables de 04 §2, run.json, catalogue DuckDB (T-014)."""

import json
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import config_hash, load_config
from family_abm.core.errors import OutputError
from family_abm.core.types import NeedKind, make_run_id
from family_abm.decision.satisficing import SatisficingEngine
from family_abm.economy.accounts import AccountId, AccountKind
from family_abm.io.catalog import build_catalog, connect
from family_abm.io.parquet import RUN_JSON, SCHEMAS
from family_abm.model import collectors
from family_abm.model.family_model import FamilyModel, RunResult
from family_abm.model.scheduler import Phase
from family_abm.nta.accounts import NTAStepRecord

HORIZON = 24
RUN_ID = "01JTEST0000000000000000000"
NEEDS = ("food", "health", "education", "housing", "rest", "security")
TYPES = {
    "str": pa.string(),
    "json": pa.string(),
    "i32": pa.int32(),
    "i64": pa.int64(),
    "f64": pa.float64(),
    "bool": pa.bool_(),
    "cat": pa.dictionary(pa.int32(), pa.string()),
}


def _columns(spec: str) -> list[tuple[str, str]]:
    return [(name, kind) for name, kind in (item.split(":") for item in spec.split())]


# Colonnes et types recopiés de 04 §2.2–2.11, indépendamment de io/parquet.py.
EXPECTED = {
    "person_steps": _columns(
        "run_id:str step:i32 household_id:str person_id:str role:cat profile_key:cat "
        "age_years:f64 employment:cat school_status:cat labor_supply:f64 yl:f64 cf:f64 cg:f64 "
        "wallet:f64 health:f64 sick:bool labor_capacity:f64 "
        + " ".join(f"need_level_{k}:f64" for k in NEEDS)
        + " "
        + " ".join(f"need_sat_{k}:f64" for k in NEEDS)
        + " "
        + " ".join(f"aspiration_{k}:f64" for k in NEEDS)
        + " intention_goal:str plan_id:str n_beliefs_active:i32 memory_size:i32 stress:f64 "
        "mood:f64 emo_joy:f64 emo_sadness:f64 emo_fear:f64 emo_anger:f64 horizon_eff:i32 "
        "alternatives_eff:i32 beta_eff:f64 fatigue:f64 in_household:bool"
    ),
    "household_steps": _columns(
        "run_id:str step:i32 household_id:str regime:cat n_members:i32 pot:f64 savings:f64 "
        "debt:f64 net_worth:f64 income_labor:f64 income_total:f64 consumption_private:f64 "
        "consumption_public:f64 commitments:f64 borrowing:f64 repayment:f64 interest_paid:f64 "
        "credit_limit:f64 arrears_months:i32 demands_n:i32 demands_partial_n:i32 "
        "demands_refused_n:i32 essential_unmet:f64 debt_to_income:f64 savings_rate_12m:f64 "
        "rav_per_eq:f64 eq_size:f64 parent_stress_mean:f64"
    ),
    "ledger": _columns(
        "run_id:str entry_id:i64 step:i32 household_id:str src_kind:cat src_owner:str "
        "dst_kind:cat dst_owner:str amount:f64 category:cat need:cat beneficiary:str "
        "initiator:str ref:str"
    ),
    "demands": _columns(
        "run_id:str step:i32 household_id:str demand_id:str person_id:str need:cat tier:i32 "
        "action:cat requested:f64 amount_min:f64 priority:i32 divisible:bool plan_id:str "
        "granted:f64 status:cat reason:cat"
    ),
    "decisions": _columns(
        "run_id:str step:i32 person_id:str rule:cat chosen_id:str chosen_description:str "
        "n_considered:i32 considered:json aspiration:json profile_eff:json intention_goal:str "
        "plan_id:str cpt:json"
    ),
    "events": _columns(
        "run_id:str step:i32 household_id:str person_id:str type:cat origin:cat payload:json"
    ),
    "nta_person_steps": _columns(
        "run_id:str step:i32 household_id:str person_id:str age_years:f64 c:f64 cf:f64 cg:f64 "
        "yl:f64 lcd:f64 tau_in_intra:f64 tau_out_intra:f64 tau_in_pub:f64 tau_out_pub:f64 "
        "tau_in_inter:f64 tau_out_inter:f64 ya:f64 s:f64 residual:f64 tau_net_behav:f64 "
        "tau_net_imputed:f64 tau_gap:f64"
    ),
    "nta_transfer_matrix": _columns(
        "run_id:str year:i32 household_id:str src_person:str dst_person:str amount:f64"
    ),
    "nta_age_profile": _columns(
        "run_id:str age:i32 person_years:f64 "
        + " ".join(
            f"{name}:f64"
            for name in [
                "c",
                "cf",
                "cg",
                "yl",
                "lcd",
                "tau_net_intra",
                "tau_net_pub",
                "tau_net_inter",
                "ya_minus_s",
                "tau_net_imputed",
            ]
        )
        + " "
        + " ".join(
            f"{name}_norm:f64"
            for name in [
                "c",
                "cf",
                "cg",
                "yl",
                "lcd",
                "tau_net_intra",
                "tau_net_pub",
                "tau_net_inter",
                "ya_minus_s",
                "tau_net_imputed",
            ]
        )
    ),
    "metrics": _columns("run_id:str scope:cat household_id:str metric:cat value:f64"),
}
WRITTEN = [name for name in EXPECTED if name != "metrics"]  # metrics : T-016 (J31)


def _schema(name: str) -> pa.Schema:
    return pa.schema([pa.field(column, TYPES[kind]) for column, kind in EXPECTED[name]])


def _model(
    out: Path, overrides: dict[str, object] | None = None, run_id: str = RUN_ID, **kwargs: Any
) -> FamilyModel:
    config = load_config(CONFIG_DIR, {"seed": 42, "horizon_months": HORIZON, **(overrides or {})})
    return FamilyModel(
        config, SatisficingEngine(config.needs), run_id=run_id, output_dir=out, **kwargs
    )


def _table(result: RunResult, name: str) -> list[dict[str, Any]]:
    assert result.run_dir is not None
    rows: list[dict[str, Any]] = pq.read_table(result.run_dir / f"{name}.parquet").to_pylist()
    return rows


def _meta(result: RunResult) -> dict[str, Any]:
    assert result.run_dir is not None
    meta: dict[str, Any] = json.loads((result.run_dir / RUN_JSON).read_text(encoding="utf-8"))
    return meta


@pytest.fixture(scope="module")
def completed(tmp_path_factory: pytest.TempPathFactory) -> tuple[FamilyModel, RunResult]:
    model = _model(tmp_path_factory.mktemp("results"))
    return model, model.run()


@pytest.fixture(scope="module")
def indebted(tmp_path_factory: pytest.TempPathFactory) -> tuple[FamilyModel, RunResult]:
    overrides = {"household_rules.baseline_household.initial_assets.loan": 400000}
    model = _model(tmp_path_factory.mktemp("debt"), overrides)
    return model, model.run()


@pytest.fixture(scope="module")
def rationed(tmp_path_factory: pytest.TempPathFactory) -> tuple[FamilyModel, RunResult]:
    overrides = {"economic_params.housing.monthly_cost_household": 320000}
    model = _model(tmp_path_factory.mktemp("rationed"), overrides)
    return model, model.run()


# --- schémas et volumes


@pytest.mark.parametrize("name", WRITTEN)
def test_written_tables_have_the_schemas_of_the_spec(
    completed: tuple[FamilyModel, RunResult], name: str
) -> None:
    _, result = completed
    assert result.run_dir is not None
    schema = pq.read_schema(result.run_dir / f"{name}.parquet").remove_metadata()
    assert schema == _schema(name)


def test_metrics_schema_is_declared_but_not_written(
    completed: tuple[FamilyModel, RunResult],
) -> None:
    _, result = completed
    assert SCHEMAS["metrics"] == _schema("metrics")
    assert result.run_dir is not None
    assert not (result.run_dir / "metrics.parquet").exists()


def test_no_partial_file_is_left(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    assert result.run_dir is not None
    assert not list(result.run_dir.glob("*.partial"))


def test_row_counts(completed: tuple[FamilyModel, RunResult]) -> None:
    model, result = completed
    n_members = len(model.households[0].members)
    assert result.status == "completed" and result.n_steps == HORIZON
    assert len(_table(result, "person_steps")) == HORIZON * n_members
    assert len(_table(result, "household_steps")) == HORIZON
    assert len(_table(result, "nta_person_steps")) == HORIZON * n_members
    assert len(_table(result, "ledger")) == len(model.ledger.all_entries())
    assert len(_table(result, "events")) == len(model.events)
    assert len(_table(result, "decisions")) == HORIZON * n_members
    assert {r["year"] for r in _table(result, "nta_transfer_matrix")} == {0, 1}
    years = sum(r["person_years"] for r in _table(result, "nta_age_profile"))
    assert years == pytest.approx(HORIZON * n_members / 12)


def test_blocks_of_twelve_steps(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    assert result.run_dir is not None
    for name in ("person_steps", "household_steps", "nta_person_steps"):
        metadata = pq.ParquetFile(result.run_dir / f"{name}.parquet").metadata
        assert metadata.num_row_groups == HORIZON // 12
    # un bloc par année ; les soldes d'ouverture partent avec la première
    assert pq.ParquetFile(result.run_dir / "ledger.parquet").metadata.num_row_groups == 2


# --- valeurs, recalculées depuis ledger.parquet


def _ledger_by_step(result: RunResult) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in _table(result, "ledger"):
        grouped[row["step"]].append(row)
    return grouped


def _sum(rows: list[dict[str, Any]], category: str, **match: object) -> Decimal:
    return sum(
        (
            Decimal(repr(r["amount"]))
            for r in rows
            if r["category"] == category and all(r[k] == v for k, v in match.items())
        ),
        Decimal(0),
    )


def test_household_flows_agree_with_the_ledger(completed: tuple[FamilyModel, RunResult]) -> None:
    model, result = completed
    ledger = _ledger_by_step(result)
    persons = _table(result, "person_steps")
    cg_by_step: dict[int, Decimal] = defaultdict(Decimal)
    for row in persons:
        cg_by_step[row["step"]] += Decimal(repr(row["cg"]))
    for row in _table(result, "household_steps"):
        entries = ledger[row["step"]]
        income = (
            _sum(entries, "labor_income")
            + _sum(entries, "asset_income")
            + _sum(entries, "public_cash_transfer")
        )
        assert Decimal(repr(row["income_total"])) == income
        assert Decimal(repr(row["income_labor"])) == _sum(entries, "labor_income")
        assert Decimal(repr(row["consumption_private"])) == _sum(entries, "private_consumption")
        assert Decimal(repr(row["consumption_public"])) == cg_by_step[row["step"]]
    last = _table(result, "household_steps")[-1]
    household = model.households[0]
    wallets = sum(
        model.ledger.balance(AccountId(AccountKind.PERSON_WALLET, p.person_id))
        for p in household.members
    )
    pot = model.ledger.balance(household.account(AccountKind.HOUSEHOLD_POT))
    savings = model.ledger.balance(household.account(AccountKind.HOUSEHOLD_SAVINGS))
    assert Decimal(repr(last["net_worth"])) == wallets + pot + savings - household.debt()
    assert last["pot"] == float(pot)


def test_person_values(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    ledger = _ledger_by_step(result)
    for row in _table(result, "person_steps"):
        entries = ledger[row["step"]]
        cf = _sum(entries, "private_consumption", beneficiary=row["person_id"])
        yl = _sum(entries, "labor_income", dst_owner=row["person_id"])
        assert (Decimal(repr(row["cf"])), Decimal(repr(row["yl"]))) == (cf, yl)
    persons = _table(result, "person_steps")
    assert persons[0]["role"] == "father" and persons[0]["age_years"] == 45.0
    assert persons[5]["need_level_security"] is None  # besoin inactif chez le bébé
    assert all(r["in_household"] and r["stress"] == 0.0 for r in persons)


def test_savings_rate_and_rav_follow_04(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    ledger = _ledger_by_step(result)
    saving: dict[int, Decimal] = defaultdict(Decimal)
    for row in _table(result, "nta_person_steps"):
        saving[row["step"]] += Decimal(repr(row["s"]))
    rows = _table(result, "household_steps")
    for row in rows:
        window = [r for r in rows if row["step"] - 12 < r["step"] <= row["step"]]
        disposable = sum(
            Decimal(repr(r["income_total"])) - _sum(ledger[r["step"]], "tax") for r in window
        )
        expected = sum(saving[r["step"]] for r in window) / disposable
        assert row["savings_rate_12m"] == pytest.approx(float(expected))
        rav = (row["income_total"] - row["commitments"]) / row["eq_size"]
        assert row["rav_per_eq"] == pytest.approx(rav)
    assert rows[0]["eq_size"] == pytest.approx(3.1)  # 10 §15


def test_debt_columns(
    indebted: tuple[FamilyModel, RunResult], completed: tuple[FamilyModel, RunResult]
) -> None:
    _, result = indebted
    ledger = _ledger_by_step(result)
    rows = _table(result, "household_steps")
    assert all(r["debt"] > 0 for r in rows[:6])
    for row in rows:
        entries = ledger[row["step"]]
        repaid = _sum(entries, "debt_repayment")
        assert Decimal(repr(row["repayment"])) == repaid
        assert Decimal(repr(row["borrowing"])) == _sum(entries, "borrowing")
        paid = min(repaid, _sum(entries, "interest_accrued"))
        assert Decimal(repr(row["interest_paid"])) == paid  # J33
        window = [r for r in rows if row["step"] - 12 < r["step"] <= row["step"]]
        income = sum(r["income_total"] for r in window)
        assert row["debt_to_income"] == pytest.approx(row["debt"] / income)
    baseline = _table(completed[1], "household_steps")[0]
    assert rows[0]["commitments"] > baseline["commitments"]  # échéance minimale due


def test_essential_unmet_under_rationing(rationed: tuple[FamilyModel, RunResult]) -> None:
    _, result = rationed
    ledger = _ledger_by_step(result)
    demands = _table(result, "demands")
    rows = _table(result, "household_steps")
    assert any(r["essential_unmet"] > 0 for r in rows)
    for row in rows:
        paid: dict[str, Decimal] = defaultdict(Decimal)
        for entry in ledger[row["step"]]:
            if entry["category"] == "private_consumption" and entry["ref"]:
                paid[entry["ref"]] += Decimal(repr(entry["amount"]))
        unmet = sum(
            max(Decimal(0), Decimal(repr(d["requested"])) - paid[d["demand_id"]])
            for d in demands
            if d["step"] == row["step"] and d["tier"] == 1
        )
        assert Decimal(repr(row["essential_unmet"])) == unmet


def test_demands_and_allocations(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    demands = _table(result, "demands")
    assert demands and all(d["status"] in {"granted", "partial", "refused"} for d in demands)
    assert all(d["granted"] <= d["requested"] for d in demands)
    saving = [d for d in demands if d["tier"] == 4]
    assert saving and all(d["need"] is None for d in saving)


def test_decisions_are_traced(completed: tuple[FamilyModel, RunResult]) -> None:
    _, result = completed
    row = _table(result, "decisions")[0]
    considered = json.loads(row["considered"])
    assert row["n_considered"] == len(considered) >= 1
    assert json.loads(row["profile_eff"])["max_alternatives"] >= 1
    aspiration = json.loads(row["aspiration"])
    assert aspiration and set(aspiration) <= {k.value for k in NeedKind}


@pytest.mark.parametrize(("sampled", "rows"), [(0, 0), (5, 18)])
def test_decision_sampling(tmp_path: Path, sampled: int, rows: int) -> None:
    overrides = {
        "horizon_months": 3,
        "output.collect.decisions": "sample",
        "output.collect.decisions_sample_households": sampled,
    }
    result = _model(tmp_path, overrides).run()
    assert len(_table(result, "decisions")) == rows


def test_events_keep_their_own_step(completed: tuple[FamilyModel, RunResult]) -> None:
    model, result = completed
    rows = _table(result, "events")
    assert [(r["step"], r["type"]) for r in rows] == [(e.step, e.type) for e in model.events]
    assert all(r["origin"] == "endogenous" for r in rows)


# --- run.json et catalogue


def test_run_json(completed: tuple[FamilyModel, RunResult]) -> None:
    model, result = completed
    meta = _meta(result)
    assert list(meta) == [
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
    ]
    assert meta["run_id"] == RUN_ID and meta["status"] == "completed"
    assert meta["failure"] is None and meta["illustrative"] is True
    assert meta["config_hash"] == config_hash(model.config)
    assert meta["seed"] == 42 and meta["horizon_months"] == HORIZON
    assert meta["scenario_id"] is None and meta["factor_values"] == {}  # scénarios : T-015
    assert meta["invariant_checks"] > 0 and meta["duration_s"] > 0
    assert result.run_dir is not None
    resolved = yaml.safe_load((result.run_dir / "config.resolved.yaml").read_text("utf-8"))
    assert resolved["seed"] == 42 and resolved["horizon_months"] == HORIZON


def test_catalog_is_queryable(completed: tuple[FamilyModel, RunResult], tmp_path: Path) -> None:
    model, result = completed
    assert result.run_dir is not None
    results_dir = result.run_dir.parent.parent
    connection = connect(results_dir)
    row = connection.execute("SELECT count(*) FROM person_steps").fetchone()
    assert row is not None and row[0] == HORIZON * len(model.households[0].members)
    joined = connection.execute(
        "SELECT r.status, count(*) FROM household_steps h JOIN runs r USING (run_id) "
        "GROUP BY r.status"
    ).fetchall()
    assert joined == [("completed", HORIZON)]
    database = build_catalog(results_dir, tmp_path / "catalog.duckdb")
    with duckdb.connect(str(database), read_only=True) as persisted:
        persisted_row = persisted.execute("SELECT count(*) FROM nta_person_steps").fetchone()
    assert persisted_row == row


def test_disabled_tables_are_not_written(tmp_path: Path) -> None:
    overrides = {
        "output.collect.ledger": False,
        "output.collect.decisions": "none",
        "output.collect.nta": False,
        "horizon_months": 3,
    }
    result = _model(tmp_path, overrides).run()
    assert result.run_dir is not None
    files = {p.name for p in result.run_dir.iterdir()}
    assert "ledger.parquet" not in files and "decisions.parquet" not in files
    assert not any(name.startswith("nta_") for name in files)
    assert {"person_steps.parquet", "household_steps.parquet", RUN_JSON} <= files


# --- échecs


def _readable(result: RunResult) -> None:
    assert result.run_dir is not None
    for path in result.run_dir.glob("*.parquet"):
        pq.read_table(path)
    assert not list(result.run_dir.glob("*.partial"))


def test_invariant_violation_fails_the_run_and_keeps_consistent_tables(tmp_path: Path) -> None:
    faulty_step = 3
    holder: list[FamilyModel] = []

    def on_phase(step: int, phase: Phase, _household: str | None) -> None:
        if step == faulty_step and phase is Phase.MEASURE:
            bank = AccountId(AccountKind.BANK, None)
            ledger = holder[0].ledger
            ledger._balances[bank] = ledger.balance(bank) + Decimal("0.01")  # faute injectée

    model = _model(tmp_path, on_phase=on_phase)
    holder.append(model)
    result = model.run()
    assert result.status == "failed" and result.n_steps == faulty_step
    assert result.failure is not None
    assert set(result.failure) == {"type", "message", "inv_id", "step", "household_id", "detail"}
    assert result.failure["inv_id"] == "INV-01" and "INV-01" in result.failure["message"]
    meta = _meta(result)
    assert meta["status"] == "failed" and meta["failure"]["step"] == faulty_step
    complete = set(range(faulty_step))
    for name in ("person_steps", "household_steps", "demands", "nta_person_steps"):
        assert {r["step"] for r in _table(result, name)} == complete, name
    ledger_steps = {r["step"] for r in _table(result, "ledger")}
    assert ledger_steps == {-1, *complete, faulty_step}  # écritures du pas fautif (J34)
    _readable(result)


def test_inv_12_checks_the_written_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = collectors.Collector._person_row

    def wrong_cf(self: collectors.Collector, step: int, *args: Any, **kwargs: Any) -> Any:
        row = real(self, step, *args, **kwargs)
        if step == 1:
            row["cf"] = row["cg"]
        return row

    monkeypatch.setattr(collectors.Collector, "_person_row", wrong_cf)
    result = _model(tmp_path, {"horizon_months": 3}).run()
    assert result.failure is not None and result.failure["inv_id"] == "INV-12"
    assert {r["step"] for r in _table(result, "person_steps")} == {0}  # pas refusé absent
    assert {r["step"] for r in _table(result, "household_steps")} == {0}


def test_inv_12_sees_a_measure_that_disagrees_with_the_ledger(tmp_path: Path) -> None:
    """``cf`` faussé et ``s`` compensé dans la mesure : seule la collecte le voit."""
    model = _model(tmp_path, {"horizon_months": 2})
    real = model.nta.compute

    def shifted(step: int) -> list[NTAStepRecord]:
        records = real(step)
        delta = Decimal("0.02")
        first = replace(records[0], cf=records[0].cf + delta, s=records[0].s - delta)
        return [first, *records[1:]]

    model.nta.compute = shifted  # type: ignore[method-assign]
    result = model.run()
    assert result.failure is not None and result.failure["inv_id"] == "INV-12"


def test_engine_errors_are_recorded_then_raised(tmp_path: Path) -> None:
    model = _model(tmp_path, {"horizon_months": 2})

    def broken(step: int) -> list[NTAStepRecord]:
        raise RuntimeError("panne simulée")

    model.nta.compute = broken  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="panne"):
        model.run()
    run_dir = tmp_path / "runs" / f"run_id={RUN_ID}"
    meta = json.loads((run_dir / RUN_JSON).read_text(encoding="utf-8"))
    assert meta["status"] == "failed" and meta["failure"]["type"] == "RuntimeError"
    for path in run_dir.glob("*.parquet"):
        pq.read_table(path)


def test_write_error_still_leaves_run_json_and_readable_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = collectors.Collector._household_row

    def bad_type(self: collectors.Collector, step: int, *args: Any) -> Any:
        row = dict(real(self, step, *args))
        if step == 13:
            row["pot"] = "pas un nombre"
        return row

    monkeypatch.setattr(collectors.Collector, "_household_row", bad_type)
    model = _model(tmp_path)
    with pytest.raises(pa.ArrowException):
        model.run()
    run_dir = tmp_path / "runs" / f"run_id={RUN_ID}"
    meta = json.loads((run_dir / RUN_JSON).read_text(encoding="utf-8"))
    assert meta["status"] == "failed"
    assert len(pq.read_table(run_dir / "household_steps.parquet")) == 12  # bloc 1 conservé
    for path in run_dir.glob("*.parquet"):
        pq.read_table(path)


def test_row_with_unknown_column_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = collectors.Collector._household_row

    def typo(self: collectors.Collector, step: int, *args: Any) -> Any:
        return {**real(self, step, *args), "debts": 0.0}

    monkeypatch.setattr(collectors.Collector, "_household_row", typo)
    with pytest.raises(OutputError, match="debts"):
        _model(tmp_path, {"horizon_months": 2}).run()


def test_run_directory_is_never_reused(tmp_path: Path) -> None:
    _model(tmp_path, {"horizon_months": 1}).run()
    with pytest.raises(OutputError, match="déjà utilisé"):
        _model(tmp_path, {"horizon_months": 1})


@pytest.mark.parametrize("run_id", ["../evil", "01jtest0000000000000000000", "ABC"])
def test_invalid_run_ids_are_refused(tmp_path: Path, run_id: str) -> None:
    with pytest.raises(OutputError, match="ULID"):
        _model(tmp_path, {"horizon_months": 1}, run_id=run_id)


# --- reproductibilité et identifiants


def test_same_seed_same_tables_byte_for_byte(tmp_path: Path) -> None:
    first = _model(tmp_path / "a", {"horizon_months": 13}).run()
    second = _model(tmp_path / "b", {"horizon_months": 13}).run()
    assert first.run_dir is not None and second.run_dir is not None
    for name in WRITTEN:
        left = (first.run_dir / f"{name}.parquet").read_bytes()
        assert left == (second.run_dir / f"{name}.parquet").read_bytes(), name


def test_without_output_nothing_is_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    config = load_config(CONFIG_DIR, {"horizon_months": 2})
    result = FamilyModel(config, SatisficingEngine(config.needs)).run()
    assert result.run_dir is None and list(tmp_path.iterdir()) == []
    assert len(result.run_id) == 26


def test_run_ids_are_ulids() -> None:
    known = make_run_id(timestamp_ms=1_700_000_000_000, entropy=bytes(range(10)))
    alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    value = 0
    for symbol in known:
        value = value * 32 + alphabet.index(symbol)
    assert value >> 80 == 1_700_000_000_000
    assert (value & ((1 << 80) - 1)).to_bytes(10, "big") == bytes(range(10))
    later = make_run_id(timestamp_ms=1_700_000_000_001, entropy=bytes(range(10)))
    assert later > known and len(later) == 26
    with pytest.raises(ValueError):
        make_run_id(entropy=bytes(3))


def test_a_step_is_never_half_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = collectors.Collector._household_row

    def typo_at_step_two(self: collectors.Collector, step: int, *args: Any) -> Any:
        row = real(self, step, *args)
        return {**row, "debts": 0.0} if step == 2 else row

    monkeypatch.setattr(collectors.Collector, "_household_row", typo_at_step_two)
    with pytest.raises(OutputError):
        _model(tmp_path, {"horizon_months": 4}).run()
    run_dir = tmp_path / "runs" / f"run_id={RUN_ID}"
    for name in ("person_steps", "household_steps", "demands", "nta_person_steps"):
        steps = set(pq.read_table(run_dir / f"{name}.parquet").column("step").to_pylist())
        assert steps == {0, 1}, name


def test_interruption_while_finishing_is_recorded_as_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(self: collectors.Collector, *args: Any) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(collectors.Collector, "_finish_tables", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _model(tmp_path, {"horizon_months": 1}).run()
    meta = json.loads((tmp_path / "runs" / f"run_id={RUN_ID}" / RUN_JSON).read_text("utf-8"))
    assert meta["status"] == "failed" and "KeyboardInterrupt" in meta["failure"]["collector_error"]
