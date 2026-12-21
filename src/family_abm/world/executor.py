"""Exécuteur du monde : seul module qui écrit au Ledger (ODD v2 SM6.2 ; règle dure 4 ; J69).

Il traduit les actions des esprits : l'usage du temps de chaque membre au TEMPS 1.5 en
occupation, sans écriture (``execute_time_use`` : contrôle et refus motivé, puis issue de
l'option ; le revenu en est acquis au TEMPS 3) ; la demande de chaque membre au TEMPS 1.5 en
montants, sans écriture (``execute_demand``), puis la décision de soins de chaque malade en sa
demande, sans écriture (``execute_care`` : contrôle et refus motivés, J80) ; l'allocation du
chef au TEMPS 2 en écritures (``execute_allocate`` : contrôle et refus motivés, cibles, calcul,
écritures, dans cet ordre et en un seul appel), puis, le mois qui précède la rentrée, ses
décisions d'inscription, sans écriture (``execute_enrollment``, J87) ; la consommation des
demandes au TEMPS 3. Il
passe aussi les écritures des processus du monde, dont les montants viennent de leurs
sous-modèles : stocks initiaux (§5.1), revenu du travail acquis puis encaissé (SM2, §3.3),
pensions et transferts reçus (SM2), revenu des actifs, intérêts et coussin (SM9). Aucun autre
module n'écrit au Ledger (``tests/architecture/test_single_writer.py``).

Trésorerie, actifs, dettes et intérêts dus sont relus dans le Ledger ; les arriérés et le
plafond de crédit sont l'état financier du foyer (SM9), passé par l'appelant. L'exécuteur ne
lit aucun état d'esprit (règle dure 7).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from family_abm.config.schemas import EconomicParams, Finance, Needs, Schooling
from family_abm.core.errors import AllocationError, LedgerError
from family_abm.core.types import MONEY_QUANTUM, HouseholdId, Money, NeedKind, PersonId, Step, q
from family_abm.protocol.actions import (
    AllocationAction,
    CareAction,
    DemandAction,
    DemandLevel,
    EnrollmentAction,
    EnrollmentOption,
    Refusal,
    RefusalCode,
    TimeUseAction,
)
from family_abm.world.accounts import OPENING_STEP, AccountId, AccountKind, FlowCategory
from family_abm.world.allocation import (
    AllocationParams,
    AllocationPlan,
    DemandBasis,
    DemandRecord,
    HouseholdFinances,
    MemberDemand,
    MonthAllocation,
    allocate_month,
    member_demand,
    with_care,
)
from family_abm.world.environment import (
    Occupation,
    TimeUseOutcome,
    time_use_options,
    time_use_outcome,
)
from family_abm.world.finance import owed
from family_abm.world.ledger import Ledger
from family_abm.world.schooling import SchoolRecord, is_eligible

ZERO = Decimal(0)
FINANCE = AccountId(AccountKind.FINANCE, None)
LENDERS = AccountId(AccountKind.LENDERS, None)
PENSION_REF = "pension"  # repère d'écriture ; l'attribution NTA lit le bénéficiaire
_LEVEL_RANK = {level: rank for rank, level in enumerate(DemandLevel)}
"""Rang des niveaux, ordre de déclaration de ``DemandLevel`` : ``sub`` < ``norm`` < ``asp``
(SM6.2, contrôle ``above_demand``)."""


def _post(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    src: AccountId,
    dst: AccountId,
    amount: Money,
    category: FlowCategory,
    *,
    need: NeedKind | None = None,
    beneficiary: PersonId | None = None,
    initiator: str = "",
    ref: str | None = None,
) -> None:
    """Seul appel de ``Ledger.post`` : un montant nul n'écrit rien, un montant négatif est une
    erreur de calcul en amont."""
    if amount < 0:
        raise LedgerError(
            f"{category} {src} → {dst} au pas {step} (foyer {household_id}) : montant négatif"
            f" {amount}"
        )
    if amount > 0:
        ledger.post(
            step,
            household_id,
            src,
            dst,
            amount,
            category,
            need=need,
            beneficiary=beneficiary,
            initiator=initiator,
            ref=ref,
        )


# --- stocks initiaux (§5.1), au pas −1, exclus de toute mesure


def post_opening_household(
    ledger: Ledger, household_id: HouseholdId, *, cash: Money, assets: Money, debt: Money
) -> None:
    """Trésorerie, actifs et dette du foyer à t = 0 (écritures ``OPENING_BALANCE``)."""
    for kind, amount in ((AccountKind.CASH, cash), (AccountKind.ASSETS, assets)):
        _post(
            ledger,
            OPENING_STEP,
            household_id,
            FINANCE,
            AccountId(kind, household_id),
            amount,
            FlowCategory.OPENING_BALANCE,
        )
    _post(
        ledger,
        OPENING_STEP,
        household_id,
        AccountId(AccountKind.DEBT, household_id),
        LENDERS,
        debt,
        FlowCategory.OPENING_BALANCE,
    )


def post_opening_personal_debt(
    ledger: Ledger, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Dette d'études d'un membre à t = 0 (``personal_debt₀``, §5.1)."""
    _post(
        ledger,
        OPENING_STEP,
        household_id,
        AccountId(AccountKind.PERSONAL_DEBT, person_id),
        LENDERS,
        amount,
        FlowCategory.OPENING_BALANCE,
    )


