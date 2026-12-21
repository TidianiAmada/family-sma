"""Langage d'actions : ce qu'un esprit renvoie au monde (ODD v2 SM6, J67 ; T-111).

Un esprit, ``LLMMind`` ou le témoin ``RuleMind``, ne renvoie au monde que des actions typées.
Chaque champ prend sa valeur dans une énumération fermée, un identifiant de membre ou un
booléen : **aucun champ ne porte un montant, un taux ou une part** (règle dure 4). Les nombres
qui font d'une action des montants (facteurs de niveau, exigences, ``ρ_x``, ``s_res``,
plafond de crédit) sont lus par l'exécuteur du monde (T-112) dans la configuration et l'état
du foyer.

- ``demand`` (domaine « demande ») : un niveau pour ALIM et un pour AUTRES ;
- ``allocate`` (domaine « allocation », le chef) : niveau accordé à chaque membre pour ALIM et
  AUTRES, et structure d'allocation. Le témoin y met la structure de l'option de référence
  qu'il retient (J67, option (b) ; J85) ;
- ``time_use`` (domaine « usage du temps ») : une option parmi celles que le statut du membre
  lui ouvre (ODD v1.0 SM6 ; J79). Les heures et le salaire de l'option sont lus par le monde ;
- ``care`` (domaine « recours aux soins ») : se soigner ou reporter, pour un membre malade, par
  lui-même s'il est majeur, par le chef sinon (ODD v1.0 SM6 ; J80). Les montants de la demande
  qui en résultent sont lus par le monde ;
- ``enrollment`` (domaine « inscription ») : inscrire ou non un membre à la rentrée suivante,
  par le chef (ODD v1.0 SM10 ; J87). Les frais sont lus par le monde.

Le schéma JSON exporté (``action_json_schema``) est structurel : ni titre ni description,
puisqu'il vient de ``src/`` (règle dure 3) ; le sens des champs, pour le modèle de langage,
est donné par les gabarits de ``config/prompts/`` (SM18, T-122).
"""

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Annotated, Any, ClassVar, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from family_abm.core.errors import ProtocolError
from family_abm.core.types import PERSON_ID_PATTERN, DecisionDomain, EducationPriority


class DemandLevel(StrEnum):
    """Niveau d'un besoin, en part de l'exigence ``r_k`` : ``sub`` = φ_sub, ``norm`` = 1,
    ``asp`` = 1 + α_asp (ODD v1.0 SM6 ; facteurs dans ``config/needs.yaml``)."""

    SUB = "sub"
    NORM = "norm"
    ASP = "asp"


class TimeUseOption(StrEnum):
    """Option d'usage du temps (ODD v1.0 SM6 ; v2 SM6.1 ; J79). Les options ouvertes dépendent
    du statut du membre ; heures et salaire sont des faits du monde (``economic_params``)."""

    FULL = "full"  # occupé : plein temps
    REDUCED = "reduced"  # occupé : temps réduit
    REST = "rest"  # occupé ou retraité : aucune heure
    SEARCH = "search"  # chômeur ou inactif : chercher un emploi
    INACTIVE = "inactive"  # chômeur ou inactif : ne pas chercher
    SUBSISTENCE = "subsistence"  # chômeur ou inactif : chercher et travailler à la subsistance
    STUDY = "study"  # étudiant : étudier
    STUDY_WORK = "study_work"  # étudiant : étudier et travailler
    DROP_OUT = "drop_out"  # étudiant : abandonner pour travailler, puis chercher
    LIGHT_WORK = "light_work"  # retraité : petit travail


class CareOption(StrEnum):
    """Option de recours aux soins d'un malade (ODD v1.0 SM6 ; v2 SM6.1 ; J80). Ce qu'elle fait
    de la demande SANTÉ et de la part vitale est une règle du monde (``world.allocation``)."""

    SEEK = "seek"  # se soigner : soins demandés, dans la part vitale
    POSTPONE = "postpone"  # reporter : SANTÉ à la routine, hors de la part vitale


class EnrollmentOption(StrEnum):
    """Option d'inscription scolaire d'un membre pour la rentrée suivante (ODD v1.0 SM10 ; v2
    SM6.1 ; J87). Renouveler une inscription est « inscrire » ; ne pas la renouveler met fin aux
    études à la rentrée."""

    ENROLL = "enroll"
    NOT_ENROLL = "not_enroll"


class ActionModel(BaseModel):
    """Base du langage d'actions : immuable, stricte (aucune conversion de type, un booléen
    n'est jamais lu dans un texte ou un entier), clés inconnues refusées.

    Le mode strict refuse aussi, en Python, un dictionnaire à la place d'un modèle ou une liste
    à la place d'un tuple : une charge externe se lit par ``parse_action`` (validation JSON),
    jamais par ``model_validate(json.loads(...))``."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


MemberRef = Annotated[str, Field(pattern=PERSON_ID_PATTERN)]
"""Identifiant d'un membre du foyer (``make_person_id``)."""


