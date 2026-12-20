"""Déclencheurs de délibération (ODD v2 SM6.3 ; J71 ; T-114).

Critères d'acceptation :
- sans plan en vigueur, seul ``no_plan`` ; avec un plan, aucun déclencheur tant que le contexte
  est inchangé et l'échéance non atteinte ;
- chaque changement d'état d'un membre depuis l'adoption (maladie ou gravité, statut,
  couverture serrée, niveaux demandés, options d'usage du temps ouvertes) déclenche, en nommant
  le membre, dans l'ordre de SM6.3 ;
- un état durablement différent de la norme ne déclenche pas s'il était connu à l'adoption ;
- un contexte dont les membres ont changé est un cas non défini (D-24) ;
- le régime est une clé de configuration fermée et obligatoire ; ``on_trigger`` exige R actif.
"""

from dataclasses import replace

import pydantic
import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.config.schemas import DeliberationSettings, SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DeliberationRegime, NeedKind, Sector, Status, q
from family_abm.protocol.actions import DemandAction, DemandLevel, TimeUseOption
from family_abm.protocol.plans import Plan, Trigger, TriggerKind
from family_abm.world.perception import Percept
from family_abm.world.triggers import (
    EXPIRED,
    NO_PLAN,
    MemberState,
    StandingPlan,
    TriggerSettings,
    delivered,
    detect,
)

MONTHLY, ON_TRIGGER = DeliberationRegime.MONTHLY, DeliberationRegime.ON_TRIGGER
SUB, NORM, ASP = DemandLevel.SUB, DemandLevel.NORM, DemandLevel.ASP
A, B = "h0000-p0", "h0000-p1"


def _demand(level: DemandLevel) -> DemandAction:
    return DemandAction(kind="demand", food=level, other=level)


PLAN = Plan(action=_demand(NORM))


def _state(
    person: str = A,
    *,
    sick: bool = False,
    severity: float = 0.0,
    status: Status = Status.EMPLOYED,
    tight: bool = False,
    demand: DemandAction | None = None,
    options: tuple[TimeUseOption, ...] | None = None,
) -> MemberState:
    return MemberState(person, sick, severity, status, tight, demand, options)


SEARCHING = (TimeUseOption.SEARCH, TimeUseOption.INACTIVE, TimeUseOption.SUBSISTENCE)


def _standing(
    context: tuple[MemberState, ...], *, adopted_at: int = 0, expires_at: int = 10**6
) -> StandingPlan:
    return StandingPlan(PLAN, adopted_at, expires_at, context, (NO_PLAN,))


# --- détection


def test_without_a_plan_only_no_plan() -> None:
    assert detect(None, (_state(),), 0) == (Trigger(kind=TriggerKind.NO_PLAN),)


def test_an_unchanged_context_before_expiry_keeps_the_plan() -> None:
    context = (_state(), _state(B, demand=_demand(NORM)))
    assert detect(_standing(context, expires_at=4), context, 3) == ()


def test_the_plan_expires_at_its_expiry_step() -> None:
    context = (_state(),)
    standing = _standing(context, adopted_at=2, expires_at=5)
    assert detect(standing, context, 4) == ()
    assert detect(standing, context, 5) == (Trigger(kind=TriggerKind.EXPIRED),)
    assert detect(standing, context, 6) == (EXPIRED,)


@pytest.mark.parametrize(
    ("changes", "kind"),
    [
        ({"sick": True, "severity": 0.4}, TriggerKind.HEALTH),
        ({"status": Status.UNEMPLOYED}, TriggerKind.STATUS),
        ({"status": Status.RETIRED}, TriggerKind.STATUS),
        ({"coverage_tight": True}, TriggerKind.COVERAGE),
        ({"demand": _demand(SUB)}, TriggerKind.DEMAND),
        # capacité de travail passée sous le seuil : le travail de subsistance se ferme (J79)
        ({"options": SEARCHING[:2]}, TriggerKind.OPTIONS),
    ],
)
def test_each_change_of_a_member_state_triggers_naming_the_member(
    changes: dict[str, object], kind: TriggerKind
) -> None:
    before = (_state(), _state(B, demand=_demand(NORM), options=SEARCHING))
    now = (before[0], replace(before[1], **changes))  # type: ignore[arg-type]
    assert detect(_standing(before), now, 1) == (Trigger(kind=kind, member=B),)


def test_changes_go_back_and_forth() -> None:
    """Une fin d'épisode, une couverture qui remonte, déclenchent aussi."""
    before = (_state(sick=True, severity=0.5, tight=True),)
    now = (_state(sick=False, tight=False),)
    kinds = [t.kind for t in detect(_standing(before), now, 1)]
    assert kinds == [TriggerKind.HEALTH, TriggerKind.COVERAGE]


