"""``LLMMind`` : l'esprit dont un modèle de langage fait le choix (ODD v2 SM13, SM18 ; J72, J95,
J99 ; T-121).

Même interface que le témoin (``Mind.deliberate``, règle dure 2), mêmes situations, mêmes
actions typées : le modèle de langage ne choisit que dans la liste que le monde présente
(SM13), et ne donne que des identifiants d'options, jamais un montant (règle dure 4). Une
délibération :

1. une seule option présentée : l'esprit la retient sans appel (J99 (4)) ;
2. sinon, la situation, en sa forme écrite unique (``minds.situation_json``, J86), devient un
   prompt (``inference.prompts``), et le modèle de langage choisit, avec la reprise unique
   (``inference.validation``) ;
3. d'un choix valide, l'esprit compile le plan (``minds.deliberation``, SM16) ;
4. après deux sorties invalides, il fait délibérer son repli, le témoin de sa personne, sur la
   même situation, et adopte son plan. Une panne du serveur, ou un rejeu infidèle, traverse
   l'esprit sans repli et termine le run (J94 (3)).

Le repli est une fabrique injectée par le modèle, appelée à chaque repli avec un collecteur
local : ``minds/`` n'importe pas le témoin (contrat C10), et la trace du témoin passe dans le
détail de celle de ``LLMMind`` (une délibération, une trace, J76). En phase 2, l'esprit n'a ni
persona propre (rôle générique, J95 (3)), ni mémoire : il ne garde rien d'une délibération à
l'autre, et ses délibérations lancées ensemble ne partagent aucun état (pas de verrou par
décideur avant la mémoire, J99 (3)). Seul le bras A de M2 est admis (J99 (2)).
"""

from collections.abc import Callable, Sequence
from typing import final

from family_abm.config.inference import PromptTemplates
from family_abm.core.errors import DecisionError
from family_abm.core.types import MindKind
from family_abm.inference.client import InferenceClient
from family_abm.inference.journal import CallContext
from family_abm.inference.prompts import build_prompt
from family_abm.inference.validation import Outcome, choose
from family_abm.minds.deliberation import compile_plan, single_option
from family_abm.minds.mind import Mind, Situation
from family_abm.minds.situation_json import to_canonical_json
from family_abm.minds.traces import JsonValue, MindTrace, TraceSink
from family_abm.protocol.plans import Plan

type FallbackFactory = Callable[[TraceSink], Mind]
"""Le repli d'une personne, construit pour chaque repli sur le collecteur qu'on lui donne."""

LLM_CHOICE = "llm_choice"  # choix du modèle de langage
SINGLE_OPTION = "single_option"  # une seule option présentée, sans appel (J99 (4))
RULE_FALLBACK = "rule_fallback"  # repli sur le témoin après deux sorties invalides
LABEL_SEPARATOR = "/"  # entre les deux niveaux d'une demande qui diffèrent


