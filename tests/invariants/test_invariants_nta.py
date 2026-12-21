"""Identités NTA I3, I4, I5 (ODD v1.0 SM13–SM15) : saines sur une mesure qui boucle, et en
échec dur dès qu'un résidu ou une somme de transferts dépasse ``ε`` (tests d'injection, sur
les lignes de la mesure et sur le classement des écritures)."""

import dataclasses
from decimal import Decimal

import pytest
from tests.nta_step import FACTS, HEAD, step_entries

from family_abm.config.nta import NTAConventions
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import InvariantViolation
from family_abm.core.types import PersonId, q
from family_abm.nta import accounts
from family_abm.nta.accounts import HouseholdFacts
from family_abm.nta.invariants import check_i3, check_i4, check_i5, check_nta, tolerance
from family_abm.nta.measure import HouseholdMeasure, measure_household

EPSILON = Decimal("1e-9")


@pytest.fixture
def measure(baseline_config: SimulationConfig) -> HouseholdMeasure:
    return measure_household(0, FACTS, step_entries(), baseline_config.nta)


def _with(measure: HouseholdMeasure, index: int, **changes: Decimal) -> HouseholdMeasure:
    records = list(measure.records)
    records[index] = dataclasses.replace(records[index], **changes)
    return dataclasses.replace(measure, records=tuple(records))


def test_a_measure_that_closes_passes_all_three(measure: HouseholdMeasure) -> None:
    check_nta(0, measure, step_entries())
    assert all(abs(r.residual_imputed) < Decimal("1e-20") for r in measure.records)


def test_epsilon_is_relative_to_the_flows_of_the_step() -> None:
    entries = step_entries()
    assert tolerance(entries) == Decimal("1e-9") * sum((e.amount for e in entries), Decimal(0))


def test_epsilon_is_that_of_the_household_not_of_the_whole_step(
    measure: HouseholdMeasure,
) -> None:
    """Un résidu au-delà de l'ε du foyer échoue, même s'il tiendrait sous l'ε de tous les
    foyers du pas : le modèle remet à ``check_nta`` les seules écritures du foyer."""
    own = step_entries()
    other = [dataclasses.replace(e, household_id="h0002") for e in step_entries()] * 1000
    residual = tolerance(own) * 2
    assert residual < tolerance(own + other)
    with pytest.raises(InvariantViolation, match="I3"):
        check_nta(0, _with(measure, 0, residual=residual), own)
    check_nta(0, _with(measure, 0, residual=residual), own + other)


def test_i3_detects_a_housing_charge_that_is_not_fully_shared(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Injection au niveau des écritures : une part de ``F_house`` amputée d'un centime fait
    échouer I3 chez la personne lésée, le chef."""
    original = accounts.housing_shares

    def short(
        amount: Decimal, facts: HouseholdFacts, conventions: NTAConventions
    ) -> dict[PersonId, Decimal]:
        shares = original(amount, facts, conventions)
        shares[facts.head_id] -= q("0.01")
        return shares

    monkeypatch.setattr(accounts, "housing_shares", short)
    entries = step_entries()
    with pytest.raises(InvariantViolation, match=f"I3 .*{HEAD}"):
        check_nta(0, measure_household(0, FACTS, entries, baseline_config.nta), entries)


def test_i3_fails_on_a_behavioural_residual(measure: HouseholdMeasure) -> None:
    with pytest.raises(InvariantViolation, match="I3 .*h0001-p1"):
        check_i3(0, _with(measure, 1, residual=Decimal("0.01")), EPSILON)
    check_i3(0, _with(measure, 1, residual=EPSILON), EPSILON)  # à ε près : admis


def test_i4_fails_on_an_imputed_residual(measure: HouseholdMeasure) -> None:
    with pytest.raises(InvariantViolation, match="I4 .*h0001-p2"):
        check_i4(0, _with(measure, 2, residual_imputed=Decimal("-0.01")), EPSILON)


@pytest.mark.parametrize(
    ("field", "module"), [("tau_net_behav", "comportemental"), ("tau_net_imputed", "imputé")]
)
def test_i5_fails_when_net_transfers_do_not_cancel(
    measure: HouseholdMeasure, field: str, module: str
) -> None:
    shifted = getattr(measure.records[0], field) + Decimal("0.01")
    with pytest.raises(InvariantViolation, match=f"I5 .*{module}"):
        check_i5(0, _with(measure, 0, **{field: shifted}), EPSILON)


def test_an_empty_step_has_nothing_to_tolerate(baseline_config: SimulationConfig) -> None:
    facts = HouseholdFacts("h0001", "h0001-p0", {"h0001-p0": 40.0})
    empty = measure_household(0, facts, [], baseline_config.nta)
    check_nta(0, empty, [])
    assert empty.records[0].lcd == 0