class DomainAction(ActionModel):
    """Action d'un domaine de décision ; ``kind`` la distingue dans l'union ``Action``."""

    domain: ClassVar[DecisionDomain]


class DemandAction(DomainAction):
    """Demande de consommation d'un membre (TEMPS 1.5) : ALIM et AUTRES à ``ℓ_k·r_k`` ;
    SANTÉ et ÉDUC sont demandées à hauteur de l'exigence (ODD v1.0 SM6)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.DEMAND

    kind: Literal["demand"]
    food: DemandLevel
    other: DemandLevel


class MemberGrant(ActionModel):
    """Niveau accordé par le chef à un membre : cible ``ℓ_k·r_k`` de son allocation pour ALIM
    et AUTRES ; SANTÉ et ÉDUC suivent la demande du membre."""

    member: MemberRef
    food: DemandLevel
    other: DemandLevel


class EducationOwnTier(ActionModel):
    """Éducation servie dans son propre palier, après le vital et le service de la dette,
    dans l'ordre ``priority`` ; ``borrow`` : le couvrir au besoin par les actifs puis l'emprunt
    (G5)."""

    placement: Literal["own_tier"]
    priority: EducationPriority
    borrow: bool


class EducationInRemainder(ActionModel):
    """Éducation servie dans le reste, au prorata, sans priorité (G2)."""

    placement: Literal["in_remainder"]


EducationRule = Annotated[EducationOwnTier | EducationInRemainder, Field(discriminator="placement")]


class TieredStructure(ActionModel):
    """Allocation par paliers : vital → service de la dette → remboursement supplémentaire
    ``ρ_x`` (``extra_repayment``, G4) → éducation → réserve d'épargne ``s_res``
    (``savings_reserve``, G6) → reste au prorata des cibles. Les options se combinent."""

    tiering: Literal["tiers"]
    education: EducationRule
    extra_repayment: bool
    savings_reserve: bool


class ProrataStructure(ActionModel):
    """Toutes les cibles réduites d'un même facteur, puis le manque de vital complété par les
    actifs puis l'emprunt (G3). Ne porte aucune autre option."""

    tiering: Literal["prorata"]


AllocationStructure = Annotated[TieredStructure | ProrataStructure, Field(discriminator="tiering")]


class AllocationAction(DomainAction):
    """Allocation du foyer par le chef (TEMPS 2) : niveau accordé à chaque membre et
    structure. ``F_house`` et le financement du vital (trésorerie → actifs → emprunt) ne
    dépendent pas de l'action : ce sont des règles du monde (ODD v1.0 SM10, SM12)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.ALLOCATION

    kind: Literal["allocate"]
    granted: tuple[MemberGrant, ...] = Field(min_length=1)
    structure: AllocationStructure

    @model_validator(mode="after")
    def _one_grant_per_member(self) -> Self:
        """Un membre au plus une fois ; que chaque membre du foyer y soit est contrôlé par
        l'exécuteur, qui connaît le foyer (T-112)."""
        counts = Counter(g.member for g in self.granted)
        repeated = sorted(member for member, n in counts.items() if n > 1)
        if repeated:
            raise ValueError(f"membres accordés plusieurs fois : {repeated}")
        return self


class TimeUseAction(DomainAction):
    """Usage du temps d'un membre (TEMPS 1.5, avant la demande) : une option ; l'exécuteur
    refuse une option que le statut du membre ne lui ouvre pas (ODD v2 SM6.1, SM6.2)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.TIME_USE

    kind: Literal["time_use"]
    option: TimeUseOption


class CareAction(DomainAction):
    """Recours aux soins d'un malade (TEMPS 1.5, après la demande) : ``member`` est le malade,
    l'émetteur lui-même s'il est majeur, un mineur dont le chef décide sinon ; l'exécuteur
    refuse un membre non malade ou un émetteur non autorisé (ODD v2 SM6.1, SM6.2 ; J80)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.CARE

    kind: Literal["care"]
    member: MemberRef
    option: CareOption


class EnrollmentAction(DomainAction):
    """Inscription scolaire d'un membre (fin du TEMPS 2 du mois qui précède la rentrée) :
    décidée par le chef, membre par membre ; l'exécuteur refuse un membre qui n'est pas
    concerné ou un émetteur qui n'est pas le chef (ODD v2 SM6.1, SM6.2 ; J87)."""

    domain: ClassVar[DecisionDomain] = DecisionDomain.ENROLLMENT

    kind: Literal["enrollment"]
    member: MemberRef
    option: EnrollmentOption


