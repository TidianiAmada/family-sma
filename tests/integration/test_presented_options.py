"""Liste présentée et choix obligatoire dans le foyer stylisé (ODD v2 SM13, SM21 ; J82 (2), J88 ;
T-124).

Critères d'acceptation :
- le monde présente à chaque délibération, quel que soit l'esprit, la liste que donne
  ``world.presentation.present`` sous les bornes K et ι du délibérant à son âge, tirée dans un
  générateur propre à (pas, domaine, membre concerné) du flux ``attention`` de sa personne ;
- le statu quo, en tête, est un fait du monde : l'option courante pour l'usage du temps,
  l'inscription actuelle, la dernière action exécutée sinon (demande, soins du même malade
  d'un épisode à l'autre, allocation si sa structure est une option de référence) ;
- deux esprits différents reçoivent, à graine égale, les mêmes listes au premier pas ;
- une option possible mais non présentée est refusée dans chaque domaine (choix de l'auteur,
  J88) ; seule la structure d'une allocation reste libre dans les bras B et C de M2
  (``choice_set: free``).
"""

from collections.abc import Callable, Sequence
from typing import Any

import pytest
from tests.conftest import CONFIG_DIR, REFERENCE_STRUCTURES

from family_abm.agents.household import HouseholdAgent, occupation_of
from family_abm.agents.person import PersonAgent
from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import PersonId
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.model.deliberation import (
    DeliberationRequest,
    Resolver,
    is_presented,
    resolve_together,
)
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    AllocationAction,
    AnyAction,
    CareAction,
    CareOption,
    DemandAction,
    DemandLevel,
    EducationOwnTier,
    EnrollmentAction,
    EnrollmentOption,
    MemberGrant,
    TieredStructure,
    TimeUseAction,
    TimeUseOption,
)
from family_abm.protocol.plans import Plan
from family_abm.world import environment, needs, presentation
from family_abm.world.presentation import Attention, Presentation, present

FATHER, MOTHER, CHILD = 0, 1, 4  # positions dans le foyer stylisé (§5.1)
SUB, NORM, ASP = DemandLevel
DECISION = 8  # septembre de la première année : décisions d'inscription (J87)
ONE_OPTION = {"profile_schedule.max_alternatives.anchors": [[0, 1]]}  # K = 1 à tout âge
TWO_OPTIONS = {"profile_schedule.max_alternatives.anchors": [[0, 2]]}  # K = 2 à tout âge
FREE_STRUCTURE = TieredStructure(
    tiering="tiers",
    education=EducationOwnTier(placement="own_tier", priority="eldest_first", borrow=True),
    extra_repayment=True,
    savings_reserve=True,
)  # aucune option de référence n'a cette structure


def _person(household: HouseholdAgent, person_id: PersonId) -> PersonAgent:
    return next(p for p in household.members if p.person_id == person_id)


def _fall_sick(person: PersonAgent) -> None:
    person.phys.sick, person.phys.severity = True, 0.5