@final
class LLMMind(Mind):
    """Esprit d'une personne, piloté par un modèle de langage (SM13, SM18).

    Parameters
    ----------
    client
        Client d'inférence de la personne : réglages du run, journal du run, graine de chaque
        requête tirée dans les flux de la personne (J95 (2)).
    templates
        Gabarits de ``config/prompts/``.
    fallback
        Fabrique du repli, le témoin de la personne (SM21).
    trace_sink
        Collecteur de traces du modèle (J72 (2)).
    """

    def __init__(
        self,
        *,
        client: InferenceClient,
        templates: PromptTemplates,
        fallback: FallbackFactory,
        trace_sink: TraceSink,
    ) -> None:
        self._client = client
        self._templates = templates
        self._fallback = fallback
        self._trace_sink = trace_sink

    async def deliberate(self, situation: Situation) -> Plan:
        """Fait choisir le modèle de langage dans la liste présentée, ou retient la seule
        option, ou retombe sur le témoin ; inscrit une trace et rend un plan à une règle.

        Parameters
        ----------
        situation
            La situation de la délibération, avec la liste que le monde présente (SM13).

        Returns
        -------
        Plan
            Une règle inconditionnelle : l'action des options choisies (SM16), ou le plan du
            témoin après un repli.

        Raises
        ------
        InferenceError
            Panne du serveur, rejeu infidèle ou situation que le constructeur de prompts
            refuse : aucune reprise, aucun repli (J94 (3)).
        DecisionError
            Repli qui n'inscrit pas une trace, et une seule (J76).

        Référence : ODD v2 SM13 (``LLMMind`` en phase 2), SM18 ; J99.
        """
        only = single_option(situation)
        if only is not None:
            plan = compile_plan(situation, only)
            self._record(situation, _label(only), SINGLE_OPTION, _detail(situation, only, None))
            return plan
        prompt = build_prompt(self._templates, to_canonical_json(situation))
        outcome = await choose(self._client, self._templates, prompt, _context(situation))
        choice = outcome.choice
        if choice is None:
            return await self._fall_back(situation, outcome)
        plan = compile_plan(situation, choice.options)
        detail = _detail(situation, choice.options, outcome) | {"llm_reason": choice.reason}
        self._record(situation, _label(choice.options), LLM_CHOICE, detail)
        return plan

    async def _fall_back(self, situation: Situation, outcome: Outcome) -> Plan:
        """Le plan du témoin sur la même situation ; sa trace passe dans celle de l'esprit."""
        captured: list[MindTrace] = []
        plan = await self._fallback(captured.append).deliberate(situation)
        if len(captured) != 1:
            percept = situation.percept
            raise DecisionError(
                f"pas {percept.step}, {percept.person_id}, {situation.domain.value} : le repli"
                f" a inscrit {len(captured)} traces, une attendue (J76)"
            )
        (witness,) = captured
        detail = _detail(situation, (), outcome) | {
            "fallback": {"reason": witness.reason, "detail": witness.detail}
        }
        self._record(situation, witness.label, RULE_FALLBACK, detail)
        return plan

    def _record(
        self, situation: Situation, label: str, reason: str, detail: dict[str, JsonValue]
    ) -> None:
        percept = situation.percept
        self._trace_sink(
            MindTrace(
                step=percept.step,
                person_id=percept.person_id,
                domain=situation.domain,
                member=situation.member,
                mind_kind=MindKind.LLM,
                label=label,
                reason=reason,
                detail=detail,
            )
        )


def _context(situation: Situation) -> CallContext:
    """Contexte du premier appel : le pas, le délibérant, le domaine, le membre concerné."""
    percept = situation.percept
    return CallContext(
        step=percept.step,
        person_id=percept.person_id,
        domain=situation.domain,
        member=situation.member,
        attempt=1,
    )


def _label(chosen: Sequence[str]) -> str:
    """L'option retenue ; pour une demande, le niveau s'il est le même pour les deux postes,
    sinon les deux, l'alimentation d'abord."""
    return chosen[0] if len(set(chosen)) == 1 else LABEL_SEPARATOR.join(chosen)


def _detail(
    situation: Situation, chosen: Sequence[str], outcome: Outcome | None
) -> dict[str, JsonValue]:
    """Ce qui explique une délibération de ``LLMMind`` (SM13) : liste présentée et statu quo,
    horizon, erreur de chaque essai (``None`` pour une sortie valide ; aucun essai sans appel),
    options retenues par l'esprit dans l'ordre des clés de la sortie et leur rang dans la
    liste, à partir de 0 (J88 (m)) ; la raison du modèle et le repli s'ajoutent. Au repli, les
    options retenues et leurs rangs sont vides : l'étiquette et la trace imbriquée sont celles
    du témoin."""
    presented = tuple(str(option) for option in situation.presented.options)
    faults: tuple[JsonValue, ...] = ()
    if outcome is not None:
        faults = tuple(None if a.fault is None else a.fault.value for a in outcome.attempts)
    return {
        "presented": presented,
        "status_quo": tuple(str(option) for option in situation.presented.status_quo),
        "horizon": situation.horizon,
        "faults": faults,
        "chosen": tuple(chosen),
        "positions": tuple(presented.index(option) for option in chosen),
        "llm_reason": None,
        "fallback": None,
    }
