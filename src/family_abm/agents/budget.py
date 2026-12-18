"""Budget du foyer : TEMPS 2 et TEMPS 3 (ODD v1.0 SM10, SM11, SM12 ; v2 SM6).

- 2.2–2.3 le chef de ménage choisit un gabarit avec son propre moteur de décision, sur sa
  projection (``economy.allocation.project``, J53), puis le compile dans l'action
  ``allocate`` : la structure du gabarit, et pour chaque membre le niveau qu'il a demandé
  (J67) ;
- puis, en un seul appel, l'exécuteur contrôle l'action (2.4, refus motivés ; un refus de
  l'action du témoin est une erreur), calcule (``world.allocation``) et écrit ``F_house``
  (2.1, que la projection du chef a anticipé) puis le plan de la structure (2.5) ;
- 3.1 consommation de l'allocation et de la bourse, remboursement minimal des dettes
  d'études ; 3.3 revenu des actifs, intérêts, épargne au-delà du coussin ; 3.4 satisfaction
  réalisée.

L'état financier du foyer est relu dans le Ledger par l'exécuteur, puis transmis au chef pour
sa projection, à laquelle s'ajoutent ses anticipations (``Outlook``) ; le revenu mis en commun
est relu dans le Ledger à chaque pas. Toute écriture passe par ``world.executor``. Le choix
et la compilation du gabarit passent dans le témoin ``RuleMind`` en T-113.
"""

from decimal import Decimal

from family_abm.agents.household import HouseholdAgent
from family_abm.config.schemas import AllocationSettings, EconomicParams, Needs
from family_abm.core.errors import AllocationError
from family_abm.core.types import Money, Step, q
from family_abm.decision import domains
from family_abm.decision.engine import DecisionEngine, EffectiveCognitiveProfile
from family_abm.economy import allocation
from family_abm.economy.allocation import Outlook, Template
from family_abm.protocol.actions import AllocationAction, MemberGrant
from family_abm.world import executor, finance, needs
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.allocation import AllocationParams

ZERO = Decimal(0)
POOLED_INCOME = frozenset(
    {
        FlowCategory.ENCASHMENT,
        FlowCategory.PUBLIC_CASH_TRANSFER,
        FlowCategory.INTER_HOUSEHOLD_TRANSFER,
    }
)
"""Entrées de trésorerie qui forment le revenu mis en commun (Ȳ₁₂ de SM12, J53 (5))."""


# --- lectures du Ledger (règle 4)


def pooled_income(household: HouseholdAgent, step: Step) -> Money:
    """Revenu mis en commun du pas : entrées de trésorerie des catégories ``POOLED_INCOME``."""
    cash = AccountId(AccountKind.CASH, household.household_id)
    return sum(
        (
            e.amount
            for e in household.ledger.entries(step, household.household_id)
            if e.dst == cash and e.category in POOLED_INCOME
        ),
        ZERO,
    )


# --- TEMPS 2


def allocation_params(params: EconomicParams) -> AllocationParams:
    """Paramètres du monde lus par l'exécution d'une structure (``finance``, J69)."""
    fin = params.finance
    return AllocationParams(fin.extra_repayment_share, fin.savings_reserve_share, fin.min_repayment)


def compile_template(template: Template, household: HouseholdAgent) -> AllocationAction:
    """Le gabarit du témoin dans l'action ``allocate`` : sa structure, et pour chaque membre le
    niveau qu'il a demandé (ODD v2 SM6.1, SM21 ; J67)."""
    demanded = household.demand_actions
    granted = tuple(
        MemberGrant(member=pid, food=demanded[pid].food, other=demanded[pid].other)
        for pid in (person.person_id for person in household.members)
    )
    return AllocationAction(kind="allocate", granted=granted, structure=template.structure())


