"""Sortie de ``LLMMind`` : schéma, lecture et reprise unique (ODD v2 SM18, bloc D ; J98 ;
T-122).

La sortie est contrainte par un schéma JSON : un objet à deux clés, la raison puis le choix, l'une
des options présentées, comme dans l'essai T-129 ; pour la demande, trois clés, la raison puis un
niveau par poste, chacun parmi les niveaux présentés (J99 (1)). Le modèle de langage ne choisit
que des identifiants d'options ; l'esprit en reprend l'action présentée, et aucun montant ne
vient de lui (règle dure 4).

Une réponse est valide si elle est achevée (fin ``stop``), se lit en un objet JSON, porte
exactement les clés demandées, chacune une fois, une raison non vide et des choix pris dans la
liste.
Sinon, une seule reprise : la conversation reprend avec la réponse invalide et un message qui
nomme l'erreur, sous la graine de l'essai suivant (J98 (3)). Après le dernier essai, l'issue
n'a pas de choix : ``LLMMind`` retombe alors sur le témoin (T-121). Une panne du serveur n'est
pas une sortie invalide : elle traverse la reprise et termine le run (J94 (3)).
"""

import json
from dataclasses import dataclass, replace
from typing import Any

from family_abm.config.inference import PromptTemplates
from family_abm.core.errors import InferenceError
from family_abm.core.types import OutputFault
from family_abm.inference.client import InferenceClient
from family_abm.inference.journal import FINISH_STOP, CallContext, LLMResponse, compact_json
from family_abm.inference.prompts import Prompt, retry_messages


@dataclass(frozen=True, slots=True)
class Choice:
    """Ce qu'on lit dans une réponse valide : une option par clé de choix, dans l'ordre des clés
    (``Prompt.choice_keys``), et la raison."""

    options: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Attempt:
    """Un essai : sa réponse, et ce qu'on y a lu, un choix ou une erreur."""

    number: int  # 1, puis 2 pour la reprise
    response: LLMResponse
    reading: Choice | OutputFault

    @property
    def choice(self) -> Choice | None:
        """Le choix lu ; None si la réponse est invalide."""
        return self.reading if isinstance(self.reading, Choice) else None

    @property
    def fault(self) -> OutputFault | None:
        """L'erreur trouvée ; None si la réponse est valide."""
        return self.reading if isinstance(self.reading, OutputFault) else None


@dataclass(frozen=True, slots=True)
class Outcome:
    """Les essais d'une délibération, dans l'ordre ; le dernier porte le choix, s'il y en a un."""

    attempts: tuple[Attempt, ...]

    def __post_init__(self) -> None:
        if not self.attempts:
            raise InferenceError("une délibération a au moins un essai")

    @property
    def choice(self) -> Choice | None:
        """Le choix du dernier essai ; None : toutes les réponses étaient invalides."""
        return self.attempts[-1].choice


def output_schema(prompt: Prompt) -> str:
    """Schéma de la sortie contrainte, en JSON compact : la raison, puis chaque choix parmi les
    options présentées, dans l'ordre montré. L'ordre des propriétés est celui de la génération
    sous décodage guidé (J98).

    Référence : ODD v2 SM18, bloc D (sortie, lecture et reprise)."""
    choice = {"type": "string", "enum": list(prompt.options)}
    schema = {
        "type": "object",
        "properties": {
            prompt.reason_key: {"type": "string"},
            **dict.fromkeys(prompt.choice_keys, choice),
        },
        "required": [prompt.reason_key, *prompt.choice_keys],
        "additionalProperties": False,
    }
    return compact_json(schema)


def read_choice(response: LLMResponse, prompt: Prompt) -> Choice | OutputFault:
    """Le choix d'une réponse, ou la première erreur trouvée, dans l'ordre : réponse inachevée
    (toute fin autre que ``stop`` : coupée à ``max_tokens``, filtrée, interrompue), pas un
    objet JSON, clés (autres que celles demandées, ou l'une en double), raison vide ou qui
    n'est pas un texte, un choix hors de la liste. Sous décodage guidé, seules les deux
    premières peuvent arriver ; les autres gardent la lecture sûre sans lui.

    Référence : ODD v2 SM18, bloc D (sortie, lecture et reprise)."""
    if response.finish_reason != FINISH_STOP:
        return OutputFault.TRUNCATED
    try:
        content = json.loads(response.text, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        return OutputFault.NOT_JSON
    if not isinstance(content, _Object):
        return OutputFault.NOT_JSON
    if content.repeated or content.keys() != {prompt.reason_key, *prompt.choice_keys}:
        return OutputFault.KEYS
    reason = content[prompt.reason_key]
    if not isinstance(reason, str) or not reason.strip():
        return OutputFault.EMPTY_REASON
    chosen: list[str] = []
    for key in prompt.choice_keys:
        option = content[key]
        if not isinstance(option, str) or option not in prompt.options:
            return OutputFault.NOT_IN_LIST
        chosen.append(option)
    return Choice(tuple(chosen), reason)


class _Object(dict[str, Any]):
    """Un objet JSON lu, qui sait si l'une de ses clés y figurait plusieurs fois."""

    repeated: bool = False


def _pairs(pairs: list[tuple[str, Any]]) -> _Object:
    content = _Object(pairs)
    content.repeated = len(content) != len(pairs)
    return content


async def choose(
    client: InferenceClient, templates: PromptTemplates, prompt: Prompt, context: CallContext
) -> Outcome:
    """Fait délibérer le modèle de langage sur un prompt, avec la reprise unique.

    Parameters
    ----------
    client
        Client d'inférence du run ; il donne le nombre d'essais.
    templates
        Gabarits de ``config/prompts/`` : messages de la reprise.
    prompt
        Messages de la délibération et options présentées.
    context
        Contexte de l'appel ; son essai est remplacé par celui de chaque appel (1, puis 2).

    Returns
    -------
    Outcome
        Les essais faits ; le dernier porte le choix, ou aucun si toutes les réponses étaient
        invalides.

    Raises
    ------
    InferenceError
        Ce que lèvent le journal et le serveur, sans reprise : une panne termine le run.

    Référence : ODD v2 SM18, bloc D ; J94 (3), J98 (3).
    """
    schema = output_schema(prompt)
    messages = prompt.messages
    attempts: list[Attempt] = []
    for number in range(1, client.attempts + 1):
        response = await client.ask(replace(context, attempt=number), messages, schema)
        reading = read_choice(response, prompt)
        attempts.append(Attempt(number, response, reading))
        if isinstance(reading, Choice):
            break
        messages = retry_messages(templates, prompt, response.text, reading)
    return Outcome(tuple(attempts))
