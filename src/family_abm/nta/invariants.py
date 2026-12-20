"""Invariants du Ledger (ODD SM13) : échec dur, jamais d'avertissement.

Chaque ``check_*`` lève ``InvariantViolation`` avec de quoi localiser la faute sans
débogueur. Les invariants du Ledger sont **exacts** : toutes les écritures sont en ``Decimal``
au centime (J46). La tolérance relative ``ε = 1e−9 × total des flux du foyer au pas`` est
réservée aux identités NTA I3–I5, qui comportent des parts non quantifiées (TVA, parts de
``F_house``, taux de la règle du manuel), calculées dans le contexte décimal ``NTA_CONTEXT``.

- **I1** partie double : la somme des soldes de tous les comptes est nulle ; complété (J45)
  par la variation de chaque compte interne égale à ses écritures, et par l'égalité des
  caches d'état avec le Ledger (règle 4) ;
- **I2** patrimoine du foyer : Δ(patrimoine) = Yl + Ya + transferts publics monétaires +
  transferts inter-ménages nets − consommation − intérêts (J44 : ``arrears`` n'est pas
  soustrait, les arriérés sont dans ``debt``) ;
- **I6** équation de la dette, exacte, appliquée à la dette du foyer et à chaque dette
  d'études (J45) ;
- **I7** trésorerie et bourses ≥ 0 ; 0 ≤ arriérés ≤ dette (J44) ; l'emprunt ne porte jamais
  la dette au-delà du plafond : après chaque écriture d'emprunt, dans l'ordre du Ledger, la
  dette courante est ≤ L (J53 (d), J55). Le plafond peut baisser sous la dette (revenu en
  baisse) et les intérêts l'y porter sans faute : seule la décision d'emprunter est bornée.

- **I3** identité NTA par personne, module comportemental (SM14) :
  ``Cf + Cg − Yl = (τ⁺ − τ⁻) + (Ya − S)`` ;
- **I4** identité NTA par personne, module imputé (SM15), les transferts intra-ménage étant
  ceux de la règle et les réallocations par les actifs celles qu'elle attribue au chef ;
- **I5** les transferts intra-ménage nets somment à zéro dans chaque foyer, pour chaque module.

I3–I5 sont vérifiés après la mesure (§3.1, 3.7), aux mêmes pas que les invariants du Ledger.
"""

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal, localcontext

from family_abm.agents.household import HouseholdAgent
from family_abm.core.errors import InvariantViolation
from family_abm.core.types import NTA_CONTEXT, HouseholdId, Money, Step
from family_abm.nta.measure import HouseholdMeasure
from family_abm.world.accounts import (
    INCOME_CATEGORIES,
    LIABILITY_ACCOUNTS,
    OUTLAY_CATEGORIES,
    AccountId,
    AccountKind,
    FlowCategory,
    is_internal,
)
from family_abm.world.finance import owed
from family_abm.world.ledger import Ledger, LedgerEntry

RELATIVE_TOLERANCE = Decimal("1e-9")
"""ε relatif de l'ODD SM13, réservé aux identités NTA I3–I5 (J46) : 1e−9 × total des flux."""

_ZERO = Decimal(0)

type Balances = Mapping[AccountId, Money]


def tolerance(entries: Iterable[LedgerEntry]) -> Decimal:
    """``ε = 1e−9 × Σ montants`` des écritures du pas (identités NTA I3–I5)."""
    return RELATIVE_TOLERANCE * sum((e.amount for e in entries), _ZERO)


def _balance(balances: Balances, account: AccountId) -> Money:
    return balances.get(account, _ZERO)


def _movements(entries: Iterable[LedgerEntry]) -> dict[AccountId, Money]:
    movements: dict[AccountId, Money] = {}
    for entry in entries:
        movements[entry.src] = movements.get(entry.src, _ZERO) - entry.amount
        movements[entry.dst] = movements.get(entry.dst, _ZERO) + entry.amount
    return movements


