"""Budget du foyer : TEMPS 2 et TEMPS 3 (ODD SM10, SM11, SM12).

- 2.1 ressources et ``F_house`` (financé au besoin comme le vital) ;
- 2.2–2.3 le chef de ménage choisit un gabarit avec son propre moteur de décision, sur sa
  projection (``economy.allocation.project``, J53) ;
- 2.5 exécution comptable : le mois 0 de la projection du gabarit retenu est le plan écrit
  au Ledger (vital, service de la dette après le vital, J54, puis le reste du gabarit) ;
- 3.1 consommation de l'allocation et de la bourse, remboursement minimal des dettes d'études ;
- 3.3 revenu des actifs, intérêts, épargne au-delà du coussin ; 3.4 satisfaction réalisée.

Les intérêts dus et le revenu mis en commun sont relus dans le Ledger à chaque pas (règle 4) :
le foyer ne garde aucun montant qui ne soit un cache vérifié par I1.
"""

from decimal import Decimal
from functools import partial

from family_abm.agents.household import HouseholdAgent
from family_abm.config.schemas import AllocationSettings, EconomicParams
from family_abm.core.errors import AllocationError
from family_abm.core.types import Money, NeedKind, Step, q
from family_abm.decision import domains
from family_abm.decision.engine import DecisionEngine, EffectiveCognitiveProfile
from family_abm.economy import allocation
from family_abm.economy.allocation import AllocationPlan, Outlook, TemplateParams
from family_abm.world import actions, finance, needs
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory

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


def interest_due(household: HouseholdAgent, step: Step) -> Money:
    """Intérêts de la dette du foyer acquis au pas précédent, dus ce pas (SM12)."""
    if step == 0:
        return ZERO
    debt = AccountId(AccountKind.DEBT, household.household_id)
    return sum(
        (
            e.amount
            for e in household.ledger.entries(step - 1, household.household_id)
            if e.src == debt and e.category is FlowCategory.INTEREST_ACCRUED
        ),
        ZERO,
    )


# --- TEMPS 2


def arbitrate(
    household: HouseholdAgent,
    step: Step,
    engine: DecisionEngine,
    params: EconomicParams,
    settings: AllocationSettings,
    *,
    price_index: float,
    reference_spending: Money,
) -> None:
    """Le chef choisit un gabarit avec son moteur (SM10), puis le foyer l'exécute."""
    fin = params.finance
    state = household.state
    history = [
        pooled_income(household, s) for s in range(max(0, step - fin.income_window + 1), step + 1)
    ]
    state.credit_limit = finance.credit_limit(history, fin.credit_multiple, fin.income_window)
    outlook = Outlook(
        cash=state.cash_cached,
        assets=state.assets_cached,
        debt=state.debt_cached,
        arrears=state.arrears,
        interest_due=interest_due(household, step),
        credit_limit=state.credit_limit,
        income=history[-1],
        housing=q(Decimal(repr(params.housing_cost)) * Decimal(repr(price_index))),
        reference_spending=reference_spending,
        debt_rate=fin.debt_rate,
        asset_rate=fin.asset_rate,
        min_repayment=fin.min_repayment,
        cash_buffer_months=fin.cash_buffer_months,
    )
    template_params = TemplateParams(settings.extra_repayment_share, settings.savings_reserve_share)
    head = household.head
    if head.percept is None:
        raise AllocationError(f"{household.household_id} au pas {step} : chef sans perception")
    problem = domains.allocation_problem(
        allocation.catalogue(settings.education_priorities),
        household.demands,
        outlook=outlook,
        params=template_params,
        head_id=head.person_id,
        head_requirements=head.percept.requirements,
        head_aspiration=head.cog.aspiration,
        settings=settings,
        status_quo=state.last_template,
    )
    decision = engine.decide(
        problem, EffectiveCognitiveProfile.from_profile(head.profile), head.streams["cognition"]
    )
    month = allocation.project(decision.choice, household.demands, outlook, template_params, 1)[0]
    _pay_housing(household, step, outlook)
    _execute(household, step, month.plan)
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


def _move(household: HouseholdAgent, step: Step) -> partial[None]:
    return partial(finance.household_move, household.ledger, step, household.household_id)


def _pay_housing(household: HouseholdAgent, step: Step, outlook: Outlook) -> None:
    """2.1 : ``F_house``, financé au besoin par les actifs puis l'emprunt."""
    housing = allocation.settle_housing(
        cash=outlook.cash,
        assets=outlook.assets,
        debt=outlook.debt,
        housing=outlook.housing,
        credit_limit=outlook.credit_limit,
    )
    move = _move(household, step)
    move(FlowCategory.SAVING_WITHDRAWAL, housing.withdrawal)
    move(FlowCategory.BORROWING, housing.borrowing)
    actions.pay_housing(household.ledger, step, household.household_id, housing.paid)


