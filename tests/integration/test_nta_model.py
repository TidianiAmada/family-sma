"""Mesure NTA dans le modèle (ODD v1.0 SM14, SM15 ; §3.1, 3.7 ; T-105, J78).

Critères d'acceptation :
- chaque pas, la mesure couvre chaque membre de chaque foyer, et ses totaux redonnent ceux du
  Ledger (revenu du travail, consommation payée, ``Cg``, TVA sur AUTRES seulement) ;
- I3–I5 sont vérifiés aux pas vérifiés ; sans observateur, un pas non vérifié ne mesure rien ;
- ``nta_person_steps`` reçoit une ligne par personne et par pas, ``nta_age_profile`` et
  ``nta_transfer_matrix`` sont écrits à la fin du run, et les tables redonnent la mesure ;
- la mesure d'un pas dont I3–I5 échouent est tout de même remise à l'observateur ;
- les conventions de mesure (``config/nta.yaml``) ne changent aucune trajectoire.
"""

import dataclasses
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import InvariantViolation, OutputError
from family_abm.core.types import NTA_CONTEXT, NeedKind, make_run_id
from family_abm.io.parquet import NTA_PROFILE_COLUMNS, NTA_STEP_COLUMNS, RunWriter
from family_abm.minds.traces import MindTrace
from family_abm.model import family_model
from family_abm.model.family_model import FamilyModel
from family_abm.model.nta_tables import NTATables
from family_abm.nta.measure import NTAStepRecord, StepMeasure
from family_abm.nta.profiles import AgeProfileAccumulator
from family_abm.world.accounts import FlowCategory
from family_abm.world.ledger import LedgerEntry

STEPS = 24
TABLES = ("nta_person_steps", "nta_age_profile", "nta_transfer_matrix")
ZERO = Decimal(0)


@pytest.fixture(scope="module")
def measured(
    baseline_config: SimulationConfig, tmp_path_factory: pytest.TempPathFactory
) -> tuple[FamilyModel, list[StepMeasure], Path]:
    out = tmp_path_factory.mktemp("nta") / "run"
    run_id = make_run_id()
    writer = RunWriter(out, TABLES)
    tables = NTATables(writer, run_id)
    seen: list[StepMeasure] = []

    def observe(measure: StepMeasure) -> None:
        seen.append(measure)
        tables(measure)

    model = FamilyModel(baseline_config, run_id=run_id, on_measure=observe)
    for _ in range(STEPS):
        model.step()
    model.close()  # fixture de module : boucle d'événements fermée ici (J96)
    tables.finish()
    writer.close()
    return model, seen, out


def test_the_table_columns_are_the_record_fields() -> None:
    fields = [f.name for f in dataclasses.fields(NTAStepRecord)]
    assert fields[:3] == ["step", "household_id", "person_id"]
    assert tuple(fields[3:]) == NTA_STEP_COLUMNS
    assert tuple(AgeProfileAccumulator().rows()) == ()
    assert "cf_paid" in NTA_PROFILE_COLUMNS


def test_each_step_measures_every_member(
    measured: tuple[FamilyModel, list[StepMeasure], Path],
) -> None:
    model, seen, _ = measured
    members = [p.person_id for p in model.households[0].members]
    assert [m.step for m in seen] == list(range(STEPS))
    for measure in seen:
        (household,) = measure.households
        assert [r.person_id for r in household.records] == members


def _ledger_total(
    entries: Sequence[LedgerEntry], *categories: FlowCategory, need: NeedKind | None = None
) -> Decimal:
    return sum(
        (
            e.amount
            for e in entries
            if e.category in categories and (need is None or e.need is need)
        ),
        ZERO,
    )


def _measured_total(records: Sequence[NTAStepRecord], name: str) -> Decimal:
    return sum((getattr(r, name) for r in records), ZERO)


def test_the_measure_adds_up_to_the_ledger(
    measured: tuple[FamilyModel, list[StepMeasure], Path], baseline_config: SimulationConfig
) -> None:
    """Totaux du foyer : exacts pour Yl et Cg ; à la précision décimale près pour ce qui
    passe par une division (parts de ``F_house``, TVA) : un dernier chiffre significatif de
    ``NTA_CONTEXT`` pour des montants inférieurs à 10¹³ FCFA."""
    model, seen, _ = measured
    vat = Decimal(repr(baseline_config.nta.vat_by_need[NeedKind.OTHER]))
    precision = Decimal(10) ** (13 - NTA_CONTEXT.prec)
    for measure in seen:
        entries = model.ledger.entries(measure.step)
        records = measure.households[0].records
        assert _measured_total(records, "yl") == _ledger_total(entries, FlowCategory.LABOR_INCOME)
        assert _measured_total(records, "cg") == _ledger_total(entries, FlowCategory.PUBLIC_INKIND)
        paid = _ledger_total(entries, FlowCategory.PRIVATE_CONSUMPTION, FlowCategory.HOUSING_CHARGE)
        assert abs(_measured_total(records, "cf_paid") - paid) < precision
        other = _ledger_total(entries, FlowCategory.PRIVATE_CONSUMPTION, need=NeedKind.OTHER)
        assert abs(_measured_total(records, "tau_out_pub") - other * vat / (1 + vat)) < precision
        assert all(abs(r.residual) < precision for r in records)


