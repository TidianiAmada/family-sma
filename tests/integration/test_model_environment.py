"""Lot L3 dans le modèle : santé et salaire initiaux, trésorerie d'ouverture, chocs, pension,
transferts reçus, travail (ODD §3.1 étape 0, TEMPS 1, TEMPS 3 ; §5.1 ; SM2–SM5)."""

from decimal import Decimal

import pytest

from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import RoleLabel, Sector, Sex, Status
from family_abm.economy import environment
from family_abm.economy.accounts import AccountKind, FlowCategory
from family_abm.model.family_model import FamilyModel


def test_initial_health_and_work_capacity(baseline_config: SimulationConfig) -> None:
    household = FamilyModel(baseline_config).households[0]
    capacity = {p.role: (p.phys.health, p.phys.work_capacity) for p in household.members}
    assert capacity == {
        RoleLabel.FATHER: (1.0, 1.0),
        RoleLabel.MOTHER: (1.0, 1.0),
        RoleLabel.ELDEST: (1.0, 1.0),
        RoleLabel.ADOLESCENT: (1.0, 0.5),  # g(15) = 0,5
        RoleLabel.CHILD: (1.0, 0.0),
        RoleLabel.BABY: (1.0, 0.0),
    }
    assert not any(p.phys.sick for p in household.members)


def test_last_wage_is_known_for_workers_at_start(baseline_config: SimulationConfig) -> None:
    household = FamilyModel(baseline_config).households[0]
    params = baseline_config.economic_params
    father, eldest = household.members[0], household.members[2]
    wage = environment.monthly_wage(48, 6, Sex.MALE, Sector.INFORMAL, params)
    assert father.econ.last_wage == wage
    assert eldest.econ.last_wage == 0


