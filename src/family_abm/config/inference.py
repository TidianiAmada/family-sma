"""Configuration de l'inférence et gabarits des prompts de ``LLMMind`` (``config/inference.yaml``,
``config/prompts/gabarits.yaml`` ; ODD v2 SM18, blocs C et D ; J95, J98 ; T-122).

Les textes de prompt vivent dans la configuration, jamais dans ``src/`` (règle dure 3). Ils sont
remplis par ``str.format`` (J98 (1)) : chaque gabarit est validé à la lecture, sur les noms
exacts de ses emplacements, pour qu'un gabarit mal écrit soit refusé au chargement et non au
milieu d'un run. Un texte que ``str.format`` ne remplit pas ne porte aucune accolade : il serait
montré tel quel, ``{{`` compris.

L'adresse du serveur, la borne de concurrence et les délais, réglages d'infrastructure qui ne
changent aucune réponse, sont hors de l'empreinte du modèle : ``config/infrastructure.yaml``,
lu par ``config/infrastructure.py`` pour le transport de ``inference/client.py`` (J98 ; J101 (4)).
"""

from collections.abc import Mapping
from enum import StrEnum
from string import Formatter
from types import MappingProxyType
from typing import Literal, Self

from pydantic import Field, model_validator

from family_abm.config.base import ConfigModel, ValueProvenance
from family_abm.core.types import DecisionDomain, OutputFault
from family_abm.protocol.actions import CareOption, DemandLevel, EnrollmentOption, TimeUseOption


class InferenceSettings(ConfigModel):
    """Paramètres d'inférence de ``LLMMind`` (ODD v2 SM18, bloc C), recopiés dans
    ``config.resolved.yaml``. La graine de chaque requête n'en fait pas partie : elle est tirée
    par délibération et par essai (J95 (2))."""

    model: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    thinking: Literal[False]  # mode réflexion désactivé (SM18, bloc C)
    temperature: float = Field(ge=0)
    top_p: float = Field(gt=0, le=1)
    top_k: int = Field(ge=-1)  # -1 : sans borne (convention de vLLM) ; 0 refusé
    max_tokens: int = Field(ge=1)  # jetons de la réponse
    retries: int = Field(ge=0, le=1)  # reprise unique après une sortie invalide (SM18)
    provenance_by_path: dict[str, ValueProvenance] = Field(default_factory=dict)

    @property
    def attempts(self) -> int:
        """Nombre d'essais d'une délibération : le premier, puis les reprises."""
        return 1 + self.retries

    @model_validator(mode="after")
    def _one_way_to_say_unbounded(self) -> Self:
        """« Sans borne » ne s'écrit que -1, pour qu'une même requête n'ait qu'une empreinte."""
        if self.top_k == 0:
            raise ValueError("inference.top_k : -1 (sans borne) ou au moins 1")
        return self


class Variant(StrEnum):
    """Variante de la consigne d'un domaine : la consigne des soins dit si le malade est le
    délibérant lui-même (J94 (2) (iii)) ; les autres domaines n'en ont qu'une."""

    DEFAULT = "default"
    SELF = "self"  # soins : le malade est le délibérant
    OTHER = "other"  # soins : le malade est un autre membre, dont le délibérant décide


OPTIONS_OF: Mapping[DecisionDomain, frozenset[str]] = MappingProxyType(
    {
        DecisionDomain.TIME_USE: frozenset(TimeUseOption),
        DecisionDomain.DEMAND: frozenset(DemandLevel),
        DecisionDomain.CARE: frozenset(CareOption),
        DecisionDomain.ALLOCATION: frozenset(),  # structures décrites champ par champ (glossary)
        DecisionDomain.ENROLLMENT: frozenset(EnrollmentOption),
    }
)
"""Options dont un domaine délibéré donne le sens, une phrase par option."""

VARIANTS_OF: Mapping[DecisionDomain, frozenset[Variant]] = MappingProxyType(
    {
        domain: frozenset({Variant.SELF, Variant.OTHER})
        if domain is DecisionDomain.CARE
        else frozenset({Variant.DEFAULT})
        for domain in OPTIONS_OF
    }
)


def placeholders(template: str) -> frozenset[str]:
    """Noms des emplacements ``{nom}`` d'un gabarit ; ``{{`` et ``}}`` sont des accolades.
    ``ValueError`` pour une accolade seule, ou un emplacement avec conversion ou format
    (``{nom!r}``, ``{nom:>5}``), qui pourrait cacher un autre emplacement."""
    names: set[str] = set()
    for _, name, spec, conversion in Formatter().parse(template):
        if name is None:
            continue
        if spec or conversion:
            raise ValueError(f"emplacement {{{name}}} avec conversion ou format")
        names.add(name)
    return frozenset(names)


