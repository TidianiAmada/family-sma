"""Temps 3 : consommations, compléments, Cg, besoins et scolarité (T-011, 10 §9, §15)."""

from dataclasses import replace
from decimal import Decimal

import pytest
from tests.conftest import CONFIG_DIR, ScriptedEngine
from tests.unit.test_allocation import trace_demands

from family_abm.config.loader import load_config
from family_abm.core.types import ActionKind, NeedKind, SchoolStatus, Tier, q
from family_abm.decision.engine import Demand, Percept
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.model.family_model import FamilyModel

D = Decimal
# Valeurs placeholder de la trace 10 §15, fixées explicitement (J3).
TRACE = {
    "economic_params.wages.father": 250000,
    "economic_params.wages.mother": 120000,
    "economic_params.income_shocks.informal.volatility": 0.0,
    "economic_params.income_shocks.formal.p_loss_monthly": 0.0,
    "economic_params.income_shocks.informal.p_loss_monthly": 0.0,
    "economic_params.health.p_episode_monthly_by_age": [[0, 0.0]],
    "economic_params.housing.monthly_cost_household": 90000,
    "economic_params.consumption_requirements.education.by_age": [
        [5, 8000],
        [12, 15000],
        [16, 25000],
        [19, 40000],
    ],
}
POT = AccountId(AccountKind.HOUSEHOLD_POT, "h0000")


def _scripted(demands: list[Demand]) -> ScriptedEngine:
    def script(percept: Percept) -> tuple[Demand, ...]:
        if percept.step != 0:
            return ()
        return tuple(d for d in demands if d.person_id == percept.person_id)

    return ScriptedEngine(script)


def _model(demands: list[Demand], overrides: dict[str, object] | None = None) -> FamilyModel:
    config = load_config(CONFIG_DIR, {**TRACE, **(overrides or {})})
    return FamilyModel(config, _scripted(demands))


def _consumption(model: FamilyModel, step: int = 0) -> list[tuple[str, str, Decimal]]:
    return [
        (e.src.kind.value, e.need.value if e.need else "", e.amount)
        for e in model.ledger.entries(step)
        if e.category is FlowCategory.PRIVATE_CONSUMPTION
    ]


def test_trace_time3_at_step_zero() -> None:
    model = _model(trace_demands())
    model.step()
    entries = model.ledger.entries(0)
    pot_paid = [
        e
        for e in entries
        if e.category is FlowCategory.PRIVATE_CONSUMPTION
        and e.src.kind is AccountKind.HOUSEHOLD_POT
    ]
    housing = [e for e in pot_paid if e.need is NeedKind.HOUSING]
    demanded = [e for e in pot_paid if e.need is not NeedKind.HOUSING]
    assert len(demanded) == 15 and sum(e.amount for e in demanded) == D(251000)
    assert len(housing) == 6 and sum(e.amount for e in housing) == D(90000)
    assert all(e.beneficiary is not None for e in pot_paid)
    wallet_paid = [
        e
        for e in entries
        if e.category is FlowCategory.PRIVATE_CONSUMPTION
        and e.src.kind is AccountKind.PERSON_WALLET
    ]
    assert wallet_paid == []  # aucun complément : l'épargne est exclue
    inkind = [e for e in entries if e.category is FlowCategory.PUBLIC_INKIND]
    assert sum(e.amount for e in inkind) == D(34000)
    by_person = {}
    for e in inkind:
        by_person.setdefault(e.beneficiary, {})[e.need] = e.amount
    assert by_person["h0000-p2"] == {NeedKind.HEALTH: D(1000), NeedKind.EDUCATION: D(12000)}
    assert by_person["h0000-p5"] == {NeedKind.HEALTH: D(2000)}
    assert model.ledger.balance(POT) == 0  # pot final nul
    assert not [e for e in entries if e.category is FlowCategory.ALLOCATION_CASH]


def _demand(
    person: str,
    key: str,
    amount: int,
    tier: Tier,
    need: NeedKind,
    *,
    divisible: bool = True,
    action: ActionKind = ActionKind.CONSUME,
) -> Demand:
    return Demand(
        demand_id=f"0-{person}-{key}",
        person_id=person,
        need=need,
        tier=tier,
        amount_requested=q(amount),
        amount_min=q(0) if divisible else q(amount),
        priority=0,
        divisible=divisible,
        action=action,
    )


BROKE = {
    "household_rules.baseline_household.initial_assets": {"pot": 0, "savings": 0, "loan": 0},
    "household_rules.pooling.mother": 0.0,  # la mère garde son revenu net : 120 000
    "household_rules.credit.limit_months_income": 0.0,
    "economic_params.wages.father": 1,  # pot quasi vide
}


