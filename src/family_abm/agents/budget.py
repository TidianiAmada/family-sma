"""Budget du foyer : TEMPS 2 et TEMPS 3 (ODD v1.0 SM10, SM11, SM12 ; v2 SM6).

- 2.2–2.3 le monde remet au chef ce qu'il perçoit pour allouer (``AllocationView`` :
  finances relues dans le Ledger, revenu mis en commun, logement, dépense de référence,
  demandes du pas) ; l'action ``allocate`` (ODD v2 SM6.1, J67) est celle de son plan en
  vigueur, ou, si un déclencheur est présent, celle du plan que son esprit rend en délibérant
  (SM6.3, J71) ;
- puis, en un seul appel, l'exécuteur contrôle l'action (2.4, refus motivés ; un refus est une
  erreur tant que le cycle de nouvel essai n'existe pas, phase 2), calcule
  (``world.allocation``) et écrit ``F_house`` (2.1) puis le plan de la structure (2.5) ;
- 3.1 consommation de l'allocation et de la bourse, remboursement minimal des dettes
  d'études ; 3.3 revenu des actifs, intérêts, épargne au-delà du coussin ; 3.4 satisfaction
  réalisée.

Le revenu mis en commun est relu dans le Ledger à chaque pas. Toute écriture passe par
``world.executor``. Le choix de la structure appartient à l'esprit du chef ; chez le témoin
``RuleMind``, c'est un gabarit G1–G6 (``baseline``, J70).
"""

from decimal import Decimal
from functools import partial

from family_abm.agents.household import HouseholdAgent
from family_abm.config.schemas import EconomicParams, Needs
from family_abm.core.errors import AllocationError
from family_abm.core.types import Money, Step, q
from family_abm.minds.mind import AllocationSituation
from family_abm.protocol.actions import AllocationAction
from family_abm.world import executor, finance, needs
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.allocation import FinancialConditions
from family_abm.world.perception import AllocationView, RequestView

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


def arbitrate(
    household: HouseholdAgent,
    step: Step,
    params: EconomicParams,
    needs_config: Needs,
    *,
    price_index: float,
    reference_spending: Money,
) -> None:
    """Le chef émet l'action ``allocate`` de son plan en vigueur, ou délibère sur sa vue de
    l'allocation et les conditions financières du monde (J72 (4)) si un déclencheur est présent
    (SM6.3) ; l'exécuteur contrôle l'action avec les paramètres mêmes remis au chef, puis écrit
    ``F_house`` et le plan de la structure (SM6.2)."""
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
    head = household.head
    if head.percept is None:
        raise AllocationError(f"{household.household_id} au pas {step} : chef sans perception")
    view = AllocationView(
        finances=finances,
        income=history[-1],
        housing=housing,
        reference_spending=reference_spending,
        requests=tuple(RequestView.of(request) for request in household.requests),
    )
    conditions = FinancialConditions.from_finance(fin)  # faits du monde (J72 (4))
    action = household.consult(
        head,
        AllocationAction,
        household.allocation_context(),
        partial(AllocationSituation, head.percept, head.profile, view, conditions),
        step,
    )
    outcome = executor.execute_allocate(
        household.ledger,
        step,
        household.household_id,
        action,
        emitter=head.person_id,
        head_id=state.head_id,
        members=[person.person_id for person in household.members],
        requests=household.requests,
        finances=finances,
        housing=housing,
        needs=needs_config,
        params=conditions.params,
    )
    month = outcome.month
    if month is None:
        raise AllocationError(
            f"{household.household_id} au pas {step} : action du chef refusée {outcome.refusals}"
        )
    allocation = month.plan
    for request in household.requests:
        demanded = request.demand.total
        ratio = float(allocation.granted(request.person_id) / demanded) if demanded > 0 else 1.0
        household.member(request.person_id).needs.ration_ratio = ratio
    household.allocation = allocation
    state.arrears = month.arrears


# --- TEMPS 3


def consume(household: HouseholdAgent, step: Step, params: EconomicParams) -> None:
    """3.1 : consommation de l'allocation et de la bourse, remboursement minimal des dettes
    d'études, écrits par l'exécuteur ; la consommation réalisée ``x_k`` est gardée pour 3.4."""
    allocation = household.allocation
    if allocation is None:
        raise AllocationError(
            f"{household.household_id} au pas {step} : consommation sans allocation"
        )
    realised = executor.execute_consumption(
        household.ledger,
        step,
        household.household_id,
        allocation,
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