AnyAction = DemandAction | AllocationAction | TimeUseAction | CareAction | EnrollmentAction
"""Une action, quel que soit son domaine ; seule liste des types d'action, que ``Action`` et
``ACTION_TYPES`` reprennent."""

Action = Annotated[AnyAction, Field(discriminator="kind")]
"""Union discriminée par ``kind``."""

ACTION_TYPES: tuple[type[DomainAction], ...] = get_args(AnyAction)
"""Types d'action, un par domaine qui en a une (phase 1)."""


class ActionPayload(RootModel[Action]):
    """Une action lue en JSON. Comme tout modèle, son validateur est compilé une fois, à la
    définition de la classe."""

    model_config = ConfigDict(frozen=True)


# --- réponse du monde : refus motivés (ODD v2 SM6.2)


class RefusalCode(StrEnum):
    """Motif d'un refus de l'exécuteur."""

    NOT_AUTHORIZED = "not_authorized"  # action que l'émetteur ne peut pas décider
    MEMBER_UNKNOWN = "member_unknown"  # identifiant hors du foyer
    MEMBER_MISSING = "member_missing"  # membre du foyer absent de ``granted``
    ABOVE_DEMAND = "above_demand"  # niveau accordé au-dessus du niveau demandé
    OPTION_UNAVAILABLE = "option_unavailable"  # option d'usage du temps fermée au membre
    NOT_SICK = "not_sick"  # soins décidés pour un membre qui n'est pas perçu malade
    NOT_ELIGIBLE = "not_eligible"  # inscription décidée pour un membre non concerné


class Refusal(BaseModel):
    """Refus d'une action valide par l'exécuteur : un motif et les membres en cause, sans
    texte, puisque le retour au modèle de langage est rédigé par les gabarits de prompts
    (SM18 ; règle dure 3).

    Membres en cause : pour ``not_authorized``, l'émetteur dans l'usage du temps et
    l'allocation, mais le malade dans les soins et le membre à inscrire dans l'inscription,
    domaines où la décision porte sur un membre ; pour les autres motifs, les membres que le
    motif désigne (J80, J87)."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    domain: DecisionDomain
    code: RefusalCode
    members: tuple[str, ...] = ()


_ANNOTATIONS = frozenset({"title", "description", "discriminator"})
"""Retirés du schéma exporté : textes produits depuis ``src/`` (règle dure 3) et mot-clé
OpenAPI ``discriminator``, étranger à JSON Schema (les constantes ``kind``, ``tiering`` et
``placement`` suffisent à distinguer les variantes)."""
_NAMED_CHILDREN = frozenset({"properties", "$defs"})


def parse_action(payload: str | bytes) -> AnyAction:
    """Lit une action en JSON (seule lecture d'une charge externe, voir ``ActionModel``) ; lève
    ``pydantic.ValidationError`` si elle est invalide."""
    return ActionPayload.model_validate_json(payload).root


def action_type(domain: DecisionDomain) -> type[DomainAction]:
    """Type d'action d'un domaine ; ``ProtocolError`` si le domaine n'a pas encore d'action."""
    for action in ACTION_TYPES:
        if action.domain is domain:
            return action
    raise ProtocolError(f"le domaine {domain.value!r} n'a pas d'action (ODD v2 SM6)")


def action_json_schema(domain: DecisionDomain | None = None) -> dict[str, Any]:
    """Schéma JSON structurel d'une action du domaine (de toute action si ``domain`` est
    None), sans titre ni description."""
    if domain is None:
        raw = ActionPayload.model_json_schema()
    else:
        raw = action_type(domain).model_json_schema()
    structural: dict[str, Any] = structural_schema(raw)
    return structural


def render_action_schema() -> str:
    """Texte canonique du schéma de toute action, exporté dans
    ``docs/schemas/actions.schema.json`` (``scripts/export_schemas.py``). Les champs gardent
    l'ordre des modèles, discriminant en tête : un décodeur contraint produit les champs dans
    l'ordre du schéma."""
    return json.dumps(action_json_schema(), ensure_ascii=False, indent=2) + "\n"


def structural_schema(node: Any) -> Any:
    """Copie d'un schéma JSON Pydantic sans ``_ANNOTATIONS`` ; les noms de champs et de
    définitions sont gardés tels quels. Sert aussi au schéma des plans (``protocol.plans``)."""
    if isinstance(node, Mapping):
        return {
            key: (
                {name: structural_schema(child) for name, child in value.items()}
                if key in _NAMED_CHILDREN
                else structural_schema(value)
            )
            for key, value in node.items()
            if key not in _ANNOTATIONS
        }
    if isinstance(node, Sequence) and not isinstance(node, str):
        return [structural_schema(item) for item in node]
    return node