def internal_accounts(household: HouseholdAgent) -> list[AccountId]:
    """Comptes internes du foyer et de ses membres (ODD SM13)."""
    people = [p.person_id for p in household.members]
    personal = [
        AccountId(kind, person)
        for person in people
        for kind in (
            AccountKind.RECEIVABLE,
            AccountKind.PURSE,
            AccountKind.MEMBER,
            AccountKind.PERSONAL_DEBT,
        )
    ]
    shared = [
        AccountId(kind, household.household_id)
        for kind in (AccountKind.CASH, AccountKind.ASSETS, AccountKind.DEBT)
    ]
    return personal + shared


# --- I1 partie double


def check_i1_global(
    step: Step, opening: Balances, closing: Balances, entries: Sequence[LedgerEntry]
) -> None:
    """I1 : la somme des soldes de tous les comptes, extérieurs compris, est nulle (exact).

    En cas d'écart, le message nomme les comptes dont la variation du pas diffère de leurs
    écritures."""
    total = sum(closing.values(), _ZERO)
    if total != 0:
        movements = _movements(entries)
        drifted = sorted(
            str(account)
            for account in set(closing) | set(opening)
            if _balance(closing, account) - _balance(opening, account)
            != movements.get(account, _ZERO)
        )
        raise InvariantViolation(
            "I1",
            step,
            None,
            f"Σ soldes attendue 0, observée {total} ; comptes en écart : {drifted}",
        )


def check_i1_household(
    step: Step,
    household: HouseholdAgent,
    entries: Sequence[LedgerEntry],
    opening: Balances,
    closing: Balances,
) -> None:
    """I1 (complément, J45) : chaque compte interne varie de ses écritures du pas, aucune
    écriture ne touche un compte interne d'un autre foyer, et chaque cache d'état égale le
    Ledger."""
    household_id = household.household_id
    accounts = internal_accounts(household)
    known = set(accounts)
    movements = _movements(entries)
    foreign = sorted(str(a) for a in movements if is_internal(a.kind) and a not in known)
    if foreign:
        raise InvariantViolation("I1", step, household_id, f"comptes hors du foyer : {foreign}")
    for account in accounts:
        observed = _balance(closing, account) - _balance(opening, account)
        expected = movements.get(account, _ZERO)
        if observed != expected:
            raise InvariantViolation(
                "I1",
                step,
                household_id,
                f"compte {account} : variation {observed}, écritures {expected}",
            )
    for account, cached in _caches(household):
        held = _balance(closing, account)
        ledger_value = owed(held) if account.kind in LIABILITY_ACCOUNTS else held
        if cached != ledger_value:
            raise InvariantViolation(
                "I1",
                step,
                household_id,
                f"compte {account} : cache {cached}, Ledger {ledger_value}",
            )


def _caches(household: HouseholdAgent) -> list[tuple[AccountId, Money]]:
    """Caches d'état du Ledger ; les passifs sont mis en cache en montant dû (positif)."""
    state = household.state
    household_id = household.household_id
    caches = [
        (AccountId(AccountKind.CASH, household_id), state.cash_cached),
        (AccountId(AccountKind.ASSETS, household_id), state.assets_cached),
        (AccountId(AccountKind.DEBT, household_id), state.debt_cached),
    ]
    for person in household.members:
        caches.append((AccountId(AccountKind.PURSE, person.person_id), person.econ.purse_cached))
        caches.append(
            (
                AccountId(AccountKind.PERSONAL_DEBT, person.person_id),
                person.econ.personal_debt_cached,
            )
        )
    return caches


# --- I2 patrimoine


def check_i2(
    step: Step,
    household: HouseholdAgent,
    entries: Sequence[LedgerEntry],
    opening: Balances,
    closing: Balances,
) -> None:
    """I2 : Δ(patrimoine) = revenus + transferts monétaires nets − consommation − intérêts.

    Patrimoine = somme des soldes internes (les passifs ont un solde négatif) : trésorerie,
    actifs, créances, bourses, comptes de passage, moins dette et dettes d'études.
    """
    accounts = internal_accounts(household)
    change = sum((_balance(closing, a) - _balance(opening, a) for a in accounts), _ZERO)
    inflows = sum((e.amount for e in entries if e.category in INCOME_CATEGORIES), _ZERO)
    outlays = sum((e.amount for e in entries if e.category in OUTLAY_CATEGORIES), _ZERO)
    inter = sum(
        (
            e.amount if e.src.kind is AccountKind.OTHER_HOUSEHOLDS else -e.amount
            for e in entries
            if e.category is FlowCategory.INTER_HOUSEHOLD_TRANSFER
        ),
        _ZERO,
    )
    expected = inflows + inter - outlays
    if change != expected:
        raise InvariantViolation(
            "I2",
            step,
            household.household_id,
            f"Δ patrimoine {change}, attendu {expected} (revenus {inflows}, inter-ménages "
            f"{inter}, consommation et intérêts {outlays})",
        )