def _expect(template: str, names: set[str], where: str) -> None:
    """Refuse (``ValueError``, qui nomme le gabarit) un gabarit dont les emplacements ne sont
    pas exactement ``names``."""
    try:
        found = placeholders(template)
    except ValueError as exc:
        raise ValueError(f"{where} : {exc}") from exc
    if found != names:
        raise ValueError(f"{where} : emplacements {sorted(found)}, attendus {sorted(names)}")


def _plain(text: str, where: str) -> None:
    """Refuse une accolade dans un texte que ``str.format`` ne remplit pas : il serait montré
    tel quel."""
    if "{" in text or "}" in text:
        raise ValueError(f"{where} : accolade dans un texte sans emplacement")


class DomainPrompt(ConfigModel):
    """Consigne d'un domaine, par variante, et sens de chacune de ses options."""

    instructions: dict[Variant, str]
    options: dict[str, str] = Field(default_factory=dict)


class StatusQuoPrompts(ConfigModel):
    """Phrase du statu quo, propre à chaque domaine (J94 (1)) : ``one`` pour une option,
    ``two`` pour la demande dont les deux niveaux en cours diffèrent."""

    label: str  # une option nommée dans la phrase : {option}
    separator: str
    last_separator: str
    one: dict[DecisionDomain, str]
    two: dict[DecisionDomain, str]


class FlagGlossary(ConfigModel):
    """Sens d'un champ booléen d'une structure d'allocation. Les clés ne sont pas ``true`` et
    ``false``, que YAML 1.1 lirait comme des booléens."""

    if_true: str
    if_false: str

    def text(self, value: bool) -> str:
        return self.if_true if value else self.if_false


class TieringGlossary(ConfigModel):
    """Sens des deux répartitions (``tiering`` des structures du protocole)."""

    tiers: str
    prorata: str  # seul texte d'une structure au prorata, qui n'a pas d'autre champ


class PlacementGlossary(ConfigModel):
    """Sens des deux places des frais d'études (``education.placement``)."""

    own_tier: str
    in_remainder: str


class PriorityGlossary(ConfigModel):
    """Sens des trois ordres de paiement des frais d'études (``EducationPriority``)."""

    younger_first: str
    eldest_first: str
    proportional: str


class StructureGlossary(ConfigModel):
    """Sens d'une option d'allocation, composé champ par champ de sa structure (J107 (4)) : un
    texte par valeur de champ, que ``inference/prompts.py`` assemble dans l'ordre des champs
    (répartition, remboursement supplémentaire, frais d'études, réserve d'épargne) ; les noms
    des champs sont les valeurs du protocole (``protocol/actions.py``)."""

    separator: str
    tiering: TieringGlossary
    extra_repayment: FlagGlossary
    placement: PlacementGlossary
    priority: PriorityGlossary
    borrow: FlagGlossary
    savings_reserve: FlagGlossary

    def texts(self) -> tuple[tuple[str, str], ...]:
        """Chaque texte montré au modèle, séparateur compris, avec son chemin sous
        ``glossary.structure``, pour les contrôles de forme. Les champs lus sont ceux du
        modèle : un sous-glossaire ajouté est contrôlé sans autre écriture. ``provenance`` et
        ``source``, jamais montrés, n'en sont pas."""
        hidden = set(ConfigModel.model_fields)
        found: list[tuple[str, object]] = []
        for name in type(self).model_fields:
            if name in hidden:
                continue
            value = getattr(self, name)
            if isinstance(value, ConfigModel):
                values = value.model_dump(exclude=hidden).items()
                found += ((f"{name}.{key}", text) for key, text in values)
            else:
                found.append((name, value))
        texts: list[tuple[str, str]] = []
        for path, text in found:
            if not isinstance(text, str):
                raise ValueError(f"prompts.glossary.structure.{path} : pas un texte")
            texts.append((path, text))
        return tuple(texts)


class GlossaryPrompts(ConfigModel):
    """Phrase qui donne le sens des options présentées, dans l'ordre montré ; pour l'allocation,
    le sens de chaque option est composé de sa structure (``structure``)."""

    sentence: str  # {descriptions}
    item: str  # {option}, {meaning}
    separator: str
    structure: StructureGlossary


