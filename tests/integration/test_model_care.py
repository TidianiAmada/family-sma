"""Recours aux soins dans le foyer stylisé (ODD v2 SM6.1, SM6.2, SM6.3, SM13 ; J80 ; T-107).

Critères d'acceptation :
- chaque membre perçu malade au TEMPS 1.1 fait l'objet d'une seule décision de soins au pas,
  dans l'ordre du foyer, prise par lui-même à partir de ``care_decision_age``, par le chef
  avant ; personne d'autre n'en fait l'objet ;
- la situation remise au chef pour un mineur porte la perception du chef et le menu chiffré
  du mineur, calculé sur sa demande du pas et sa santé perçue ;
- un report atteint la demande du pas, l'allocation du chef et la consommation : SANTÉ à la
  routine, hors de la part vitale, et le malade est non soigné au pas suivant ;
- un malade a un plan de soins tant qu'il est perçu malade, et seulement alors ; un mineur qui
  atteint ``care_decision_age`` en cours d'épisode décide lui-même, et le plan du chef est
  retiré ;
- en régime ``on_trigger``, le chef reçoit telle quelle la maladie du mineur dont il décide les
  soins, et son plan de soins est repris sans délibération un mois sans déclencheur ;
- un plan de soins pour un autre malade que celui pour qui le décideur est consulté, une
  demande manquante au rang du malade ou une décision refusée sont des erreurs dures ;
- « se soigner » ne change rien au monde : avec tous les soins décidés ainsi, le Ledger et les
  autres décisions sont ceux d'un run sans décision de soins ;
- le malade est soigné au TEMPS 1.2 si et seulement si, au pas de la dépense, il n'a pas reporté
  ses soins et que sa dépense de santé couvre sa demande SANTÉ de ce pas, quels que soient son
  âge (passages de la routine à 5, 18 et 50 ans), les prix et les arrondis ; un report n'est
  jamais soigné, même avec un ``c_care`` petit ; un malade évalué sans demande au pas précédent
  est une erreur dure (J108 (2)).
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR, observed_model

from family_abm.agents.household import HouseholdAgent
from family_abm.agents.person import PersonAgent
from family_abm.config.loader import load_config
from family_abm.config.schemas import DeliberationSettings, SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, DeliberationRegime, NeedKind
from family_abm.minds.mind import CareSituation, Mind, Situation
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    CareAction,
    CareOption,
    DemandAction,
    DemandLevel,
    Refusal,
    RefusalCode,
)
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world import executor, health, needs
from family_abm.world.allocation import DemandBasis, with_care

FATHER, MOTHER, ADOLESCENT, CHILD = 0, 1, 3, 4  # positions dans le foyer stylisé (§5.1)
STEPS = 24
HORIZON = 60


class _Caring(Mind):
    """Décide les soins par ``choose`` et délègue le reste à l'esprit d'origine ; garde les
    situations de soins reçues."""

    def __init__(self, inner: Mind, choose: Callable[[CareSituation], CareAction]) -> None:
        self._inner = inner
        self._choose = choose
        self.cares: list[CareSituation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, CareSituation):
            self.cares.append(situation)
            return Plan(action=self._choose(situation))
        return await self._inner.deliberate(situation)


def _caring(person: PersonAgent, choose: Callable[[CareSituation], CareAction]) -> _Caring:
    mind = _Caring(person.mind, choose)
    person.mind = mind
    return mind


def _option(option: CareOption) -> Callable[[CareSituation], CareAction]:
    return lambda s: CareAction(kind="care", member=s.member, option=option)


def _fall_sick(person: PersonAgent, severity: float = 0.5) -> None:
    """Rend la personne malade avant le pas : elle est perçue malade au TEMPS 1.1 (l'étape 0.2
    ne tire pas de nouvel épisode pour qui l'est déjà)."""
    person.phys.sick, person.phys.severity = True, severity


def _care_plans(household: HouseholdAgent, person: PersonAgent) -> list[str]:
    """Décideurs qui tiennent un plan de soins pour ``person``."""
    return [
        decider
        for decider, domain, member in household.standing_plans
        if domain is DecisionDomain.CARE and member == person.person_id
    ]


def test_each_member_perceived_sick_gets_one_care_decision_by_its_decider(
    baseline_config: SimulationConfig,
) -> None:
    model, traces = observed_model(baseline_config)
    household = model.households[0]
    decision_age = baseline_config.economic_params.health.care_decision_age
    _fall_sick(household.members[MOTHER])
    _fall_sick(household.members[CHILD])
    deciders = set()
    for step in range(STEPS):
        model.step()
        made = [
            (t.person_id, t.member)
            for t in traces
            if t.step == step and t.domain is DecisionDomain.CARE
        ]
        expected = []
        for person in household.members:
            percept = person.percept
            assert percept is not None
            if percept.sick:
                adult = percept.age_years >= decision_age
                decider = person.person_id if adult else household.state.head_id
                expected.append((decider, person.person_id))
        assert made == expected
        deciders.update(made)
        for person in household.members:  # un plan de soins par épisode, et pendant l'épisode
            assert _care_plans(household, person) == [
                d for d, m in expected if m == person.person_id
            ]
    head, mother, child = (household.members[i].person_id for i in (FATHER, MOTHER, CHILD))
    assert {(mother, mother), (head, child)} <= deciders


def test_the_head_decides_for_a_sick_minor_on_the_minor_s_menu(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    head, child = household.members[FATHER], household.members[CHILD]
    mind = _caring(head, _option(CareOption.SEEK))
    _fall_sick(child, 0.6)
    model.step()
    (situation,) = mind.cares
    assert situation.percept is head.percept and situation.member == child.person_id
    assert situation.household_size == len(household.members)
    assert situation.triggers == (Trigger(kind=TriggerKind.NO_PLAN),) and situation.plan is None
    patient = child.percept
    assert patient is not None and (patient.sick, patient.severity) == (True, 0.6)
    record = household.requests[CHILD]
    menu = health.care_menu(
        record,
        situation.presented.options,
        health=patient.health,
        severity=0.6,
        status=patient.status,
        ration_ratio=patient.ration_ratio,
        params=baseline_config.economic_params.health,
        needs=baseline_config.needs,
    )
    assert situation.menu == menu


def test_a_minor_who_comes_of_age_during_the_episode_decides_for_himself(
    baseline_config: SimulationConfig,
) -> None:
    """Au pas où l'adolescent atteint ``care_decision_age``, il délibère sur ses propres soins
    (pas de plan à lui) et le plan du chef pour lui est retiré (J80 (11))."""
    model = FamilyModel(baseline_config)
    household = model.households[0]
    head, teen = household.members[FATHER], household.members[ADOLESCENT]
    decision_age = baseline_config.economic_params.health.care_decision_age
    teen.age_months = round(decision_age * 12) - 2  # un mois de moins que l'âge après 0.1
    by_head = _caring(head, _option(CareOption.SEEK))
    by_teen = _caring(teen, _option(CareOption.SEEK))
    _fall_sick(teen)
    model.step()
    assert teen.age_years < decision_age
    assert [s.member for s in by_head.cares] == [teen.person_id] and by_teen.cares == []
    assert _care_plans(household, teen) == [head.person_id]
    _fall_sick(teen)  # toujours malade s'il a guéri à l'étape 1.2
    model.step()
    assert teen.age_years == decision_age
    assert [s.member for s in by_head.cares] == [teen.person_id]  # pas de seconde décision
    (situation,) = by_teen.cares
    assert situation.member == teen.person_id and situation.percept is teen.percept
    assert situation.triggers == (Trigger(kind=TriggerKind.NO_PLAN),) and situation.plan is None
    assert _care_plans(household, teen) == [teen.person_id]


def test_a_postponed_care_reaches_the_allocation_and_leaves_the_patient_untreated(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    mother = household.members[MOTHER]
    _caring(mother, _option(CareOption.POSTPONE))
    _fall_sick(mother)
    model.step()
    request = household.requests[MOTHER]
    routine = needs.routine_health(mother.age_years, baseline_config.needs, 1.0)
    assert request.basis.care_postponed
    assert request.demand.amounts[NeedKind.HEALTH] == routine
    assert NeedKind.HEALTH not in request.demand.vital
    allocation = household.allocation
    assert allocation is not None
    assert allocation.grants[mother.person_id].get(NeedKind.HEALTH, routine) <= routine
    spent = mother.needs.consumption.get(NeedKind.HEALTH)
    assert spent is not None and spent <= routine
    # au pas suivant, la mise à jour 1.2 du monde la tient pour non soignée (SM3)
    updates: list[dict[str, object]] = []
    update_health = health.update_health

    def spy(level: float, **kwargs: Any) -> health.HealthUpdate:
        updates.append(kwargs)
        return update_health(level, **kwargs)

    monkeypatch.setattr(health, "update_health", spy)
    model.step()
    assert len(updates) == len(household.members)
    assert updates[MOTHER]["treated"] is False


def test_on_trigger_the_head_receives_the_minor_s_illness_as_it_is(
    baseline_config: SimulationConfig,
) -> None:
    """J80 (2), J89 : une nouvelle gravité du mineur parvient au chef par ``health``, telle que le
    monde la détecte ; son menu porte l'état du mineur au pas."""
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=DeliberationRegime.ON_TRIGGER)}
    )
    model = FamilyModel(config)
    household = model.households[0]
    head, child = household.members[FATHER], household.members[CHILD]
    mind = _caring(head, _option(CareOption.SEEK))
    _fall_sick(child, 0.3)
    model.step()  # le chef délibère pour l'enfant (no_plan) ; R = 3 : rien n'échoit au pas 1
    _fall_sick(child, 0.7)
    model.step()
    assert [s.triggers for s in mind.cares] == [
        (Trigger(kind=TriggerKind.NO_PLAN),),
        (Trigger(kind=TriggerKind.HEALTH, member=child.person_id),),
    ]
    assert mind.cares[1].plan is not None and mind.cares[1].plan.domain is DecisionDomain.CARE
    menu, percept = mind.cares[1].menu, child.percept
    assert percept is not None and percept.step == 1
    assert (menu.severity, menu.status, menu.ration_ratio) == (
        percept.severity,
        percept.status,
        percept.ration_ratio,
    )


