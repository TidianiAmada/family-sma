"""Journal des appels au modèle de langage (ODD v2 SM18 ; J93 ; T-120).

Tout appel au modèle passe par un journal, que le modèle construit et injecte dans le client
d'inférence à sa construction (règle dure 15), comme le collecteur des traces des esprits
(T-115). Deux modes (J93 (1)) :

- ``record`` : la requête part au serveur injecté (``Backend``), puis l'appel (contexte,
  requête, rang, réponse, durée) est inscrit dans le collecteur injecté (``CallSink``) ;
- ``replay`` : aucun serveur ; la réponse est lue parmi les appels d'un run enregistré, et
  l'appel enregistré, durée comprise, est inscrit de nouveau, pour que la table ``llm_calls``
  du run rejoué reprenne celle du run source.

Règle de rejeu (J93 (2)) : la k-ième requête d'empreinte F reçoit la k-ième réponse
enregistrée pour F. Le rang est fixé à l'émission de la requête, avant toute attente : des
appels concurrents se rejouent à l'identique, quel que soit l'ordre d'arrivée des réponses,
pourvu que l'appelant émette ses requêtes, et tire leurs graines, dans un ordre qui n'en
dépend pas (T-122, T-123). Une empreinte absente du journal, une requête au-delà des réponses
enregistrées pour son empreinte, un contexte qui diffère de l'enregistrement et, à la
fermeture, une réponse non lue sont des erreurs dures (``JournalError``) : ni repli ni appel
au serveur.

Un échec du serveur se propage sans rien inscrire, et le rang de la requête reste pris : refaite
au-dessus du journal, la requête prendrait un nouveau rang et ne se rejouerait pas. Le
transport ne réessaie pas (J101 (3)) : un run coupé se reprend par le journal (``resuming``,
mode ``record`` qui relit d'abord les pas déjà enregistrés ; J101 (2), T-130). La reprise
après une sortie invalide (T-122) est une autre requête, qui prend son propre rang.

Le journal ne tire aucun aléa : la graine de chaque requête est tirée par l'appelant dans le
flux ``inference`` (règle dure 8, T-122) et fait partie de l'empreinte.
"""

import hashlib
import json
import math
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import asdict, dataclass
from typing import Self

import numpy as np

from family_abm.core.errors import InferenceError, JournalError
from family_abm.core.types import DecisionDomain, JournalMode, PersonId, Step

MAX_SEED = int(np.iinfo(np.int64).max)
"""Plus grande graine admise : les graines, positives, sont celles que la colonne ``seed``
(``int64``) de ``llm_calls`` relit telles quelles."""

SYSTEM, USER, ASSISTANT = "system", "user", "assistant"  # rôles des messages (API OpenAI)
FINISH_STOP = "stop"  # raison de fin d'une réponse achevée (API OpenAI)
FINISH_LENGTH = "length"  # raison de fin d'une réponse coupée à ``max_tokens``


def canonical_json(value: object) -> str:
    """Forme canonique d'une valeur JSON : clés triées, sans espace, caractères non échappés ;
    ``ValueError`` pour un nombre non fini."""
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


@dataclass(frozen=True, slots=True)
class Message:
    """Un message de la conversation remise au modèle."""

    role: str  # « system », « user » ou « assistant »
    content: str


@dataclass(frozen=True, slots=True)
class LLMRequest:
    """Une requête au modèle : tout ce qui détermine sa réponse, et rien d'autre (ODD+LLM,
    bloc C). Le texte des messages vient des gabarits de ``config/prompts/`` (T-122).

    La construction refuse (``InferenceError``) ce qui ne se relirait pas à l'identique de la
    table ``llm_calls`` : température ou ``top_p`` qui n'est pas un flottant fini (un entier
    s'écrirait ``1`` dans l'empreinte et se relirait ``1.0``), graine hors de ``int64`` ou
    négative, schéma de sortie qui n'est pas du JSON compact. Le schéma garde l'ordre de ses
    clés : sous décodage guidé, l'ordre des propriétés fixe celui de leur génération, et la
    raison est écrite avant le choix (SM18 ; J98).
    """

    model: str
    revision: str
    thinking: bool  # mode réflexion : False, seule valeur admise (SM18, bloc C)
    messages: tuple[Message, ...]
    temperature: float
    top_p: float
    top_k: int
    max_tokens: int
    seed: int  # tirée dans le flux ``inference`` (règle dure 8)
    response_schema: str | None  # schéma de la sortie contrainte, en JSON compact ; None : libre

    def __post_init__(self) -> None:
        for name, value in (("temperature", self.temperature), ("top_p", self.top_p)):
            if not isinstance(value, float) or not math.isfinite(value):
                raise InferenceError(f"requête : {name} doit être un flottant fini ({value!r})")
        if not isinstance(self.thinking, bool):
            raise InferenceError(f"requête : thinking doit être un booléen ({self.thinking!r})")
        if isinstance(self.seed, bool) or not 0 <= self.seed <= MAX_SEED:
            raise InferenceError(f"requête : graine hors de int64 positif ({self.seed!r})")
        if self.response_schema is not None and not _is_compact(self.response_schema):
            raise InferenceError("requête : le schéma de sortie n'est pas du JSON compact")

    def canonical(self) -> str:
        """Forme canonique de la requête (``canonical_json`` de ses champs)."""
        return canonical_json(asdict(self))

    def fingerprint(self) -> str:
        """Empreinte de la requête : SHA-256 de sa forme canonique, en hexadécimal."""
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()


