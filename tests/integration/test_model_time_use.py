"""Usage du temps dans le modèle (ODD v2 SM6.1, SM6.2, SM6.3 ; v1.0 SM2, SM6 ; J79 ; T-106).

Critères d'acceptation :
- au TEMPS 1.5, chaque membre à qui une option est ouverte émet l'action ``time_use`` avant sa
  demande ; l'élève, l'enfant et le bébé n'en émettent pas ;
- l'issue de l'option s'applique à l'état du membre ; un travail de subsistance acquiert
  ``w_sub × heures × wc`` au TEMPS 3, sans changer le dernier salaire, base de la pension ;
- un abandon met fin à l'inscription au TEMPS 1.5 : la demande d'éducation du mois, émise sur la
  perception du TEMPS 1.1, est servie ; la consommation publique d'éducation du mois cesse ;
- embauché, un chômeur travaille à plein temps ; l'emploi perdu, il ne travaille plus ;
- en régime ``on_trigger``, une option fermée depuis l'adoption du plan fait délibérer
  (``options``) : le plan n'est jamais repris sur une option que l'exécuteur refuserait.
"""

from collections.abc import Callable

import pytest
from tests.conftest import keep_time_use

from family_abm.config.schemas import DeliberationSettings, EconomicParams, SimulationConfig
from family_abm.core.types import DeliberationRegime, MemberEventType, NeedKind, Sector, Status
from family_abm.minds.mind import Mind, Situation, TimeUseSituation
from family_abm.model.family_model import FamilyModel
from family_abm.model.scheduler import Phase
from family_abm.protocol.actions import TimeUseAction, TimeUseOption
from family_abm.protocol.plans import Plan, TriggerKind
from family_abm.world import environment
from family_abm.world.accounts import FlowCategory
from family_abm.world.environment import EmploymentChange

FATHER, MOTHER, ELDEST, ADOLESCENT = 0, 1, 2, 3  # positions dans le foyer stylisé (§5.1)


class _Choosing(Mind):
    """Choisit son usage du temps par ``choose`` et délègue le reste à l'esprit d'origine."""

    def __init__(self, inner: Mind, choose: Callable[[TimeUseSituation], TimeUseOption]) -> None:
        self._inner = inner
        self._choose = choose
        self.uses: list[TimeUseSituation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, TimeUseSituation):
            self.uses.append(situation)
            return Plan(action=TimeUseAction(kind="time_use", option=self._choose(situation)))
        return await self._inner.deliberate(situation)


def _choosing(model: FamilyModel, position: int, choose: Callable[..., TimeUseOption]) -> _Choosing:
    person = model.households[0].members[position]
    mind = _Choosing(person.mind, choose)
    person.mind = mind
    return mind


