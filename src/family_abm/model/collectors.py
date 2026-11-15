"""Collecte : états, écritures et mesure de chaque pas → tables de 04 §2 (10 §14).

La collecte lit le modèle après la mesure NTA et avant le vieillissement : les lignes d'un
pas portent l'âge et le profil en vigueur pendant ce pas. Les montants passent du
``Decimal`` au ``float`` ici, et nulle part avant. Les colonnes V2/V3 portent leur valeur
neutre (02 §4). Les lignes d'un pas ne sont transmises aux tables qu'après la vérification
d'INV-12 sur les valeurs écrites, pour tous les foyers : un pas refusé n'apparaît dans
aucune table. Elles partent sur disque par blocs de 12 pas (04 §1).

Les ratios par pas de ``household_steps`` (``debt_to_income``, ``savings_rate_12m``,
``rav_per_eq``) suivent les formules de 04 §3.1 sur les 12 derniers pas disponibles, pas
courant compris, et sont nuls quand le dénominateur l'est (J31, J32). La table ``metrics``
n'est pas écrite ici : le point d'entrée (T-016) l'écrit à partir d'``analysis/indicators.py``.
"""

import dataclasses
import json
import subprocess
from collections import deque
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from importlib import metadata
from pathlib import Path
from typing import Any, Literal

import yaml

from family_abm.agents.household import HouseholdAgent
from family_abm.agents.person import PersonAgent
from family_abm.config.loader import config_hash, is_illustrative
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    DemandStatus,
    Emotion,
    HouseholdId,
    Money,
    NeedKind,
    Step,
    Tier,
)
from family_abm.decision.engine import AlternativeEval, DecisionTrace, EffectiveCognitiveProfile
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger, LedgerEntry
from family_abm.io.parquet import NTA_PROFILE_COLUMNS, NTA_STEP_COLUMNS, Row, RunWriter
from family_abm.model.events import ModelEvent
from family_abm.nta.accounts import NTAStepRecord
from family_abm.nta.attribution import TransferMatrix
from family_abm.nta.invariants import InvariantChecker
from family_abm.nta.profiles import AgeProfileAccumulator, annual_transfer_matrix

PACKAGE = "family-abm"
_ZERO = Decimal(0)

type RunStatus = Literal["completed", "failed"]


def tables_for(config: SimulationConfig) -> list[str]:
    """Tables écrites selon ``output.collect`` ; ``demands`` et ``events`` le sont toujours."""
    collect = config.output.collect
    tables = ["demands", "events"]
    if collect.person_steps:
        tables.append("person_steps")
    if collect.household_steps:
        tables.append("household_steps")
    if collect.ledger:
        tables.append("ledger")
    if collect.decisions != "none":
        tables.append("decisions")
    if collect.nta:
        tables += ["nta_person_steps", "nta_transfer_matrix", "nta_age_profile"]
    return tables


def _money(amount: Decimal) -> float:
    return float(amount)


def _ratio(numerator: Decimal, denominator: Decimal) -> float | None:
    return float(numerator / denominator) if denominator > 0 else None


def _total(entries: Sequence[LedgerEntry], category: FlowCategory) -> Decimal:
    return sum((e.amount for e in entries if e.category is category), _ZERO)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _alternative_json(alternative: AlternativeEval) -> dict[str, Any]:
    return {
        "alternative_id": alternative.alternative_id,
        "description": alternative.description,
        "projected_levels": {k.value: v for k, v in alternative.projected_levels.items()},
        "acceptable": alternative.acceptable,
        "failed_need": alternative.failed_need.value if alternative.failed_need else None,
    }


def git_commit() -> str | None:
    """``git rev-parse HEAD`` du dépôt du moteur, ou ``None`` hors dépôt."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() or None


def engine_version() -> str:
    """Version installée du paquet du moteur (``run.json``, 04 §2.1)."""
    try:
        return metadata.version(PACKAGE)
    except metadata.PackageNotFoundError:
        return "unknown"


def _window() -> deque[Decimal]:
    return deque(maxlen=MONTHS_PER_YEAR)


@dataclasses.dataclass(slots=True)
class _History:
    """12 derniers pas d'un foyer, lus au Ledger, pour les ratios de ``household_steps``."""

    income: deque[Decimal] = dataclasses.field(default_factory=_window)
    saving: deque[Decimal] = dataclasses.field(default_factory=_window)
    disposable: deque[Decimal] = dataclasses.field(default_factory=_window)