def compact_json(value: object) -> str:
    """Forme compacte d'une valeur JSON : sans espace, caractères non échappés, clés dans leur
    ordre ; ``ValueError`` pour un nombre non fini. C'est celle du schéma de sortie, dont
    l'ordre des propriétés compte (J98)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _is_compact(text: str) -> bool:
    try:
        return compact_json(json.loads(text)) == text
    except ValueError:
        return False


@dataclass(frozen=True, slots=True)
class CallContext:
    """Délibération qui fait l'appel, hors de l'empreinte : une ligne de ``llm_calls`` se joint
    à sa trace de ``mind_traces`` par le pas, la personne, le domaine et le membre concerné."""

    step: Step
    person_id: PersonId  # le délibérant
    domain: DecisionDomain
    member: PersonId  # membre concerné : le délibérant, le soigné (J80) ou l'inscrit (J87)
    attempt: int  # 1, puis 2 pour la reprise après une sortie invalide (SM18)

    def where(self) -> str:
        """Le contexte en clair, pour les messages d'erreur."""
        return f"pas {self.step}, {self.person_id}, {self.domain.value}, essai {self.attempt}"


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Réponse du modèle, telle que le serveur l'a rendue."""

    text: str
    finish_reason: str  # « stop », ou « length » si la réponse a atteint ``max_tokens``
    prompt_tokens: int
    completion_tokens: int


@dataclass(frozen=True, slots=True)
class LLMCall:
    """Un appel journalisé : une ligne de la table ``llm_calls``."""

    context: CallContext
    request: LLMRequest
    rank: int  # rang parmi les requêtes de même empreinte du run, à partir de 0
    response: LLMResponse
    # durée de l'appel, en secondes, attente sous la borne de concurrence et délai de la boucle
    # d'événements compris (SM18, bloc E) ; hors de l'empreinte
    latency_s: float

    @property
    def fingerprint(self) -> str:
        """Empreinte de la requête de l'appel."""
        return self.request.fingerprint()


type Backend = Callable[[LLMRequest], Awaitable[LLMResponse]]
"""Serveur du modèle : transport vers le serveur compatible OpenAI (T-130) ou LLM simulé
(tests)."""

type CallSink = Callable[[LLMCall], None]
"""Où le journal inscrit les appels : la méthode ``record`` du collecteur du modèle
(``model/llm_calls.py``)."""

type Clock = Callable[[], float]
"""Horloge de la durée des appels, en secondes."""