def test_only_members_with_an_open_option_decide_their_time_use(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    minds = [_choosing(model, i, lambda s: keep_time_use(s).option) for i in range(6)]
    model.step()
    assert [len(m.uses) for m in minds] == [1, 1, 1, 0, 0, 0]  # adolescent de 15 ans : élève


def test_subsistence_work_earns_the_subsistence_wage_without_changing_the_last_wage(
    baseline_config: SimulationConfig,
) -> None:
    """L'aîné (21 ans, étudiant) choisit d'étudier et de travailler sans emploi : travail de
    subsistance à mi-temps, payé ``w_sub × 0,5 × wc`` au TEMPS 3."""
    model = FamilyModel(baseline_config)
    _choosing(model, ELDEST, lambda _s: TimeUseOption.STUDY_WORK)
    eldest = model.households[0].members[ELDEST]
    before = eldest.econ.last_wage
    model.step()
    econ, params = eldest.econ, baseline_config.economic_params
    assert (econ.status, econ.sector, econ.hours, econ.subsistence) == (
        Status.STUDENT_WORKER,
        Sector.NONE,
        params.time_use.hours.study_work,
        True,
    )
    wage = environment.subsistence_wage(eldest.age_years, econ.educ_years, eldest.sex, params)
    expected = environment.labour_income(wage, econ.hours, eldest.phys.work_capacity)
    assert econ.yl == expected > 0
    accrued = [
        e.amount
        for e in model.ledger.entries(0)
        if e.category is FlowCategory.LABOR_INCOME and e.dst.owner == eldest.person_id
    ]
    assert accrued == [expected]
    assert econ.last_wage == before


def test_dropping_out_ends_enrollment_after_the_month_education_demand(
    baseline_config: SimulationConfig,
) -> None:
    model = FamilyModel(baseline_config)
    _choosing(model, ELDEST, lambda _s: TimeUseOption.DROP_OUT)
    eldest = model.households[0].members[ELDEST]
    model.step()
    econ = eldest.econ
    assert not econ.enrolled
    assert (econ.status, econ.hours, econ.subsistence) == (Status.UNEMPLOYED, 1.0, True)
    request = next(r for r in model.households[0].requests if r.person_id == eldest.person_id)
    assert request.demand.amounts[NeedKind.EDUCATION] > 0  # perçu inscrit au TEMPS 1.1
    public_education = [
        e
        for e in model.ledger.entries(0)
        if e.category is FlowCategory.PUBLIC_INKIND
        and e.beneficiary == eldest.person_id
        and e.need is NeedKind.EDUCATION
        and e.amount > 0
    ]
    assert public_education == []


@pytest.mark.parametrize(
    ("event", "status", "sector", "hours"),
    [
        (MemberEventType.JOB_FOUND, Status.EMPLOYED, Sector.INFORMAL, 1.0),
        (MemberEventType.JOB_LOSS, Status.UNEMPLOYED, Sector.NONE, 0.0),
        (MemberEventType.RETIREMENT, Status.RETIRED, Sector.FORMAL, 0.0),
    ],
)
def test_hiring_means_full_time_and_losing_the_job_means_no_hours(
    baseline_config: SimulationConfig,
    monkeypatch: pytest.MonkeyPatch,
    event: MemberEventType,
    status: Status,
    sector: Sector,
    hours: float,
) -> None:
    model = FamilyModel(baseline_config)
    household = model.households[0]
    mother = household.members[MOTHER]
    mother.econ.hours, mother.econ.subsistence = 0.5, True  # état de départ quelconque
    change = EmploymentChange(status, sector, event)
    monkeypatch.setattr(environment, "next_employment", lambda *_a, **_k: change)
    household.draw_shocks(baseline_config.economic_params)
    assert (mother.econ.status, mother.econ.hours, mother.econ.subsistence) == (
        status,
        hours,
        False,
    )


def test_the_income_earned_at_time_3_is_the_income_the_menu_announced(
    baseline_config: SimulationConfig,
) -> None:
    """J72 (4), J79 (7) : pour chaque membre qui a délibéré, le revenu du travail acquis au
    TEMPS 3.1 est celui que le menu de sa situation annonçait pour l'option qu'il a choisie,
    au centime près ; le menu porte la capacité de travail qui a servi à le chiffrer."""
    model = FamilyModel(baseline_config)
    household = model.households[0]
    spies: dict[int, _Choosing] = {}
    plans: dict[int, list[TimeUseOption]] = {}

    def recorder(position: int) -> Callable[[TimeUseSituation], TimeUseOption]:
        def choose(situation: TimeUseSituation) -> TimeUseOption:
            options = situation.presented.options
            option = options[(situation.percept.step + position) % len(options)]
            plans[position].append(option)
            return option

        return choose

    for position in (FATHER, MOTHER, ELDEST):
        plans[position] = []
        spies[position] = _choosing(model, position, recorder(position))
    checked = 0
    for _ in range(24):
        model.step()
        for position, spy in spies.items():
            person = household.members[position]
            situation, option = spy.uses[-1], plans[position][-1]
            if situation.percept.step != model.step_index - 1:
                continue
            (entry,) = [e for e in situation.menu.entries if e.option is option]
            assert person.econ.yl == entry.income
            assert situation.menu.work_capacity == person.phys.work_capacity
            checked += 1
    assert checked == 24 * 3


def test_a_closed_option_makes_the_member_deliberate_again(
    baseline_config: SimulationConfig,
) -> None:
    """Régime ``on_trigger`` : l'aîné travaille à la subsistance en étudiant ; sa capacité de
    travail tombe sous le seuil au pas 3 sans changement de statut ni de maladie. Le plan en
    vigueur viserait une option fermée : le monde le fait délibérer (``options``) au lieu de le
    reprendre, et l'exécuteur ne refuse rien."""
    config = baseline_config.model_copy(
        update={"deliberation": DeliberationSettings(regime=DeliberationRegime.ON_TRIGGER)}
    )
    weak_at = 3

    def weaken(step: int, phase: Phase, _household: str | None) -> None:
        if step == weak_at and phase is Phase.TIME1:
            model.households[0].members[ELDEST].phys.health = 0.05

    model = FamilyModel(config, on_phase=weaken)
    params: EconomicParams = config.economic_params

    def choose(situation: TimeUseSituation) -> TimeUseOption:
        open_ = situation.presented.options
        return TimeUseOption.STUDY_WORK if TimeUseOption.STUDY_WORK in open_ else open_[0]

    mind = _choosing(model, ELDEST, choose)
    for _ in range(weak_at + 1):
        model.step()
    eldest = model.households[0].members[ELDEST]
    assert eldest.phys.work_capacity <= params.time_use.subsistence_min_capacity
    last = mind.uses[-1]
    assert last.percept.step == weak_at
    assert TriggerKind.OPTIONS in {t.kind for t in last.triggers}
    assert last.presented.options == (TimeUseOption.STUDY,)
    assert (eldest.econ.status, eldest.econ.hours) == (Status.STUDENT, 0.0)
