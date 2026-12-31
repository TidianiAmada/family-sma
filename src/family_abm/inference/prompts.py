"""Prompts de ``LLMMind`` : situation montrée et messages d'une délibération (ODD v2 SM18, bloc
D ; J94, J95 (3), (4), J98 ; T-122).

Le constructeur ne lit d'une situation que sa forme écrite, le JSON canonique de
``minds/situation_json.py`` (J86) : l'inférence ne connaît pas les esprits. Les textes viennent
des gabarits de ``config/prompts/``, remplis par ``str.format`` ; aucun texte de prompt n'est
écrit ici (règle dure 3).

Deux messages : le message système (rôle générique, J95 (3)), puis le message de la
délibération, qui donne dans l'ordre la consigne du domaine et le sens des options présentées,
la description de la perception, la situation montrée, la liste au cadre neutre suivie de la
phrase du statu quo (J94 (1)), et la consigne de sortie : la raison puis le choix, ou, pour la
demande, la raison puis un niveau par poste (J99 (1)). La reprise unique ajoute la réponse
invalide et un message qui nomme son erreur (J98 (3)).

La situation montrée est le JSON canonique, à quatre changements près, des valeurs calculées sur
ses données (J94 (2), J95 (4), J98 (4), J107 (4)) :

- allocation : chaque projection distincte n'est montrée qu'une fois, avec les options qui la
  partagent ; deux projections sont identiques si leurs mois ont la même forme canonique ;
- usage du temps : chaque option du menu porte l'écart entre son revenu et celui de
  l'occupation actuelle (``income_change``) ;
- demande : chaque niveau porte la somme de ses montants (``total``) ;
- soins : chaque option porte l'écart entre sa santé projetée et la santé du malade perçue en
  début de mois (``health_change``).

Le sens des options d'allocation est composé de leur structure, champ par champ, avec les textes
de ``glossary.structure``, dans l'ordre des champs : répartition, remboursement supplémentaire,
frais d'études, réserve d'épargne (J107 (4)).

Les gabarits ne couvrent que le choix d'une option présentée (bras A de M2, comme l'essai
T-129) : une situation d'allocation à structure libre (bras B et C) est refusée, tant que
l'auteur n'a pas choisi le bras principal (J92 ⚑ (b), J98).
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, assert_never

from pydantic import TypeAdapter

from family_abm.config.inference import (
    DomainPrompt,
    PriorityGlossary,
    PromptTemplates,
    StatusQuoPrompts,
    StructureGlossary,
    Variant,
)
from family_abm.core.errors import InferenceError
from family_abm.core.types import (
    DecisionDomain,
    EducationPriority,
    OutputFault,
    json_number,
    money_text,
    q,
)
from family_abm.inference.journal import ASSISTANT, SYSTEM, USER, Message, canonical_json
from family_abm.protocol.actions import AllocationStructure, EducationOwnTier, ProrataStructure

# champs de la forme écrite d'une situation (minds/situation_json.py)
DOMAIN, PRESENTED, OPTIONS, STATUS_QUO = "domain", "presented", "options", "status_quo"
MENU, ENTRIES, INCOME, CURRENT_INCOME = "menu", "entries", "income", "current_income"
INCOME_CHANGE = "income_change"  # ajouté au menu de l'usage du temps (J98 (4))
OUTLOOKS, OPTION_ID, MONTHS, STRUCTURE = "outlooks", "option_id", "months", "structure"
PROJECTIONS = "projections"  # ajouté à la situation d'allocation (J95 (4))
AMOUNTS, HEALTH = "amounts", "health"
TOTAL = "total"  # ajouté à chaque niveau du menu de la demande (J107 (4))
HEALTH_CHANGE = "health_change"  # ajouté à chaque option du menu des soins (J107 (4))
FREE_STRUCTURE = "free_structure"  # structure libre de l'allocation (bras B et C de M2)
PATIENT, PERCEPT, PERSON_ID, STEP = "patient", "percept", "person_id", "step"

_UNREADABLE = (KeyError, IndexError, TypeError, AttributeError, ValueError, ArithmeticError)
"""Erreurs d'une situation mal formée : champ absent, mauvais type (dont une liste ou un texte où
un objet est attendu), montant illisible, structure d'allocation hors du protocole
(``ValidationError`` est une ``ValueError``)."""

_STRUCTURE: TypeAdapter[AllocationStructure] = TypeAdapter(AllocationStructure)


@dataclass(frozen=True, slots=True)
class Prompt:
    """Les messages d'une délibération, les options entre lesquelles choisir, dans l'ordre
    présenté par le monde, et les clés de la sortie demandée : la raison, puis un choix par clé
    (un seul ; pour la demande, l'alimentation puis les autres besoins, J99 (1))."""

    domain: DecisionDomain
    messages: tuple[Message, ...]
    options: tuple[str, ...]
    reason_key: str
    choice_keys: tuple[str, ...]


def build_prompt(templates: PromptTemplates, situation_json: str) -> Prompt:
    """Messages de la première délibération sur une situation.

    Parameters
    ----------
    templates
        Gabarits de ``config/prompts/``.
    situation_json
        La situation en JSON canonique (``minds.situation_json.to_canonical_json``).

    Returns
    -------
    Prompt
        Message système, message de la délibération, options présentées.

    Raises
    ------
    InferenceError
        Situation illisible (champ absent ou de mauvais type, structure d'allocation hors du
        protocole), liste présentée vide, avec un doublon ou un statu quo qui n'y figure pas ;
        allocation à structure libre, ou option décrite deux fois dans ``outlooks`` ; domaine
        sans gabarit, option présentée sans sens, statu quo sans phrase ; champ ajouté déjà
        présent. Le message nomme le pas, le délibérant et le domaine.

    Référence : ODD v2 SM18, bloc D ; J94, J95, J98, J107.
    """
    situation = _parse(situation_json)
    where = _where(situation)
    try:
        return _build(templates, situation, where)
    except _UNREADABLE as exc:
        raise InferenceError(f"{where} : situation illisible ({exc!r})") from exc


def retry_messages(
    templates: PromptTemplates, prompt: Prompt, answer: str, fault: OutputFault
) -> tuple[Message, ...]:
    """Messages de la reprise unique : la conversation, la réponse invalide et un message qui
    nomme son erreur, le même pour tous les domaines (J98 (3), J99 (1)).

    Référence : ODD v2 SM18, bloc D (sortie, lecture et reprise)."""
    correction = templates.retry.message.format(fault=templates.retry.faults[fault])
    return (*prompt.messages, Message(ASSISTANT, answer), Message(USER, correction))


def shown_situation(situation_json: str) -> str:
    """La situation telle que le prompt la montre, en JSON canonique : projections regroupées
    pour l'allocation, écart au revenu actuel pour l'usage du temps, total de chaque niveau pour
    la demande, écart de santé de chaque option pour les soins, le reste tel quel.

    Raises
    ------
    InferenceError
        Situation illisible, ou champ ajouté déjà présent.

    Référence : ODD v2 SM18, bloc D (situation montrée) ; J95 (4), J98 (4), J107 (4)."""
    situation = _parse(situation_json)
    where = _where(situation)
    try:
        return _shown(situation, where)
    except _UNREADABLE as exc:
        raise InferenceError(f"{where} : situation illisible ({exc!r})") from exc


def _parse(situation_json: str) -> dict[str, Any]:
    try:
        situation = json.loads(situation_json)
    except ValueError as exc:
        raise InferenceError(f"situation illisible : pas du JSON ({exc})") from exc
    if not isinstance(situation, dict):
        raise InferenceError("situation illisible : pas un objet JSON")
    return situation


def _where(situation: dict[str, Any]) -> str:
    """Pas, délibérant et domaine de la situation, pour les messages d'erreur, lus sans
    supposer la situation bien formée."""
    percept = situation.get(PERCEPT)
    if not isinstance(percept, dict):
        percept = {}
    return f"pas {percept.get(STEP)}, {percept.get(PERSON_ID)}, {situation.get(DOMAIN)}"


def _build(templates: PromptTemplates, situation: dict[str, Any], where: str) -> Prompt:
    domain = DecisionDomain(situation[DOMAIN])
    prompt = templates.domains.get(domain)
    if prompt is None:
        raise InferenceError(f"{where} : aucun gabarit pour ce domaine")
    if situation.get(FREE_STRUCTURE) is True:
        raise InferenceError(
            f"{where} : structure libre (bras B ou C de M2) sans gabarit (J92 ⚑ (b), J98)"
        )
    options, status_quo = _presented(situation, where)
    instructions = _paragraphs(
        prompt.instructions[_variant(domain, situation)],
        _glossary(
            templates, _meanings(templates, domain, prompt, situation, where), options, where
        ),
    )
    reason, choices, instruction = _output(templates, domain)
    user = templates.user.format(
        instructions=instructions,
        perception=templates.perception,
        situation=_shown(situation, where),
        listing=_listing(templates, domain, options, status_quo, where),
        output=instruction,
    )
    messages = (Message(SYSTEM, templates.system), Message(USER, user))
    return Prompt(domain, messages, options, reason, choices)


def _output(templates: PromptTemplates, domain: DecisionDomain) -> tuple[str, tuple[str, ...], str]:
    """Clé de la raison, clés des choix et consigne de sortie du domaine : un niveau par poste
    pour la demande (J68 (2), J99 (1)), un choix pour les autres domaines."""
    output = templates.output
    if domain is DecisionDomain.DEMAND:
        demand = output.demand
        instruction = demand.instruction.format(
            reason=output.reason, food=demand.food, other=demand.other
        )
        return output.reason, (demand.food, demand.other), instruction
    instruction = output.instruction.format(reason=output.reason, choice=output.choice)
    return output.reason, (output.choice,), instruction


def _presented(situation: dict[str, Any], where: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Options présentées et statu quo : des textes ; options non vides et sans doublon ;
    statu quo pris parmi elles. Le monde le garantit (``world/presentation.py``) ; le
    constructeur, qui ne reçoit qu'un texte, le vérifie."""
    presented = situation[PRESENTED]
    options, status_quo = (
        _texts(presented[key], f"{PRESENTED}.{key}") for key in (OPTIONS, STATUS_QUO)
    )
    if not options or len(set(options)) != len(options):
        raise InferenceError(f"{where} : options présentées vides ou en double {list(options)}")
    if len(set(status_quo)) != len(status_quo) or not set(status_quo) <= set(options):
        raise InferenceError(f"{where} : statu quo {list(status_quo)} hors des options présentées")
    return options, status_quo


def _texts(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise TypeError(f"{field} n'est pas une liste de textes")
    return tuple(value)


def _shown(situation: dict[str, Any], where: str) -> str:
    """La situation montrée, en JSON canonique ; modifie ``situation``, que l'appelant a lue
    pour l'occasion."""
    match DecisionDomain(situation[DOMAIN]):
        case DecisionDomain.ALLOCATION:
            _group_projections(situation, where)
        case DecisionDomain.TIME_USE:
            _add_income_changes(situation, where)
        case DecisionDomain.DEMAND:
            _add_totals(situation, where)
        case DecisionDomain.CARE:
            _add_health_changes(situation, where)
        case _:
            pass
    return canonical_json(situation)


def _group_projections(situation: dict[str, Any], where: str) -> None:
    """Chaque projection distincte une fois, avec les options qui la partagent, dans l'ordre
    présenté ; ``outlooks`` garde de chaque option tout sauf ses mois (J95 (4))."""
    _refuse_present(situation, PROJECTIONS, where)
    by_months: dict[str, dict[str, Any]] = {}
    for outlook in situation[OUTLOOKS]:
        months = outlook.pop(MONTHS)
        group = by_months.setdefault(canonical_json(months), {OPTIONS: [], MONTHS: months})
        group[OPTIONS].append(outlook[OPTION_ID])
    situation[PROJECTIONS] = list(by_months.values())


def _add_income_changes(situation: dict[str, Any], where: str) -> None:
    """Écart signé entre le revenu de chaque option et celui de l'occupation actuelle, en
    francs CFA par mois, au centime ; défini même quand ce revenu est nul (J98 (4))."""
    menu = situation[MENU]
    current = Decimal(menu[CURRENT_INCOME])
    for entry in menu[ENTRIES]:
        _refuse_present(entry, INCOME_CHANGE, where)
        entry[INCOME_CHANGE] = money_text(q(Decimal(entry[INCOME]) - current))


def _add_totals(situation: dict[str, Any], where: str) -> None:
    """Somme des montants de chaque niveau du menu de la demande, frais d'études d'un inscrit
    compris, en francs CFA par mois, au centime, sans passer par un flottant (J107 (4))."""
    for amounts in situation[MENU][AMOUNTS].values():
        _refuse_present(amounts, TOTAL, where)
        total = sum((_amount(value) for value in amounts.values()), Decimal(0))
        amounts[TOTAL] = money_text(q(total))


def _add_health_changes(situation: dict[str, Any], where: str) -> None:
    """Écart signé entre la santé projetée de chaque option et la santé du malade perçue en
    début de mois (``menu.health``), écrit comme les autres santés, sans arrondi (J107 (4))."""
    menu = situation[MENU]
    perceived = _health(menu[HEALTH])
    for entry in menu[ENTRIES]:
        _refuse_present(entry, HEALTH_CHANGE, where)
        entry[HEALTH_CHANGE] = json_number(_health(entry[HEALTH]) - perceived)


def _amount(value: object) -> Decimal:
    """Un montant de la forme écrite : un texte décimal (``minds/situation_json.py``)."""
    if not isinstance(value, str):
        raise TypeError(f"montant {value!r} : pas un texte")
    return Decimal(value)


def _health(value: object) -> float:
    """Une santé de la forme écrite : un nombre JSON, jamais un booléen."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"santé {value!r} : pas un nombre")
    return float(value)


def _refuse_present(content: dict[str, Any], field: str, where: str) -> None:
    if field in content:
        raise InferenceError(f"{where} : situation montrée, le champ {field!r} existe déjà")


def _variant(domain: DecisionDomain, situation: dict[str, Any]) -> Variant:
    """La consigne des soins dit si le malade est le délibérant lui-même (J94 (2) (iii))."""
    if domain is not DecisionDomain.CARE:
        return Variant.DEFAULT
    is_self = situation[MENU][PATIENT] == situation[PERCEPT][PERSON_ID]
    return Variant.SELF if is_self else Variant.OTHER


def _meanings(
    templates: PromptTemplates,
    domain: DecisionDomain,
    prompt: DomainPrompt,
    situation: dict[str, Any],
    where: str,
) -> dict[str, str]:
    """Sens des options du domaine : ceux du gabarit ; pour l'allocation, dont les options sont
    des structures, le sens de chacune composé de sa structure (J107 (4)), lue comme une charge
    du protocole (validation JSON, comme ``ActionModel``). Une option décrite deux fois dans
    ``outlooks`` est refusée : le monde ne le fait pas, le constructeur le vérifie."""
    if domain is not DecisionDomain.ALLOCATION:
        return dict(prompt.options)
    words = templates.glossary.structure
    meanings: dict[str, str] = {}
    for outlook in situation[OUTLOOKS]:
        option = outlook[OPTION_ID]
        if not isinstance(option, str):
            raise TypeError(f"{OUTLOOKS}.{OPTION_ID} {option!r} : pas un texte")
        if option in meanings:
            raise InferenceError(f"{where} : option {option!r} en double dans {OUTLOOKS}")
        structure = _STRUCTURE.validate_json(canonical_json(outlook[STRUCTURE]))
        meanings[option] = _structure_meaning(words, structure)
    return meanings


def _structure_meaning(words: StructureGlossary, structure: AllocationStructure) -> str:
    """Sens d'une structure d'allocation, dans l'ordre des champs (J107 (4)) : une structure au
    prorata n'a qu'un texte ; une structure par paliers dit sa répartition, son remboursement
    supplémentaire, la place des frais d'études (leur ordre et leur financement s'ils ont leur
    palier), puis sa réserve d'épargne. C'est l'ordre des paiements du monde (SM6.2) quand les
    études ont leur palier ; avec le reste des demandes, elles sont payées après la réserve, ce
    que dit la consigne de l'allocation, non ce texte."""
    if isinstance(structure, ProrataStructure):
        return words.tiering.prorata
    parts = [words.tiering.tiers, words.extra_repayment.text(structure.extra_repayment)]
    education = structure.education
    if isinstance(education, EducationOwnTier):
        parts += (
            words.placement.own_tier,
            _priority(words.priority, education.priority),
            words.borrow.text(education.borrow),
        )
    else:
        parts.append(words.placement.in_remainder)
    parts.append(words.savings_reserve.text(structure.savings_reserve))
    return words.separator.join(parts)


def _priority(words: PriorityGlossary, priority: EducationPriority) -> str:
    match priority:
        case "younger_first":
            return words.younger_first
        case "eldest_first":
            return words.eldest_first
        case "proportional":
            return words.proportional
        case unreachable:
            assert_never(unreachable)


def _glossary(
    templates: PromptTemplates, meanings: dict[str, str], options: tuple[str, ...], where: str
) -> str:
    """Sens des options présentées, dans l'ordre montré ; erreur dure pour une option sans
    sens."""
    unknown = [option for option in options if option not in meanings]
    if unknown:
        raise InferenceError(f"{where} : options sans sens {unknown}")
    glossary = templates.glossary
    items = (glossary.item.format(option=o, meaning=meanings[o]) for o in options)
    return glossary.sentence.format(descriptions=glossary.separator.join(items))


def _listing(
    templates: PromptTemplates,
    domain: DecisionDomain,
    options: tuple[str, ...],
    status_quo: tuple[str, ...],
    where: str,
) -> str:
    """Liste au cadre neutre, dans l'ordre présenté, puis la phrase du statu quo (J94 (1))."""
    lines = "\n".join(templates.option_line.format(option=option) for option in options)
    listing = templates.listing.format(options=lines)
    if not status_quo:
        return listing
    words = templates.status_quo
    sentences = (words.one, words.two)  # phrases d'un statu quo d'une option, de deux
    count = len(status_quo)
    if count > len(sentences) or domain not in sentences[count - 1]:
        raise InferenceError(f"{where} : statu quo de {count} options sans phrase")
    labels = [words.label.format(option=option) for option in status_quo]
    sentence = sentences[count - 1][domain].format(labels=_joined(words, labels))
    return "\n".join((listing, sentence))


def _joined(words: StatusQuoPrompts, labels: list[str]) -> str:
    """Les options nommées, séparées par le séparateur, la dernière par le dernier séparateur."""
    *first, last = labels
    return words.last_separator.join((words.separator.join(first), last)) if first else last


def _paragraphs(*parts: str) -> str:
    """Les paragraphes non vides, séparés par une ligne vide."""
    lines: list[str] = []
    for part in parts:
        if part:
            if lines:
                lines.append("")
            lines.append(part)
    return "\n".join(lines)
