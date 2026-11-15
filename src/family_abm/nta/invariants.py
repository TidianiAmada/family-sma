"""Invariants comptables INV-01 à INV-12 : échec dur, jamais d'avertissement (10 §12).

Chaque ``check_inv_xx`` lève ``InvariantViolation`` avec de quoi localiser la faute sans
débogueur. ``InvariantChecker`` les appelle à trois moments : fin de Temps 2 (INV-07, INV-09),
fin de Temps 3 avant la mesure (structure du ``Ledger``), après la mesure (identités NTA).
Les montants viennent du ``Ledger`` ; seuls INV-02 (caches), INV-08 (composition), INV-09
(décisions d'allocation) et INV-10 (parts) confrontent le ``Ledger`` à un état ou lisent un état.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from family_abm.agents.allocation import AllocationResult
from family_abm.agents.household import HouseholdAgent
from family_abm.core.errors import InvariantViolation
from family_abm.core.types import (
    MONEY_QUANTUM,
    WEIGHT_SUM_TOLERANCE,
    HouseholdId,
    Money,
    PersonId,
    Step,
    Tier,
)
from family_abm.decision.engine import Demand
from family_abm.economy.accounts import (
    CONSUMPTION_CATEGORIES,
    LIABILITY_ACCOUNTS,
    AccountId,
    AccountKind,
    FlowCategory,
    is_internal,
)
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.nta.accounts import NTAStepRecord

EPSILON = MONEY_QUANTUM
"""Tolérance des identités NTA : 0,01 FCFA (10 §12), convention de mesure à ne pas relâcher."""

_ZERO = Decimal(0)


def _balance(balances: Mapping[AccountId, Money], account: AccountId) -> Money:
    return balances.get(account, _ZERO)


def _total(entries: Iterable[LedgerEntry], category: FlowCategory) -> Money:
    return sum((e.amount for e in entries if e.category is category), _ZERO)


def _movements(entries: Iterable[LedgerEntry]) -> dict[AccountId, Money]:
    """Variation de chaque compte due aux écritures."""
    movements: dict[AccountId, Money] = {}
    for entry in entries:
        movements[entry.src] = movements.get(entry.src, _ZERO) - entry.amount
        movements[entry.dst] = movements.get(entry.dst, _ZERO) + entry.amount
    return movements


def _internal_accounts(household_id: HouseholdId, members: Sequence[PersonId]) -> list[AccountId]:
    wallets = [AccountId(AccountKind.PERSON_WALLET, person) for person in members]
    return [
        *wallets,
        AccountId(AccountKind.HOUSEHOLD_POT, household_id),
        AccountId(AccountKind.HOUSEHOLD_SAVINGS, household_id),
        AccountId(AccountKind.HOUSEHOLD_LOAN, household_id),
    ]


# --- structure du Ledger


def check_inv_01(
    step: Step,
    opening: Mapping[AccountId, Money],
    closing: Mapping[AccountId, Money],
    entries: Sequence[LedgerEntry],
) -> None:
    """INV-01 — double entrée : la somme de tous les soldes est exactement nulle."""
    total = sum(closing.values(), _ZERO)
    if total != 0:
        movements = _movements(entries)
        drifted = [
            str(account)
            for account in closing
            if _balance(closing, account) - _balance(opening, account)
            != movements.get(account, _ZERO)
        ]
        raise InvariantViolation(
            "INV-01",
            step,
            None,
            f"Σ soldes attendue 0, observée {total} ; comptes sans écriture correspondante : "
            f"{sorted(drifted)}",
        )


def _check_movements(
    step: Step,
    household_id: HouseholdId,
    accounts: Sequence[AccountId],
    entries: Sequence[LedgerEntry],
    opening: Mapping[AccountId, Money],
    closing: Mapping[AccountId, Money],
) -> None:
    movements = _movements(entries)
    known = set(accounts)
    foreign = sorted(str(a) for a in movements if is_internal(a.kind) and a not in known)
    if foreign:
        raise InvariantViolation(
            "INV-02", step, household_id, f"écritures sur des comptes hors du foyer : {foreign}"
        )
    for account in accounts:
        observed = _balance(closing, account) - _balance(opening, account)
        expected = movements.get(account, _ZERO)
        if observed != expected:
            raise InvariantViolation(
                "INV-02",
                step,
                household_id,
                f"compte {account} : variation attendue {expected}, observée {observed}, "
                f"écart {observed - expected}",
            )


def _check_caches(
    step: Step, household: HouseholdAgent, closing: Mapping[AccountId, Money]
) -> None:
    household_id = household.household_id
    state = household.state
    caches = [
        *(
            (AccountId(AccountKind.PERSON_WALLET, p.person_id), p.econ.wallet_cached)
            for p in household.members
        ),
        (AccountId(AccountKind.HOUSEHOLD_POT, household_id), state.cached_pot),
        (AccountId(AccountKind.HOUSEHOLD_SAVINGS, household_id), state.cached_savings),
        (AccountId(AccountKind.HOUSEHOLD_LOAN, household_id), state.cached_loan),
    ]
    for account, cached in caches:
        if cached != _balance(closing, account):
            raise InvariantViolation(
                "INV-02",
                step,
                household_id,
                f"compte {account} : cache {cached}, Ledger {_balance(closing, account)}",
            )


def check_inv_02(
    step: Step,
    household: HouseholdAgent,
    entries: Sequence[LedgerEntry],
    opening: Mapping[AccountId, Money],
    closing: Mapping[AccountId, Money],
) -> None:
    """INV-02 — chaque compte interne varie de ses entrées moins ses sorties ; cache = Ledger."""
    members = [p.person_id for p in household.members]
    accounts = _internal_accounts(household.household_id, members)
    _check_movements(step, household.household_id, accounts, entries, opening, closing)
    _check_caches(step, household, closing)


def check_inv_03(
    step: Step,
    household_id: HouseholdId,
    members: Sequence[PersonId],
    closing: Mapping[AccountId, Money],
) -> None:
    """INV-03 — portefeuilles, pot et épargne ≥ 0 ; prêt ≤ 0."""
    for account in _internal_accounts(household_id, members):
        balance = _balance(closing, account)
        invalid = balance > 0 if account.kind in LIABILITY_ACCOUNTS else balance < 0
        if invalid:
            raise InvariantViolation(
                "INV-03", step, household_id, f"compte {account} : solde interdit {balance}"
            )


def check_inv_08(
    step: Step,
    household_id: HouseholdId,
    entries: Sequence[LedgerEntry],
    members: Sequence[PersonId],
) -> None:
    """INV-08 — toute consommation a un besoin et un bénéficiaire membre du foyer.

    ``Ledger.post`` refuse déjà les champs manquants, mais ne connaît pas la composition du
    foyer : ce contrôle vérifie l'appartenance réelle.
    """
    known = frozenset(members)
    for entry in entries:
        if entry.category not in CONSUMPTION_CATEGORIES:
            continue
        if entry.need is None or entry.beneficiary not in known:
            raise InvariantViolation(
                "INV-08",
                step,
                household_id,
                f"écriture {entry.entry_id} ({entry.category}, {entry.src} → {entry.dst}) : "
                f"besoin {entry.need}, bénéficiaire {entry.beneficiary}",
            )


def check_inv_10(
    step: Step,
    household_id: HouseholdId,
    ownership: Mapping[PersonId, float],
    weights: Mapping[PersonId, float],
) -> None:
    """INV-10 — ``Σω = 1``, ``Σ weights = 1``, ω ≥ 0 (à 1e-12). Une part NaN échoue."""
    for name, shares in (("ω", ownership), ("weights", weights)):
        try:
            total = math.fsum(shares.values())
        except (ValueError, OverflowError) as error:  # parts infinies ou démesurées
            raise InvariantViolation(
                "INV-10", step, household_id, f"Σ {name} incalculable : {dict(shares)}"
            ) from error
        if not abs(total - 1.0) <= WEIGHT_SUM_TOLERANCE:
            raise InvariantViolation(
                "INV-10", step, household_id, f"Σ {name} attendue 1, observée {total!r}"
            )
    negative = {person: share for person, share in ownership.items() if not share >= 0}
    if negative:
        raise InvariantViolation("INV-10", step, household_id, f"parts ω négatives : {negative}")


# --- fin de Temps 2


def check_inv_07(
    step: Step,
    household_id: HouseholdId,
    entries: Sequence[LedgerEntry],
    debt_before: Money,
    debt_after: Money,
) -> None:
    """INV-07 — ``debt_t = debt_t−1 + intérêts + emprunts − remboursements``, exact."""
    expected = (
        debt_before
        + _total(entries, FlowCategory.INTEREST_ACCRUED)
        + _total(entries, FlowCategory.BORROWING)
        - _total(entries, FlowCategory.DEBT_REPAYMENT)
    )
    if debt_after != expected:
        raise InvariantViolation(
            "INV-07",
            step,
            household_id,
            f"dette attendue {expected}, observée {debt_after}, écart {debt_after - expected}",
        )


@dataclass(frozen=True, slots=True)
class _Financing:
    """Écritures de financement du pas et soldes du foyer en fin de Temps 2."""

    withdrawal: Money
    deposit: Money
    borrowing: Money
    repayment: Money
    pot: Money
    savings: Money
    debt: Money


def _check_grants(
    step: Step,
    household_id: HouseholdId,
    demands: Mapping[str, Demand],
    result: AllocationResult,
) -> None:
    allocated = sorted(a.demand_id for a in result.allocations)
    if allocated != sorted(demands):
        raise InvariantViolation(
            "INV-09",
            step,
            household_id,
            f"allocations {allocated} ne couvrant pas exactement les demandes {sorted(demands)}",
        )
    for allocation in result.allocations:
        demand = demands[allocation.demand_id]
        granted, requested = allocation.granted, demand.amount_requested
        partial_indivisible = not demand.divisible and granted not in (_ZERO, requested)
        if granted < 0 or granted > requested or partial_indivisible:
            raise InvariantViolation(
                "INV-09",
                step,
                household_id,
                f"demande {demand.demand_id} (divisible : {demand.divisible}) : "
                f"accordé {granted}, demandé {requested}",
            )


def _check_postings(
    step: Step, household_id: HouseholdId, result: AllocationResult, financing: _Financing
) -> None:
    pairs = (
        ("retrait", result.withdrawal, financing.withdrawal),
        ("dépôt", result.deposit, financing.deposit),
        ("emprunt", result.borrowing, financing.borrowing),
        ("remboursement", result.repayment_paid, financing.repayment),
    )
    for name, decided, posted in pairs:
        if decided != posted:
            raise InvariantViolation(
                "INV-09", step, household_id, f"{name} décidé {decided}, écritures {posted}"
            )


def _check_deposit(
    step: Step,
    household_id: HouseholdId,
    demands: Mapping[str, Demand],
    result: AllocationResult,
) -> None:
    granted_saving = sum(
        (a.granted for a in result.allocations if demands[a.demand_id].tier is Tier.SAVING),
        _ZERO,
    )
    if result.deposit != granted_saving:
        raise InvariantViolation(
            "INV-09",
            step,
            household_id,
            f"dépôt {result.deposit}, épargne accordée {granted_saving}",
        )


def _check_sources(
    step: Step, household_id: HouseholdId, credit_limit: Money, financing: _Financing
) -> None:
    debt_before = financing.debt - financing.borrowing + financing.repayment
    margin = max(_ZERO, credit_limit - debt_before)
    if financing.borrowing > margin:
        raise InvariantViolation(
            "INV-09",
            step,
            household_id,
            f"emprunt {financing.borrowing} au-delà de la marge {margin} "
            f"(plafond {credit_limit}, dette avant financement {debt_before})",
        )
    savings_before = financing.savings + financing.withdrawal - financing.deposit
    if financing.withdrawal > savings_before:
        raise InvariantViolation(
            "INV-09",
            step,
            household_id,
            f"retrait {financing.withdrawal} au-delà de l'épargne {savings_before}",
        )


def _check_resources(
    step: Step, household_id: HouseholdId, result: AllocationResult, financing: _Financing
) -> None:
    granted = sum((a.granted for a in result.allocations), _ZERO)
    housing = sum(result.housing_paid.values(), _ZERO)
    uses = granted + housing + result.repayment_paid
    # pot avant financement + retrait + emprunt : retrait et emprunt s'annulent
    resources = financing.pot + financing.repayment + financing.deposit
    if uses > resources:
        raise InvariantViolation(
            "INV-09",
            step,
            household_id,
            f"emplois {uses} (accordé {granted}, logement {housing}, "
            f"échéance {result.repayment_paid}) au-delà des ressources {resources}",
        )


def check_inv_09(
    step: Step,
    household_id: HouseholdId,
    demands: Mapping[str, Demand],
    result: AllocationResult,
    credit_limit: Money,
    entries: Sequence[LedgerEntry],
    balances: Mapping[AccountId, Money],
) -> None:
    """INV-09 — allocations cohérentes, financements dans les ressources et la marge de crédit.

    La borne d'emprunt porte sur la dette **avant** financement, reconstituée depuis les
    écritures du pas : celle que ``allocate()`` a reçue. La marge est plafonnée à 0 par le
    bas : une dette déjà au-delà du plafond interdit tout emprunt (J30).
    """
    financing = _Financing(
        withdrawal=_total(entries, FlowCategory.SAVING_WITHDRAWAL),
        deposit=_total(entries, FlowCategory.SAVING_DEPOSIT),
        borrowing=_total(entries, FlowCategory.BORROWING),
        repayment=_total(entries, FlowCategory.DEBT_REPAYMENT),
        pot=_balance(balances, AccountId(AccountKind.HOUSEHOLD_POT, household_id)),
        savings=_balance(balances, AccountId(AccountKind.HOUSEHOLD_SAVINGS, household_id)),
        debt=-_balance(balances, AccountId(AccountKind.HOUSEHOLD_LOAN, household_id)),
    )
    _check_grants(step, household_id, demands, result)
    _check_postings(step, household_id, result, financing)
    _check_deposit(step, household_id, demands, result)
    _check_sources(step, household_id, credit_limit, financing)
    _check_resources(step, household_id, result, financing)


# --- identités NTA


def check_inv_04(records: Sequence[NTAStepRecord]) -> None:
    """INV-04 — identité NTA individuelle : ``|residual_i| ≤ ε``."""
    for record in records:
        if abs(record.residual) > EPSILON:
            raise InvariantViolation(
                "INV-04",
                record.step,
                record.household_id,
                f"personne {record.person_id} : résidu {record.residual}",
            )


def check_inv_05(step: Step, household_id: HouseholdId, records: Sequence[NTAStepRecord]) -> None:
    """INV-05 — ``|Σ (τ⁺intra − τ⁻intra)| ≤ ε`` par foyer."""
    total = sum((r.tau_in_intra - r.tau_out_intra for r in records), _ZERO)
    if abs(total) > EPSILON:
        detail = {r.person_id: str(r.tau_in_intra - r.tau_out_intra) for r in records}
        raise InvariantViolation(
            "INV-05", step, household_id, f"Σ τ intra attendue 0, observée {total} ; {detail}"
        )


def check_inv_06(step: Step, household_id: HouseholdId, records: Sequence[NTAStepRecord]) -> None:
    """INV-06 — désépargne du foyer ; la part publique en nature compense Cg."""
    labor = sum((r.yl for r in records), _ZERO)
    assets = sum((r.ya for r in records), _ZERO)
    public = sum((r.tau_in_pub - r.cg - r.tau_out_pub for r in records), _ZERO)
    inter = sum((r.tau_in_inter - r.tau_out_inter for r in records), _ZERO)
    consumption = sum((r.cf for r in records), _ZERO)
    saving = sum((r.s for r in records), _ZERO)
    gap = labor + assets + public + inter - consumption - saving
    if abs(gap) > EPSILON:
        raise InvariantViolation(
            "INV-06",
            step,
            household_id,
            f"désépargne : écart {gap} (ΣYl {labor}, ΣYa {assets}, τ public espèces {public}, "
            f"τ inter {inter}, ΣCf {consumption}, ΣS {saving})",
        )


def check_inv_11(step: Step, household_id: HouseholdId, records: Sequence[NTAStepRecord]) -> None:
    """INV-11 — ``|Σ tau_net_imputed| ≤ ε`` par foyer."""
    total = sum((r.tau_net_imputed for r in records), _ZERO)
    if abs(total) > EPSILON:
        detail = {r.person_id: str(r.tau_net_imputed) for r in records}
        raise InvariantViolation(
            "INV-11", step, household_id, f"Σ τ imputé attendue 0, observée {total} ; {detail}"
        )


def check_inv_12(
    step: Step,
    household_id: HouseholdId,
    entries: Sequence[LedgerEntry],
    members: Sequence[PersonId],
    collected: Mapping[PersonId, tuple[Decimal, Decimal]],
) -> None:
    """INV-12 — ``(cf, yl)`` collectés pour chaque membre = écritures du pas, à ε.

    Appelé par la collecte (T-014). Un membre absent de ``collected`` échoue.
    """
    expected_cf = dict.fromkeys(members, _ZERO)
    expected_yl = dict.fromkeys(members, _ZERO)
    for entry in entries:
        if entry.category is FlowCategory.PRIVATE_CONSUMPTION and entry.beneficiary in expected_cf:
            expected_cf[entry.beneficiary] += entry.amount
        elif entry.category is FlowCategory.LABOR_INCOME and entry.dst.owner in expected_yl:
            expected_yl[entry.dst.owner] += entry.amount
    for person in members:
        if person not in collected:
            raise InvariantViolation("INV-12", step, household_id, f"{person} non collecté")
        cf, yl = collected[person]
        if abs(cf - expected_cf[person]) > EPSILON or abs(yl - expected_yl[person]) > EPSILON:
            raise InvariantViolation(
                "INV-12",
                step,
                household_id,
                f"personne {person} : cf collecté {cf}, attendu {expected_cf[person]} ; "
                f"yl collecté {yl}, attendu {expected_yl[person]}",
            )


class InvariantChecker:
    """Vérifie les invariants d'un run, à chaque pas ou tous les ``period`` pas.

    ``every_step`` est tiré une fois par run (``checks.invariant_run_sample_rate``) ; un run
    non échantillonné reste vérifié aux pas ``period − 1``, ``2·period − 1``, etc., et à son
    dernier pas : les invariants ne sont jamais désactivés (03 §2). Les soldes de début de
    pas suivent tous les pas, vérifiés ou non.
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
        # vérifications passées : un appel de check_inv_xx réussi, global ou par foyer
        self.checks_passed = 0

    def is_checked(self, step: Step) -> bool:
        return self.every_step or step == self._last_step or (step + 1) % self._period == 0

    def _entries_by_household(self, step: Step) -> dict[HouseholdId, list[LedgerEntry]]:
        grouped: dict[HouseholdId, list[LedgerEntry]] = {}
        for entry in self._ledger.entries(step):
            grouped.setdefault(entry.household_id, []).append(entry)
        return grouped

    def after_time2(self, step: Step) -> None:
        """Fin de Temps 2 : équation de la dette, cohérence des allocations de chaque foyer."""
        if not self.is_checked(step):
            return
        balances = self._ledger.balances_snapshot()
        grouped = self._entries_by_household(step)
        for household in self._households:
            household_id = household.household_id
            entries = grouped.get(household_id, [])
            loan = AccountId(AccountKind.HOUSEHOLD_LOAN, household_id)
            debt_before = -_balance(self._opening, loan)
            check_inv_07(step, household_id, entries, debt_before, -_balance(balances, loan))
            if household.last_result is None:
                raise InvariantViolation("INV-09", step, household_id, "Temps 2 sans allocation")
            demands = {d.demand_id: d for ds in household.demand_sets.values() for d in ds.demands}
            check_inv_09(
                step,
                household_id,
                demands,
                household.last_result,
                household.state.credit_limit,
                entries,
                balances,
            )
            self.checks_passed += 2

    def after_time3(self, step: Step) -> None:
        """Fin de Temps 3, avant la mesure : structure du ``Ledger`` et parts."""
        closing = self._ledger.balances_snapshot()
        if self.is_checked(step):
            check_inv_01(step, self._opening, closing, self._ledger.entries(step))
            grouped = self._entries_by_household(step)
            unknown = grouped.keys() - {h.household_id for h in self._households}
            if unknown:
                raise InvariantViolation(
                    "INV-02", step, None, f"écritures de foyers inconnus : {sorted(unknown)}"
                )
            for household in self._households:
                household_id = household.household_id
                entries = grouped.get(household_id, [])
                members = [p.person_id for p in household.members]
                check_inv_08(step, household_id, entries, members)
                check_inv_02(step, household, entries, self._opening, closing)
                check_inv_03(step, household_id, members, closing)
                check_inv_10(step, household_id, household.state.ownership, household.state.weights)
                self.checks_passed += 4
            self.checks_passed += 1
        self._opening = closing

    def after_measure(self, step: Step, records: Sequence[NTAStepRecord]) -> None:
        """Après la mesure : identités NTA, par personne puis par foyer."""
        if not self.is_checked(step):
            return
        check_inv_04(records)
        by_household: dict[HouseholdId, list[NTAStepRecord]] = {}
        for record in records:
            by_household.setdefault(record.household_id, []).append(record)
        for household_id, rows in by_household.items():
            check_inv_05(step, household_id, rows)
            check_inv_06(step, household_id, rows)
            check_inv_11(step, household_id, rows)
            self.checks_passed += 3
        self.checks_passed += 1

    def after_collection(
        self,
        step: Step,
        household: HouseholdAgent,
        entries: Sequence[LedgerEntry],
        collected: Mapping[PersonId, tuple[Decimal, Decimal]],
    ) -> None:
        """Collecte d'un foyer : ``(cf, yl)`` des lignes de ``person_steps`` contre ses
        écritures du pas (INV-12). Appelé seulement quand ``person_steps`` est collecté."""
        if not self.is_checked(step):
            return
        household_id = household.household_id
        members = [p.person_id for p in household.members]
        check_inv_12(step, household_id, entries, members, collected)
        self.checks_passed += 1