def test_divisible_shortfall_is_completed_from_the_wallet() -> None:
    food = _demand("h0000-p1", "food", 200000, Tier.ESSENTIAL, NeedKind.FOOD)
    model = _model([food], BROKE)
    model.step()
    wallet = [c for c in _consumption(model) if c[0] == "person_wallet"]
    assert wallet == [("person_wallet", "food", D(120000))]  # tout le portefeuille


def test_indivisible_is_completed_only_in_full() -> None:
    fits = _demand(
        "h0000-p1", "education", 100000, Tier.EDUCATION, NeedKind.EDUCATION, divisible=False
    )
    model = _model([fits], BROKE)
    model.step()
    assert [c for c in _consumption(model) if c[0] == "person_wallet"] == [
        ("person_wallet", "education", D(100000))
    ]
    too_big = _demand(
        "h0000-p1", "education", 130000, Tier.EDUCATION, NeedKind.EDUCATION, divisible=False
    )
    model = _model([too_big], BROKE)
    model.step()
    assert [c for c in _consumption(model) if c[0] == "person_wallet"] == []


def test_saving_shortfall_is_never_completed() -> None:
    saving = Demand("0-h0000-p1-security", "h0000-p1", None, Tier.SAVING, q(50000), q(0), 0, True)
    model = _model([saving], BROKE)
    model.step()
    assert _consumption(model) == [c for c in _consumption(model) if c[1] == "housing"]


def test_needs_levels_follow_spending() -> None:
    # Le père reçoit la moitié de son exigence alimentaire (35 000) ; ρ_food = 0,5.
    food = _demand("h0000-p0", "food", 17500, Tier.ESSENTIAL, NeedKind.FOOD)
    model = _model([food])
    model.step()
    father = model.households[0].member("h0000-p0")
    assert father.econ.spent_by_need[NeedKind.FOOD] == D(17500)
    assert father.needs.satisfaction[NeedKind.FOOD] == pytest.approx(0.5)
    assert father.needs.level[NeedKind.FOOD] == pytest.approx(0.5 * 1.0 + 0.5 * 0.5)
    assert father.needs.satisfaction[NeedKind.HOUSING] == 1.0  # logement payé en entier
    assert father.needs.satisfaction[NeedKind.HEALTH] == 0.0  # aucune routine demandée


def test_security_is_a_household_value() -> None:
    model = _model(trace_demands())
    model.step()
    household = model.households[0]
    values = {
        p.needs.satisfaction[NeedKind.SECURITY]
        for p in household.members
        if NeedKind.SECURITY in p.needs.active
    }
    assert len(values) == 1
    savings = model.ledger.balance(AccountId(AccountKind.HOUSEHOLD_SAVINGS, "h0000"))
    target = household.savings_target()
    assert values.pop() == pytest.approx(min(1.0, float(savings / target)))


def test_granted_episode_care_marks_the_person_cared() -> None:
    sick = {"economic_params.health.p_episode_monthly_by_age": [[0, 1.0]]}
    care = _demand(
        "h0000-p0",
        "health_episode",
        40000,
        Tier.ESSENTIAL,
        NeedKind.HEALTH,
        divisible=False,
        action=ActionKind.SEEK_CARE,
    )
    model = _model([care], sick)
    model.step()
    father = model.households[0].member("h0000-p0")
    assert father.phys.sick and father.phys.cared
    assert father.needs.satisfaction[NeedKind.HEALTH] == 1.0
    untreated = _model([], sick)
    untreated.step()
    assert not untreated.households[0].member("h0000-p0").phys.cared


def _always(demands: list[Demand], overrides: dict[str, object]) -> FamilyModel:
    """Moteur scripté qui répète les mêmes demandes à chaque pas."""

    def script(percept: Percept) -> tuple[Demand, ...]:
        return tuple(
            replace(d, demand_id=f"{percept.step}{d.demand_id[1:]}")
            for d in demands
            if d.person_id == percept.person_id
        )

    config = load_config(CONFIG_DIR, {**TRACE, **overrides})
    return FamilyModel(config, ScriptedEngine(script))


NO_RESOURCES = {
    **BROKE,
    "economic_params.wages.mother": 1,
    "household_rules.baseline_household.initial_assets": {"pot": 0, "savings": 0, "loan": 0},
}


def test_three_refused_fees_lead_to_dropout() -> None:
    fee = _demand(
        "h0000-p4", "education", 8000, Tier.EDUCATION, NeedKind.EDUCATION, divisible=False
    )
    model = _always([fee], NO_RESOURCES)
    for _ in range(3):
        model.step()
    child = model.households[0].member("h0000-p4")
    assert child.school_status is SchoolStatus.DROPPED_OUT
    dropouts = [(e.step, e.person_id) for e in model.events if e.type == "school_dropout"]
    assert dropouts == [(2, "h0000-p4")]
    assert child.needs.satisfaction[NeedKind.EDUCATION] == 0.0


