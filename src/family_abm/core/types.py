"""Énumérations, alias et objets-valeurs du noyau (ODD §2.2, §2.4).

Toutes les énumérations, y compris celles des couches V2 et V3, sont déclarées dès la V1
pour figer les schémas de sortie. ``RoleLabel`` est une étiquette d'initialisation : elle
n'est jamais testée dans la logique du modèle (D-01).
"""

import math
import os
import re
import time
from decimal import ROUND_HALF_EVEN, Context, Decimal, InvalidOperation
from enum import StrEnum
from typing import Literal

# --------------------------------------------------------------------------- alias

type Money = Decimal
"""Montant monétaire du ``Ledger`` (quantifié à ``MONEY_QUANTUM`` par ``q``)."""
type Step = int
"""Mois écoulés depuis t₀ (≥ 0)."""
type PersonId = str
"""``"{household_id}-p{index}"``, ex. ``"h0007-p3"``."""
type HouseholdId = str
"""``"h{index:04d}"``, ex. ``"h0007"``."""
type RunId = str
"""Identifiant de run (ULID)."""
type ConfigHash = str
"""SHA-256 de la configuration résolue (JSON canonique)."""

MONTHS_PER_YEAR = 12
"""Conversion années ↔ mois (pas mensuel, 03 §1)."""

MONEY_QUANTUM = Decimal("0.01")
"""Quantum monétaire du ``Ledger`` (convention de mesure, pas un paramètre du modèle)."""

NTA_CONTEXT = Context(prec=28, rounding=ROUND_HALF_EVEN)
"""Contexte décimal de la mesure NTA (SM14, SM15) et de ses identités I3–I5 : la précision
par défaut de Python (28 chiffres significatifs), fixée pour que la mesure ne dépende pas du
contexte du fil d'exécution (convention de calcul, pas un paramètre du modèle)."""


def q(value: Decimal | int | float | str) -> Decimal:
    """Quantifie un montant au centime, arrondi bancaire (``ROUND_HALF_EVEN``).

    C'est la seule porte d'entrée d'un montant calculé (``float``) vers le ``Ledger`` : le
    ``float`` est converti via sa représentation décimale la plus courte, pour ne pas propager
    le bruit binaire. Lève ``ValueError`` pour un booléen, une valeur non finie, illisible ou
    hors de la précision décimale.
    """
    if isinstance(value, bool):
        raise ValueError(f"un booléen n'est pas un montant : {value!r}")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"montant non fini : {value!r}")
        value = repr(value)
    try:
        amount = Decimal(value)
        if not amount.is_finite():
            raise ValueError(f"montant non fini : {value!r}")
        return amount.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_EVEN)
    except InvalidOperation as exc:
        raise ValueError(f"montant illisible ou hors précision : {value!r}") from exc


def money_text(cents: Decimal) -> str:
    """Un montant au centime (``q``) en texte, sans exposant, zéro sans signe : la graphie
    unique des montants dans la forme écrite des situations et dans les prompts (J86)."""
    return format(cents.copy_abs() if cents.is_zero() else cents, "f")


def json_number(value: float) -> float | int | str:
    """Flottant en nombre JSON : la graphie unique des flottants dans la forme écrite des
    situations et dans les prompts.

    Parameters
    ----------
    value
        Un flottant, sans unité propre (santé, part, facteur, mois de réserve…).

    Returns
    -------
    float | int | str
        Un entier si la valeur est entière (``-0.0`` compris), pour que deux valeurs égales
        n'aient qu'une graphie ; le flottant sinon ; ``repr`` d'une valeur non finie, en texte.

    Référence : ODD v2 SM13 (forme écrite), SM18 bloc D (situation montrée) ; J86, J107.
    """
    if not math.isfinite(value):
        return repr(float(value))
    return int(value) if value.is_integer() else float(value)


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_ULID_TIME_BITS = 48
_ULID_RANDOM_BYTES = 10
_ULID_LENGTH = 26
_ULID_SYMBOL_BITS = 5


