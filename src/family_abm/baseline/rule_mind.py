"""``RuleMind`` : l'esprit à règles témoin (ODD v2 SM21 ; v1.0 SM6, SM10 ; J57, J67, J70).

Le satisficing de l'ODD v1.0 derrière l'interface ``Mind.deliberate()`` : mêmes situations,
mêmes actions typées que ``LLMMind`` (règle dure 2), rendues dans un plan compilé à une seule
règle (SM16). Le témoin délibère quand le monde le lui demande (SM6.3), chaque mois en régime
``monthly``, aux déclencheurs en régime ``on_trigger`` ; il ne lit ni les déclencheurs ni le plan
en vigueur, qui est sa décision précédente dans le domaine (J71).

- **Demande** (TEMPS 1.5) : le membre choisit un niveau ℓ ∈ {sub, norm, asp} par satisficing
  sur ses critères de besoin et de retenue (``domains.demand_problem``), et l'émet pour ALIM et
  AUTRES (J67 (2)).
- **Allocation** (TEMPS 2, le chef) : le chef choisit un gabarit G1–G6 décliné selon la priorité
  scolaire, en rejouant chaque gabarit sur son horizon avec le calcul même du monde
  (``domains.allocation_problem``, ``templates.project``), puis le compile dans l'action
  ``allocate`` en accordant à chaque membre le niveau qu'il a demandé (``compile_template``).

État propre au témoin, que le monde ne lit pas (règle dure 7) : aspirations ``A_k``, fixes en V1
(J41) ; statu quo par domaine, l'option retenue à la décision précédente (« norm » pour la
première demande, aucun pour la première allocation) ; journal des décisions (SM6, 6. de la
v1.0). Tous les tirages viennent du générateur du témoin, le flux ``cognition`` de sa personne
(règle dure 8).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, assert_never, final

import numpy as np

from family_abm.baseline import domains
from family_abm.baseline.satisficing import (
    Criterion,
    Decision,
    DecisionProblem,
    EffectiveCognitiveProfile,
    Evaluation,
    satisfice,
)
from family_abm.baseline.templates import Outlook, catalogue, compile_template
from family_abm.config.schemas import AllocationSettings, Finance, Needs, SimulationConfig
from family_abm.core.types import DecisionDomain, NeedKind, Step
from family_abm.minds.mind import AllocationSituation, DemandSituation, Mind, Situation
from family_abm.protocol.actions import AllocationAction, DemandAction, DemandLevel
from family_abm.protocol.plans import Plan
from family_abm.world.allocation import AllocationParams


@dataclass(frozen=True, slots=True)
class RuleMindSettings:
    """Configuration lue par le témoin : facteurs de niveau et exigences (``needs``), réglages du
    chef (``household.allocation`` : critères, tolérances, priorités scolaires), et paramètres
    du monde que sa projection rejoue (``economic_params.finance``)."""

    needs: Needs
    allocation: AllocationSettings
    finance: Finance

    @classmethod
    def from_config(cls, config: SimulationConfig) -> "RuleMindSettings":
        return cls(config.needs, config.household.allocation, config.economic_params.finance)


@dataclass(frozen=True, slots=True)
class RuleDecision:
    """Une décision du témoin dans son journal (ODD v1.0 SM6, 6. ; v2 SM21) : de quoi dire,
    pour chaque candidat évalué, quels critères il a passés et avec quelles valeurs."""

    step: Step
    domain: DecisionDomain
    status_quo: str | None  # statu quo au moment de la décision
    profile: EffectiveCognitiveProfile  # K̃, H̃, ι du décideur à son âge
    criteria: tuple[Criterion, ...]  # dans l'ordre de priorité, avec leurs seuils
    label: str  # option retenue : niveau de demande, ou gabarit « G1/younger_first »
    reason: Literal["threshold", "fallback"]
    evaluated: tuple[Evaluation, ...]  # candidats évalués, dans l'ordre d'évaluation
    k: int  # budget de recherche tiré


@final
class RuleMind(Mind):
    """Esprit témoin d'une personne : satisficing de l'ODD v1.0 (SM21)."""

    def __init__(
        self,
        *,
        rng: np.random.Generator,
        aspiration: Mapping[NeedKind, float],
        settings: RuleMindSettings,
    ) -> None:
        self._rng = rng
        self._settings = settings
        self.aspiration: dict[NeedKind, float] = dict(aspiration)  # A_k = A₀(âge initial), J41
        self.status_quo: dict[DecisionDomain, str | None] = {
            DecisionDomain.DEMAND: DemandLevel.NORM.value,
            DecisionDomain.ALLOCATION: None,
        }
        self.journal: list[RuleDecision] = []

    def deliberate(self, situation: Situation) -> Plan:
        """Résout le domaine de la situation par satisficing, inscrit la décision au journal,
        en fait le statu quo du domaine, et rend un plan dont l'action est ``demand`` ou
        ``allocate``.

        Référence : ODD v2 SM21, SM16 ; v1.0 SM6, SM10.
        """
        match situation:
            case DemandSituation():
                return Plan(action=self._demand(situation))
            case AllocationSituation():
                return Plan(action=self._allocate(situation))
            case unreachable:
                assert_never(unreachable)

    def _demand(self, situation: DemandSituation) -> DemandAction:
        problem = domains.demand_problem(
            situation.percept,
            aspiration=self.aspiration,
            restraint=situation.scaffold["restraint"],
            n_members=situation.household_size,
            config=self._settings.needs,
            status_quo=self.status_quo[DecisionDomain.DEMAND],
        )
        level = self._decide(problem, situation).choice
        return DemandAction(kind="demand", food=level, other=level)

    def _allocate(self, situation: AllocationSituation) -> AllocationAction:
        percept, view, settings = situation.percept, situation.view, self._settings
        finance = settings.finance
        outlook = Outlook(
            finances=view.finances,
            income=view.income,
            housing=view.housing,
            reference_spending=view.reference_spending,
            debt_rate=finance.debt_rate,
            asset_rate=finance.asset_rate,
            cash_buffer_months=finance.cash_buffer_months,
        )
        problem = domains.allocation_problem(
            catalogue(settings.allocation.education_priorities),
            [request.demand for request in view.requests],
            outlook=outlook,
            params=AllocationParams.from_finance(finance),
            head_id=percept.person_id,
            head_requirements=percept.requirements,
            head_aspiration=self.aspiration,
            settings=settings.allocation,
            status_quo=self.status_quo[DecisionDomain.ALLOCATION],
        )
        template = self._decide(problem, situation).choice
        return compile_template(template, view.requests)

    def _decide[T](self, problem: DecisionProblem[T], situation: Situation) -> Decision[T]:
        """Satisficing avec le profil d'échafaudage du décideur, dans son générateur, puis
        inscription au journal (``_record``)."""
        profile = EffectiveCognitiveProfile.from_profile(situation.scaffold)
        decision = satisfice(problem, profile, self._rng)
        self._record(problem, profile, decision, situation.percept.step)
        return decision

    def _record[T](
        self,
        problem: DecisionProblem[T],
        profile: EffectiveCognitiveProfile,
        decision: Decision[T],
        step: Step,
    ) -> None:
        """Inscrit la décision au journal, puis en fait le statu quo de son domaine."""
        self.journal.append(
            RuleDecision(
                step=step,
                domain=problem.domain,
                status_quo=problem.status_quo,
                profile=profile,
                criteria=tuple(problem.criteria),
                label=decision.label,
                reason=decision.reason,
                evaluated=decision.evaluated,
                k=decision.k,
            )
        )
        self.status_quo[problem.domain] = decision.label