# --- I6 dette


def check_i6(
    step: Step,
    household_id: HouseholdId,
    account: AccountId,
    entries: Sequence[LedgerEntry],
    opening: Balances,
    closing: Balances,
) -> None:
    """I6 : ``dette_{t+1} = dette_t + emprunts + intérêts − remboursements``, exacte."""
    before, after = owed(_balance(opening, account)), owed(_balance(closing, account))
    concerned = [e for e in entries if account in (e.src, e.dst)]
    expected = (
        before
        + sum((e.amount for e in concerned if e.category is FlowCategory.BORROWING), _ZERO)
        + sum((e.amount for e in concerned if e.category is FlowCategory.INTEREST_ACCRUED), _ZERO)
        - sum((e.amount for e in concerned if e.category is FlowCategory.DEBT_REPAYMENT), _ZERO)
    )
    if after != expected:
        raise InvariantViolation(
            "I6",
            step,
            household_id,
            f"{account} : dette {after}, attendue {expected}, écart {after - expected}",
        )


# --- I7 bornes


def check_i7(
    step: Step,
    household: HouseholdAgent,
    entries: Sequence[LedgerEntry],
    opening: Balances,
    closing: Balances,
) -> None:
    """I7 : trésorerie et bourses ≥ 0 ; 0 ≤ arriérés ≤ dette (les arriérés sont une part de la
    dette, J44) ; après chaque écriture d'emprunt, dans l'ordre du Ledger, la dette courante
    ne dépasse pas le plafond L, qui doit exister (SM12, J53 (d), J55)."""
    household_id = household.household_id
    accounts = [AccountId(AccountKind.CASH, household_id)] + [
        AccountId(AccountKind.PURSE, p.person_id) for p in household.members
    ]
    for account in accounts:
        if _balance(closing, account) < 0:
            raise InvariantViolation(
                "I7", step, household_id, f"{account} négatif : {_balance(closing, account)}"
            )
    debt_account = AccountId(AccountKind.DEBT, household_id)
    debt = owed(_balance(closing, debt_account))
    arrears = household.state.arrears
    if not _ZERO <= arrears <= debt:
        raise InvariantViolation(
            "I7", step, household_id, f"arriérés {arrears} hors de [0, dette {debt}]"
        )
    limit = household.state.credit_limit
    running = owed(_balance(opening, debt_account))
    for entry in entries:  # dans l'ordre du Ledger
        if debt_account not in (entry.src, entry.dst):
            continue
        if entry.category is FlowCategory.DEBT_REPAYMENT:
            running -= entry.amount
            continue
        running += entry.amount  # emprunt ou intérêts
        if entry.category is not FlowCategory.BORROWING:
            continue
        if limit is None:
            raise InvariantViolation(
                "I7", step, household_id, f"emprunt {entry.amount} sans plafond de crédit"
            )
        if running > limit:
            raise InvariantViolation(
                "I7",
                step,
                household_id,
                f"emprunt {entry.amount} : dette {running} au-delà du plafond {limit}",
            )


# --- I3, I4, I5 : identités NTA (SM14, SM15), à ε relatif près (J46)


def check_i3(step: Step, measure: HouseholdMeasure, epsilon: Decimal) -> None:
    """I3 : identité comportementale de chaque personne."""
    for record in measure.records:
        if abs(record.residual) > epsilon:
            raise InvariantViolation(
                "I3",
                step,
                measure.household_id,
                f"{record.person_id} : résidu {record.residual} > ε {epsilon} (LCD {record.lcd})",
            )