def make_run_id(timestamp_ms: int | None = None, entropy: bytes | None = None) -> RunId:
    """ULID (26 caractères, base 32 de Crockford) : 48 bits d'horodatage en millisecondes
    puis 80 bits d'aléa système. L'identifiant d'un run n'est pas une grandeur du modèle :
    son aléa ne passe pas par ``RngStreams`` et ne touche aucune trajectoire."""
    now = time.time_ns() // 1_000_000 if timestamp_ms is None else timestamp_ms
    noise = os.urandom(_ULID_RANDOM_BYTES) if entropy is None else entropy
    if not 0 <= now < 1 << _ULID_TIME_BITS or len(noise) != _ULID_RANDOM_BYTES:
        raise ValueError(f"horodatage ou aléa invalide pour un ULID : {now}, {len(noise)} octets")
    value = (now << (8 * _ULID_RANDOM_BYTES)) | int.from_bytes(noise, "big")
    symbols = []
    for _ in range(_ULID_LENGTH):
        symbols.append(_CROCKFORD[value & ((1 << _ULID_SYMBOL_BITS) - 1)])
        value >>= _ULID_SYMBOL_BITS
    return "".join(reversed(symbols))


def make_household_id(index: int) -> HouseholdId:
    """Identifiant de foyer ``"h{index:04d}"`` (02 §3)."""
    if index < 0:
        raise ValueError(f"indice de foyer négatif : {index}")
    return f"h{index:04d}"


def make_person_id(household_id: HouseholdId, index: int) -> PersonId:
    """Identifiant de personne ``"{household_id}-p{index}"`` (02 §3)."""
    if index < 0:
        raise ValueError(f"indice de personne négatif : {index}")
    return f"{household_id}-p{index}"


PERSON_ID_PATTERN = r"^h[0-9]{4,}-p[0-9]+$"
"""Forme des identifiants produits par ``make_person_id`` (le langage d'actions désigne les
membres par leur identifiant, ODD v2 SM6). ``[0-9]`` plutôt que la classe abrégée des chiffres,
que Pydantic lit en Unicode et JSON Schema en ASCII : la classe explicite a le même sens pour
les deux."""


def household_of(person_id: PersonId) -> HouseholdId:
    """Foyer d'une personne, d'après son identifiant ``"{household_id}-p{index}"`` (02 §3).
    Lève ``ValueError`` si l'identifiant n'a pas la forme de ``PERSON_ID_PATTERN``."""
    if re.fullmatch(PERSON_ID_PATTERN, person_id) is None:
        raise ValueError(f"identifiant de personne invalide : {person_id!r}")
    return person_id.rpartition("-p")[0]


# --------------------------------------------------------------------------- énumérations


class MemberEventType(StrEnum):
    """Événements endogènes d'un membre ou du foyer (étape 0 et TEMPS 1, lot L3)."""

    JOB_LOSS = "job_loss"
    JOB_FOUND = "job_found"
    RETIREMENT = "retirement"
    HEALTH_EPISODE = "health_episode"
    RECOVERED = "recovered"
    REMITTANCE = "remittance"
    SCHOOL_YEAR = "school_year"  # année d'études validée (rentrée, J87)
    ENROLLED = "enrolled"  # première inscription ou retour à l'école (rentrée, J87)
    LEFT_SCHOOL = "left_school"  # inscription non renouvelée à la rentrée (J87)


class RoleLabel(StrEnum):
    """Étiquette d'initialisation (ODD §2.2) — jamais une clé de comportement (D-01)."""

    FATHER = "father"
    MOTHER = "mother"
    ELDEST = "eldest"
    ADOLESCENT = "adolescent"
    CHILD = "child"
    BABY = "baby"
    OTHER = "other"  # membres hors du noyau stylisé (population EHCVM, V3)


class Sex(StrEnum):
    FEMALE = "F"
    MALE = "M"


class Status(StrEnum):
    """Statut d'activité d'une personne (ODD §2.2)."""

    EMPLOYED = "employed"  # occupé
    UNEMPLOYED = "unemployed"  # chômeur
    INACTIVE = "inactive"
    PUPIL = "pupil"  # scolarisé
    STUDENT = "student"  # étudiant
    STUDENT_WORKER = "student_worker"  # étudiant-travailleur
    RETIRED = "retired"
    TOO_YOUNG = "too_young"  # trop jeune


