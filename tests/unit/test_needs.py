"""Besoins, exigences par âge, satisfaction (SM4) et traduction des niveaux du langage
d'actions en montants (ODD v2 SM6.1)."""

from decimal import Decimal

import pydantic
import pytest

from family_abm.config.schemas import Needs, SimulationConfig
from family_abm.core.types import NeedKind, q
from family_abm.protocol.actions import DemandLevel
from family_abm.world import needs


@pytest.fixture(scope="module")
def config(baseline_config: SimulationConfig) -> Needs:
    return baseline_config.needs


@pytest.mark.parametrize(
    ("age", "share"),
    [(0, 0.43), (9, 0.43 + 0.57 * 0.5), (18, 1.0), (59.9, 1.0), (70, 0.9), (500, 0.0)],
)
def test_food_equivalence_scale(config: Needs, age: float, share: float) -> None:
    assert needs.equivalence(age, config.food, config) == pytest.approx(share)


def test_equivalence_is_continuous_at_old_age(config: Needs) -> None:
    before = needs.equivalence(config.old_age - 1e-9, config.food, config)
    assert before == pytest.approx(needs.equivalence(config.old_age, config.food, config))


def _requirements(
    config: Needs,
    age: float,
    *,
    enrolled: bool = False,
    educ_years: float = 0.0,
    sick: bool = False,
    severity: float = 0.0,
    price_index: float = 1.0,
) -> dict[NeedKind, Decimal]:
    return needs.requirements(
        age,
        enrolled=enrolled,
        educ_years=educ_years,
        sick=sick,
        severity=severity,
        care_cost=40000.0,
        needs=config,
        price_index=price_index,
    )


def test_adult_requirements_without_schooling_or_illness(config: Needs) -> None:
    assert _requirements(config, 30) == {
        NeedKind.FOOD: Decimal("35000.00"),
        NeedKind.OTHER: Decimal("15000.00"),
        NeedKind.HEALTH: Decimal("3000.00"),
    }


def test_schooling_and_illness_add_requirements(config: Needs) -> None:
    required = _requirements(config, 9, enrolled=True, educ_years=2, sick=True, severity=0.5)
    assert required[NeedKind.EDUCATION] == Decimal("5045.00")
    assert required[NeedKind.HEALTH] == Decimal("22000.00")  # 2 000 + 40 000 × 0,5


def test_the_schooling_costs_start_at_zero_years(config: Needs) -> None:
    """Sans palier à 0, un élève d'un niveau plus bas ne coûterait rien, sans erreur (J87)."""
    fields = config.model_dump() | {"education_cost_by_years": ((6.0, 5045.0),)}
    with pytest.raises(pydantic.ValidationError, match="premier palier à 6.0, attendu à 0"):
        Needs(**fields)


def test_requirements_scale_with_prices(config: Needs) -> None:
    assert _requirements(config, 30, price_index=1.1)[NeedKind.FOOD] == Decimal("38500.00")


def test_routine_health_is_the_healthy_requirement(config: Needs) -> None:
    for age in (1, 9, 30, 70):
        assert (
            needs.routine_health(age, config, 1.1)
            == _requirements(config, age, price_index=1.1)[NeedKind.HEALTH]
        )


def test_reference_spending_adds_housing_and_requirements() -> None:
    members = [
        {NeedKind.FOOD: Decimal("100.00"), NeedKind.OTHER: Decimal("50.00")},
        {NeedKind.FOOD: Decimal("40.00")},
    ]
    assert needs.reference_spending(1000.0, members, 1.1) == Decimal("1290.00")


def test_subsistence_is_a_share_of_food(config: Needs) -> None:
    assert needs.subsistence({NeedKind.FOOD: Decimal("35000.00")}, config) == Decimal("21000.00")


@pytest.mark.parametrize(
    ("consumed", "required", "share"),
    [("0", "0", 1.0), ("500", "1000", 0.5), ("2000", "1000", 1.0), ("0", "1000", 0.0)],
)
def test_satisfaction_is_capped_ratio(consumed: str, required: str, share: float) -> None:
    assert needs.satisfaction(Decimal(consumed), Decimal(required)) == share