def _execute(household: HouseholdAgent, step: Step, plan: AllocationPlan) -> None:
    """2.5 : entrées de trésorerie d'abord, puis sorties : service et remboursement, virements
    aux membres, épargne réservée."""
    move = _move(household, step)
    move(FlowCategory.SAVING_WITHDRAWAL, plan.withdrawal)
    move(FlowCategory.BORROWING, plan.borrowing)
    move(FlowCategory.DEBT_REPAYMENT, plan.service_paid + plan.extra_repayment)
    for person, demand in zip(household.members, household.demands, strict=True):
        granted = plan.granted(person.person_id) if person.person_id in plan.grants else ZERO
        actions.allocate(household.ledger, step, household.household_id, person.person_id, granted)
        demanded = demand.total
        person.needs.ration_ratio = float(granted / demanded) if demanded > 0 else 1.0
    move(FlowCategory.SAVING_DEPOSIT, plan.savings)
    household.plan = plan


# --- TEMPS 3


def consume(household: HouseholdAgent, step: Step, params: EconomicParams) -> None:
    """3.1 : chaque membre dépense son allocation par besoin, complète ses AUTRES sur sa
    bourse jusqu'à sa demande, puis rembourse le minimum ``m_s`` de sa dette d'études
    (J53 (11)). La consommation réalisée ``x_k`` est gardée pour 3.4."""
    plan = household.plan
    if plan is None:
        raise AllocationError(
            f"{household.household_id} au pas {step} : consommation sans allocation"
        )
    ledger, hid = household.ledger, household.household_id
    min_repayment = Decimal(repr(params.finance.student_min_repayment))
    for person, demand in zip(household.members, household.demands, strict=True):
        pid = person.person_id
        consumed: dict[NeedKind, Money] = {}
        for need, amount in plan.grants.get(pid, {}).items():
            actions.consume(ledger, step, hid, pid, need, amount)
            consumed[need] = consumed.get(need, ZERO) + amount
        gap = demand.amounts.get(NeedKind.OTHER, ZERO) - consumed.get(NeedKind.OTHER, ZERO)
        topped = min(person.econ.purse_cached, max(ZERO, gap))
        actions.consume(ledger, step, hid, pid, NeedKind.OTHER, topped, from_purse=True)
        if topped > 0:
            consumed[NeedKind.OTHER] = consumed.get(NeedKind.OTHER, ZERO) + topped
        repayment = min(
            person.econ.purse_cached, q(person.econ.personal_debt_cached * min_repayment)
        )
        finance.personal_debt_move(ledger, step, hid, pid, FlowCategory.DEBT_REPAYMENT, repayment)
        actions.return_unspent(ledger, step, hid, pid)
        person.needs.consumption = consumed


def close_finance(
    household: HouseholdAgent, step: Step, params: EconomicParams, reference_spending: Money
) -> None:
    """3.3 : revenu des actifs, intérêts dus au pas suivant, intérêts des dettes d'études,
    trésorerie au-delà du coussin ``c_buf`` versée aux actifs (même ordre que la projection
    du chef) ; 3.4 : satisfaction réalisée ``s_k = min(1, x_k / r_k)`` (SM4)."""
    fin = params.finance
    state = household.state
    ledger, hid = household.ledger, household.household_id
    move = _move(household, step)
    move(FlowCategory.ASSET_INCOME, q(state.assets_cached * Decimal(repr(fin.asset_rate))))
    move(FlowCategory.INTEREST_ACCRUED, q(state.debt_cached * Decimal(repr(fin.debt_rate))))
    rate = Decimal(repr(fin.student_debt_rate))
    for person in household.members:
        interest = q(person.econ.personal_debt_cached * rate)
        finance.personal_debt_move(
            ledger, step, hid, person.person_id, FlowCategory.INTEREST_ACCRUED, interest
        )
    buffer = q(reference_spending * Decimal(repr(fin.cash_buffer_months)))
    move(FlowCategory.SAVING_DEPOSIT, max(ZERO, state.cash_cached - buffer))
    for person in household.members:
        if person.percept is None:
            raise AllocationError(f"{person.person_id} au pas {step} : satisfaction sans exigences")
        consumed = person.needs.consumption
        person.needs.satisfaction = {
            need: needs.satisfaction(consumed.get(need, ZERO), required)
            for need, required in person.percept.requirements.items()
        }
