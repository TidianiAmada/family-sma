"""La mesure NTA sur un run complet (T-012, 10 §11, INV-04/05/06/11)."""

import pytest
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import load_config
from family_abm.core.types import MONEY_QUANTUM
from family_abm.decision.satisficing import SatisficingEngine
from family_abm.model.family_model import FamilyModel
from family_abm.nta.accounts import NTAStepRecord
from family_abm.nta.attribution import TransferMatrix
from family_abm.nta.profiles import annual_transfer_matrix, nta_age_profile


def _run(
    seed: int,
) -> tuple[FamilyModel, list[NTAStepRecord], list[tuple[int, str, TransferMatrix]]]:
    config = load_config(CONFIG_DIR, {"seed": seed})
    model = FamilyModel(config, SatisficingEngine(config.needs))
    records: list[NTAStepRecord] = []
    transfers: list[tuple[int, str, TransferMatrix]] = []
    for step in range(config.horizon_months):
        model.step()
        records.extend(model.last_nta)
        transfers.extend((step, h, m) for h, m in model.nta.last_transfers.items())
    return model, records, transfers


@pytest.mark.parametrize("seed", [42, 7])
def test_identities_hold_at_every_step_of_a_run(seed: int) -> None:
    model, records, _ = _run(seed)
    n_members = len(model.households[0].members)
    assert len(records) == model.config.horizon_months * n_members
    assert all(abs(r.residual) <= MONEY_QUANTUM for r in records)
    by_step: dict[int, list[NTAStepRecord]] = {}
    for r in records:
        by_step.setdefault(r.step, []).append(r)
    for rows in by_step.values():
        assert abs(sum(r.tau_net_behav for r in rows)) <= MONEY_QUANTUM
        assert abs(sum(r.tau_net_imputed for r in rows)) <= MONEY_QUANTUM
        cash_public = sum(r.tau_in_pub - r.cg - r.tau_out_pub for r in rows)
        assert abs(sum(r.yl + r.ya - r.cf - r.s for r in rows) + cash_public) <= MONEY_QUANTUM


def test_age_is_measured_before_ageing() -> None:
    model, records, _ = _run(42)
    first = [r for r in records if r.step == 0]
    start = load_config(CONFIG_DIR, {}).household_rules.baseline_household.members
    assert [r.age_years for r in first] == [float(m.age) for m in start]
    assert model.step_index == model.config.horizon_months


def test_profiles_and_annual_matrix_from_a_run() -> None:
    model, records, transfers = _run(42)
    profile = nta_age_profile(records)
    total_years = model.config.horizon_months * len(model.households[0].members) / 12
    assert sum(r.person_years for r in profile) == pytest.approx(total_years)
    matrix = annual_transfer_matrix(transfers)
    assert {r.year for r in matrix} == set(range(model.config.horizon_months // 12))