class Sector(StrEnum):
    FORMAL = "formal"
    INFORMAL = "informal"
    NONE = "none"


class NeedKind(StrEnum):
    """Catégories de besoins (ODD SM4). Le logement et l'énergie forment une charge fixe du
    foyer (``F_house``), pas un besoin individuel."""

    FOOD = "food"  # ALIM
    HEALTH = "health"  # SANTÉ
    EDUCATION = "education"  # EDUC
    OTHER = "other"  # AUTRES


EducationPriority = Literal["younger_first", "eldest_first", "proportional"]
"""Ordre de service du palier éducation : cadet d'abord, aîné d'abord, au prorata (ODD v1.0
SM10). Partagé par la configuration du témoin et le langage d'actions (ODD v2 SM6)."""


class DecisionDomain(StrEnum):
    """Domaines de décision d'un esprit (ODD v2 SM6, J67). Ils bornent aussi la portée des
    hypothèses comportementales (J65 (4)). En phase 1, ``TIME_USE``, ``DEMAND``, ``CARE``,
    ``ALLOCATION`` et ``ENROLLMENT`` ont une action ; les autres sont déclarés pour figer les
    schémas, comme les énumérations des couches suivantes de ce module."""

    DEMAND = "demand"  # demande de consommation (phase 1)
    ALLOCATION = "allocation"  # allocation du foyer (phase 1)
    TIME_USE = "time_use"  # usage du temps (ODD v1.0 SM6 ; phase 1, J79)
    CARE = "care"  # recours aux soins (ODD v1.0 SM6 ; phase 1, J80)
    ENROLLMENT = "enrollment"  # inscription scolaire (ODD v1.0 SM10 ; phase 1, J87)
    NEGOTIATION = "negotiation"  # négociation du foyer (SM17, phase 4)
    KINSHIP = "kinship"  # demandes d'aide et tontines entre foyers (SM8, phase 7)


class MindKind(StrEnum):
    """Type d'esprit d'un run (règle dure 2 ; ODD v2 SM13) : toute expérience se lance avec
    l'un ou l'autre, à conditions initiales et chocs identiques."""

    RULE = "rule"  # témoin à règles RuleMind (SM21)
    LLM = "llm"  # esprit génératif LLMMind (phase 2)


class DeliberationRegime(StrEnum):
    """Régime de délibération d'un run, le même pour tous les esprits (ODD v2 SM6.3, J71) : il
    fixe l'échéance d'un plan compilé."""

    MONTHLY = "monthly"  # échéance au pas suivant : délibération chaque mois (v1.0)
    ON_TRIGGER = "on_trigger"  # échéance R du profil d'échafaudage, ou déclencheur avant


class OutputFault(StrEnum):
    """Pourquoi une réponse du modèle de langage n'est pas valide (ODD v2 SM18, bloc D ; J98) :
    elle déclenche la reprise unique, puis le repli sur le témoin."""

    TRUNCATED = "truncated"  # inachevée : coupée à max_tokens, ou toute fin autre que « stop »
    NOT_JSON = "not_json"  # pas un objet JSON
    KEYS = "keys"  # clés autres que la raison et le choix, ou l'une en double
    EMPTY_REASON = "empty_reason"  # raison vide, ou qui n'est pas un texte
    NOT_IN_LIST = "not_in_list"  # choix hors de la liste présentée


class JournalMode(StrEnum):
    """Mode du journal des appels au modèle de langage (ODD v2 SM18 ; J93 (1)) : tout appel
    réel est journalisé (règle dure 15), donc fait en ``record``."""

    RECORD = "record"  # appel au serveur, inscrit au journal
    REPLAY = "replay"  # réponse lue dans le journal d'un run enregistré, sans serveur


class HouseholdRegime(StrEnum):
    COMMON = "common"  # régime commun
    SEPARATE_SPHERES = "separate_spheres"  # V3 (SM18)


class Emotion(StrEnum):
    """V3 — cinq émotions (ODD §2.2, SM16) ; l'humeur est portée à part."""

    STRESS = "stress"
    FEAR = "fear"
    ANGER = "anger"
    JOY = "joy"
    FATIGUE = "fatigue"