F, OTHER, HEALTH = NeedKind.FOOD, NeedKind.OTHER, NeedKind.HEALTH
REQUIRED = {F: q(1000), OTHER: q(500), HEALTH: q(100)}
SUB, NORM, ASP = DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP


def test_levels_scale_food_and_other_only(config: Needs) -> None:
    assert needs.demand_amounts(SUB, SUB, REQUIRED, config) == {
        F: q(600),
        OTHER: q(300),
        HEALTH: q(100),
    }
    assert needs.demand_amounts(ASP, ASP, REQUIRED, config)[F] == q(1200)


def test_each_need_has_its_own_level(config: Needs) -> None:
    """J67 (2) : un niveau pour ALIM, un pour AUTRES."""
    amounts = needs.demand_amounts(NORM, SUB, REQUIRED, config)
    assert (amounts[F], amounts[OTHER], amounts[HEALTH]) == (q(1000), q(300), q(100))


def test_vital_part_is_subsistence_food_and_care_when_sick(config: Needs) -> None:
    amounts = needs.demand_amounts(NORM, NORM, REQUIRED, config)
    assert needs.vital_part(amounts, REQUIRED, sick=False, config=config) == {F: q(600)}
    sick = needs.vital_part(amounts, REQUIRED, sick=True, config=config)
    assert sick == {F: q(600), HEALTH: q(100)}
    sub = needs.demand_amounts(SUB, ASP, REQUIRED, config)
    assert needs.vital_part(sub, REQUIRED, sick=False, config=config)[F] == q(600)


def test_the_level_menu_prices_each_level_as_the_world_does(config: Needs) -> None:
    """J72 (4) : le menu chiffré de la situation de demande porte, pour chaque niveau, sa part de
    l'exigence (φ_sub, 1, 1 + α_asp) et son montant par besoin, calculés comme l'exécuteur les
    traduit ; il est en lecture seule."""
    menu = needs.level_menu(REQUIRED, config, tuple(DemandLevel))
    assert set(menu.factors) == set(menu.amounts) == set(DemandLevel)
    for level in DemandLevel:
        assert menu.factors[level] == needs.level_factor(level, config)
        assert menu.amounts[level] == needs.demand_amounts(level, level, REQUIRED, config)
    assert menu.factors[DemandLevel.SUB] == config.subsistence_share
    assert menu.factors[DemandLevel.ASP] == 1.0 + config.aspiration_margin
    with pytest.raises(TypeError):
        menu.amounts[DemandLevel.NORM][F] = q(1)  # type: ignore[index]
    with pytest.raises(TypeError):
        menu.factors[DemandLevel.NORM] = 2.0  # type: ignore[index]
    alone = needs.level_menu(REQUIRED, config, (NORM,))  # les seuls niveaux présentés (J88)
    assert (dict(alone.factors), dict(alone.amounts)) == ({NORM: 1.0}, {NORM: menu.amounts[NORM]})


def test_the_level_menu_keeps_unscaled_and_zero_requirements(config: Needs) -> None:
    """ÉDUC et SANTÉ valent leur exigence à tout niveau ; une exigence nulle reste nulle ; le
    niveau ``norm`` vaut l'exigence (facteur 1)."""
    enrolled = {F: q(1000), OTHER: q(0), HEALTH: q(100), NeedKind.EDUCATION: q(2500)}
    menu = needs.level_menu(enrolled, config, tuple(DemandLevel))
    assert menu.factors[DemandLevel.NORM] == 1.0
    assert menu.amounts[DemandLevel.NORM] == enrolled
    for level in DemandLevel:
        assert menu.amounts[level][NeedKind.EDUCATION] == q(2500)
        assert menu.amounts[level][HEALTH] == q(100)
        assert menu.amounts[level][OTHER] == q(0)