def test_on_trigger_the_care_plan_holds_without_deliberation_a_month_without_trigger(
    baseline_config: SimulationConfig,
) -> None:
    """Sans déclencheur, le chef ne délibère pas : l'action du plan de soins en vigueur est
    exécutée telle quelle (SM6.3)."""
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=DeliberationRegime.ON_TRIGGER)}
    )
    model = FamilyModel(config)
    household = model.households[0]
    head, child = household.members[FATHER], household.members[CHILD]
    mind = _caring(head, _option(CareOption.POSTPONE))
    _fall_sick(child, 0.3)
    model.step()  # no_plan ; R = 3 : rien n'échoit au pas 1
    _fall_sick(child, 0.3)  # même gravité : pas de déclencheur ``health``
    model.step()
    assert len(mind.cares) == 1
    assert household.requests[CHILD].basis.care_postponed
    assert _care_plans(household, child) == [head.person_id]


def test_a_missing_demand_at_the_patient_s_rank_is_a_hard_error(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    _fall_sick(household.members[CHILD])
    model.step()
    params, needs_config = baseline_config.economic_params, baseline_config.needs
    household.requests.reverse()
    with pytest.raises(DecisionError, match="demande de h0000-p1 au rang de h0000-p4"):
        household.care_points(params, needs_config)
    household.requests.clear()
    with pytest.raises(DecisionError, match="aucune demande au rang de h0000-p4"):
        household.care_points(params, needs_config)


def test_a_refused_care_is_a_hard_error(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Garde de la phase 1 : le foyer consulte le décideur de ``care_decider``, si bien que
    l'exécuteur ne refuse pas ; un refus reste une erreur dure (SM6.2)."""

    def refuse(action: CareAction, **_: object) -> executor.CareExecution:
        refusal = Refusal(
            domain=DecisionDomain.CARE, code=RefusalCode.NOT_AUTHORIZED, members=(action.member,)
        )
        return executor.CareExecution((refusal,), None)

    monkeypatch.setattr(executor, "execute_care", refuse)
    model = FamilyModel(baseline_config)
    _fall_sick(model.households[0].members[CHILD])
    with pytest.raises(DecisionError, match="refusés \\(not_authorized\\)"):
        model.step()


def test_seeking_care_everywhere_changes_nothing_in_the_world(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """« Se soigner » laisse la demande telle quelle, et les plans de soins ont leur propre clé :
    avec tous les soins décidés ainsi par des esprits qui ne tirent rien, le Ledger et les
    décisions des autres domaines sont ceux d'un run sans décision de soins (J80 (1))."""
    config = baseline_config.model_copy(update={"horizon_months": HORIZON})
    seeking, traces = observed_model(config)
    minds = [_caring(p, _option(CareOption.SEEK)) for p in seeking.households[0].members]
    assert seeking.run().status == "completed"
    assert any(mind.cares for mind in minds)
    monkeypatch.setattr(HouseholdAgent, "care_points", lambda *_: [])
    without, traces_without = observed_model(config)
    assert without.run().status == "completed"
    assert seeking.ledger.all_entries() == without.ledger.all_entries()
    assert traces == traces_without


def test_a_care_plan_for_another_patient_is_a_hard_error(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    head = household.members[FATHER]
    _caring(head, lambda s: CareAction(kind="care", member=head.person_id, option=CareOption.SEEK))
    _fall_sick(household.members[CHILD])
    with pytest.raises(DecisionError, match="plan de soins pour h0000-p0 au lieu de h0000-p4"):
        model.step()


# --- soigné au TEMPS 1.2 : la demande SANTÉ du pas de la dépense, servie en entier (J108 (2))


def _treated_by_the_update(household: HouseholdAgent, run: Callable[[], object]) -> list[bool]:
    """``treated`` passé à la mise à jour SM3 de chaque membre pendant ``run``."""
    seen: list[bool] = []
    update_health = health.update_health

    def spy(level: float, **kwargs: Any) -> health.HealthUpdate:
        seen.append(bool(kwargs["treated"]))
        return update_health(level, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(health, "update_health", spy)
        run()
    assert len(seen) == len(household.members)
    return seen


def test_a_patient_served_in_full_is_treated_when_his_routine_rises_at_50(
    baseline_config: SimulationConfig,
) -> None:
    """Consigne des soins : « ``seek`` le suppose soigné ». Servi en entier à 49 ans 11 mois, le
    père est soigné au pas suivant, à 50 ans, bien que sa routine passe de 3 000 à 6 000 FCFA
    (avant T-133, la routine était prise à l'âge du mois d'évaluation)."""
    with FamilyModel(baseline_config) as model:
        household = model.households[0]
        father = household.members[FATHER]
        father.age_months = 50 * 12 - 2  # l'étape 0.1 du pas 0 le porte à 49 ans 11 mois
        _caring(father, _option(CareOption.SEEK))
        _fall_sick(father, 0.2)
        model.step()
        record = household.requests[FATHER]
        assert record.basis.sick and not record.basis.care_postponed
        due = record.demand.amounts[NeedKind.HEALTH]
        assert father.needs.consumption[NeedKind.HEALTH] == due
        assert _treated_by_the_update(household, model.step)[FATHER] is True


def _patient(
    config: SimulationConfig,
    model: FamilyModel,
    age_months: int,
    severity: float,
    price: float,
    option: CareOption,
) -> tuple[HouseholdAgent, PersonAgent, Decimal]:
    """La mère malade et sa seule demande du pas, avec la décision de soins ``option`` : au rang
    0 de ``requests``, non au sien (1), pour que la lecture se fasse par membre et non par rang.
    Rend sa demande SANTÉ."""
    household = model.households[0]
    mother = household.members[MOTHER]
    mother.age_months = age_months
    mother.phys.sick, mother.phys.severity, mother.phys.new_episode = True, severity, False
    requirements = household.requirements_of(mother, config.needs, config.economic_params, price)
    basis = DemandBasis(mother.person_id, mother.age_years, requirements, True, price)
    action = DemandAction(kind="demand", food=DemandLevel.NORM, other=DemandLevel.NORM)
    record = with_care(executor.execute_demand(action, basis, config.needs), option, config.needs)
    household.requests = [record]
    return household, mother, record.demand.amounts[NeedKind.HEALTH]


def _next_update(config: SimulationConfig, household: HouseholdAgent, person: PersonAgent) -> bool:
    def update() -> None:
        person.grow_older()  # étape 0.1 du pas suivant
        household.update_health(config.economic_params, config.needs)

    return _treated_by_the_update(household, update)[household.members.index(person)]


@settings(max_examples=60, deadline=None)
@example(months=5 * 12 - 1, severity=0.2, price=1.0, short_cents=99_900)  # routine 3 000 → 2 000
@example(months=18 * 12 - 1, severity=0.2, price=1.0, short_cents=0)  # routine 2 000 → 3 000
@example(months=50 * 12 - 1, severity=0.2, price=1.0, short_cents=0)  # routine 3 000 → 6 000
@given(
    months=st.integers(min_value=0, max_value=80 * 12),
    severity=st.floats(min_value=0.2, max_value=0.8),
    price=st.sampled_from([1.0, 0.987654, 1.0337, 1.237]),
    short_cents=st.integers(min_value=0, max_value=2000),
)
def test_seeking_care_is_treated_iff_the_health_demand_is_served_in_full(
    baseline_config: SimulationConfig,
    months: int,
    severity: float,
    price: float,
    short_cents: int,
) -> None:
    """Consigne des soins : « Le malade n'est soigné que si l'allocation du foyer sert en entier
    sa dépense de santé » ; ``short_cents`` centimes de moins que la demande SANTÉ. Au passage
    de 5 ans, la règle d'avant T-133 soignait avec 999 FCFA de moins."""
    config = baseline_config
    with FamilyModel(config) as model:
        household, mother, due = _patient(config, model, months, severity, price, CareOption.SEEK)
        mother.needs.consumption = {
            NeedKind.HEALTH: max(Decimal(0), due - Decimal(short_cents) / 100)
        }
        assert _next_update(config, household, mother) is (short_cents == 0)


@pytest.mark.parametrize(
    ("months", "severity", "price", "short_cents", "treated"),
    [
        # q(r·P) + q(c_care·gravité·P) = 11 259,25 < r_SANTÉ = 11 259,26 : soigné à tort avant
        (30 * 12, 0.21, 0.987654, 1, False),
        # q(c_care·gravité) = 14 384,01 > r_SANTÉ − routine = 14 384,00 : non soigné à tort avant
        (10 * 12, 0.35960012500000005, 1.0, 0, True),
    ],
)
def test_care_no_longer_depends_on_separate_roundings(
    months: int, severity: float, price: float, short_cents: int, treated: bool
) -> None:
    """J108 (2) : la routine et le seuil n'ont plus d'arrondis séparés ; seul compte l'arrondi
    de la demande SANTÉ. Les prix du monde sont ceux de la dépense."""
    config = load_config(CONFIG_DIR, {"economic_params.prices.base_index": price})
    with FamilyModel(config) as model:
        household, mother, due = _patient(config, model, months, severity, price, CareOption.SEEK)
        mother.needs.consumption = {NeedKind.HEALTH: due - Decimal(short_cents) / 100}
        assert _next_update(config, household, mother) is treated


def test_postponed_care_is_never_treated_even_when_the_routine_falls_at_5() -> None:
    """Consigne des soins : « ``postpone`` non soigné », par construction et non par la marge
    ``c_care·ξ_min`` > 1 000 FCFA : ici ``c_care`` = 4 000, valeur que la configuration admet, et
    la routine de 5 ans est inférieure de 1 000 FCFA à celle du mois de la dépense."""
    config = load_config(CONFIG_DIR, {"economic_params.health.care_cost": 4000.0})
    with FamilyModel(config) as model:
        household, mother, due = _patient(config, model, 5 * 12 - 1, 0.2, 1.0, CareOption.POSTPONE)
        mother.needs.consumption = {NeedKind.HEALTH: due}
        assert _next_update(config, household, mother) is False


def test_a_patient_without_last_month_s_demand_is_a_hard_error(
    baseline_config: SimulationConfig,
) -> None:
    """Le TEMPS 1.2 lit la demande de chaque malade évalué : une demande manquante, alors que le
    foyer en a, est une erreur dure, non un « non soigné » silencieux (J108 (2))."""
    config = baseline_config
    with FamilyModel(config) as model:
        household, mother, _ = _patient(config, model, 30 * 12, 0.3, 1.0, CareOption.SEEK)
        father = household.members[FATHER]
        _fall_sick(father, 0.3)
        with pytest.raises(DecisionError, match=f"{father.person_id}, malade, sans demande"):
            household.update_health(config.economic_params, config.needs)