def test_months_without_fee_demand_do_not_count() -> None:
    model = _model([])  # aucun frais demandé : le compteur ne bouge pas (J21)
    child = model.households[0].member("h0000-p4")
    child.refused_edu_months = 2
    for _ in range(6):
        model.step()
    assert child.school_status is SchoolStatus.ENROLLED and child.refused_edu_months == 2
    assert child.needs.satisfaction[NeedKind.EDUCATION] == 0.0  # frais non payés
    assert not [e for e in model.events if e.type == "school_dropout"]


def test_envelope_is_expressed_at_current_prices() -> None:
    # J22 : E_t = (accordé_t−1 + portefeuille au Temps 1) × P_t / P_t−1. La mère garde une
    # part de son revenu : son portefeuille est non nul et l'indexation est visible.
    seen: list[tuple[int, Decimal | None, Decimal]] = []
    food = _demand("h0000-p1", "food", 35000, Tier.ESSENTIAL, NeedKind.FOOD)
    holder: list[FamilyModel] = []

    def script(percept: Percept) -> tuple[Demand, ...]:
        if percept.person_id != "h0000-p1":
            return ()
        wallet = holder[0].ledger.balance(AccountId(AccountKind.PERSON_WALLET, "h0000-p1"))
        seen.append((percept.step, percept.envelope, wallet))
        return (replace(food, demand_id=f"{percept.step}-h0000-p1-food"),)

    config = load_config(CONFIG_DIR, {**TRACE, "economic_params.prices.inflation_annual": 0.12})
    model = FamilyModel(config, ScriptedEngine(script))
    holder.append(model)
    model.step()
    model.step()
    (_, first, _), (_, second, wallet) = seen
    assert first is None
    ratio = model.households[0].price_ratio(1)
    assert ratio > 1 and wallet > 0
    assert second == ((D(35000) + wallet) * ratio).quantize(D("0.01"))
    assert second != D(35000) + wallet  # indexée, pas nominale


def test_paid_fees_reset_the_refusal_counter() -> None:
    fee = _demand(
        "h0000-p4", "education", 8000, Tier.EDUCATION, NeedKind.EDUCATION, divisible=False
    )
    model = _model([fee])
    child = model.households[0].member("h0000-p4")
    child.refused_edu_months = 2
    model.step()
    assert child.refused_edu_months == 0 and child.school_status is SchoolStatus.ENROLLED
    assert child.needs.satisfaction[NeedKind.EDUCATION] == 1.0


def test_fees_refused_by_pot_but_paid_from_wallet_reset_the_counter() -> None:
    # Pot vide : la demande de frais de l'enfant est refusée par le foyer, puis payée en
    # entier depuis son portefeuille (crédité ici par une écriture de test).
    fee = _demand(
        "h0000-p4", "education", 8000, Tier.EDUCATION, NeedKind.EDUCATION, divisible=False
    )
    model = _always([fee], NO_RESOURCES)
    child = model.households[0].member("h0000-p4")
    child.refused_edu_months = 2
    model.ledger.post(
        0,
        "h0000",
        AccountId(AccountKind.EMPLOYER, None),
        AccountId(AccountKind.PERSON_WALLET, "h0000-p4"),
        q(10000),
        FlowCategory.LABOR_INCOME,
    )
    model.step()
    wallet_paid = [c for c in _consumption(model) if c[0] == "person_wallet"]
    assert ("person_wallet", "education", D(8000)) in wallet_paid
    assert child.refused_edu_months == 0 and child.school_status is SchoolStatus.ENROLLED


def test_partial_grant_is_completed_from_the_wallet() -> None:
    # Pot de 30 000 (ouverture) : 30 000 accordés sur 100 000, le reste vient du portefeuille.
    food = _demand("h0000-p1", "food", 100000, Tier.ESSENTIAL, NeedKind.FOOD)
    partial = {
        **BROKE,
        "household_rules.baseline_household.initial_assets": {
            "pot": 30000,
            "savings": 0,
            "loan": 0,
        },
        "economic_params.housing.monthly_cost_household": 0.01,
    }
    model = _model([food], partial)
    model.step()
    paid = {(c[0], c[1]): c[2] for c in _consumption(model) if c[1] == "food"}
    pot_part = paid[("household_pot", "food")]
    assert 0 < pot_part < D(100000)
    assert paid[("person_wallet", "food")] == D(100000) - pot_part


def test_untreated_sick_health_uses_routine_spending_only() -> None:
    # Malade, soin d'épisode non demandé, routine payée en entier : sat = facteur × 1.
    sick = {"economic_params.health.p_episode_monthly_by_age": [[0, 1.0]]}
    routine = _demand("h0000-p0", "health", 3000, Tier.OTHER, NeedKind.HEALTH)
    model = _model([routine], sick)
    model.step()
    father = model.households[0].member("h0000-p0")
    factor = model.config.needs.health.sat_untreated_factor
    assert father.phys.sick and not father.phys.cared
    assert father.needs.satisfaction[NeedKind.HEALTH] == pytest.approx(factor * 1.0)