def test_opening_cash_is_one_month_of_reference_spending(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    # F_house 69 725 + exigences r_k des six membres aux âges du §5.1 (calcul à la main) :
    # père et mère 53 000 chacun ; aîné 58 045 ; adolescente 51 970 ; enfant 40 128,34 ;
    # bébé 24 241,66
    assert model.reference_spending(household) == Decimal("350110.00")
    assert household.state.cash_cached == Decimal("350110.00")


def test_workers_accrue_wage_times_hours_times_capacity(baseline_config: SimulationConfig) -> None:
    model = FamilyModel(baseline_config)
    model.step()
    params = baseline_config.economic_params
    for person in model.households[0].members:
        econ = person.econ
        if econ.status is Status.EMPLOYED:
            wage = environment.monthly_wage(
                person.age_years, econ.educ_years, person.sex, econ.sector, params
            )
            expected = environment.labour_income(wage, econ.hours, person.phys.work_capacity)
            assert econ.yl == expected > 0
        else:
            assert econ.yl == 0


def test_formal_worker_retires_and_receives_pension_same_step(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    father = household.members[0]
    father.econ.sector = Sector.FORMAL
    father.econ.last_wage = Decimal("200000.00")
    father.age_months = 60 * 12 - 1  # 60 ans à l'étape 0.1 du premier pas
    model.step()
    assert (father.econ.status, father.econ.pension, father.econ.yl) == (
        Status.RETIRED,
        Decimal("100000.00"),
        0,
    )
    retirement = [e for e in model.events if e.type == "retirement"]
    assert [(e.step, e.person_id) for e in retirement] == [(0, father.person_id)]
    pensions = [e for e in model.ledger.entries(0) if e.ref == "pension"]
    assert len(pensions) == 1
    entry = pensions[0]
    assert (entry.src.kind, entry.dst.kind, entry.amount, entry.beneficiary) == (
        AccountKind.STATE,
        AccountKind.CASH,
        Decimal("100000.00"),
        father.person_id,
    )
    assert entry.category is FlowCategory.PUBLIC_CASH_TRANSFER


def test_remittances_are_paid_to_the_head_and_logged(baseline_config: SimulationConfig) -> None:
    model = FamilyModel(baseline_config)
    model.run()
    head = model.households[0].head
    events = [e for e in model.events if e.type == "remittance"]
    entries = [e for e in model.ledger.all_entries() if e.src.kind is AccountKind.OTHER_HOUSEHOLDS]
    assert events, "aucun transfert reçu sur l'horizon (p = 0,3 par mois)"
    assert [(e.step, Decimal(e.detail["amount"])) for e in events] == [
        (e.step, e.amount) for e in entries
    ]
    allowed = {
        Decimal(repr(value)) for value, _ in baseline_config.economic_params.remittances.amounts
    }
    assert {e.amount for e in entries} <= allowed
    assert all(
        e.beneficiary == head.person_id and e.category is FlowCategory.INTER_HOUSEHOLD_TRANSFER
        for e in entries
    )


def test_health_states_stay_consistent_over_the_horizon(baseline_config: SimulationConfig) -> None:
    model = FamilyModel(baseline_config)
    sick_without_episode = []
    for _ in range(baseline_config.horizon_months):
        before = {p.person_id: p.phys.sick for p in model.households[0].members}
        model.step()
        step_events = {
            (e.type, e.person_id) for e in model.events if e.step == model.step_index - 1
        }
        for person in model.households[0].members:
            phys = person.phys
            assert 0.0 <= phys.work_capacity <= phys.health <= 1.0
            assert phys.sick == (phys.severity > 0)
            onset = ("health_episode", person.person_id) in step_events
            if phys.sick and not before[person.person_id] and not onset:
                sick_without_episode.append((model.step_index, person.person_id))
            if ("recovered", person.person_id) in step_events:
                assert before[person.person_id] or onset
    assert sick_without_episode == []
    assert any(e.type == "health_episode" for e in model.events)


def test_remittance_parameters_do_not_shift_other_streams(
    baseline_config: SimulationConfig,
) -> None:
    """Nombres aléatoires communs : sans transferts reçus, les chocs d'emploi et de santé de
    chaque membre restent les mêmes (flux nommés, tirages en nombre constant)."""
    params = baseline_config.economic_params
    without = baseline_config.model_copy(
        update={
            "economic_params": params.model_copy(
                update={"remittances": params.remittances.model_copy(update={"p_monthly": 0.0})}
            )
        }
    )

    def shocks(config: SimulationConfig) -> list[tuple[int, str, str | None]]:
        model = FamilyModel(config)
        model.run()
        return [
            (e.step, e.type, e.person_id)
            for e in model.events
            if e.type in {"health_episode", "job_loss", "job_found", "retirement"}
        ]

    assert shocks(without) == shocks(baseline_config)
    model = FamilyModel(without)
    model.run()
    assert not any(e.type == "remittance" for e in model.events)


@pytest.mark.parametrize("seed", [1, 7])
def test_same_seed_same_ledger(baseline_config: SimulationConfig, seed: int) -> None:
    config = baseline_config.model_copy(update={"seed": seed})
    runs = []
    for _ in range(2):
        model = FamilyModel(config)
        model.run()
        runs.append(model.ledger.all_entries())
    assert runs[0] == runs[1]


def test_retired_member_other_than_head_keeps_the_pension_attribution(
    baseline_config: SimulationConfig,
) -> None:
    """J49 (4) : la pension d'un membre autre que le chef va à la trésorerie, attribuée au
    retraité, sans partage par π ; les invariants de clôture tiennent à chaque pas."""
    model = FamilyModel(baseline_config)
    mother = model.households[0].members[1]
    mother.econ.sector = Sector.FORMAL
    mother.age_months = 60 * 12 - 1
    for _ in range(3):
        model.step()  # invariants contrôlés à la clôture de chaque pas
    assert mother.econ.status is Status.RETIRED
    pensions = [e for e in model.ledger.all_entries() if e.ref == "pension"]
    assert [e.step for e in pensions] == [0, 1, 2]
    assert {(e.beneficiary, e.dst.kind, e.amount) for e in pensions} == {
        (mother.person_id, AccountKind.CASH, mother.econ.pension)
    }
    assert (
        mother.econ.pension
        == environment.pension(mother.econ.last_wage, baseline_config.economic_params)
        > 0
    )
    # retraitée à l'étape 0.2 du premier pas, avant tout travail : pension sur le salaire
    # initial (J50 (8)). Sa bourse ne reçoit que sa part de son salaire du mois −1, encaissé
    # au pas 0 (J53) : la pension n'est pas partagée selon π.
    to_purse = [
        e
        for e in model.ledger.all_entries()
        if e.dst.kind is AccountKind.PURSE and e.dst.owner == mother.person_id
    ]
    assert [(e.step, e.category) for e in to_purse] == [(0, FlowCategory.ENCASHMENT)]
