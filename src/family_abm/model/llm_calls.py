"""Collecteur des appels au modèle de langage et table ``llm_calls`` (ODD v2 SM18 ; J93 (4) ;
T-120).

Le modèle construit un collecteur par run et injecte sa méthode ``record`` dans le journal
(``inference.journal.CallSink``), comme le collecteur des traces des esprits
(``model/traces.py``, T-115). À la collecte de chaque pas, il le vide vers l'observateur
``on_calls``, que le pilote fait écrire dans la table ``llm_calls``, une ligne par appel, pour
tous les foyers. Pour un rejeu, le pilote relit cette table dans le run enregistré et en fait
la source du journal (``read_calls`` ; ``model/runner.py``, T-121).
"""

import json
from collections.abc import Callable, Iterable
from pathlib import Path

from family_abm.core.errors import JournalError
from family_abm.core.types import DecisionDomain, RunId
from family_abm.inference.journal import CallContext, LLMCall, LLMRequest, LLMResponse, Message
from family_abm.io.parquet import Row, read_rows, to_json

TABLE = "llm_calls"

type CallOrder = tuple[int, str, str, str, int, str, int]

type CallObserver = Callable[[tuple[LLMCall, ...]], None]
"""Destinataire des appels de chaque pas, dans l'ordre de ``call_order`` : la table, ou un
test."""


def call_order(call: LLMCall) -> CallOrder:
    """Clé d'ordre des appels : pas, délibérant, domaine, membre concerné, essai, puis empreinte
    et rang. Elle ne dépend pas de l'ordre d'arrivée des réponses d'appels concurrents (T-123),
    de sorte que la table d'un run rejoué reprend ligne à ligne celle du run enregistré."""
    context = call.context
    return (
        context.step,
        context.person_id,
        context.domain.value,
        context.member,
        context.attempt,
        call.fingerprint,
        call.rank,
    )


class CallCollector:
    """Appels inscrits par le journal depuis la dernière collecte."""

    def __init__(self) -> None:
        self._pending: list[LLMCall] = []

    def record(self, call: LLMCall) -> None:
        """Le ``CallSink`` injecté dans le journal."""
        self._pending.append(call)

    def drain(self) -> tuple[LLMCall, ...]:
        """Les appels en attente, dans l'ordre de ``call_order`` ; le collecteur est vidé."""
        calls, self._pending = tuple(sorted(self._pending, key=call_order)), []
        return calls


def call_rows(run_id: RunId, calls: Iterable[LLMCall]) -> list[Row]:
    """Lignes de ``llm_calls`` : une par appel, dans l'ordre reçu."""
    return [_row(run_id, call) for call in calls]


def _row(run_id: RunId, call: LLMCall) -> Row:
    context, request, response = call.context, call.request, call.response
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    return {
        "run_id": run_id,
        "step": context.step,
        "person_id": context.person_id,
        "domain": context.domain.value,
        "member": context.member,
        "attempt": context.attempt,
        "fingerprint": call.fingerprint,
        "rank": call.rank,
        "model": request.model,
        "revision": request.revision,
        "thinking": request.thinking,
        "messages": to_json(messages, where=f"{TABLE}, pas {context.step}"),
        "temperature": request.temperature,
        "top_p": request.top_p,
        "top_k": request.top_k,
        "max_tokens": request.max_tokens,
        "seed": request.seed,
        "response_schema": request.response_schema,
        "text": response.text,
        "finish_reason": response.finish_reason,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "latency_s": call.latency_s,
    }


def calls_from_rows(rows: Iterable[Row]) -> tuple[LLMCall, ...]:
    """Appels d'une table ``llm_calls`` relue, dans l'ordre des lignes. Lève ``JournalError``
    si l'empreinte écrite d'une ligne n'est plus celle de sa requête."""
    calls: list[LLMCall] = []
    for row in rows:
        call = _call(row)
        if call.fingerprint != row["fingerprint"]:
            raise JournalError(
                f"{TABLE}, pas {row['step']}, {row['person_id']} : "
                "empreinte qui ne correspond plus à sa requête"
            )
        calls.append(call)
    return tuple(calls)


def _call(row: Row) -> LLMCall:
    context = CallContext(
        step=row["step"],
        person_id=row["person_id"],
        domain=DecisionDomain(row["domain"]),
        member=row["member"],
        attempt=row["attempt"],
    )
    request = LLMRequest(
        model=row["model"],
        revision=row["revision"],
        thinking=row["thinking"],
        messages=tuple(Message(m["role"], m["content"]) for m in json.loads(row["messages"])),
        temperature=row["temperature"],
        top_p=row["top_p"],
        top_k=row["top_k"],
        max_tokens=row["max_tokens"],
        seed=row["seed"],
        response_schema=row["response_schema"],
    )
    response = LLMResponse(
        text=row["text"],
        finish_reason=row["finish_reason"],
        prompt_tokens=row["prompt_tokens"],
        completion_tokens=row["completion_tokens"],
    )
    return LLMCall(context, request, row["rank"], response, row["latency_s"])


def read_calls(run_dir: Path) -> tuple[LLMCall, ...]:
    """Appels de la table ``llm_calls`` d'un run enregistré, source d'un journal de rejeu."""
    return calls_from_rows(read_rows(run_dir, TABLE))
