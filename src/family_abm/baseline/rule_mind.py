"""``RuleMind`` : l'esprit à règles témoin (ODD v2 SM21 ; v1.0 SM6, SM10 ; J57, J67, J70).

Le satisficing de l'ODD v1.0 derrière l'interface ``Mind.deliberate()`` : mêmes situations,
mêmes actions typées que ``LLMMind`` (règle dure 2), rendues dans un plan compilé à une seule
règle (SM16). Le témoin délibère quand le monde le lui demande (SM6.3), chaque mois en régime
``monthly``, aux déclencheurs en régime ``on_trigger`` ; il ne lit ni les déclencheurs ni le plan
en vigueur, qui est sa décision précédente dans le domaine (J71).

- **Usage du temps** (TEMPS 1.5, avant la demande) : le membre choisit une option parmi celles
  que le monde lui ouvre, par satisficing sur ses critères d'études, de ration et de santé
  (``domains.time_use_problem``) ; son statu quo est l'option courante, fait du monde (J79).
- **Demande** (TEMPS 1.5) : le membre choisit un niveau ℓ ∈ {sub, norm, asp} par satisficing
  sur ses critères de besoin et de retenue (``domains.demand_problem``), et l'émet pour ALIM et
  AUTRES (J67 (2)).
- **Soins** (TEMPS 1.5, après la demande) : le malade majeur, ou le chef pour un mineur malade,
  choisit de se soigner ou de reporter, par satisficing sur la santé projetée du malade et la
  retenue (``domains.care_problem`` ; J80).
- **Allocation** (TEMPS 2, le chef) : le chef choisit un gabarit G1–G6 décliné selon la priorité
  scolaire, en rejouant chaque gabarit sur son horizon avec le calcul même du monde
  (``domains.allocation_problem``, ``templates.project``), puis le compile dans l'action
  ``allocate`` en accordant à chaque membre le niveau qu'il a demandé (``compile_template``).

État propre au témoin, que le monde ne lit pas (règle dure 7), réduit à ce qui lui sert à
décider : aspirations ``A_k``, fixes en V1 (J41) ; statu quo par domaine, l'option retenue à la
décision précédente (« norm » pour la première demande, aucun pour la première allocation).
L'usage du temps n'en a pas : son statu quo est l'option courante de la situation, fait du
monde, aucun si l'occupation n'en réalise aucune (J79). Les soins en ont un par malade, le chef
décidant pour plusieurs : l'option retenue à la décision précédente des soins de ce malade,
épisode précédent compris, aucune avant la première (J80). Ce qui explique une décision (SM6,
6. de la v1.0) n'est pas gardé : il part, à chaque délibération, dans le collecteur de traces
injecté à la construction (``minds.traces``, J72 (2)). Tous les tirages viennent du générateur
du témoin, le flux ``cognition`` de sa personne (règle dure 8).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import assert_never, final

import numpy as np

from family_abm.baseline import domains
from family_abm.baseline.satisficing import (
    Decision,
    DecisionProblem,
    EffectiveCognitiveProfile,
    satisfice,
)
from family_abm.baseline.templates import Outlook, catalogue, compile_template
from family_abm.config.schemas import AllocationSettings, SimulationConfig
from family_abm.core.types import DecisionDomain, MindKind, NeedKind, PersonId
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.minds.traces import JsonValue, MindTrace, TraceSink
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    DemandLevel,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan


@dataclass(frozen=True, slots=True)
class RuleMindSettings:
    """Préférences du témoin, seules lues dans la configuration (J72 (4)) : réglages du chef
    (``household.allocation`` : ordre des critères, tolérance de dette, seuil du coussin,
    priorités scolaires examinées). Les faits du monde (φ_sub, α_asp, taux, m, ρ_x, s_res,
    coussin de trésorerie) lui parviennent par la situation, comme à ``LLMMind`` ; ses
    aspirations A_k, par son constructeur."""

    allocation: AllocationSettings

    @classmethod
    def from_config(cls, config: SimulationConfig) -> "RuleMindSettings":
        return cls(config.household.allocation)


@final
class RuleMind(Mind):
    """Esprit témoin d'une personne : satisficing de l'ODD v1.0 (SM21)."""

    def __init__(
        self,
        *,
        rng: np.random.Generator,
        aspiration: Mapping[NeedKind, float],
        settings: RuleMindSettings,
        trace_sink: TraceSink,
    ) -> None:
        self._rng = rng
        self._settings = settings
        self._trace_sink = trace_sink  # collecteur du modèle (J72 (2))
        self.aspiration: dict[NeedKind, float] = dict(aspiration)  # A_k = A₀(âge initial), J41
        self.status_quo: dict[DecisionDomain, str | None] = {
            DecisionDomain.DEMAND: DemandLevel.NORM.value,
            DecisionDomain.ALLOCATION: None,
        }  # usage du temps : sans objet, le statu quo est l'option courante (J79)
        self.care_status_quo: dict[PersonId, str] = {}  # soins : par malade (J80)

    def deliberate(self, situation: Situation) -> Plan:
        """Résout le domaine de la situation par satisficing, en inscrit la trace dans le
        collecteur, en fait le statu quo du domaine (par malade pour les soins, sans objet pour
        l'usage du temps), et rend un plan dont l'action est ``time_use``, ``demand``, ``care``
        ou ``allocate``.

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
            case unreachable:
                assert_never(unreachable)

    def _time_use(self, situation: TimeUseSituation) -> TimeUseAction:
        problem = domains.time_use_problem(
            situation.percept,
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
            aspiration=self.aspiration,
            restraint=situation.scaffold["restraint"],
            n_members=situation.household_size,
            menu=situation.menu,
            status_quo=self.status_quo[DecisionDomain.DEMAND],
        )
        level = self._decide(problem, situation).choice
        return DemandAction(kind="demand", food=level, other=level)

    def _care(self, situation: CareSituation) -> CareAction:
        patient = situation.menu.patient
        problem = domains.care_problem(
            situation.percept,
            aspiration=self.aspiration,
            restraint=situation.scaffold["restraint"],
            n_members=situation.household_size,
            menu=situation.menu,
            status_quo=self.care_status_quo.get(patient),
        )
        decision = self._decide(problem, situation)
        self.care_status_quo[patient] = decision.label
        return CareAction(kind="care", member=patient, option=decision.choice)

    def _allocate(self, situation: AllocationSituation) -> AllocationAction:
        percept, view, settings = situation.percept, situation.view, self._settings
        conditions = situation.conditions  # faits du monde (J72 (4))
        outlook = Outlook(
            finances=view.finances,
            income=view.income,
            housing=view.housing,
            reference_spending=view.reference_spending,
            debt_rate=conditions.debt_rate,
            asset_rate=conditions.asset_rate,
            cash_buffer_months=conditions.cash_buffer_months,
        )
        problem = domains.allocation_problem(
            catalogue(settings.allocation.education_priorities),
            [request.demand for request in view.requests],
            outlook=outlook,
            params=conditions.params,
            head_id=percept.person_id,
            head_requirements=percept.requirements,
            head_aspiration=self.aspiration,
            settings=settings.allocation,
            status_quo=self.status_quo[DecisionDomain.ALLOCATION],
        )
        template = self._decide(problem, situation).choice
        return compile_template(template, view.requests)

    def _decide[T](self, problem: DecisionProblem[T], situation: Situation) -> Decision[T]:
        """Satisficing avec le profil d'échafaudage du décideur, dans son générateur ; la trace
        part dans le collecteur, et l'option retenue devient le statu quo du domaine, sauf pour
        l'usage du temps, dont le statu quo est l'option courante de la situation (J79), et pour
        les soins, dont le statu quo est tenu par malade (J80)."""
        profile = EffectiveCognitiveProfile.from_profile(situation.scaffold)
        decision = satisfice(problem, profile, self._rng)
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
                detail=_detail(problem, profile, decision),
            )
        )
        if problem.domain in self.status_quo:  # ni l'usage du temps (J79), ni les soins (J80)
            self.status_quo[problem.domain] = decision.label
        return decision


def _detail[T](
    problem: DecisionProblem[T], profile: EffectiveCognitiveProfile, decision: Decision[T]
) -> dict[str, JsonValue]:
    """Ce qui explique une décision du témoin (v1.0 SM6, 6.) : statu quo, budget de recherche K
    tiré, profil effectif, critères dans l'ordre de priorité avec leurs seuils, et chaque
    candidat évalué, dans l'ordre, avec ses valeurs et les critères passés."""
    return {
        "status_quo": problem.status_quo,
        "k": decision.k,
        "profile": {
            "max_alternatives": profile.max_alternatives,
            "planning_horizon": profile.planning_horizon,
            "impulsivity": profile.impulsivity,
            "present_bias": profile.present_bias,
            "discount_factor": profile.discount_factor,
        },
        "criteria": tuple(
            {"name": c.name, "threshold": c.threshold, "at_most": c.at_most}
            for c in problem.criteria
        ),
        "evaluated": tuple(
            {"label": e.label, "values": e.values, "passed": e.passed} for e in decision.evaluated
        ),
    }
