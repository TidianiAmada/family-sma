"""Consommation publique en nature et complément personnel (T-011, 10 §9)."""

from decimal import Decimal

from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import NeedKind
from family_abm.economy.actions import personal_complement
from family_abm.economy.public import inkind_amounts

D = Decimal


def test_inkind_amounts_match_trace(baseline_config: SimulationConfig) -> None:
    inkind = baseline_config.economic_params.public.inkind_by_age

    def amounts(age: float, enrolled: bool) -> dict[NeedKind, Decimal]:
        return inkind_amounts(age, enrolled=enrolled, inkind=inkind, price_index=D(1))

    assert amounts(20, True) == {NeedKind.HEALTH: D(1000), NeedKind.EDUCATION: D(12000)}
    assert amounts(15, True) == {NeedKind.HEALTH: D(1000), NeedKind.EDUCATION: D(9000)}
    assert amounts(9, True) == {NeedKind.HEALTH: D(1000), NeedKind.EDUCATION: D(6000)}
    assert amounts(1, False) == {NeedKind.HEALTH: D(2000)}
    assert amounts(45, False) == {NeedKind.HEALTH: D(1000)}
    indexed = inkind_amounts(1, enrolled=False, inkind=inkind, price_index=D("1.02"))
    assert indexed == {NeedKind.HEALTH: D(2040)}


def test_complement_divisible_up_to_wallet() -> None:
    assert personal_complement(requested=D(100), granted=D(40), divisible=True, wallet=D(30)) == D(
        30
    )
    assert personal_complement(requested=D(100), granted=D(40), divisible=True, wallet=D(90)) == D(
        60
    )
    assert personal_complement(requested=D(100), granted=D(100), divisible=True, wallet=D(90)) == 0
    assert personal_complement(requested=D(100), granted=D(0), divisible=True, wallet=D(0)) == 0


def test_complement_indivisible_all_or_nothing() -> None:
    assert personal_complement(requested=D(100), granted=D(0), divisible=False, wallet=D(99)) == 0
    assert personal_complement(requested=D(100), granted=D(0), divisible=False, wallet=D(100)) == D(
        100
    )