def arbitrate(
    household: HouseholdAgent,
    step: Step,
    engine: DecisionEngine,
    params: EconomicParams,
    settings: AllocationSettings,
    needs_config: Needs,
    *,
    price_index: float,
    reference_spending: Money,
) -> None:
    """Le chef choisit un gabarit avec son moteur (SM10) et émet l'action ``allocate`` ;
    l'exécuteur la contrôle, puis écrit ``F_house`` et le plan (SM6.2)."""
    fin = params.finance
    state = household.state
    history = [
        pooled_income(household, s) for s in range(max(0, step - fin.income_window + 1), step + 1)
    ]
    state.credit_limit = finance.credit_limit(history, fin.credit_multiple, fin.income_window)
    finances = executor.household_finances(
        household.ledger,
        step,
        household.household_id,
        arrears=state.arrears,
        credit_limit=state.credit_limit,
    )
    housing = q(Decimal(repr(params.housing_cost)) * Decimal(repr(price_index)))
    outlook = Outlook(
        finances=finances,
        income=history[-1],
        housing=housing,
        reference_spending=reference_spending,
        debt_rate=fin.debt_rate,
        asset_rate=fin.asset_rate,
        cash_buffer_months=fin.cash_buffer_months,
    )
    world_params = allocation_params(params)
    head = household.head
    if head.percept is None:
        raise AllocationError(f"{household.household_id} au pas {step} : chef sans perception")
    problem = domains.allocation_problem(
        allocation.catalogue(settings.education_priorities),
        household.demands,
        outlook=outlook,
        params=world_params,
        head_id=head.person_id,
        head_requirements=head.percept.requirements,
        head_aspiration=head.cog.aspiration,
        settings=settings,
        status_quo=state.last_template,
    )
    decision = engine.decide(
        problem, EffectiveCognitiveProfile.from_profile(head.profile), head.streams["cognition"]
    )
    action = compile_template(decision.choice, household)
    # le témoin émet au nom du chef : le contrôle d'autorisation porte sur l'émetteur réel
    # quand ``Mind.deliberate`` l'émettra (phase 2)
    outcome = executor.execute_allocate(
        household.ledger,
        step,
        household.household_id,
        action,
        emitter=head.person_id,
        head_id=state.head_id,
        bases=household.bases,
        demanded=household.demand_actions,
        finances=finances,
        housing=housing,
        needs=needs_config,
        params=world_params,
    )
    month = outcome.month
    if month is None:
        raise AllocationError(
            f"{household.household_id} au pas {step} : action du témoin refusée {outcome.refusals}"
        )
    plan = month.plan
    for person, demand in zip(household.members, household.demands, strict=True):
        granted = plan.granted(person.person_id)
        demanded = demand.total
        person.needs.ration_ratio = float(granted / demanded) if demanded > 0 else 1.0
    household.plan = plan
    state.arrears = month.arrears
    state.last_template = decision.label
    state.alloc_log.append(
        {
            "step": str(step),
            "template": decision.label,
            "reason": decision.reason,
            "evaluated": ",".join(e.label for e in decision.evaluated),
        }
    )


# --- TEMPS 3


def consume(household: HouseholdAgent, step: Step, params: EconomicParams) -> None:
    """3.1 : consommation de l'allocation et de la bourse, remboursement minimal des dettes
    d'études, écrits par l'exécuteur ; la consommation réalisée ``x_k`` est gardée pour 3.4."""
    plan = household.plan
    if plan is None:
        raise AllocationError(
            f"{household.household_id} au pas {step} : consommation sans allocation"
        )
    realised = executor.execute_consumption(
        household.ledger,
        step,
        household.household_id,
        plan,
        household.demands,
        student_min_repayment=params.finance.student_min_repayment,
    )
    for person in household.members:
        person.needs.consumption = realised[person.person_id]


def close_finance(
    household: HouseholdAgent, step: Step, params: EconomicParams, reference_spending: Money
) -> None:
    """3.3 : revenu des actifs, intérêts, coussin (écrits par l'exécuteur) ; 3.4 : satisfaction
    réalisée ``s_k = min(1, x_k / r_k)`` (SM4)."""
    executor.close_finance(
        household.ledger,
        step,
        household.household_id,
        [person.person_id for person in household.members],
        finance=params.finance,
        reference_spending=reference_spending,
    )
    for person in household.members:
        if person.percept is None:
            raise AllocationError(f"{person.person_id} au pas {step} : satisfaction sans exigences")
        consumed = person.needs.consumption
        person.needs.satisfaction = {
            need: needs.satisfaction(consumed.get(need, ZERO), required)
            for need, required in person.percept.requirements.items()
        }