def test_the_tables_hold_the_measure(
    measured: tuple[FamilyModel, list[StepMeasure], Path],
) -> None:
    model, seen, out = measured
    steps = pq.read_table(out / "nta_person_steps.parquet").to_pylist()
    records = [r for m in seen for h in m.households for r in h.records]
    assert len(steps) == len(records) == STEPS * len(model.households[0].members)
    for row, record in zip(steps, records, strict=True):
        assert (row["step"], row["person_id"]) == (record.step, record.person_id)
        assert row["lcd"] == float(record.lcd)
        assert row["tau_gap"] == float(record.tau_gap)
    profile = pq.read_table(out / "nta_age_profile.parquet").to_pylist()
    assert sorted(row["age"] for row in profile) == [row["age"] for row in profile]
    assert sum(row["person_years"] for row in profile) == pytest.approx(len(records) / 12)
    matrix = pq.read_table(out / "nta_transfer_matrix.parquet").to_pylist()
    assert {row["year"] for row in matrix} == {0, 1}
    assert all(row["src_person"] != row["dst_person"] for row in matrix)


def test_without_observer_an_unchecked_step_measures_nothing(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = baseline_config.checks.model_copy(update={"invariant_run_sample_rate": 0.0})
    config = baseline_config.model_copy(update={"checks": checks, "horizon_months": 24})
    calls: list[int] = []
    original = family_model.measure_household

    def counting(step: int, *args: object, **kwargs: object) -> object:
        calls.append(step)
        return original(step, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(family_model, "measure_household", counting)
    model = FamilyModel(config)
    for _ in range(24):
        model.step()
    assert calls == [11, 23]  # vérifiés tous les 12 pas, et au dernier


def test_tables_are_finished_once_and_only_those_the_writer_holds(
    measured: tuple[FamilyModel, list[StepMeasure], Path], tmp_path: Path
) -> None:
    _, seen, _ = measured
    writer = RunWriter(tmp_path / "run", ("nta_person_steps",))
    tables = NTATables(writer, make_run_id())
    for measure in seen[:2]:
        tables(measure)
    tables.finish()
    with pytest.raises(OutputError, match="finish"):
        tables.finish()
    with pytest.raises(OutputError, match="après finish"):
        tables(seen[2])
    writer.close()
    assert sorted(p.name for p in (tmp_path / "run").iterdir()) == ["nta_person_steps.parquet"]


def test_the_measure_of_a_failing_step_still_reaches_the_observer(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(step: int, *_: object) -> None:
        raise InvariantViolation("I3", step, "h0000", "injectée")

    monkeypatch.setattr(family_model, "check_nta", failing)
    seen: list[StepMeasure] = []
    model = FamilyModel(baseline_config, on_measure=seen.append)
    with pytest.raises(InvariantViolation, match="injectée"):
        model.step()
    assert [m.step for m in seen] == [0]
    assert seen[0].households[0].records


def test_measurement_conventions_change_no_trajectory(baseline_config: SimulationConfig) -> None:
    """Autres taux de TVA et autre échelle du logement : même Ledger, mêmes traces. Les
    conventions de ``config/nta.yaml`` ne sont lues que par la mesure (J78 (7))."""
    config = baseline_config.model_copy(update={"horizon_months": STEPS})
    nta = config.nta
    other = nta.model_copy(
        update={
            "vat_by_need": {need: 0.5 for need in nta.vat_by_need},
            "housing_vat": 0.5,
            "housing_scale": ((0.0, 1.0),),
        }
    )
    runs = []
    for variant in (config, config.model_copy(update={"nta": other})):
        traces: list[MindTrace] = []
        measures: list[StepMeasure] = []
        model = FamilyModel(
            variant,
            on_traces=lambda collected: traces.extend(collected.traces),  # noqa: B023
            on_measure=measures.append,
        )
        assert model.run().status == "completed"
        runs.append((model.ledger.all_entries(), traces, measures))
    (entries, traces, measures), (entries_other, traces_other, measures_other) = runs
    assert entries == entries_other
    assert traces == traces_other
    assert measures != measures_other  # les conventions agissent bien sur la mesure