def test_a_quick_relapse_triggers_through_its_severity() -> None:
    """Guérison en 1.2 puis nouvel épisode en 0.2 du pas suivant : le membre est perçu malade
    aux deux pas, mais la gravité a changé (revue T-114)."""
    before = (_state(sick=True, severity=0.5),)
    now = (_state(sick=True, severity=0.8),)
    assert detect(_standing(before), now, 1) == (Trigger(kind=TriggerKind.HEALTH, member=A),)


def test_a_state_known_at_adoption_does_not_trigger_again() -> None:
    """La part servie restée basse, connue à l'adoption, ne fait pas délibérer chaque mois."""
    context = (_state(sick=True, severity=0.5, tight=True, status=Status.UNEMPLOYED),)
    assert detect(_standing(context), context, 7) == ()


def test_triggers_come_in_the_order_of_sm6_3() -> None:
    before = (_state(), _state(B, demand=_demand(NORM), options=SEARCHING))
    now = (
        _state(sick=True, severity=0.3, tight=True),
        _state(B, status=Status.UNEMPLOYED, demand=_demand(ASP), options=SEARCHING[:2]),
    )
    found = detect(_standing(before, expires_at=1), now, 1)
    assert [(t.kind, t.member) for t in found] == [
        (TriggerKind.EXPIRED, None),
        (TriggerKind.HEALTH, A),
        (TriggerKind.COVERAGE, A),
        (TriggerKind.STATUS, B),
        (TriggerKind.DEMAND, B),
        (TriggerKind.OPTIONS, B),
    ]


def test_a_changed_composition_is_undefined() -> None:
    with pytest.raises(DecisionError, match="D-24"):
        detect(_standing((_state(),)), (_state(), _state(B)), 1)


def _states(person: str) -> st.SearchStrategy[MemberState]:
    return st.builds(
        MemberState,
        person_id=st.just(person),
        sick=st.booleans(),
        severity=st.sampled_from([0.0, 0.3, 0.8]),
        status=st.sampled_from(list(Status)),
        coverage_tight=st.booleans(),
        demand=st.one_of(st.none(), st.sampled_from([_demand(level) for level in DemandLevel])),
        options=st.one_of(st.none(), st.sampled_from([SEARCHING, SEARCHING[:2]])),
    )


@given(
    then=st.tuples(_states(A), _states(B)),
    now=st.tuples(_states(A), _states(B)),
    expires_at=st.integers(1, 30),
    step=st.integers(1, 30),
)
def test_no_trigger_iff_same_states_and_not_expired(
    then: tuple[MemberState, ...], now: tuple[MemberState, ...], expires_at: int, step: int
) -> None:
    """Propriété : le plan s'applique sans délibération si et seulement si l'état de chaque
    membre est celui de l'adoption et l'échéance n'est pas atteinte ; les déclencheurs d'état
    viennent membre par membre, dans l'ordre du foyer."""
    found = detect(_standing(then, expires_at=expires_at), now, step)
    expired = step >= expires_at
    assert (found == ()) == (then == now and not expired)
    assert (EXPIRED in found) == expired
    members = [t.member for t in found if t.member is not None]
    assert members == sorted(members)  # A avant B
    assert {t.member for t in found if t.member is not None} == {
        b.person_id for a, b in zip(then, now, strict=True) if a != b
    }


# --- état d'un membre lu dans sa perception


def _percept(ratio: float, *, sick: bool = False, severity: float = 0.0) -> Percept:
    return Percept(
        step=3,
        person_id=A,
        age_years=40.0,
        is_head=True,
        status=Status.EMPLOYED,
        sector=Sector.INFORMAL,
        educ_years=6.0,
        enrolled=False,
        health=1.0,
        sick=sick,
        severity=severity,
        work_capacity=1.0,
        purse=q(0),
        personal_debt=q(0),
        ration_ratio=ratio,
        requirements={NeedKind.FOOD: q(1)},
        price_index=1.0,
        budget=q(0),
        budget_tight=None,
        household_debt=q(0),
    )


@pytest.mark.parametrize(("ratio", "tight"), [(0.89, True), (0.9, False), (1.0, False)])
def test_coverage_is_tight_strictly_below_the_perception_threshold(
    ratio: float, tight: bool
) -> None:
    """Même seuil et même sens que le signal « serré » de SM5 (``< seuil``), appliqués à la part
    servie du membre (J71 (C))."""
    state = MemberState.of(_percept(ratio, sick=True, severity=0.6), 0.9, _demand(SUB))
    assert (state.person_id, state.sick, state.severity) == (A, True, 0.6)
    assert state.status is Status.EMPLOYED
    assert state.coverage_tight is tight and state.demand == _demand(SUB)


# --- configuration


def test_settings_follow_the_configuration(baseline_config: SimulationConfig) -> None:
    settings = TriggerSettings.from_config(baseline_config)
    assert settings.regime is MONTHLY  # run de référence (J71)
    perception = baseline_config.profile_schedule.perception
    assert settings.tight_coverage_threshold == perception.tight_coverage_threshold


