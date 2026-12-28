"""LLM simulé (ODD v2 SM18 ; J93 (3) ; T-120 ; règle dure 16).

Remplace le serveur du modèle (``journal.Backend``) dans les tests, qui n'appellent jamais un
vrai modèle. Il rend des réponses écrites à l'avance :

- par empreinte de la requête : une file par empreinte, servie dans l'ordre ; une empreinte
  écrite dont la file est vide est une erreur, sans recours aux autres réponses ;
- dans l'ordre : une file servie aux requêtes qu'aucune empreinte écrite ne couvre ;
- à défaut, par une règle de réponse injectée par le test (fonction de la requête), pour un
  run long.

Un texte devient une réponse arrêtée normalement, sans compte de jetons. Le simulé ne contrôle
pas les sorties : une sortie invalide, écrite à dessein, sert à tester la reprise et le repli.
Il ne tire aucun aléa.
"""

from collections import deque
from collections.abc import Callable, Mapping, Sequence

from family_abm.core.errors import InferenceError
from family_abm.inference.journal import LLMRequest, LLMResponse

FINISH_STOP = "stop"
"""Raison de fin d'une réponse écrite en texte : arrêt normal du modèle."""

type Reply = str | LLMResponse
"""Réponse écrite : un texte, ou une réponse complète (raison de fin, jetons)."""

type Rule = Callable[[LLMRequest], Reply]
"""Règle de réponse injectée par un test."""


class ScriptedLLM:
    """Serveur simulé : réponses écrites par empreinte, puis dans l'ordre, puis règle."""

    def __init__(
        self,
        *,
        by_fingerprint: Mapping[str, Sequence[Reply]] | None = None,
        in_order: Sequence[Reply] = (),
        rule: Rule | None = None,
    ) -> None:
        self._by_fingerprint = {
            fingerprint: deque(replies) for fingerprint, replies in (by_fingerprint or {}).items()
        }
        self._in_order = deque(in_order)
        self._rule = rule
        self._requests: list[LLMRequest] = []

    @property
    def requests(self) -> tuple[LLMRequest, ...]:
        """Requêtes reçues, dans l'ordre."""
        return tuple(self._requests)

    async def __call__(self, request: LLMRequest) -> LLMResponse:
        self._requests.append(request)
        reply = self._reply(request)
        if isinstance(reply, LLMResponse):
            return reply
        return LLMResponse(reply, FINISH_STOP, 0, 0)

    def assert_exhausted(self) -> None:
        """Lève ``InferenceError`` si une réponse écrite n'a pas servi."""
        unused = len(self._in_order) + sum(map(len, self._by_fingerprint.values()))
        if unused:
            raise InferenceError(f"LLM simulé : {unused} réponse(s) écrite(s) non servie(s)")

    def _reply(self, request: LLMRequest) -> Reply:
        fingerprint = request.fingerprint()
        if fingerprint in self._by_fingerprint:
            queue = self._by_fingerprint[fingerprint]
            if not queue:
                raise InferenceError(f"LLM simulé : plus de réponse écrite pour {fingerprint}")
            return queue.popleft()
        if self._in_order:
            return self._in_order.popleft()
        if self._rule is not None:
            return self._rule(request)
        raise InferenceError("LLM simulé : aucune réponse pour cette requête")
