"""``RuleMind`` : l'esprit à règles témoin (ODD v2 SM21 ; v1.0 SM6, SM10 ; J57, J67, J70).

Le satisficing de l'ODD v1.0 derrière l'interface ``Mind.deliberate()`` : mêmes situations,
mêmes actions typées que ``LLMMind`` (règle dure 2), rendues dans un plan compilé à une seule
règle (SM16). Le témoin délibère quand le monde le lui demande (SM6.3), chaque mois en régime
``monthly``, aux déclencheurs en régime ``on_trigger`` ; il ne lit ni les déclencheurs ni le plan
en vigueur, qui est sa décision précédente dans le domaine (J71).

Dans chaque domaine, il parcourt la liste que le monde lui présente, statu quo en tête, et y
prend la première option qui satisfait tous ses critères (``satisficing`` ; J88) :

- **Usage du temps** (TEMPS 1.5, avant la demande) : le membre choisit une option par satisficing
  sur ses critères d'études, de ration et de santé (``domains.time_use_problem`` ; J79).
- **Demande** (TEMPS 1.5) : le membre choisit un niveau ℓ ∈ {sub, norm, asp} par satisficing
  sur ses critères de besoin et de retenue (``domains.demand_problem``), et l'émet pour ALIM et
  AUTRES (J67 (2)).
- **Soins** (TEMPS 1.5, après la demande) : le malade majeur, ou le chef pour un mineur malade,
  choisit de se soigner ou de reporter, par satisficing sur la santé projetée du malade et la
  retenue (``domains.care_problem`` ; J80).
- **Allocation** (TEMPS 2, le chef) : le chef choisit une des options de référence présentées
  (gabarits G1–G6), sur les projections que le monde a mises dans sa situation
  (``domains.allocation_problem`` ; J85), et émet sa structure en accordant à chaque membre le
  niveau qu'il a demandé : son action est toujours recevable (J69 (3)).
- **Inscription** (fin du TEMPS 2, le mois qui précède la rentrée, le chef) : pour chaque membre
  concerné, le chef l'inscrit si l'allocation du mois couvrirait assez ses frais
  (``domains.enrollment_problem`` ; J87).

État propre au témoin, que le monde ne lit pas (règle dure 7) : ses aspirations ``A_k``, fixes
en V1 (J41). Il ne tire rien au hasard et ne tient pas de statu quo : l'ordre et la longueur de
la liste, comme le statu quo, lui viennent du monde (J88). Ce qui explique une décision (SM6, 6.
de la v1.0) n'est pas gardé : il part, à chaque délibération, dans le collecteur de traces
injecté à la construction (``minds.traces``, J72 (2)).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import assert_never, final

from family_abm.baseline import domains
from family_abm.baseline.satisficing import Decision, DecisionProblem, satisfice
from family_abm.config.schemas import Anchor, SimulationConfig
from family_abm.core.curves import piecewise_linear
from family_abm.core.types import MindKind, NeedKind
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.minds.traces import JsonValue, MindTrace, TraceSink
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    EnrollmentAction,
    MemberGrant,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan


@dataclass(frozen=True, slots=True)
class RuleMindSettings:
    """Préférences du témoin, seules lues dans la configuration (J72 (4)) : celles du chef
    (``household.allocation`` : ordre des critères, tolérance de dette, seuil du coussin) et la
    retenue θ_ret par âge (``profile_schedule.restraint`` ; ``WITNESS_PREFERENCES``, J88). Les
    faits du monde (φ_sub, α_asp, taux, m, ρ_x, s_res, coussin de trésorerie, options de
    référence et leurs projections) lui parviennent par la situation, comme à ``LLMMind`` ; ses
    aspirations A_k, par son constructeur. β, δ et ς, préférences du témoin eux aussi, sont
    inactifs en V1 et ne sont pas lus."""

    allocation: domains.HeadPreferences
    restraint: tuple[Anchor, ...]  # θ_ret : ancres (âge en années, valeur), interpolées (SM1)

    @classmethod
    def from_config(cls, config: SimulationConfig) -> "RuleMindSettings":
        return cls(
            domains.HeadPreferences.from_settings(config.household.allocation),
            config.profile_schedule.restraint.anchors,
        )

    def restraint_at(self, age_years: float) -> float | None:
        """θ_ret à un âge ; None avant sa première ancre (pas de C_retenue, J53)."""
        return piecewise_linear(self.restraint, age_years)


@final
class RuleMind(Mind):
    """Esprit témoin d'une personne : satisficing de l'ODD v1.0 (SM21)."""

    def __init__(
        self,
        *,
        aspiration: Mapping[NeedKind, float],
        settings: RuleMindSettings,
        trace_sink: TraceSink,
    ) -> None:
        self._settings = settings
        self._trace_sink = trace_sink  # collecteur du modèle (J72 (2))
        self.aspiration: dict[NeedKind, float] = dict(aspiration)  # A_k = A₀(âge initial), J41

    async def deliberate(self, situation: Situation) -> Plan:
        """Résout le domaine de la situation par satisficing, en inscrit la trace dans le
        collecteur, et rend un plan dont l'action est ``time_use``, ``demand``, ``care``,
        ``allocate`` ou ``enrollment``. Coroutine sans attente (J95 (1)) : lancées ensemble,
        les délibérations du témoin se font dans l'ordre des requêtes.

        Référence : ODD v2 SM21, SM16 ; v1.0 SM6, SM10.
        """
        match situation:
            case TimeUseSituation():
                return Plan(action=self._time_use(situation))
            case DemandSituation():
                return Plan(action=self._demand(situation))
            case CareSituation():
                return Plan(action=self._care(situation))
            case AllocationSituation():
                return Plan(action=self._allocate(situation))
            case EnrollmentSituation():
                return Plan(action=self._enroll(situation))
            case unreachable:
                assert_never(unreachable)

    def _time_use(self, situation: TimeUseSituation) -> TimeUseAction:
        problem = domains.time_use_problem(
            situation.percept,
            situation.presented.options,
            aspiration=self.aspiration,
            menu=situation.menu,
            pooling=situation.pooling,
            household_requirements=situation.household_requirements,
            reference_health=situation.reference_health,
        )
        option = self._decide(problem, situation).choice
        return TimeUseAction(kind="time_use", option=option)

    def _demand(self, situation: DemandSituation) -> DemandAction:
        problem = domains.demand_problem(
            situation.percept,
            situation.presented.options,
            aspiration=self.aspiration,
            restraint=self._settings.restraint_at(situation.percept.age_years),
            n_members=situation.household_size,
            menu=situation.menu,
        )
        level = self._decide(problem, situation).choice
        return DemandAction(kind="demand", food=level, other=level)

    def _care(self, situation: CareSituation) -> CareAction:
        problem = domains.care_problem(
            situation.percept,
            situation.presented.options,
            aspiration=self.aspiration,
            restraint=self._settings.restraint_at(situation.percept.age_years),
            n_members=situation.household_size,
            menu=situation.menu,
        )
        option = self._decide(problem, situation).choice
        return CareAction(kind="care", member=situation.member, option=option)

    def _allocate(self, situation: AllocationSituation) -> AllocationAction:
        problem = domains.allocation_problem(
            situation.outlooks,
            where=f"{situation.percept.person_id} au pas {situation.percept.step}",
            head_aspiration=self.aspiration,
            preferences=self._settings.allocation,
        )
        structure = self._decide(problem, situation).choice.structure
        granted = tuple(
            MemberGrant(member=r.person_id, food=r.action.food, other=r.action.other)
            for r in situation.view.requests
        )
        return AllocationAction(kind="allocate", granted=granted, structure=structure)

    def _enroll(self, situation: EnrollmentSituation) -> EnrollmentAction:
        problem = domains.enrollment_problem(
            situation.menu, situation.presented.options, aspiration=self.aspiration
        )
        option = self._decide(problem, situation).choice
        return EnrollmentAction(kind="enrollment", member=situation.member, option=option)

    def _decide[T](self, problem: DecisionProblem[T], situation: Situation) -> Decision[T]:
        """Satisficing sur l'horizon du décideur ; la trace part dans le collecteur."""
        decision = satisfice(problem, situation.horizon)
        percept = situation.percept
        self._trace_sink(
            MindTrace(
                step=percept.step,
                person_id=percept.person_id,
                domain=problem.domain,
                member=situation.member,
                mind_kind=MindKind.RULE,
                label=decision.label,
                reason=decision.reason,
                detail=_detail(problem, situation, decision),
            )
        )
        return decision


def _detail[T](
    problem: DecisionProblem[T], situation: Situation, decision: Decision[T]
) -> dict[str, JsonValue]:
    """Ce qui explique une décision du témoin (v1.0 SM6, 6.) : liste présentée par le monde,
    statu quo, horizon, critères dans l'ordre de priorité avec leurs seuils, et chaque candidat
    évalué, dans l'ordre, avec ses valeurs et les critères passés."""
    return {
        "presented": tuple(str(option) for option in situation.presented.options),
        "status_quo": tuple(str(option) for option in situation.presented.status_quo),
        "horizon": situation.horizon,
        "criteria": tuple(
            {"name": c.name, "threshold": c.threshold, "at_most": c.at_most}
            for c in problem.criteria
        ),
        "evaluated": tuple(
            {"label": e.label, "values": e.values, "passed": e.passed} for e in decision.evaluated
        ),
    }
