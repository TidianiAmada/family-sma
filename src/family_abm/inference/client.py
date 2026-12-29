"""Client d'inférence de ``LLMMind`` : requête, graine et concurrence bornée (ODD v2 SM18, bloc C ;
J95 (2), J98 ; T-122).

Tout appel au modèle de langage passe par ce client, qui forme la requête et la remet au journal
(règle dure 15) : les paramètres viennent de ``config/inference.yaml``, la graine d'un
générateur propre à la délibération et à l'essai (règle dure 8). Le serveur est injecté dans le
journal : le LLM simulé dans les tests, rien en ``replay`` ; le transport HTTP vers le serveur
compatible OpenAI viendra avec T-130 (J98 (2)).

La borne de concurrence s'applique sous le journal, aux seuls appels au serveur (``bounded``) :
le rang d'une requête est pris à son émission, avant toute attente (J96 ⚑ (a)). Rien ici ne
change une annulation ni une panne du serveur en autre chose : elles traversent le client.
"""

import asyncio
from collections.abc import Callable, Sequence

from family_abm.config.inference import InferenceSettings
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
