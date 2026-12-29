"""Collecteur des traces des esprits et des plans adoptés (ODD v2 SM13, SM6.3 ; J71 (5),
J72 (2)).

Le modèle construit un collecteur par run et injecte sa méthode ``record`` dans chaque esprit
à la construction (``minds.traces.TraceSink``). Au TEMPS de la collecte de chaque pas, il le
vide et y joint les plans adoptés au pas, lus dans les plans en vigueur des foyers
(``standing_plans``, ``adopted_at``) : seule trace des motifs d'une délibération. Le tout est
remis à un observateur (``StepTraces``) ; sans observateur, rien n'est gardé, et rien ne
s'accumule d'un pas à l'autre. Les traces d'une sous-phase sont remises dans l'ordre de ses
requêtes : avec ``LLMMind``, les délibérations lancées ensemble finissent dans l'ordre des
réponses (J96 ⚑ (c), T-121). ``tables_observer`` écrit ce que reçoit l'observateur dans les
tables ``mind_traces`` et ``plans`` (``io/parquet.py``) ; le rythme des blocs Parquet et la
fermeture des tables restent à qui pilote le run (T-118).

Seuls ``model/`` et ``io/`` lisent le collecteur (règle dure 7).
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass

from family_abm.agents.household import HouseholdAgent, PlanKey
from family_abm.core.errors import OutputError
from family_abm.core.types import DecisionDomain, HouseholdId, PersonId, RunId, Step
from family_abm.io.parquet import Row, RunWriter, to_json
from family_abm.minds.traces import MindTrace
from family_abm.protocol.plans import Plan, Trigger
from family_abm.world.triggers import Consultation


class TraceCollector:
    """Traces inscrites par les esprits depuis la dernière collecte, dans l'ordre."""

    def __init__(self) -> None:
        self._pending: list[MindTrace] = []

    def record(self, trace: MindTrace) -> None:
        """Le ``TraceSink`` injecté dans les esprits."""
        self._pending.append(trace)

    def __len__(self) -> int:
        """Nombre de traces en attente : la marque d'une résolution, pour ``order_since``."""
        return len(self._pending)

    def order_since(self, start: int, keys: Sequence[PlanKey]) -> None:
        """Remet dans l'ordre des requêtes (``keys`` : décideur, domaine, membre concerné) les
        traces inscrites depuis ``start``. Le tri est stable : le témoin, qui délibère dans
        l'ordre des requêtes, garde son ordre ; une trace sans requête, qu'aucun esprit
        n'inscrit (une trace par délibération, J76), reste après les autres (J96 ⚑ (c))."""
        rank = {key: index for index, key in enumerate(keys)}
        unknown = len(rank)

        def place(trace: MindTrace) -> int:
            return rank.get(PlanKey(trace.person_id, trace.domain, trace.member), unknown)

        self._pending[start:] = sorted(self._pending[start:], key=place)

    def drain(self) -> tuple[MindTrace, ...]:
        """Les traces en attente, dans l'ordre d'inscription ; le collecteur est vidé."""
        traces, self._pending = tuple(self._pending), []
        return traces


@dataclass(frozen=True, slots=True)
class AdoptedPlan:
    """Plan adopté au pas par un membre dans un domaine, pour un membre concerné (lui-même,
    sauf pour les soins d'un mineur, J80, et l'inscription, J87), avec les déclencheurs
    détectés qui l'ont fait délibérer (``StandingPlan``, J71 (5))."""

    household_id: HouseholdId
    person_id: PersonId  # le décideur
    domain: DecisionDomain
    member: PersonId  # membre concerné
    adopted_at: Step
    expires_at: Step
    plan: Plan
    triggers: tuple[Trigger, ...]


@dataclass(frozen=True, slots=True)
class StepTraces:
    """Ce que la collecte d'un pas remet à l'observateur : les traces des délibérations, les
    plans adoptés, toutes les consultations du pas, délibérations et plans appliqués (J83), et,
    si la configuration le demande (``output.collect.situations``), la situation de chaque
    délibération telle qu'elle a été remise à l'esprit, en JSON canonique
    (``minds.situation_json``, J86)."""

    step: Step
    traces: tuple[MindTrace, ...]
    plans: tuple[AdoptedPlan, ...]
    consultations: tuple[Consultation, ...]
    situations: Mapping[PlanKey, str] | None = None  # None : non demandées


type TraceObserver = Callable[[StepTraces], None]
"""Destinataire des traces de chaque pas : écriture des tables, ou test."""


def adopted_plans(households: Iterable[HouseholdAgent], step: Step) -> tuple[AdoptedPlan, ...]:
    """Plans adoptés au pas ``step``, foyer par foyer, dans l'ordre des plans en vigueur (ordre
    de première adoption, pas forcément celui des délibérations) : une ligne de ``plans`` se
    joint à sa trace de ``mind_traces`` par ``(step, person_id, domain, member)`` (J80)."""
    return tuple(
        AdoptedPlan(
            household.household_id,
            person_id,
            domain,
            member,
            standing.adopted_at,
            standing.expires_at,
            standing.plan,
            standing.triggers,
        )
        for household in households
        for (person_id, domain, member), standing in household.standing_plans.items()
        if standing.adopted_at == step
    )


def trace_rows(run_id: RunId, collected: StepTraces) -> list[Row]:
    """Lignes de ``mind_traces`` : une par délibération du pas. Lève ``OutputError`` si les
    situations sont demandées et que celle d'une délibération manque."""
    return [
        {
            "run_id": run_id,
            "step": trace.step,
            "person_id": trace.person_id,
            "domain": trace.domain.value,
            "member": trace.member,
            "mind": trace.mind_kind.value,
            "label": trace.label,
            "reason": trace.reason,
            "detail": to_json(
                trace.detail,
                where=f"mind_traces, pas {trace.step}, {trace.person_id}, {trace.domain.value}",
            ),
            "situation": _situation(collected, trace),
        }
        for trace in collected.traces
    ]


def _situation(collected: StepTraces, trace: MindTrace) -> str | None:
    """Situation de la délibération tracée, jointe par décideur, domaine et membre concerné ;
    None si elles ne sont pas demandées."""
    if collected.situations is None:
        return None
    key = PlanKey(trace.person_id, trace.domain, trace.member)
    if key not in collected.situations:
        raise OutputError(f"mind_traces, pas {trace.step} : pas de situation pour {key}")
    return collected.situations[key]


def plan_rows(run_id: RunId, collected: StepTraces) -> list[Row]:
    """Lignes de ``plans`` : une par plan adopté au pas."""
    return [
        {
            "run_id": run_id,
            "step": adopted.adopted_at,
            "household_id": adopted.household_id,
            "person_id": adopted.person_id,
            "domain": adopted.domain.value,
            "member": adopted.member,
            "expires_at": adopted.expires_at,
            "plan": adopted.plan.model_dump_json(),
            "triggers": to_json(
                tuple(t.model_dump(mode="json") for t in adopted.triggers),
                where=f"plans, pas {adopted.adopted_at}, {adopted.person_id}",
            ),
        }
        for adopted in collected.plans
    ]


def tables_observer(writer: RunWriter, run_id: RunId) -> TraceObserver:
    """Observateur qui ajoute les traces et les plans du pas aux tables ``mind_traces`` et
    ``plans`` du run, si ``writer`` les tient."""

    def write(collected: StepTraces) -> None:
        if "mind_traces" in writer:
            writer.table("mind_traces").extend(trace_rows(run_id, collected))
        if "plans" in writer:
            writer.table("plans").extend(plan_rows(run_id, collected))

    return write