def test_the_regime_is_a_closed_and_required_configuration_key() -> None:
    assert SimulationConfig.model_fields["deliberation"].is_required()
    assert DeliberationSettings(regime="on_trigger").regime is ON_TRIGGER  # type: ignore[arg-type]
    with pytest.raises(pydantic.ValidationError):
        DeliberationSettings(regime="weekly")  # type: ignore[arg-type]


def test_on_trigger_requires_an_active_reconsideration_period(
    baseline_config: SimulationConfig,
) -> None:
    """J71 : l'échéance en régime on_trigger est R, qui doit être actif dans la version simulée ;
    l'erreur vient au chargement de la configuration, avant toute délibération."""
    data = baseline_config.model_dump()
    data["deliberation"]["regime"] = "on_trigger"
    assert SimulationConfig.model_validate(data).deliberation.regime is ON_TRIGGER
    data["profile_schedule"]["reconsideration_period"]["active_since"] = "v2"
    with pytest.raises(pydantic.ValidationError, match="reconsideration_period actif depuis v2"):
        SimulationConfig.model_validate(data)
    data["deliberation"]["regime"] = "monthly"  # rien n'est tiré : R peut être inactif
    assert SimulationConfig.model_validate(data).deliberation.regime is MONTHLY


# --- déclencheurs remis à l'esprit (J72 (3))

HEALTH, STATUS = TriggerKind.HEALTH, TriggerKind.STATUS
COVERAGE, DEMAND, MEMBER = TriggerKind.COVERAGE, TriggerKind.DEMAND, TriggerKind.MEMBER


def test_the_deliberant_receives_only_the_causes_in_its_view() -> None:
    """La santé et le statut d'un autre membre lui parviennent sous le motif ``member``, qui
    nomme le membre sans la cause, une seule fois ; ses propres déclencheurs, l'échéance, la
    couverture serrée et la demande des autres lui parviennent tels quels."""
    found = (
        EXPIRED,
        Trigger(kind=HEALTH, member=A),
        Trigger(kind=STATUS, member=A),
        Trigger(kind=HEALTH, member=B),
        Trigger(kind=STATUS, member=B),
        Trigger(kind=COVERAGE, member=B),
        Trigger(kind=DEMAND, member=B),
    )
    assert delivered(found, A) == (
        EXPIRED,
        Trigger(kind=HEALTH, member=A),
        Trigger(kind=STATUS, member=A),
        Trigger(kind=MEMBER, member=B),
        Trigger(kind=COVERAGE, member=B),
        Trigger(kind=DEMAND, member=B),
    )
    assert delivered((NO_PLAN,), A) == (NO_PLAN,)


MEMBERS = (A, B, "h0000-p2")
_STATES = st.tuples(
    st.booleans(), st.sampled_from([Status.EMPLOYED, Status.UNEMPLOYED]), st.booleans()
)


def _context(states: list[tuple[bool, Status, bool]]) -> tuple[MemberState, ...]:
    return tuple(
        _state(person, sick=sick, severity=0.5 if sick else 0.0, status=status, tight=tight)
        for person, (sick, status, tight) in zip(MEMBERS, states, strict=True)
    )


@given(
    adopted=st.lists(_STATES, min_size=3, max_size=3),
    current=st.lists(_STATES, min_size=3, max_size=3),
    deliberant=st.sampled_from(MEMBERS),
    expired=st.booleans(),
)
def test_delivery_hides_only_the_causes_outside_the_view(
    adopted: list[tuple[bool, Status, bool]],
    current: list[tuple[bool, Status, bool]],
    deliberant: str,
    expired: bool,
) -> None:
    """Sur des contextes quelconques : plus aucune cause hors de la vue ; ``member`` pour un
    autre membre si et seulement si sa santé ou son statut a déclenché, une seule fois ; les
    autres déclencheurs restent tels quels et dans l'ordre ; rien n'est perdu ; remettre deux
    fois ne change rien."""
    standing = _standing(_context(adopted), expires_at=3 if expired else 10**6)
    found = detect(standing, _context(current), 3)
    remitted = delivered(found, deliberant)
    hidden = {HEALTH, STATUS}
    assert not any(t.kind in hidden and t.member != deliberant for t in remitted)
    for member in MEMBERS:
        if member == deliberant:
            continue
        caused = any(t.kind in hidden and t.member == member for t in found)
        assert remitted.count(Trigger(kind=MEMBER, member=member)) == int(caused)
    kept = [t for t in found if not (t.kind in hidden and t.member != deliberant)]
    assert [t for t in remitted if t.kind is not MEMBER] == kept
    assert bool(remitted) == bool(found)
    assert delivered(remitted, deliberant) == remitted


@given(st.lists(st.sampled_from([HEALTH, STATUS, COVERAGE]), max_size=3))
def test_a_member_receives_its_own_demand_triggers_unchanged(kinds: list[TriggerKind]) -> None:
    """Pour sa propre demande, le contexte ne porte que le membre lui-même : rien ne change."""
    found = (EXPIRED, *(Trigger(kind=kind, member=A) for kind in kinds))
    assert delivered(found, A) == found