def check_i4(step: Step, measure: HouseholdMeasure, epsilon: Decimal) -> None:
    """I4 : identité de chaque personne avec les transferts imputés par la règle du manuel."""
    for record in measure.records:
        if abs(record.residual_imputed) > epsilon:
            raise InvariantViolation(
                "I4",
                step,
                measure.household_id,
                f"{record.person_id} : résidu {record.residual_imputed} > ε {epsilon} "
                f"(transfert imputé net {record.tau_net_imputed})",
            )


def check_i5(step: Step, measure: HouseholdMeasure, epsilon: Decimal) -> None:
    """I5 : transferts intra-ménage nets de somme nulle, pour chaque module."""
    totals = {
        "comportemental": sum((r.tau_net_behav for r in measure.records), _ZERO),
        "imputé": sum((r.tau_net_imputed for r in measure.records), _ZERO),
    }
    for module, total in totals.items():
        if abs(total) > epsilon:
            raise InvariantViolation(
                "I5",
                step,
                measure.household_id,
                f"module {module} : transferts intra-ménage nets de somme {total} > ε {epsilon}",
            )


def check_nta(step: Step, measure: HouseholdMeasure, entries: Iterable[LedgerEntry]) -> None:
    """I3, I4 et I5 d'un foyer au pas, à ``ε = 1e−9 ×`` total des flux du foyer au pas, dans
    le contexte décimal ``NTA_CONTEXT``."""
    with localcontext(NTA_CONTEXT):
        epsilon = tolerance(entries)
        check_i3(step, measure, epsilon)
        check_i4(step, measure, epsilon)
        check_i5(step, measure, epsilon)


# --- vérificateur


class InvariantChecker:
    """Vérifie les invariants d'un run, à chaque pas ou tous les ``period`` pas (J28).

    ``every_step`` est tiré une fois par run (``checks.invariant_run_sample_rate``) ; un run
    non échantillonné reste vérifié aux pas ``period − 1``, ``2·period − 1``…, et à son
    dernier pas. Les soldes de début de pas suivent tous les pas, vérifiés ou non.
    """

    def __init__(
        self,
        ledger: Ledger,
        households: Sequence[HouseholdAgent],
        *,
        every_step: bool,
        period: int,
        last_step: Step,
    ) -> None:
        self._ledger = ledger
        self._households = households
        self.every_step = every_step
        self._period = period
        self._last_step = last_step
        self._opening = ledger.balances_snapshot()
        self.checks_passed = 0  # appels de vérification réussis, globaux ou par foyer

    def is_checked(self, step: Step) -> bool:
        return self.every_step or step == self._last_step or (step + 1) % self._period == 0

    def after_close(self, step: Step) -> None:
        """Clôture du pas (ODD §3.1, 3.6) : I1, I2, I6, I7."""
        closing = self._ledger.balances_snapshot()
        if self.is_checked(step):
            entries = self._ledger.entries(step)
            grouped: dict[HouseholdId, list[LedgerEntry]] = {}
            for entry in entries:
                grouped.setdefault(entry.household_id, []).append(entry)
            unknown = grouped.keys() - {h.household_id for h in self._households}
            if unknown:
                raise InvariantViolation(
                    "I1", step, None, f"écritures de foyers inconnus : {sorted(unknown)}"
                )
            # par foyer d'abord : une faute y est localisée (foyer, compte)
            for household in self._households:
                own = grouped.get(household.household_id, [])
                check_i1_household(step, household, own, self._opening, closing)
                check_i2(step, household, own, self._opening, closing)
                liabilities = [AccountId(AccountKind.DEBT, household.household_id)] + [
                    AccountId(AccountKind.PERSONAL_DEBT, p.person_id) for p in household.members
                ]
                for account in liabilities:
                    check_i6(step, household.household_id, account, own, self._opening, closing)
                check_i7(step, household, own, self._opening, closing)
                self.checks_passed += 3 + len(liabilities)
            check_i1_global(step, self._opening, closing, entries)
            self.checks_passed += 1
        self._opening = closing
