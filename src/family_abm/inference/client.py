"""Client d'inférence de ``LLMMind`` : requête, graine, concurrence bornée et transport HTTP
(ODD v2 SM18, bloc C et *Transport* ; J95 (2), J98, J101 ; T-122, T-130).

Tout appel au modèle de langage passe par ce client, qui forme la requête et la remet au journal
(règle dure 15) : les paramètres viennent de ``config/inference.yaml``, la graine d'un
générateur propre à la délibération et à l'essai (règle dure 8). Le serveur est injecté dans le
journal : le transport HTTP vers le serveur compatible OpenAI en ``record`` (``http_backend``),
le LLM simulé dans les tests, rien en ``replay``.

La borne de concurrence s'applique sous le journal, aux seuls appels au serveur (``bounded``) :
le rang d'une requête est pris à son émission, avant toute attente (J96 ⚑ (a)). Rien ici ne
change une annulation ni une panne du serveur en autre chose : elles traversent le client.

Ce module est le seul du dépôt qui touche au réseau (contrat d'import, test d'architecture,
garde des tests ; J93 ⚑ (d), J101 (9)). Le transport ne fait aucun nouvel essai : une panne du
serveur termine le run, qui se reprend par le journal (J94 (3), J101 (2), (3)).
"""

import asyncio
import time
from collections.abc import Callable, Sequence
from typing import Any

import httpx

from family_abm.config.inference import InferenceSettings
from family_abm.config.infrastructure import InfrastructureSettings
from family_abm.core.errors import InferenceError
from family_abm.core.rng import RngStreams
from family_abm.inference.journal import (
    MAX_SEED,
    Backend,
    CallContext,
    Journal,
    LLMRequest,
    LLMResponse,
    Message,
)

INFERENCE_STREAM = "inference"  # flux des graines des requêtes (core/rng.py)

CHAT_PATH = "/v1/chat/completions"  # API compatible OpenAI (vLLM 0.8.5.post1, J101 (5))
HEALTH_PATH = "/health"  # 200 quand le serveur vLLM est prêt
MODELS_PATH = "/v1/models"  # modèles servis
HTTP_OK = httpx.codes.OK
EXCERPT = 300  # caractères d'une réponse en erreur repris dans le message

type SeedSource = Callable[[CallContext], int]
"""Graine d'une requête, d'après le contexte de son appel : ``inference_seed`` sur les flux du
délibérant (T-121)."""


def inference_seed(streams: RngStreams, context: CallContext) -> int:
    """Graine d'une requête, tirée d'un générateur propre à l'usage : flux ``inference``, pas,
    délibérant, domaine, membre concerné, essai (J95 (2)). ``streams`` sont les flux du
    délibérant, comme pour la liste présentée (J88). La graine ne dépend ni de l'ordre ni du
    nombre des autres appels, et deux runs appariés gardent la même graine pour la même
    délibération.

    Référence : ODD v2 SM18, bloc C ; règle dure 8."""
    generator = streams.for_use(
        INFERENCE_STREAM,
        context.step,
        context.person_id,
        context.domain.value,
        context.member,
        str(context.attempt),
    )
    return int(generator.integers(MAX_SEED, endpoint=True))


def bounded(backend: Backend, limit: int) -> Backend:
    """Le serveur, au plus ``limit`` appels à la fois. À placer sous le journal, qui prend le
    rang des requêtes avant toute attente. Le sémaphore se lie à la boucle d'événements à sa
    première attente : un serveur borné sert un seul run, dans la boucle du modèle (J96), et
    n'est jamais repris d'un run à l'autre (``run --seeds``).

    Référence : ODD v2 SM18, bloc C ; J96 ⚑ (a)."""
    if limit < 1:
        raise InferenceError(f"borne de concurrence : au moins un appel ({limit})")
    semaphore = asyncio.Semaphore(limit)

    async def call(request: LLMRequest) -> LLMResponse:
        async with semaphore:
            return await backend(request)

    return call


def chat_body(request: LLMRequest) -> dict[str, Any]:
    """Corps de l'appel ``POST /v1/chat/completions`` : exactement les champs de la requête.
    Le schéma de la sortie contrainte part tel quel, en JSON compact (``guided_json``), pour
    que l'ordre de ses clés reste celui de la génération (bloc D) ; la révision du modèle ne
    passe pas par l'API (⚑ J101 (c)).

    Référence : ODD v2 SM18, *Transport* ; J101 (5)."""
    body: dict[str, Any] = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "temperature": request.temperature,
        "top_p": request.top_p,
        "top_k": request.top_k,
        "max_completion_tokens": request.max_tokens,
        "seed": request.seed,
        "n": 1,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": request.thinking},
    }
    if request.response_schema is not None:
        body["guided_json"] = request.response_schema
    return body


def chat_response(reply: httpx.Response, server: str) -> LLMResponse:
    """Réponse du modèle lue dans celle du serveur : texte (vide si le serveur n'en rend pas),
    raison de fin, jetons du prompt et de la réponse.

    Raises
    ------
    InferenceError
        Statut autre que 200, ou réponse illisible : une panne du serveur (J94 (3)).

    Référence : ODD v2 SM18, *Transport*."""
    if reply.status_code != HTTP_OK:
        raise InferenceError(
            f"serveur {server} : statut {reply.status_code} ({reply.text[:EXCERPT]!r})"
        )
    try:
        payload = reply.json()
        (choice,) = payload["choices"]
        content = choice["message"]["content"]
        text = "" if content is None else content
        finish_reason = choice["finish_reason"]
        usage = payload["usage"]
        prompt_tokens, completion_tokens = usage["prompt_tokens"], usage["completion_tokens"]
    except (ValueError, KeyError, TypeError) as error:
        raise InferenceError(
            f"serveur {server} : réponse illisible ({type(error).__name__} : {error})"
        ) from error
    texts_ok = isinstance(text, str) and isinstance(finish_reason, str)
    counts = (prompt_tokens, completion_tokens)
    if not texts_ok or not all(isinstance(n, int) and not isinstance(n, bool) for n in counts):
        raise InferenceError(f"serveur {server} : réponse illisible ({reply.text[:EXCERPT]!r})")
    return LLMResponse(text, finish_reason, prompt_tokens, completion_tokens)


