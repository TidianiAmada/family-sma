"""Squelette du modèle : foyer stylisé, ordre d'un pas, vieillissement (ODD §3.1, §5.1, SM1)."""

import inspect

import pytest
from tests.conftest import observed_model, traces_of

from family_abm.agents import person as person_module
from family_abm.agents.person import PersonAgent
from family_abm.baseline.rule_mind import RuleMind
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import HouseholdId, NeedKind, RoleLabel, Sector, Status, Step
from family_abm.model.family_model import FamilyModel
from family_abm.model.scheduler import Phase

STEP_ORDER = [
    Phase.ENVIRONMENT,
    Phase.TIME1,
    Phase.TIME2,
    Phase.TIME3,
    Phase.CLOSE,
    Phase.MEASURE,
    Phase.COLLECT,
]


def _witness(person: PersonAgent) -> RuleMind:
    """L'esprit témoin de la personne : le test l'observe, le monde ne le lit pas."""
    assert isinstance(person.mind, RuleMind)
    return person.mind


def test_stylized_household_of_section_5_1(baseline_config: SimulationConfig) -> None:
    household = FamilyModel(baseline_config).households[0]
    people = {p.role: p for p in household.members}
    assert [p.role for p in household.members] == [
        RoleLabel.FATHER,
        RoleLabel.MOTHER,
        RoleLabel.ELDEST,
        RoleLabel.ADOLESCENT,
        RoleLabel.CHILD,
        RoleLabel.BABY,
    ]
    assert [p.age_months for p in household.members] == [576, 504, 252, 180, 96, 12]
    assert household.head is people[RoleLabel.FATHER]
    assert people[RoleLabel.ELDEST].econ.status is Status.STUDENT
    assert people[RoleLabel.ELDEST].econ.enrolled
    assert people[RoleLabel.BABY].econ.status is Status.TOO_YOUNG
    assert people[RoleLabel.MOTHER].econ.sector is Sector.INFORMAL  # Q-D, J37
    assert household.state.pooling[people[RoleLabel.FATHER].person_id] == 1.0


def test_initial_aspiration_is_a0_of_initial_age(baseline_config: SimulationConfig) -> None:
    """A₀ du tableau §2.3 aux âges du §5.1 (valeurs écrites à la main)."""
    expected = [0.8, 0.8, 0.85 - 0.05 * 3 / 7, 0.9, 0.95 - 0.05 * 2 / 6, 1.0]
    members = FamilyModel(baseline_config).households[0].members
    for person, value in zip(members, expected, strict=True):
        assert _witness(person).aspiration == pytest.approx(dict.fromkeys(NeedKind, value))


def test_aspiration_is_fixed_in_v1_while_the_profile_matures(
    baseline_config: SimulationConfig,
) -> None:
    """J41 : en V1, l'aspiration reste A₀(âge initial) ; seule la capacité mûrit."""
    model = FamilyModel(baseline_config)
    baby = model.households[0].members[-1]
    for _ in range(72):
        model.step()
    assert _witness(baby).aspiration == dict.fromkeys(NeedKind, 1.0)
    a0_at_7 = model.schedule_of_profiles.initial_aspiration(baby.age_years)
    assert a0_at_7 == pytest.approx(0.95 - 0.05 / 6)  # A₀ à 7 ans : jamais relu (J41)
    assert baby.profile["max_alternatives"] == pytest.approx(2 + 1 / 6)  # K a mûri


def test_step_order_of_section_3_1(baseline_config: SimulationConfig) -> None:
    trace: list[tuple[Step, Phase, HouseholdId | None]] = []
    model = FamilyModel(baseline_config, on_phase=lambda *event: trace.append(event))
    for _ in range(3):
        model.step()
    by_step: dict[Step, list[Phase]] = {}
    for step, phase, _ in trace:
        by_step.setdefault(step, []).append(phase)
    assert by_step == {step: STEP_ORDER for step in range(3)}


def test_ageing_comes_first_and_updates_the_profile(baseline_config: SimulationConfig) -> None:
    ages: list[int] = []
    model = FamilyModel(baseline_config)
    baby = model.households[0].members[-1]
    model._on_phase = lambda step, phase, _h: (
        ages.append(baby.age_months) if phase is Phase.TIME1 else None
    )
    before = baby.profile["impulsivity"]
    model.step()
    assert ages == [13]  # étape 0.1 avant le TEMPS 1
    assert baby.profile["impulsivity"] == pytest.approx(1.0 - 0.1 * 13 / 36)
    assert baby.profile["impulsivity"] < before


def test_maturation_keeps_the_mind_and_its_content(baseline_config: SimulationConfig) -> None:
    """Le vieillissement change le profil d'échafaudage, pas l'esprit ni ce qu'il retient."""
    model, traces = observed_model(baseline_config)
    child = model.households[0].members[4]
    mind = _witness(child)
    mind.aspiration[NeedKind.FOOD] = 0.42
    for _ in range(48):  # de 8 à 12 ans : K, H et ι changent
        model.step()
    assert child.mind is mind and mind.aspiration[NeedKind.FOOD] == 0.42
    assert len(traces_of(traces, child.person_id)) == 48  # une demande par pas, pas d'allocation
    assert child.profile["max_alternatives"] == pytest.approx(3.0)


def test_a_full_horizon_runs(baseline_config: SimulationConfig) -> None:
    result = FamilyModel(baseline_config).run()
    assert result.status == "completed" and result.n_steps == baseline_config.horizon_months


def test_one_person_class_and_role_never_read_by_logic() -> None:
    """D-01 : une seule classe de personne ; le rôle n'est qu'une étiquette."""
    assert PersonAgent.__subclasses__() == []
    source = inspect.getsource(person_module)
    assert "self.role ==" not in source and "role is" not in source