class Journal:
    """Passage obligé de tout appel au modèle de langage (règle dure 15). Se construit par
    ``recording``, ``resuming`` ou ``replaying`` ; le constructeur refuse (``InferenceError``)
    un mode ``record`` sans serveur, ou avec des appels enregistrés hors d'une reprise ou d'un
    pas postérieur à elle, et un mode ``replay`` avec un serveur ou un pas de reprise."""

    def __init__(
        self,
        mode: JournalMode,
        sink: CallSink,
        backend: Backend | None,
        recorded: Iterable[LLMCall],
        clock: Clock,
        resume_step: Step | None = None,
    ) -> None:
        self._mode = mode
        self._sink = sink
        self._backend = backend
        self._clock = clock
        self._resume_step = resume_step
        self._issued: Counter[str] = Counter()
        self._recorded: dict[tuple[str, int], LLMCall] = {}
        for call in recorded:
            key = (call.fingerprint, call.rank)
            if key in self._recorded:
                raise JournalError(f"journal : deux appels de même empreinte et rang {key}")
            self._recorded[key] = call
        self._counts = Counter(fingerprint for fingerprint, _ in self._recorded)
        if (mode is JournalMode.RECORD) != (backend is not None):
            raise InferenceError(f"journal {mode} : serveur {backend!r} incohérent avec le mode")
        if mode is JournalMode.REPLAY and resume_step is not None:
            raise InferenceError("journal replay : pas de reprise")
        if mode is JournalMode.RECORD and self._recorded and resume_step is None:
            raise InferenceError("journal record : aucun appel enregistré hors d'une reprise")
        if mode is JournalMode.RECORD and resume_step is not None:
            late = [c for c in self._recorded.values() if c.context.step >= resume_step]
            if late:
                where = late[0].context.where()
                raise InferenceError(f"reprise au pas {resume_step} : appel enregistré au {where}")
        self._closed = False

    @classmethod
    def recording(
        cls, backend: Backend, sink: CallSink, *, clock: Clock = time.perf_counter
    ) -> Self:
        """Journal ``record`` : chaque requête part à ``backend``, chaque appel va à ``sink``."""
        return cls(JournalMode.RECORD, sink, backend, (), clock)

    @classmethod
    def resuming(
        cls,
        recorded: Iterable[LLMCall],
        backend: Backend,
        sink: CallSink,
        *,
        from_step: Step,
        clock: Clock = time.perf_counter,
    ) -> Self:
        """Journal ``record`` qui reprend un run coupé : les requêtes des pas antérieurs à
        ``from_step`` reçoivent les réponses de ``recorded``, appels des ``from_step`` premiers
        pas du run coupé, par la règle du rejeu ; à partir de ``from_step``, toutes doivent
        avoir été lues, et les requêtes partent à ``backend``. Chaque appel, relu ou nouveau,
        va à ``sink`` (ODD v2 SM18, *Reprise d'un run coupé* ; J101 (2))."""
        return cls(JournalMode.RECORD, sink, backend, recorded, clock, from_step)

    @classmethod
    def replaying(cls, recorded: Iterable[LLMCall], sink: CallSink) -> Self:
        """Journal ``replay`` sur les appels d'un run enregistré, sans serveur ; chaque appel
        rejoué va à ``sink``."""
        return cls(JournalMode.REPLAY, sink, None, recorded, time.perf_counter)

    @property
    def mode(self) -> JournalMode:
        """Mode du journal, fixé à la construction."""
        return self._mode

    async def complete(self, context: CallContext, request: LLMRequest) -> LLMResponse:
        """Réponse à ``request``, du serveur (``record``) ou du journal (``replay``, et
        ``record`` repris, avant le pas de reprise).

        Lève ``JournalError`` si le journal est fermé ; en rejeu, si la requête est absente du
        journal ou si son contexte diffère de l'enregistrement ; dans une reprise, si une
        réponse enregistrée n'est pas lue au premier appel d'un pas de reprise ou postérieur.
        Une erreur du serveur se propage sans rien inscrire.
        """
        if self._closed:
            raise JournalError(f"journal fermé : aucun appel après la fermeture ({context})")
        fingerprint = request.fingerprint()
        rank = self._issued[fingerprint]  # pris à l'émission, avant toute attente
        self._issued[fingerprint] += 1
        resumed = self._resume_step is not None and context.step < self._resume_step
        if self._mode is JournalMode.REPLAY or resumed:
            call = self._replayed(context, fingerprint, rank)
        else:
            assert self._backend is not None  # garanti par le constructeur
            if self._recorded:  # reprise : tout le préfixe relu avant le premier appel
                unread = len(self._recorded)
                first = next(iter(self._recorded.values())).context.where()
                raise JournalError(
                    f"reprise, {context.where()} : {unread} réponse(s) enregistrée(s) non"
                    f" lue(s) avant le pas {self._resume_step}, dont {first}"
                )
            start = self._clock()
            response = await self._backend(request)
            call = LLMCall(context, request, rank, response, self._clock() - start)
        self._sink(call)
        return call.response

    def close(self) -> None:
        """Ferme le journal ; en rejeu ou dans une reprise, une réponse enregistrée non lue est
        une erreur dure."""
        self._closed = True
        if self._recorded:
            unread = len(self._recorded)
            first = next(iter(self._recorded.values()))
            where = first.context.where()
            what = "rejeu" if self._mode is JournalMode.REPLAY else "reprise"
            raise JournalError(f"{what} : {unread} réponse(s) non lue(s), dont {where}")

    def _replayed(self, context: CallContext, fingerprint: str, rank: int) -> LLMCall:
        call = self._recorded.pop((fingerprint, rank), None)
        where = context.where()
        if call is None and not self._counts[fingerprint]:
            raise JournalError(f"rejeu, {where} : empreinte absente du journal ({fingerprint})")
        if call is None:
            count = self._counts[fingerprint]
            raise JournalError(f"rejeu, {where} : rang {rank} absent des {count} réponse(s)")
        if call.context != context:
            raise JournalError(f"rejeu, {where} : contexte différent de l'appel {call.context}")
        return call