class DemandOutputPrompts(ConfigModel):
    """Sortie de la demande : la raison, puis un niveau pour l'alimentation et un pour les
    autres besoins (J68 (2), J99 (1))."""

    food: str = Field(pattern=r"^[a-z_]+$")
    other: str = Field(pattern=r"^[a-z_]+$")
    instruction: str  # {reason}, {food}, {other}


class OutputPrompts(ConfigModel):
    """Sortie demandée : un objet JSON, la raison puis le choix ; pour la demande, la raison
    puis les deux niveaux."""

    reason: str = Field(pattern=r"^[a-z_]+$")
    choice: str = Field(pattern=r"^[a-z_]+$")
    instruction: str  # {reason}, {choice}
    demand: DemandOutputPrompts


class RetryPrompts(ConfigModel):
    """Message de la reprise unique : il nomme l'erreur de la réponse invalide (J98 (3))."""

    message: str  # {fault}
    faults: dict[OutputFault, str]


class PromptTemplates(ConfigModel):
    """Gabarits des deux messages d'une délibération de ``LLMMind`` (ODD v2 SM18, bloc D)."""

    system: str
    user: str  # {instructions}, {perception}, {situation}, {listing}, {output}
    perception: str
    listing: str  # {options}
    option_line: str  # {option}
    status_quo: StatusQuoPrompts
    glossary: GlossaryPrompts
    domains: dict[DecisionDomain, DomainPrompt]
    output: OutputPrompts
    retry: RetryPrompts

    @model_validator(mode="after")
    def _well_formed(self) -> Self:
        user = {"instructions", "perception", "situation", "listing", "output"}
        _plain(self.system, "prompts.system")
        _expect(self.user, user, "prompts.user")
        _plain(self.perception, "prompts.perception")
        _expect(self.listing, {"options"}, "prompts.listing")
        _expect(self.option_line, {"option"}, "prompts.option_line")
        _expect(self.status_quo.label, {"option"}, "prompts.status_quo.label")
        for word in (self.status_quo.separator, self.status_quo.last_separator):
            _plain(word, "prompts.status_quo")
        for kind, sentences in (("one", self.status_quo.one), ("two", self.status_quo.two)):
            for domain, sentence in sentences.items():
                _expect(sentence, {"labels"}, f"prompts.status_quo.{kind}.{domain}")
        _expect(self.glossary.sentence, {"descriptions"}, "prompts.glossary.sentence")
        _expect(self.glossary.item, {"option", "meaning"}, "prompts.glossary.item")
        _plain(self.glossary.separator, "prompts.glossary.separator")
        for path, text in self.glossary.structure.texts():
            _plain(text, f"prompts.glossary.structure.{path}")
        output, demand = self.output, self.output.demand
        _expect(output.instruction, {"reason", "choice"}, "prompts.output")
        _expect(demand.instruction, {"reason", "food", "other"}, "prompts.output.demand")
        if output.reason == output.choice:
            raise ValueError("prompts.output : la raison et le choix ont la même clé")
        demand_keys = (output.reason, demand.food, demand.other)
        if len(set(demand_keys)) != len(demand_keys):
            raise ValueError("prompts.output.demand : la raison et les deux niveaux, trois clés")
        _expect(self.retry.message, {"fault"}, "prompts.retry.message")
        for fault, text in self.retry.faults.items():
            _plain(text, f"prompts.retry.faults.{fault}")
        self._complete()
        return self

    def _complete(self) -> None:
        """Un gabarit par domaine délibéré, par variante et par option ; une phrase de statu
        quo par domaine ; un message par type d'erreur."""
        if self.domains.keys() != OPTIONS_OF.keys():
            raise ValueError(f"prompts.domains : domaines {sorted(self.domains)}")
        for domain, prompt in self.domains.items():
            if prompt.instructions.keys() != VARIANTS_OF[domain]:
                raise ValueError(
                    f"prompts.domains.{domain} : variantes {sorted(prompt.instructions)}"
                )
            if prompt.options.keys() != OPTIONS_OF[domain]:
                raise ValueError(f"prompts.domains.{domain} : options {sorted(prompt.options)}")
            for text in (*prompt.instructions.values(), *prompt.options.values()):
                _plain(text, f"prompts.domains.{domain}")
        if self.status_quo.one.keys() != OPTIONS_OF.keys():
            raise ValueError(f"prompts.status_quo.one : domaines {sorted(self.status_quo.one)}")
        if self.status_quo.two.keys() != {DecisionDomain.DEMAND}:
            raise ValueError("prompts.status_quo.two : la demande seule a deux niveaux en cours")
        if self.retry.faults.keys() != set(OutputFault):
            raise ValueError(f"prompts.retry.faults : erreurs {sorted(self.retry.faults)}")
