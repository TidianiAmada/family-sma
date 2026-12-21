"""Budget du foyer : TEMPS 2 et TEMPS 3 (ODD v1.0 SM10, SM11, SM12 ; v2 SM6).

- 2.2–2.3 l'action ``allocate`` (ODD v2 SM6.1, J67) est celle du plan en vigueur du chef, ou,
  si un déclencheur est présent, celle du plan que son esprit rend en délibérant (SM6.3, J71),
  par le cycle de délibération du modèle (``allocation_point``, T-128, J84). Le monde lui remet
  alors ce qu'il perçoit pour allouer (``AllocationView`` : finances relues dans le Ledger,
  revenu mis en commun, logement, dépense de référence, demandes du pas, maladie, gravité,
  statut et part servie de chaque membre, J89) et la projection de chaque option de référence
  présentée sur son horizon (``world.projection``, J85) ;
- puis, en un seul appel, l'exécuteur contrôle l'action (2.4, refus motivés ; un refus est une
  erreur tant que le cycle de nouvel essai n'existe pas, phase 2), calcule
  (``world.allocation``) et écrit ``F_house`` (2.1) puis le plan de la structure (2.5) ;
- 3.1 consommation de l'allocation et de la bourse, remboursement minimal des dettes
  d'études ; 3.3 revenu des actifs, intérêts, épargne au-delà du coussin ; 3.4 satisfaction
  réalisée.

Le revenu mis en commun est relu dans le Ledger à chaque pas. Toute écriture passe par
``world.executor``. Le choix de la structure appartient à l'esprit du chef ; le témoin
``RuleMind`` choisit parmi les options de référence (``baseline``, J70, J85).
"""

from decimal import Decimal
from functools import partial

from family_abm.agents.household import DecisionPoint, HouseholdAgent
from family_abm.agents.person import PersonAgent
from family_abm.config.schemas import AllocationSettings, EconomicParams, Needs
from family_abm.core.errors import AllocationError
from family_abm.core.types import DecisionDomain, Money, Step, q
from family_abm.minds.mind import AllocationSituation
from family_abm.protocol.actions import AllocationAction
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world import executor, finance, needs, presentation, projection
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.allocation import AllocatedMonth, FinancialConditions, HouseholdFinances
from family_abm.world.perception import AllocationView, MemberView, Percept, RequestView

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


def allocation_point(
    household: HouseholdAgent,
    step: Step,
    params: EconomicParams,
    needs_config: Needs,
    *,
    settings: AllocationSettings,
    price_index: float,
    reference_spending: Money,
) -> DecisionPoint[AllocationAction]:
    """Point de décision de l'allocation du chef (2.2–2.3) : plafond de crédit du pas, finances
    relues dans le Ledger, vue de l'allocation et conditions financières du monde (J72 (4)),
    sur lesquelles le chef délibère si un déclencheur est présent (SM6.3). Les options de
    référence ne lui sont présentées et projetées que s'il délibère (J85, J88). À l'exécution,
    l'exécuteur contrôle l'action avec les paramètres mêmes remis au chef, puis écrit
    ``F_house`` et le plan de la structure (2.4–2.5, SM6.2).

    Préparer ce point modifie l'état du foyer (``credit_limit`` du pas). À appeler une seule
    fois par pas, après les soins.

    Raises
    ------
    AllocationError
        Chef sans perception ; à l'exécution, action refusée (erreur dure en phase 1).
    DecisionError
        Membre sans perception (``HouseholdAgent.perceived``).

    Référence : ODD v2 SM6.1–SM6.3 ; v1.0 SM10, SM12.
    """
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
    percept = head.percept
    if percept is None:
        raise AllocationError(f"{household.household_id} au pas {step} : chef sans perception")
    view = AllocationView(
        finances=finances,
        income=history[-1],
        housing=housing,
        reference_spending=reference_spending,
        requests=tuple(RequestView.of(request) for request in household.requests),
        members=tuple(MemberView.of(household.perceived(member)) for member in household.members),
    )
    conditions = FinancialConditions.from_finance(fin)  # faits du monde (J72 (4))

    return DecisionPoint(
        head,
        AllocationAction,
        household.allocation_context(),
        partial(_allocation_situation, household, percept, view, conditions, settings),
        step,
        head.person_id,
        partial(
            _execute_allocation, household, head, step, finances, housing, needs_config, conditions
        ),
    )


def _allocation_situation(
    household: HouseholdAgent,
    percept: Percept,
    view: AllocationView,
    conditions: FinancialConditions,
    settings: AllocationSettings,
    triggers: tuple[Trigger, ...],
    plan: Plan | None,
) -> AllocationSituation:
    """Situation d'allocation du chef qui délibère : les options de référence ne lui sont
    présentées, et les options présentées projetées, que dans ce cas, jamais quand le plan en
    vigueur s'applique (J85, J88). Statu quo : l'option de référence dont la structure est celle
    de la dernière allocation exécutée ; aucun avant la première, ou si cette structure n'est
    pas une option de référence (structure libre)."""
    head = household.head
    options = {option.id: option for option in settings.reference_options}
    last = household.last_action(AllocationAction, head.person_id)
    presented = head.present(
        tuple(options),
        status_quo=[
            option.id
            for option in options.values()
            if last is not None and option.structure == last.structure
        ],
        most_gratifying=[
            option.id
            for option in options.values()
            if presentation.borrows_for_education(option.structure)
        ],
        step=percept.step,
        domain=DecisionDomain.ALLOCATION,
        member=head.person_id,
    )
    outlooks = projection.option_outlooks(
        [options[option_id] for option_id in presented.options],
        percept,
        view,
        conditions,
        months=head.profile.projected_months,
        debt_income_months=settings.debt_income_months,
    )
    return AllocationSituation(
        percept,
        head.horizon,
        presented,
        free_structure=settings.choice_set == "free",
        view=view,
        conditions=conditions,
        outlooks=outlooks,
        triggers=triggers,
        plan=plan,
    )


def _execute_allocation(
    household: HouseholdAgent,
    decider: PersonAgent,
    step: Step,
    finances: HouseholdFinances,
    housing: Money,
    needs_config: Needs,
    conditions: FinancialConditions,
    action: AllocationAction,
) -> None:
    """2.4–2.5 : l'exécuteur contrôle l'action et écrit ``F_house`` et le plan de la structure ;
    la part servie de chaque membre et les arriérés du foyer en découlent (SM6.2)."""
    state = household.state
    outcome = executor.execute_allocate(
        household.ledger,
        step,
        household.household_id,
        action,
        emitter=decider.person_id,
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
    household.allocated = AllocatedMonth(
        action.structure, outcome.targets, finances, housing, conditions.params
    )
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