class Collector:
    """Remplit les tables d'un run et écrit ``run.json`` à la fin (04 §1–2, 10 §14)."""

    def __init__(
        self,
        config: SimulationConfig,
        run_id: str,
        writer: RunWriter,
        ledger: Ledger,
        invariants: InvariantChecker,
        *,
        scenario_id: str | None,
        experiment_id: str | None,
        factor_values: Mapping[str, Any],
    ) -> None:
        self._config = config
        self.run_id = run_id
        self._writer = writer
        self.run_dir = writer.run_dir
        self._ledger = ledger
        self._invariants = invariants
        self._scenario_id = scenario_id
        self._experiment_id = experiment_id
        self._factor_values = dict(factor_values)
        self._created_at = datetime.now(UTC).isoformat()
        self._events_written = 0
        self._ledger_through: Step | None = None  # dernier pas écrit dans ``ledger``
        self._history: dict[HouseholdId, _History] = {}
        self._profile = AgeProfileAccumulator()
        self._year_transfers: list[tuple[Step, HouseholdId, TransferMatrix]] = []
        collect = config.output.collect
        self._decision_households = (
            None if collect.decisions == "all" else collect.decisions_sample_households
        )
        if "ledger" in writer:
            writer.table("ledger").extend(self._ledger_rows(ledger.entries(-1)))  # ouverture

    # --- un pas

    def collect(
        self,
        step: Step,
        households: Sequence[HouseholdAgent],
        records: Sequence[NTAStepRecord],
        transfers: Mapping[HouseholdId, TransferMatrix],
        events: Sequence[ModelEvent],
    ) -> None:
        """Lignes du pas ``step`` (après la mesure, avant le vieillissement)."""
        step_entries = self._ledger.entries(step)
        entries_by_household: dict[HouseholdId, list[LedgerEntry]] = {}
        for entry in step_entries:
            entries_by_household.setdefault(entry.household_id, []).append(entry)
        records_by_household: dict[HouseholdId, list[NTAStepRecord]] = {}
        for record in records:
            records_by_household.setdefault(record.household_id, []).append(record)
        writer = self._writer
        pending: dict[str, list[Row]] = {name: [] for name in writer.tables}
        for household in households:
            household_id = household.household_id
            entries = entries_by_household.get(household_id, [])
            rows = records_by_household.get(household_id, [])
            if "person_steps" in writer:
                person_rows = self._person_rows(step, household, rows)
                collected = {
                    row["person_id"]: (Decimal(repr(row["cf"])), Decimal(repr(row["yl"])))
                    for row in person_rows
                }
                self._invariants.after_collection(step, household, entries, collected)
                pending["person_steps"] += person_rows
            if "household_steps" in writer:
                pending["household_steps"].append(
                    self._household_row(step, household, entries, rows)
                )
            pending["demands"] += self._demand_rows(step, household)
            if "decisions" in writer and self._samples_decisions(household):
                pending["decisions"] += self._decision_rows(step, household)
        if "ledger" in writer:
            pending["ledger"] += self._ledger_rows(step_entries)
        pending["events"] += self._event_rows(events)
        if "nta_person_steps" in writer:
            pending["nta_person_steps"] += [self._nta_row(r) for r in records]
        # le pas est vérifié, et chaque ligne conforme : transmission aux tables, entière
        for name, table_rows in pending.items():
            for row in table_rows:
                writer.table(name).check(row)
        for name, table_rows in pending.items():
            writer.table(name).extend(table_rows)
        self._events_written = len(events)
        if "ledger" in writer:
            self._ledger_through = step
        if "nta_person_steps" in writer:
            self._profile.add(records)
            self._year_transfers.extend((step, h, m) for h, m in transfers.items())
        if (step + 1) % MONTHS_PER_YEAR == 0:
            self._flush_year()

    def _samples_decisions(self, household: HouseholdAgent) -> bool:
        limit = self._decision_households
        return limit is None or household.index < limit

    def _person_rows(
        self, step: Step, household: HouseholdAgent, records: Sequence[NTAStepRecord]
    ) -> list[Row]:
        flows = {r.person_id: r for r in records}
        rows: list[Row] = []
        for person in household.members:
            record = flows.get(person.person_id)
            cf, yl, cg = (record.cf, record.yl, record.cg) if record else (_ZERO, _ZERO, _ZERO)
            rows.append(self._person_row(step, household, person, cf=cf, yl=yl, cg=cg))
        return rows

    def _person_row(
        self,
        step: Step,
        household: HouseholdAgent,
        person: PersonAgent,
        *,
        cf: Decimal,
        yl: Decimal,
        cg: Decimal,
    ) -> dict[str, Any]:
        demand_set = household.demand_sets.get(person.person_id)
        profile = (
            demand_set.trace.profile_effective
            if demand_set is not None
            else EffectiveCognitiveProfile.from_profile(person.profile)
        )
        wallet = self._ledger.balance(AccountId(AccountKind.PERSON_WALLET, person.person_id))
        intention = person.cog.intention
        row: dict[str, Any] = {
            "run_id": self.run_id,
            "step": step,
            "household_id": household.household_id,
            "person_id": person.person_id,
            "role": person.role.value,
            "profile_key": person.profile_key,
            "age_years": person.age_years,
            "employment": person.econ.employment.value,
            "school_status": person.school_status.value,
            "labor_supply": person.econ.labor_supply,
            "yl": _money(yl),
            "cf": _money(cf),
            "cg": _money(cg),
            "wallet": _money(wallet),
            "health": person.phys.health,
            "sick": person.phys.sick,
            "labor_capacity": person.phys.labor_capacity,
            "intention_goal": intention.goal if intention is not None else None,
            "plan_id": intention.plan_id if intention is not None else None,
            "n_beliefs_active": len(person.cog.beliefs),
            "memory_size": 0,  # mémoire épisodique : V2
            "stress": person.aff.stress,
            "mood": person.aff.mood,
            "horizon_eff": profile.planning_horizon,
            "alternatives_eff": profile.max_alternatives,
            "beta_eff": profile.beta,
            "fatigue": person.phys.fatigue,
            "in_household": True,  # départ du jeune adulte : V2 (D13)
        }
        for kind in NeedKind:
            row[f"need_level_{kind.value}"] = person.needs.level.get(kind)
            row[f"need_sat_{kind.value}"] = person.needs.satisfaction.get(kind)
            row[f"aspiration_{kind.value}"] = person.cog.aspiration.get(kind)
        for emotion in Emotion:
            row[f"emo_{emotion.value}"] = person.aff.emotions.get(emotion, 0.0)
        return row

    def _household_row(
        self,
        step: Step,
        household: HouseholdAgent,
        entries: Sequence[LedgerEntry],
        records: Sequence[NTAStepRecord],
    ) -> Row:
        ledger = self._ledger
        pot = ledger.balance(household.account(AccountKind.HOUSEHOLD_POT))
        savings = ledger.balance(household.account(AccountKind.HOUSEHOLD_SAVINGS))
        debt = household.debt()
        wallets = sum(
            (
                ledger.balance(AccountId(AccountKind.PERSON_WALLET, p.person_id))
                for p in household.members
            ),
            _ZERO,
        )
        income_total = household.income_total(step, entries)
        repayment = _total(entries, FlowCategory.DEBT_REPAYMENT)
        accrued = _total(entries, FlowCategory.INTEREST_ACCRUED)
        inputs = household.last_input
        commitments = (
            sum(inputs.housing_shares.values(), _ZERO) + inputs.min_repayment
            if inputs is not None
            else _ZERO
        )
        result = household.last_result
        statuses = [a.status for a in result.allocations] if result is not None else []
        eq_size = household.equivalence_size()
        return {
            "run_id": self.run_id,
            "step": step,
            "household_id": household.household_id,
            "regime": household.state.regime.value,
            "n_members": len(household.members),
            "pot": _money(pot),
            "savings": _money(savings),
            "debt": _money(debt),
            "net_worth": _money(wallets + pot + savings - debt),
            "income_labor": _money(_total(entries, FlowCategory.LABOR_INCOME)),
            "income_total": _money(income_total),
            "consumption_private": _money(_total(entries, FlowCategory.PRIVATE_CONSUMPTION)),
            "consumption_public": _money(_total(entries, FlowCategory.PUBLIC_INKIND)),
            "commitments": _money(commitments),
            "borrowing": _money(_total(entries, FlowCategory.BORROWING)),
            "repayment": _money(repayment),
            # part de l'échéance imputée d'abord à l'intérêt du mois (J33)
            "interest_paid": _money(min(repayment, accrued)),
            "credit_limit": _money(household.state.credit_limit),
            "arrears_months": household.state.arrears_months,
            "demands_n": len(statuses),
            "demands_partial_n": statuses.count(DemandStatus.PARTIAL),
            "demands_refused_n": statuses.count(DemandStatus.REFUSED),
            "essential_unmet": _money(self._essential_unmet(household, entries)),
            **self._ratios(household, entries, records, income_total, commitments, debt, eq_size),
            "eq_size": eq_size,
            "parent_stress_mean": 0.0,  # stress : V3
        }

    def _ratios(
        self,
        household: HouseholdAgent,
        entries: Sequence[LedgerEntry],
        records: Sequence[NTAStepRecord],
        income_total: Decimal,
        commitments: Decimal,
        debt: Decimal,
        eq_size: float,
    ) -> dict[str, float | None]:
        """Ratios de 04 §3.1 sur les 12 derniers pas disponibles, pas courant compris."""
        history = self._history.setdefault(household.household_id, _History())
        history.income.append(income_total)
        history.saving.append(sum((r.s for r in records), _ZERO))
        history.disposable.append(income_total - _total(entries, FlowCategory.TAX))
        saving = sum(history.saving, _ZERO)
        return {
            "debt_to_income": _ratio(debt, sum(history.income, _ZERO)),
            "savings_rate_12m": _ratio(saving, sum(history.disposable, _ZERO)),
            "rav_per_eq": float(income_total - commitments) / eq_size if eq_size > 0 else None,
        }

    @staticmethod
    def _essential_unmet(household: HouseholdAgent, entries: Sequence[LedgerEntry]) -> Money:
        """FCFA d'essentiel demandés et non payés, ni par le pot ni par le portefeuille."""
        paid: dict[str, Decimal] = {}
        for entry in entries:
            if entry.category is FlowCategory.PRIVATE_CONSUMPTION and entry.ref is not None:
                paid[entry.ref] = paid.get(entry.ref, _ZERO) + entry.amount
        return sum(
            (
                max(_ZERO, d.amount_requested - paid.get(d.demand_id, _ZERO))
                for ds in household.demand_sets.values()
                for d in ds.demands
                if d.tier is Tier.ESSENTIAL
            ),
            _ZERO,
        )

    def _demand_rows(self, step: Step, household: HouseholdAgent) -> list[Row]:
        result = household.last_result
        allocations = {a.demand_id: a for a in result.allocations} if result else {}
        rows: list[Row] = []
        for demand_set in household.demand_sets.values():
            for demand in demand_set.demands:
                allocation = allocations.get(demand.demand_id)
                rows.append(
                    {
                        "run_id": self.run_id,
                        "step": step,
                        "household_id": household.household_id,
                        "demand_id": demand.demand_id,
                        "person_id": demand.person_id,
                        "need": demand.need.value if demand.need is not None else None,
                        "tier": int(demand.tier),
                        "action": demand.action.value,
                        "requested": _money(demand.amount_requested),
                        "amount_min": _money(demand.amount_min),
                        "priority": demand.priority,
                        "divisible": demand.divisible,
                        "plan_id": demand.plan_id,
                        "granted": _money(allocation.granted) if allocation else None,
                        "status": allocation.status.value if allocation else None,
                        "reason": (allocation.reason or None) if allocation else None,
                    }
                )
        return rows

    def _decision_rows(self, step: Step, household: HouseholdAgent) -> list[Row]:
        rows: list[Row] = []
        for demand_set in household.demand_sets.values():
            trace: DecisionTrace = demand_set.trace
            chosen = next(
                (a for a in trace.considered if a.alternative_id == trace.chosen_id), None
            )
            rows.append(
                {
                    "run_id": self.run_id,
                    "step": step,
                    "person_id": trace.person_id,
                    "rule": trace.rule,
                    "chosen_id": trace.chosen_id,
                    "chosen_description": chosen.description if chosen is not None else None,
                    "n_considered": len(trace.considered),
                    "considered": _json([_alternative_json(a) for a in trace.considered]),
                    "aspiration": _json({k.value: v for k, v in trace.aspiration.items()}),
                    "profile_eff": _json(dataclasses.asdict(trace.profile_effective)),
                    "intention_goal": trace.intention_goal,
                    "plan_id": trace.plan_id,
                    "cpt": _json(dict(trace.cpt)) if trace.cpt is not None else None,
                }
            )
        return rows

    def _event_rows(self, events: Sequence[ModelEvent]) -> list[Row]:
        """Événements apparus depuis la dernière collecte, y compris ceux du vieillissement
        du pas précédent, chacun avec son propre pas."""
        return [
            {
                "run_id": self.run_id,
                "step": event.step,
                "household_id": event.household_id,
                "person_id": event.person_id,
                "type": event.type,
                "origin": event.origin,
                "payload": _json(dict(event.detail)),
            }
            for event in events[self._events_written :]
        ]

    def _ledger_rows(self, entries: Sequence[LedgerEntry]) -> list[Row]:
        return [
            {
                "run_id": self.run_id,
                "entry_id": e.entry_id,
                "step": e.step,
                "household_id": e.household_id,
                "src_kind": e.src.kind.value,
                "src_owner": e.src.owner,
                "dst_kind": e.dst.kind.value,
                "dst_owner": e.dst.owner,
                "amount": _money(e.amount),
                "category": e.category.value,
                "need": e.need.value if e.need is not None else None,
                "beneficiary": e.beneficiary,
                "initiator": e.initiator,
                "ref": e.ref,
            }
            for e in entries
        ]

    def _nta_row(self, record: NTAStepRecord) -> Row:
        row: dict[str, Any] = {
            "run_id": self.run_id,
            "step": record.step,
            "household_id": record.household_id,
            "person_id": record.person_id,
        }
        for name in NTA_STEP_COLUMNS:
            row[name] = float(getattr(record, name))
        return row

    def _flush_year(self) -> None:
        """Matrice de l'année écoulée, puis écriture du bloc. Une année incomplète (horizon
        non multiple de 12, run interrompu) somme les mois disponibles (J32)."""
        if "nta_transfer_matrix" in self._writer and self._year_transfers:
            self._writer.table("nta_transfer_matrix").extend(
                {
                    "run_id": self.run_id,
                    "year": row.year,
                    "household_id": row.household_id,
                    "src_person": row.src_person,
                    "dst_person": row.dst_person,
                    "amount": row.amount,
                }
                for row in annual_transfer_matrix(self._year_transfers)
            )
            self._year_transfers = []
        self._writer.flush()

    # --- fin de run

    def finish(
        self,
        events: Sequence[ModelEvent],
        *,
        status: RunStatus,
        failure: Mapping[str, Any] | None,
        duration_s: float,
        n_households: int,
        failed_step: Step | None = None,
    ) -> None:
        """Dernier bloc, profils par âge et fermeture des tables, puis ``run.json``, écrit
        même si l'écriture des tables échoue (le run est alors ``failed``)."""
        collector_error: BaseException | None = None
        try:
            self._finish_tables(events, failed_step)
        except BaseException as error:  # run.json doit toujours être écrit, même interrompu
            collector_error = error
            status = "failed"
        finally:
            self._write_metadata(
                status=status,
                failure=failure,
                collector_error=collector_error,
                duration_s=duration_s,
                n_households=n_households,
            )
        if collector_error is not None:
            raise collector_error

    def _finish_tables(self, events: Sequence[ModelEvent], failed_step: Step | None) -> None:
        writer = self._writer
        try:
            writer.table("events").extend(self._event_rows(events))
            self._events_written = len(events)
            # écritures du pas fautif, pour le diagnostic (J34)
            behind = self._ledger_through is None or (
                failed_step is not None and failed_step > self._ledger_through
            )
            if failed_step is not None and "ledger" in writer and behind:
                writer.table("ledger").extend(self._ledger_rows(self._ledger.entries(failed_step)))
            self._flush_year()
            if "nta_age_profile" in writer:
                writer.table("nta_age_profile").extend(self._profile_rows())
        finally:
            writer.close()

    def _write_metadata(
        self,
        *,
        status: RunStatus,
        failure: Mapping[str, Any] | None,
        collector_error: BaseException | None,
        duration_s: float,
        n_households: int,
    ) -> None:
        config = self._config
        record = dict(failure) if failure is not None else None
        if collector_error is not None:
            record = record or {}
            record["collector_error"] = f"{type(collector_error).__name__}: {collector_error}"
        self._writer.write_run_json(
            {
                "run_id": self.run_id,
                "created_at": self._created_at,
                "engine_version": engine_version(),
                "git_commit": git_commit(),
                "config_hash": config_hash(config),
                "model_version": config.model.version,
                "scenario_id": self._scenario_id,
                "experiment_id": self._experiment_id,
                "factor_values": self._factor_values,
                "seed": config.seed,
                "n_households": n_households,
                "horizon_months": config.horizon_months,
                "data_source": config.data.source,
                "illustrative": is_illustrative(config),
                "status": status,
                "failure": record,
                "duration_s": duration_s,
                "invariant_checks": self._invariants.checks_passed,
            }
        )
        # après run.json : un échec de la sérialisation ne prive pas le run de ses métadonnées
        self._writer.write_config(
            yaml.safe_dump(
                config.model_dump(mode="json", by_alias=True), sort_keys=False, allow_unicode=True
            )
        )

    def _profile_rows(self) -> list[Row]:
        rows: list[Row] = []
        for profile in self._profile.rows():
            row: dict[str, Any] = {
                "run_id": self.run_id,
                "age": profile.age,
                "person_years": profile.person_years,
            }
            for name in NTA_PROFILE_COLUMNS:
                row[name] = profile.values[name]
                row[f"{name}_norm"] = profile.normalized[name]
            rows.append(row)
        return rows