def http_backend(
    settings: InfrastructureSettings, *, transport: httpx.AsyncBaseTransport | None = None
) -> Backend:
    """Transport HTTP vers le serveur compatible OpenAI de ``settings``, à placer sous le
    journal (et sous ``bounded``). Chaque appel ouvre et ferme sa propre connexion : rien ne
    survit à la boucle d'événements d'un run (J96). Aucun nouvel essai : un refus de
    connexion, un délai dépassé ou une réponse en erreur lèvent ``InferenceError``, panne du
    serveur qui termine le run (J94 (3)). ``transport`` remplace le réseau dans les tests.

    Référence : ODD v2 SM18, *Transport* ; J101 (3), (6)."""
    server = _checked(settings.server_url)

    async def call(request: LLMRequest) -> LLMResponse:
        body = chat_body(request)
        try:
            async with httpx.AsyncClient(
                base_url=server,
                timeout=settings.request_timeout_s,
                transport=transport,
                trust_env=False,  # serveur local : ni mandataire ni variable d'environnement
            ) as client:
                reply = await client.post(CHAT_PATH, json=body)
        except httpx.HTTPError as error:
            raise InferenceError(f"serveur {server} : {type(error).__name__} ({error})") from error
        return chat_response(reply, server)

    return call


def wait_for_server(
    settings: InfrastructureSettings,
    model: str,
    *,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Attend que le serveur soit prêt (``GET /health`` rend 200), au plus
    ``ready_timeout_s`` secondes, puis vérifie qu'il sert ``model`` (``GET /v1/models``).
    Appelée par la commande avant le premier pas, hors de la boucle du modèle.

    Raises
    ------
    InferenceError
        Serveur pas prêt dans le délai, liste des modèles illisible, ou modèle non servi : le
        run est refusé avant tout pas.

    Référence : ODD v2 SM18, *Transport* ; J101 (3)."""
    server = _checked(settings.server_url)
    deadline = clock() + settings.ready_timeout_s
    with httpx.Client(
        base_url=server, timeout=settings.request_timeout_s, transport=transport, trust_env=False
    ) as client:
        while True:
            try:
                status = client.get(HEALTH_PATH).status_code
                last = f"statut {status}"
            except httpx.HTTPError as error:
                status, last = None, type(error).__name__
            if status == HTTP_OK:
                break
            if clock() >= deadline:
                raise InferenceError(
                    f"serveur {server} : pas prêt après {settings.ready_timeout_s} s ({last})"
                )
            sleep(settings.ready_poll_s)
        served = _served_models(client, server)
    if model not in served:
        raise InferenceError(f"serveur {server} : sert {served}, pas {model}")


def _checked(server: str) -> str:
    """``server`` si ``httpx`` le lit ; sinon ``InferenceError``, avant toute connexion
    (``InfrastructureSettings`` refuse déjà ce qu'elle sait reconnaître)."""
    try:
        httpx.URL(server)
    except httpx.InvalidURL as error:
        raise InferenceError(f"adresse du serveur illisible : {server!r} ({error})") from error
    return server


def _served_models(client: httpx.Client, server: str) -> list[str]:
    """Identifiants des modèles servis (``GET /v1/models``)."""
    try:
        reply = client.get(MODELS_PATH)
        if reply.status_code != HTTP_OK:
            raise InferenceError(f"serveur {server} : {MODELS_PATH}, statut {reply.status_code}")
        served = [card["id"] for card in reply.json()["data"]]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise InferenceError(f"serveur {server} : {MODELS_PATH} illisible ({error})") from error
    if not all(isinstance(name, str) for name in served):
        raise InferenceError(f"serveur {server} : {MODELS_PATH} illisible ({served!r})")
    return served


class InferenceClient:
    """Forme les requêtes d'un run et les remet au journal.

    Parameters
    ----------
    settings
        ``config/inference.yaml`` : modèle, révision, échantillonnage, jetons, essais.
    journal
        Journal du run, en ``record`` ou en ``replay`` (SM18 ; J93).
    seed_of
        Graine de chaque requête (``inference_seed`` sur les flux du délibérant, J95 (2)).

    Référence : ODD v2 SM18, bloc C ; J95 (2), J98.
    """

    def __init__(self, settings: InferenceSettings, journal: Journal, seed_of: SeedSource) -> None:
        self._settings = settings
        self._journal = journal
        self._seed_of = seed_of

    @property
    def attempts(self) -> int:
        """Nombre d'essais d'une délibération : le premier, puis la reprise unique."""
        return self._settings.attempts

    async def ask(
        self, context: CallContext, messages: Sequence[Message], response_schema: str | None
    ) -> LLMResponse:
        """La réponse du modèle à une conversation, par le journal (règle dure 15).

        Référence : ODD v2 SM18, bloc C."""
        settings = self._settings
        request = LLMRequest(
            model=settings.model,
            revision=settings.revision,
            thinking=settings.thinking,
            messages=tuple(messages),
            temperature=settings.temperature,
            top_p=settings.top_p,
            top_k=settings.top_k,
            max_tokens=settings.max_tokens,
            seed=self._seed_of(context),
            response_schema=response_schema,
        )
        return await self._journal.complete(context, request)