def _recording(
    seen: list[DeliberationRequest],
    replace: Callable[[Situation], AnyAction | None] = lambda _situation: None,
    observe: Callable[[DeliberationRequest], None] = lambda _request: None,
) -> Resolver:
    """Résolveur du modèle qui garde les requêtes, les montre à ``observe`` avant toute
    exécution de la sous-phase, et remplace, quand ``replace`` rend une action, le plan de
    l'esprit par cette action."""

    async def resolve(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        for request in requests:
            observe(request)
        seen.extend(requests)
        plans = await resolve_together(requests)
        replaced = [replace(request.situation) for request in requests]
        return [
            plan if action is None else Plan(action=action)
            for plan, action in zip(plans, replaced, strict=True)
        ]

    return resolve


# --- la liste que le monde tire


def _time_use_before(person: PersonAgent, config: SimulationConfig) -> Any:
    """Usage du temps : options ouvertes et option courante, lues sur l'état du délibérant avant
    l'exécution, sans passer par la situation ni par le foyer."""
    occupation = occupation_of(person)
    options = environment.time_use_options(
        occupation,
        age_years=person.age_years,
        work_capacity=person.phys.work_capacity,
        params=config.economic_params,
    )
    current = environment.current_time_use(occupation, config.economic_params.time_use)
    return options, presentation.LEAST_EFFORT, () if current is None else (current,)


def _catalogue(situation: Situation) -> Any:
    """Catalogue du domaine, options les plus gratifiantes et statu quo attendus, établis sans
    passer par le foyer ; None : statu quo suivi par le test (dernière action exécutée)."""
    match situation:
        case EnrollmentSituation():
            enrolled = situation.menu.entry.enrolled
            current = EnrollmentOption.ENROLL if enrolled else EnrollmentOption.NOT_ENROLL
            return tuple(EnrollmentOption), presentation.AT_SCHOOL, (current,)
        case AllocationSituation():
            borrowing = [
                option_id
                for option_id, structure in REFERENCE_STRUCTURES.items()
                if presentation.borrows_for_education(structure)
            ]
            return tuple(REFERENCE_STRUCTURES), borrowing, None
        case CareSituation():
            return tuple(CareOption), presentation.TREATED, None
        case DemandSituation():
            return tuple(DemandLevel), presentation.HIGHEST_DEMAND, None
    raise AssertionError(situation)


@pytest.mark.parametrize("mind", [None, "first"], ids=["témoin", "premier présenté"])
def test_the_world_draws_each_list_under_the_bounds_of_the_decider(
    baseline_config: SimulationConfig, mind: str | None
) -> None:
    """24 mois, la mère et l'enfant malades au départ, sous le témoin ou sous un autre esprit :
    chaque liste est celle que ``present`` tire avec K et ι du délibérant à son âge, dans le
    générateur de (pas, domaine, membre concerné). Le statu quo est l'état du membre, lu avant
    l'exécution, pour l'usage du temps et l'inscription ; la dernière action exécutée sinon, que
    le test suit lui-même à partir des plans adoptés (régime ``monthly`` : un plan délibéré
    chaque mois)."""
    seen: list[DeliberationRequest] = []
    config = baseline_config
    before: dict[int, Any] = {}

    def snapshot(request: DeliberationRequest) -> None:
        if isinstance(request.situation, TimeUseSituation):
            person = _person(household, request.key.decider)
            before[id(request)] = _time_use_before(person, config)

    model = FamilyModel(config, resolver=_recording(seen, observe=snapshot))
    household = model.households[0]
    if mind is not None:
        for member in household.members:
            member.mind = _FirstPresented()
    for position in (MOTHER, CHILD):
        _fall_sick(household.members[position])
    last: dict[tuple[str, PersonId], tuple[str, ...]] = {}
    checked: set[str] = set()
    sizes: set[int] = set()
    for _ in range(24):
        start = len(seen)
        model.step()
        for request in seen[start:]:
            situation = request.situation
            person = _person(household, request.key.decider)
            if isinstance(situation, TimeUseSituation):
                catalogue, gratifying, status_quo = before[id(request)]
            else:
                catalogue, gratifying, status_quo = _catalogue(situation)
            domain = request.key.domain.value
            if status_quo is None:
                status_quo = last.get((domain, request.key.member), ())
                if isinstance(situation, DemandSituation) and not status_quo:
                    status_quo = presentation.INITIAL_DEMAND
            # recalculé sur l'état d'après le pas : le profil n'a pas changé depuis la décision
            # (il change à l'étape 0.1 du pas suivant), ni le générateur, propre à la décision
            attention = Attention(
                person.profile["max_alternatives"] or 0.0, person.profile["impulsivity"] or 0.0
            )
            expected = present(
                catalogue,
                status_quo=status_quo,
                most_gratifying=gratifying,
                attention=attention,
                rng=person.streams.for_use(
                    "attention", situation.percept.step, domain, request.key.member
                ),
            )
            assert situation.presented == expected, (request.key, situation.percept.step)
            assert _offered(situation) == expected.options  # menus et projections restreints
            checked.add(domain)
            sizes.add(len(expected.options))
        for request, adopted in _adopted(household, seen[start:]):
            last[request.key.domain.value, request.key.member] = adopted
    assert checked == {"time_use", "demand", "care", "allocation", "enrollment"}
    assert {1, 5} <= sizes  # du bébé (K = 1) au chef (K = 5, quatorze options)


def _offered(situation: Situation) -> tuple[object, ...]:
    """Options que chiffrent le menu ou les projections de la situation, dans leur ordre."""
    match situation:
        case TimeUseSituation() | CareSituation():
            return tuple(entry.option for entry in situation.menu.entries)
        case DemandSituation():
            assert list(situation.menu.factors) == list(situation.menu.amounts)
            return tuple(situation.menu.factors)
        case AllocationSituation():
            return tuple(outlook.option_id for outlook in situation.outlooks)
        case EnrollmentSituation():
            return situation.presented.options  # le menu porte les élèves, pas les options
    raise AssertionError(situation)


def _adopted(
    household: HouseholdAgent, requests: Sequence[DeliberationRequest]
) -> list[tuple[DeliberationRequest, tuple[str, ...]]]:
    """Action exécutée de chaque requête du pas, lue dans le plan adopté, sous la forme du statu
    quo qu'elle donnera."""
    adopted = []
    for request in requests:
        action = household.standing_plans[request.key].plan.action
        match action:
            case DemandAction():
                adopted.append((request, (action.food, action.other)))
            case CareAction():
                adopted.append((request, (action.option,)))
            case AllocationAction():
                same = [i for i, s in REFERENCE_STRUCTURES.items() if s == action.structure]
                adopted.append((request, tuple(same)))
    return adopted


class _FirstPresented(Mind):
    """Un autre esprit, sans tirage : la première option présentée, toute structure libre
    exceptée ; l'allocation accorde à chacun ce qu'il a demandé."""

    async def deliberate(self, situation: Situation) -> Plan:
        return Plan(action=_first(situation))


def _first(situation: Situation) -> AnyAction:
    match situation:
        case TimeUseSituation():
            return TimeUseAction(kind="time_use", option=situation.presented.options[0])
        case DemandSituation():
            level = situation.presented.options[0]
            return DemandAction(kind="demand", food=level, other=level)
        case CareSituation():
            option = situation.presented.options[0]
            return CareAction(kind="care", member=situation.member, option=option)
        case EnrollmentSituation():
            option = situation.presented.options[0]
            return EnrollmentAction(kind="enrollment", member=situation.member, option=option)
        case AllocationSituation():
            grants = tuple(
                MemberGrant(member=r.person_id, food=r.action.food, other=r.action.other)
                for r in situation.view.requests
            )
            structure = REFERENCE_STRUCTURES[situation.presented.options[0]]
            return AllocationAction(kind="allocate", granted=grants, structure=structure)
    raise AssertionError(situation)


def _first_step_lists(
    config: SimulationConfig, mind: Mind | None
) -> list[tuple[object, Presentation[Any]]]:
    seen: list[DeliberationRequest] = []
    model = FamilyModel(config, resolver=_recording(seen))
    if mind is not None:
        for person in model.households[0].members:
            person.mind = mind
    model.step()
    return [(request.key, request.situation.presented) for request in seen]


def test_two_minds_receive_the_same_lists(baseline_config: SimulationConfig) -> None:
    """Au premier pas, rien de ce qu'un esprit a décidé n'entre encore dans le statu quo : le
    témoin et un autre esprit reçoivent, à graine égale, les mêmes listes (J82 (2))."""
    witness = _first_step_lists(baseline_config, None)
    other = _first_step_lists(baseline_config, _FirstPresented())
    assert witness == other and len(witness) > 6


# --- le statu quo


def test_the_status_quo_of_care_spans_the_episodes_of_the_patient(
    baseline_config: SimulationConfig,
) -> None:
    """Le chef reporte les soins de l'enfant ; guéri au pas suivant, puis de nouveau malade, il
    reçoit ce report comme statu quo (J80 ⚑ (g), réglé par J88)."""
    seen: list[DeliberationRequest] = []

    def postpone(situation: Situation) -> AnyAction | None:
        if isinstance(situation, CareSituation):
            return CareAction(kind="care", member=situation.member, option=CareOption.POSTPONE)
        return None

    model = FamilyModel(baseline_config, resolver=_recording(seen, postpone))
    child = model.households[0].members[CHILD]
    _fall_sick(child)
    model.step()
    child.phys.sick = False
    model.step()
    _fall_sick(child)
    model.step()
    cares = [r.situation for r in seen if isinstance(r.situation, CareSituation)]
    assert [s.percept.step for s in cares] == [0, 2]
    assert [s.presented.status_quo for s in cares] == [(), (CareOption.POSTPONE,)]
    assert cares[1].presented.options[0] is CareOption.POSTPONE


def test_a_free_structure_leaves_the_head_without_status_quo() -> None:
    """Bras B et C de M2 : le chef peut allouer une structure qui n'est pas une option de
    référence ; acceptée, elle ne donne pas de statu quo à la délibération suivante, et K
    options lui sont présentées (⚑ J88)."""
    config = load_config(CONFIG_DIR, TWO_OPTIONS | {"household.allocation.choice_set": "free"})
    seen: list[DeliberationRequest] = []

    def free(situation: Situation) -> AnyAction | None:
        if isinstance(situation, AllocationSituation):
            granted = _first(situation)
            assert isinstance(granted, AllocationAction)
            return granted.model_copy(update={"structure": FREE_STRUCTURE})
        return None

    model = FamilyModel(config, resolver=_recording(seen, free))
    for _ in range(2):
        model.step()
    allocations = [r.situation for r in seen if isinstance(r.situation, AllocationSituation)]
    assert [s.free_structure for s in allocations] == [True, True]
    assert [len(s.presented.options) for s in allocations] == [2, 2]
    assert [s.presented.status_quo for s in allocations] == [(), ()]
    head = model.households[0].state.head_id
    executed = model.households[0].last_actions[allocations[0].domain, head]
    assert isinstance(executed, AllocationAction) and executed.structure == FREE_STRUCTURE


# --- choix obligatoire dans la liste présentée (J88)


def _unpresented(situation: Situation) -> AnyAction | None:
    """Une option que le monde autorise mais qui n'est pas présentée : le père, occupé à plein
    temps, se repose ; un niveau de demande, des soins, une inscription ou une option de
    référence hors de la liste."""
    shown = situation.presented.options
    match situation:
        case TimeUseSituation() if situation.menu.current is TimeUseOption.FULL:
            assert TimeUseOption.REST not in shown
            return TimeUseAction(kind="time_use", option=TimeUseOption.REST)
        case DemandSituation():
            level = next(level for level in DemandLevel if level not in shown)
            return DemandAction(kind="demand", food=level, other=level)
        case CareSituation():
            option = next(option for option in CareOption if option not in shown)
            return CareAction(kind="care", member=situation.member, option=option)
        case EnrollmentSituation():
            option = next(option for option in EnrollmentOption if option not in shown)
            return EnrollmentAction(kind="enrollment", member=situation.member, option=option)
        case AllocationSituation():
            granted = _first(situation)
            other = next(i for i in REFERENCE_STRUCTURES if i not in shown)
            assert isinstance(granted, AllocationAction)
            return granted.model_copy(update={"structure": REFERENCE_STRUCTURES[other]})
    return None


@pytest.mark.parametrize(
    ("kind", "steps", "action_kind"),
    [
        (TimeUseSituation, 1, "time_use"),
        (DemandSituation, 1, "demand"),
        (CareSituation, 1, "care"),
        (AllocationSituation, 1, "allocate"),
        (EnrollmentSituation, DECISION + 1, "enrollment"),
    ],
)
def test_an_option_outside_the_list_is_refused_in_every_domain(
    kind: type[Situation], steps: int, action_kind: str
) -> None:
    """K = 1 à tout âge : une seule option présentée, le statu quo s'il y en a un. Choisir une
    autre option, que le monde autoriserait, est une erreur dure en phase 1 ; l'action refusée
    n'est pas exécutée."""
    config = load_config(CONFIG_DIR, ONE_OPTION | {"household.allocation.choice_set": "reference"})
    refused: list[AnyAction] = []

    def outside(situation: Situation) -> AnyAction | None:
        if not isinstance(situation, kind):
            return None
        action = _unpresented(situation)
        if isinstance(situation, TimeUseSituation) and action is not None:
            person = _person(model.households[0], situation.percept.person_id)
            assert TimeUseOption.REST in environment.time_use_options(
                occupation_of(person),
                age_years=person.age_years,
                work_capacity=situation.menu.work_capacity,
                params=config.economic_params,
            )  # une option que le monde autorise
        if action is not None:
            refused.append(action)
        return action

    model = FamilyModel(config, resolver=_recording([], outside))
    _fall_sick(model.households[0].members[CHILD])
    expected = f'choisit hors de la liste présentée .*"kind":"{action_kind}"'
    with pytest.raises(DecisionError, match=expected):
        for _ in range(steps):
            model.step()
    executed = model.households[0].last_actions.values()
    assert refused and not any(action in executed for action in refused)


def test_both_levels_of_a_demand_must_be_presented(baseline_config: SimulationConfig) -> None:
    """Une demande porte deux niveaux, ALIM et AUTRES : chacun doit être présenté."""
    model = FamilyModel(baseline_config, resolver=_recording([]))
    model.step()
    person = model.households[0].members[FATHER]
    percept = person.percept
    assert percept is not None
    situation = DemandSituation(
        percept,
        person.horizon,
        Presentation((NORM, SUB), (NORM,)),
        6,
        needs.level_menu(percept.requirements, baseline_config.needs, (NORM, SUB)),
        (),
        None,
    )
    assert is_presented(situation, DemandAction(kind="demand", food=SUB, other=NORM))
    assert not is_presented(situation, DemandAction(kind="demand", food=NORM, other=ASP))
    assert not is_presented(situation, DemandAction(kind="demand", food=ASP, other=NORM))
    wrong_domain = CareAction(kind="care", member=person.person_id, option=CareOption.SEEK)
    with pytest.raises(DecisionError, match="domaine demand et action du domaine care"):
        is_presented(situation, wrong_domain)


def test_the_same_choices_inside_the_list_are_accepted() -> None:
    """Témoin du test précédent : la première option présentée est acceptée partout."""
    config = load_config(CONFIG_DIR, ONE_OPTION | {"household.allocation.choice_set": "reference"})
    model = FamilyModel(config, resolver=_recording([], _first))
    _fall_sick(model.households[0].members[CHILD])
    for _ in range(DECISION + 1):
        model.step()
    assert model.step_index == DECISION + 1