def post_opening_receivable(
    ledger: Ledger, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Revenu du travail acquis au mois −1, encaissé au pas 0 (§3.3, J53)."""
    _post(
        ledger,
        OPENING_STEP,
        household_id,
        FINANCE,
        AccountId(AccountKind.RECEIVABLE, person_id),
        amount,
        FlowCategory.OPENING_BALANCE,
    )


# --- mouvements de trésorerie, d'actifs et de dette (SM9)


_HOUSEHOLD_ROUTES: dict[FlowCategory, tuple[AccountKind, AccountKind]] = {
    FlowCategory.SAVING_WITHDRAWAL: (AccountKind.ASSETS, AccountKind.CASH),
    FlowCategory.SAVING_DEPOSIT: (AccountKind.CASH, AccountKind.ASSETS),
    FlowCategory.BORROWING: (AccountKind.DEBT, AccountKind.CASH),
    FlowCategory.DEBT_REPAYMENT: (AccountKind.CASH, AccountKind.DEBT),
    FlowCategory.ASSET_INCOME: (AccountKind.FINANCE, AccountKind.CASH),
    FlowCategory.INTEREST_ACCRUED: (AccountKind.DEBT, AccountKind.LENDERS),
}
"""Comptes source et destination de chaque mouvement du foyer (SM9)."""
_EXTERNAL = frozenset({AccountKind.FINANCE, AccountKind.LENDERS})


def _route_account(kind: AccountKind, household_id: HouseholdId) -> AccountId:
    return AccountId(kind, None if kind in _EXTERNAL else household_id)


def household_move(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    category: FlowCategory,
    amount: Money,
    *,
    initiator: str = "",
) -> None:
    """Mouvement entre la trésorerie, les actifs, la dette et l'extérieur du foyer, selon la
    catégorie ; un montant nul n'écrit rien."""
    route = _HOUSEHOLD_ROUTES.get(category)
    if route is None:
        raise LedgerError(f"{household_id} au pas {step} : mouvement du foyer inconnu {category}")
    src, dst = (_route_account(kind, household_id) for kind in route)
    _post(ledger, step, household_id, src, dst, amount, category, initiator=initiator)


def personal_debt_move(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    category: FlowCategory,
    amount: Money,
) -> None:
    """Intérêts (dette → prêteurs) ou remboursement (bourse → dette) d'une dette d'études ;
    un montant nul n'écrit rien."""
    debt = AccountId(AccountKind.PERSONAL_DEBT, person_id)
    if category is FlowCategory.INTEREST_ACCRUED:
        src, dst = debt, LENDERS
    elif category is FlowCategory.DEBT_REPAYMENT:
        src, dst = AccountId(AccountKind.PURSE, person_id), debt
    else:
        raise LedgerError(
            f"{person_id} (foyer {household_id}) au pas {step} : mouvement de dette d'études"
            f" inconnu {category}"
        )
    _post(ledger, step, household_id, src, dst, amount, category, initiator=person_id)


# --- revenus : travail acquis puis encaissé (§3.3), pensions et transferts reçus (SM2)


def accrue_labor_income(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Travailler : ``yl`` acquis au pas t, en créance du membre (EMPLOYEURS → receivable_i).
    Un revenu nul n'écrit rien ; un revenu négatif est une erreur."""
    if amount < 0:
        raise ValueError(f"{person_id} au pas {step} : revenu du travail négatif {amount}")
    _post(
        ledger,
        step,
        household_id,
        AccountId(AccountKind.EMPLOYERS, None),
        AccountId(AccountKind.RECEIVABLE, person_id),
        amount,
        FlowCategory.LABOR_INCOME,
        initiator=person_id,
    )


def pooled_share(amount: Money, pooling: float) -> Money:
    """Part ``π × montant`` versée à la trésorerie, arrondie au centime (bancaire) ; le reste
    va à la bourse, si bien que les deux parts somment exactement au montant encaissé."""
    exact = amount * Decimal(repr(pooling))
    return exact.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_EVEN)


def encash(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    pooling: float,
) -> None:
    """Étape 0.3 : la créance acquise au pas précédent est encaissée — part ``π_i`` à la
    trésorerie du foyer, reste à la bourse personnelle (§3.1)."""
    receivable = AccountId(AccountKind.RECEIVABLE, person_id)
    amount = ledger.balance(receivable)
    to_cash = pooled_share(amount, pooling)
    for destination, part in (
        (AccountId(AccountKind.CASH, household_id), to_cash),
        (AccountId(AccountKind.PURSE, person_id), amount - to_cash),
    ):
        _post(
            ledger,
            step,
            household_id,
            receivable,
            destination,
            part,
            FlowCategory.ENCASHMENT,
            initiator=person_id,
        )


def pay_pension(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """Pension d'un retraité, versée à la trésorerie et attribuée au retraité (SM2, J47)."""
    _post(
        ledger,
        step,
        household_id,
        AccountId(AccountKind.STATE, None),
        AccountId(AccountKind.CASH, household_id),
        amount,
        FlowCategory.PUBLIC_CASH_TRANSFER,
        beneficiary=person_id,
        ref=PENSION_REF,
    )


def receive_remittance(
    ledger: Ledger, step: Step, household_id: HouseholdId, head_id: PersonId, amount: Money
) -> None:
    """Transfert reçu d'autres ménages, versé à la trésorerie et attribué au chef (SM2)."""
    _post(
        ledger,
        step,
        household_id,
        AccountId(AccountKind.OTHER_HOUSEHOLDS, None),
        AccountId(AccountKind.CASH, household_id),
        amount,
        FlowCategory.INTER_HOUSEHOLD_TRANSFER,
        beneficiary=head_id,
    )


# --- TEMPS 3.1 : consommation publique en nature (SM14, J78)


def provide_public_services(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    amounts: Mapping[NeedKind, Money],
) -> None:
    """``Cg`` : services publics consommés par la personne (``amounts``, FCFA par besoin,
    calculés par ``environment.public_inkind``), de l'ÉTAT vers le MARCHÉ, à son bénéfice,
    dans l'ordre de ``NeedKind`` ; un montant nul ou absent n'écrit rien, et aucun compte du
    foyer n'est touché.

    Référence : ODD v1.0 SM14, §3.1 TEMPS 3.1 (J78 (1))."""
    for need in NeedKind:
        _post(
            ledger,
            step,
            household_id,
            AccountId(AccountKind.STATE, None),
            AccountId(AccountKind.MARKET, None),
            amounts.get(need, ZERO),
            FlowCategory.PUBLIC_INKIND,
            need=need,
            beneficiary=person_id,
        )


# --- TEMPS 1.5 : l'action « time_use » (SM6.1, SM6.2 ; J79)


@dataclass(frozen=True, slots=True)
class TimeUseExecution:
    """Résultat de l'action ``time_use`` : ses refus motivés et, si elle est acceptée, l'issue
    de l'option (nouvelle occupation, fin de l'inscription)."""

    refusals: tuple[Refusal, ...]
    outcome: TimeUseOutcome | None  # None si l'action est refusée


def execute_time_use(
    action: TimeUseAction,
    *,
    emitter: PersonId,
    occupation: Occupation,
    age_years: float,
    work_capacity: float,
    params: EconomicParams,
) -> TimeUseExecution:
    """Contrôle puis traduit l'usage du temps d'un membre (SM6.1, SM6.2), sans écriture : le
    revenu de l'occupation est acquis au TEMPS 3 (``accrue_labor_income``).

    L'exécuteur calcule lui-même les options ouvertes (``environment.time_use_options``, à
    l'âge et à la capacité de travail wc du pas) : une option que le statut, l'âge ou la
    capacité du membre ne lui ouvre pas est refusée avec le motif ``option_unavailable`` ;
    l'appelant en fait une erreur dure en phase 1.

    Référence : ODD v2 SM6.2 ; J79.
    """
    options = time_use_options(
        occupation, age_years=age_years, work_capacity=work_capacity, params=params
    )
    if action.option not in options:
        refusal = Refusal(
            domain=action.domain, code=RefusalCode.OPTION_UNAVAILABLE, members=(emitter,)
        )
        return TimeUseExecution((refusal,), None)
    outcome = time_use_outcome(action.option, occupation, params.time_use)
    return TimeUseExecution((), outcome)


# --- TEMPS 1.5 : l'action « demand » (SM6.1)


def execute_demand(action: DemandAction, basis: DemandBasis, needs: Needs) -> DemandRecord:
    """Traduit la demande d'un membre en montants et en part vitale (SM6.1), sans écriture :
    la demande est consommée au TEMPS 3 (``execute_consumption``). Aucun refus n'est défini,
    puisque chaque membre ne demande que pour lui-même (J70)."""
    return DemandRecord(action, basis, member_demand(basis, action.food, action.other, needs))


# --- TEMPS 1.5, après la demande : l'action « care » (SM6.1 ; J80)


@dataclass(frozen=True, slots=True)
class CareExecution:
    """Résultat de l'action ``care`` : ses refus, ou la demande du malade selon la décision."""

    refusals: tuple[Refusal, ...]
    record: DemandRecord | None  # None si l'action est refusée


def care_decider(
    patient: PersonId, age_years: float, *, head_id: PersonId, decision_age: float
) -> PersonId:
    """Qui décide des soins d'un malade (SM6.1 ; J80 (2)) : lui-même s'il a au moins
    ``decision_age`` ans (``health.care_decision_age``), le chef sinon. L'orchestrateur consulte
    ce décideur, et ``execute_care`` contrôle l'émetteur par la même règle. ⚑ J80 (h) : en phase 4,
    la règle relèvera des institutions du foyer (``world/institutions.py``)."""
    return patient if age_years >= decision_age else head_id


def execute_care(
    action: CareAction,
    *,
    emitter: PersonId,
    head_id: PersonId,
    records: Sequence[DemandRecord],
    decision_age: float,
    needs: Needs,
) -> CareExecution:
    """Contrôle la décision de soins d'un malade et rend sa demande, sans écriture : la
    demande est consommée au TEMPS 3, et les cibles de l'allocation sont calculées sur la même
    base au TEMPS 2.

    Parameters
    ----------
    action
        Décision de soins (``seek`` ou ``postpone``) pour le membre ``action.member``.
    emitter
        Le décideur.
    head_id
        Chef de ménage, qui décide des soins d'un malade de moins de ``decision_age`` ans.
    records
        Demandes du pas (TEMPS 1.5), une par membre du foyer.
    decision_age
        ``health.care_decision_age`` : âge à partir duquel un malade décide de ses soins.
    needs
        Besoins (``needs.yaml``) : routine de santé et facteurs de niveau.

    Returns
    -------
    CareExecution
        Refus, dans cet ordre et au premier qui s'applique, nommant le malade :
        ``member_unknown`` (membre absent des demandes), ``not_sick`` (membre non perçu malade
        au TEMPS 1.1), ``not_authorized`` (émetteur autre que ``care_decider``). Sinon la
        demande du malade : telle quelle pour ``seek`` ; pour ``postpone``, ses niveaux
        traduits de nouveau, SANTÉ à la routine et part vitale sans la santé
        (``allocation.with_care``).

    Référence : ODD v2 SM6.1, SM6.2 ; J80.
    """
    patient = action.member

    def refused(code: RefusalCode) -> CareExecution:
        return CareExecution((Refusal(domain=action.domain, code=code, members=(patient,)),), None)

    record = next((r for r in records if r.person_id == patient), None)
    if record is None:
        return refused(RefusalCode.MEMBER_UNKNOWN)
    if not record.basis.sick:
        return refused(RefusalCode.NOT_SICK)
    decider = care_decider(
        patient, record.basis.age_years, head_id=head_id, decision_age=decision_age
    )
    if emitter != decider:
        return refused(RefusalCode.NOT_AUTHORIZED)
    return CareExecution((), with_care(record, action.option, needs))


# --- refus motivés (SM6.2)


def check_allocation(
    action: AllocationAction,
    *,
    emitter: PersonId,
    head_id: PersonId,
    members: Sequence[PersonId],
    demanded: Mapping[PersonId, DemandAction],
) -> tuple[Refusal, ...]:
    """Contrôles de l'action ``allocate`` que seul le monde peut faire (SM6.2) ; un tuple vide
    si l'action est acceptée. ``members`` : la composition du foyer ; ``demanded`` : la demande
    de chaque membre qui en a émis une au pas.

    Sous la règle « chef arbitre » (SM7, Q4), seul le chef de ménage alloue ; sinon, chaque
    motif est rapporté avec les membres en cause : identifiant hors du foyer, membre du foyer
    absent, niveau accordé au-dessus du niveau demandé."""
    domain = action.domain
    if emitter != head_id:
        return (Refusal(domain=domain, code=RefusalCode.NOT_AUTHORIZED, members=(emitter,)),)
    granted = {g.member: g for g in action.granted}
    unknown = tuple(pid for pid in granted if pid not in members)
    missing = tuple(pid for pid in members if pid not in granted)
    above = tuple(
        pid
        for pid, g in granted.items()
        if (demand := demanded.get(pid)) is not None
        and (
            _LEVEL_RANK[g.food] > _LEVEL_RANK[demand.food]
            or _LEVEL_RANK[g.other] > _LEVEL_RANK[demand.other]
        )
    )
    found = (
        (RefusalCode.MEMBER_UNKNOWN, unknown),
        (RefusalCode.MEMBER_MISSING, missing),
        (RefusalCode.ABOVE_DEMAND, above),
    )
    return tuple(
        Refusal(domain=domain, code=code, members=members) for code, members in found if members
    )


def allocation_targets(
    action: AllocationAction, bases: Sequence[DemandBasis], config: Needs
) -> tuple[MemberDemand, ...]:
    """Cible de chaque membre, dans l'ordre de ``bases`` : montants des niveaux accordés
    (SM6.1). Calcul pur, appelé par ``execute_allocate`` après le contrôle de l'action ; chaque
    membre de ``bases`` doit figurer dans ``action.granted``."""
    granted = {g.member: g for g in action.granted}
    return tuple(
        member_demand(basis, granted[basis.person_id].food, granted[basis.person_id].other, config)
        for basis in bases
    )


# --- TEMPS 2 : état financier, contrôle de l'action, F_house, puis le plan


def household_finances(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    *,
    arrears: Money,
    credit_limit: Money,
) -> HouseholdFinances:
    """État financier du foyer au TEMPS 2 : trésorerie, actifs et dette relus dans le Ledger,
    intérêts acquis au pas précédent (dus ce pas), arriérés et plafond de crédit du foyer."""
    debt = AccountId(AccountKind.DEBT, household_id)
    interest_due = ZERO
    if step > 0:
        interest_due = sum(
            (
                e.amount
                for e in ledger.entries(step - 1, household_id)
                if e.src == debt and e.category is FlowCategory.INTEREST_ACCRUED
            ),
            ZERO,
        )
    return HouseholdFinances(
        cash=ledger.balance(AccountId(AccountKind.CASH, household_id)),
        assets=ledger.balance(AccountId(AccountKind.ASSETS, household_id)),
        debt=owed(ledger.balance(debt)),
        arrears=arrears,
        interest_due=interest_due,
        credit_limit=credit_limit,
    )


@dataclass(frozen=True, slots=True)
class AllocationOutcome:
    """Issue de l'action ``allocate`` : ses refus, ou le mois exécuté si elle est acceptée."""

    refusals: tuple[Refusal, ...]
    month: MonthAllocation | None
    targets: tuple[MemberDemand, ...] = ()  # cibles des niveaux accordés, si elle est acceptée


def execute_allocate(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    action: AllocationAction,
    *,
    emitter: PersonId,
    head_id: PersonId,
    members: Sequence[PersonId],
    requests: Sequence[DemandRecord],
    finances: HouseholdFinances,
    housing: Money,
    needs: Needs,
    params: AllocationParams,
) -> AllocationOutcome:
    """Exécute l'action ``allocate`` (SM6.2) : contrôle (refus motivés), puis cibles des niveaux
    accordés, calcul du mois et écritures, seulement si l'action est acceptée. ``members`` : la
    composition du foyer, dans l'ordre des virements ; ``requests`` : la demande de chaque
    membre au pas. Un membre sans demande est un cas non défini (J69 (3)) : erreur."""
    by_member = {request.person_id: request for request in requests}
    if len(by_member) != len(requests) or set(by_member) != set(members):
        raise AllocationError(
            f"{household_id} au pas {step} : demandes {[r.person_id for r in requests]} pour"
            f" le foyer {list(members)}"
        )
    demanded = {pid: request.action for pid, request in by_member.items()}
    refusals = check_allocation(
        action, emitter=emitter, head_id=head_id, members=members, demanded=demanded
    )
    if refusals:
        return AllocationOutcome(refusals, None)
    bases = [by_member[pid].basis for pid in members]
    targets = allocation_targets(action, bases, needs)
    month = allocate_month(action.structure, targets, finances, housing=housing, params=params)
    _write_allocation(ledger, step, household_id, month, members)
    return AllocationOutcome((), month, targets)


def _write_allocation(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    month: MonthAllocation,
    members: Sequence[PersonId],
) -> None:
    """2.1 ``F_house`` (actifs, emprunt, charge), puis 2.5 le plan : entrées de trésorerie
    d'abord, puis service et remboursement, virement de chaque membre (dans l'ordre de
    ``members``), réserve d'épargne."""
    housing, plan = month.housing, month.plan
    outsiders = plan.grants.keys() - set(members)
    if outsiders:
        raise AllocationError(
            f"{household_id} au pas {step} : parts pour des non-membres {sorted(outsiders)}"
        )
    household_move(ledger, step, household_id, FlowCategory.SAVING_WITHDRAWAL, housing.withdrawal)
    household_move(ledger, step, household_id, FlowCategory.BORROWING, housing.borrowing)
    _post(
        ledger,
        step,
        household_id,
        AccountId(AccountKind.CASH, household_id),
        AccountId(AccountKind.MARKET, None),
        housing.paid,
        FlowCategory.HOUSING_CHARGE,
    )
    household_move(ledger, step, household_id, FlowCategory.SAVING_WITHDRAWAL, plan.withdrawal)
    household_move(ledger, step, household_id, FlowCategory.BORROWING, plan.borrowing)
    repayment = plan.service_paid + plan.extra_repayment
    household_move(ledger, step, household_id, FlowCategory.DEBT_REPAYMENT, repayment)
    for person_id in members:
        _post(
            ledger,
            step,
            household_id,
            AccountId(AccountKind.CASH, household_id),
            AccountId(AccountKind.MEMBER, person_id),
            plan.granted(person_id),
            FlowCategory.ALLOCATION,
            initiator=household_id,
        )
    household_move(ledger, step, household_id, FlowCategory.SAVING_DEPOSIT, plan.savings)


# --- fin du TEMPS 2, le mois qui précède la rentrée : l'action « enrollment » (SM6.1 ; J87)


@dataclass(frozen=True, slots=True)
class EnrollmentExecution:
    """Résultat de l'action ``enrollment`` : ses refus, ou l'inscription décidée."""

    refusals: tuple[Refusal, ...]
    enrolls: bool | None  # None si l'action est refusée


def execute_enrollment(
    action: EnrollmentAction,
    *,
    emitter: PersonId,
    head_id: PersonId,
    records: Sequence[SchoolRecord],
    params: Schooling,
) -> EnrollmentExecution:
    """Contrôle la décision d'inscription d'un membre et la rend, sans écriture : elle prend
    effet à la rentrée, et les frais sont demandés puis consommés comme tout besoin (SM4).

    Parameters
    ----------
    action
        Décision (``enroll`` ou ``not_enroll``) pour le membre ``action.member``.
    emitter
        Le décideur.
    head_id
        Chef de ménage, seul à décider des inscriptions (v1.0 SM10).
    records
        Situation de chaque membre du foyer à la rentrée suivante.
    params
        ``economic_params.schooling`` : âges.

    Returns
    -------
    EnrollmentExecution
        Refus, dans cet ordre et au premier qui s'applique, nommant le membre à inscrire :
        ``member_unknown`` (hors du foyer), ``not_eligible`` (membre non concerné,
        ``schooling.is_eligible``), ``not_authorized`` (émetteur autre que le chef). Sinon,
        l'inscription décidée.

    Référence : ODD v2 SM6.1, SM6.2 ; J87.
    """

    def refused(code: RefusalCode) -> EnrollmentExecution:
        refusal = Refusal(domain=action.domain, code=code, members=(action.member,))
        return EnrollmentExecution((refusal,), None)

    record = next((r for r in records if r.person_id == action.member), None)
    if record is None:
        return refused(RefusalCode.MEMBER_UNKNOWN)
    if not is_eligible(record, params):
        return refused(RefusalCode.NOT_ELIGIBLE)
    if emitter != head_id:
        return refused(RefusalCode.NOT_AUTHORIZED)
    return EnrollmentExecution((), action.option is EnrollmentOption.ENROLL)


# --- TEMPS 3 : consommation des demandes, bourse, dette d'études


def _consume(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    need: NeedKind,
    amount: Money,
    *,
    from_purse: bool = False,
) -> None:
    """Consommer, se soigner, étudier : compte de passage (ou bourse) → MARCHÉ, au bénéfice
    du titulaire."""
    kind = AccountKind.PURSE if from_purse else AccountKind.MEMBER
    _post(
        ledger,
        step,
        household_id,
        AccountId(kind, person_id),
        AccountId(AccountKind.MARKET, None),
        amount,
        FlowCategory.PRIVATE_CONSUMPTION,
        need=need,
        beneficiary=person_id,
        initiator=person_id,
    )


def execute_consumption(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    plan: AllocationPlan,
    demands: Sequence[MemberDemand],
    *,
    student_min_repayment: float,
) -> dict[PersonId, dict[NeedKind, Money]]:
    """3.1 : chaque membre dépense son allocation par besoin, complète ses AUTRES sur sa
    bourse jusqu'à sa demande, rembourse le minimum ``m_s`` de sa dette d'études (J53 (11)),
    puis rend à la trésorerie l'allocation non dépensée. Rend la consommation réalisée."""
    share = Decimal(repr(student_min_repayment))
    realised: dict[PersonId, dict[NeedKind, Money]] = {}
    for demand in demands:
        pid = demand.person_id
        purse = AccountId(AccountKind.PURSE, pid)
        consumed: dict[NeedKind, Money] = {}
        for need, amount in plan.grants.get(pid, {}).items():
            _consume(ledger, step, household_id, pid, need, amount)
            consumed[need] = consumed.get(need, ZERO) + amount
        gap = demand.amounts.get(NeedKind.OTHER, ZERO) - consumed.get(NeedKind.OTHER, ZERO)
        topped = min(ledger.balance(purse), max(ZERO, gap))
        _consume(ledger, step, household_id, pid, NeedKind.OTHER, topped, from_purse=True)
        if topped > 0:
            consumed[NeedKind.OTHER] = consumed.get(NeedKind.OTHER, ZERO) + topped
        debt = owed(ledger.balance(AccountId(AccountKind.PERSONAL_DEBT, pid)))
        repayment = min(ledger.balance(purse), q(debt * share))
        personal_debt_move(ledger, step, household_id, pid, FlowCategory.DEBT_REPAYMENT, repayment)
        member = AccountId(AccountKind.MEMBER, pid)
        _post(
            ledger,
            step,
            household_id,
            member,
            AccountId(AccountKind.CASH, household_id),
            ledger.balance(member),
            FlowCategory.ALLOCATION_RETURN,
            initiator=pid,
        )
        realised[pid] = consumed
    return realised


# --- TEMPS 3.3 : revenu des actifs, intérêts, coussin (SM9)


def close_finance(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    members: Sequence[PersonId],
    *,
    finance: Finance,
    reference_spending: Money,
) -> None:
    """Revenu des actifs, intérêts dus au pas suivant, intérêts des dettes d'études, puis
    trésorerie au-delà du coussin ``c_buf`` versée aux actifs (même ordre que la projection
    des options de référence, ``world.projection``)."""
    assets = ledger.balance(AccountId(AccountKind.ASSETS, household_id))
    household_move(
        ledger,
        step,
        household_id,
        FlowCategory.ASSET_INCOME,
        q(assets * Decimal(repr(finance.asset_rate))),
    )
    debt = owed(ledger.balance(AccountId(AccountKind.DEBT, household_id)))
    household_move(
        ledger,
        step,
        household_id,
        FlowCategory.INTEREST_ACCRUED,
        q(debt * Decimal(repr(finance.debt_rate))),
    )
    rate = Decimal(repr(finance.student_debt_rate))
    for person_id in members:
        personal = owed(ledger.balance(AccountId(AccountKind.PERSONAL_DEBT, person_id)))
        personal_debt_move(
            ledger, step, household_id, person_id, FlowCategory.INTEREST_ACCRUED, q(personal * rate)
        )
    buffer = q(reference_spending * Decimal(repr(finance.cash_buffer_months)))
    cash = ledger.balance(AccountId(AccountKind.CASH, household_id))
    surplus = max(ZERO, cash - buffer)
    household_move(ledger, step, household_id, FlowCategory.SAVING_DEPOSIT, surplus)
