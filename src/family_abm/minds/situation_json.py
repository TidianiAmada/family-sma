"""Sérialisation canonique d'une situation de délibération (ODD v2 SM13 ; J81 ; T-127, J86).

Une situation donne toujours les mêmes octets, quels que soient l'ordre d'insertion de ses
mappings, le hachage des chaînes (``PYTHONHASHSEED``) et la graphie de ses montants. C'est la
forme sous laquelle une situation sort du moteur : la colonne ``situation`` de ``mind_traces``
et, en phase 2, le constructeur de prompts (T-122), qui n'en aura pas d'autre.

Le texte porte le domaine (``domain``) et tous les champs de la situation, rien de plus et rien
de moins : aucun nom, aucune unité et aucune valeur n'y est ajouté.

- Objets (situation, perception, menus, projections, plan, déclencheurs) : un objet JSON, un
  membre par champ. Les propriétés calculées, dont ``member``, n'y sont pas.
- Mappings : clés d'énumération par leur valeur ; toutes les clés sont triées. Un ordre qui
  compte est porté par un n-uplet (options d'un menu, demandes du foyer), gardé tel quel.
- N-uplets et listes : tableaux, dans l'ordre. Ensembles figés : tableaux triés.
- Montants (``Decimal``) : en texte, au centime, sans exposant (``"69725.00"``) ; le zéro n'a
  qu'une graphie. Un montant non fini ou plus fin que le centime est refusé.
- Flottants : nombres JSON, écriture la plus courte qui redonne la même valeur, sans décimale
  si la valeur est entière (``1`` et ``1.0`` sont égaux) ; les non finis en texte (``"inf"``,
  ``"-inf"``, ``"nan"``), comme dans les autres colonnes JSON (J76 (4)).
- Absence (``None``) : ``null``.
"""

import json
import math
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel

from family_abm.core.errors import DecisionError
from family_abm.core.types import q
from family_abm.minds.mind import Situation


def to_canonical_json(situation: Situation) -> str:
    """Texte JSON canonique de la situation.

    Parameters
    ----------
    situation
        Situation construite par le monde ; elle n'est pas modifiée.

    Returns
    -------
    str
        JSON strict sur une ligne, clés triées, sans espace, caractères non ASCII gardés.

    Raises
    ------
    DecisionError
        La situation porte une valeur d'un type non prévu, ou un montant non fini ou plus fin que
        le centime : le chemin de la valeur est donné.

    Référence : ODD v2 SM13 ; J86.
    """
    content = {"domain": situation.domain.value, **_members(situation, "")}
    return json.dumps(
        content, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def _members(value: object, path: str) -> dict[str, object]:
    """Champs d'un objet du monde (dataclass) ou du protocole (Pydantic), par leur nom."""
    if isinstance(value, BaseModel):
        names = list(type(value).model_fields)
    elif is_dataclass(value):
        names = [field.name for field in fields(value)]
    else:
        raise DecisionError(f"situation non sérialisable : {type(value).__name__} en {path or '/'}")
    return {name: _plain(getattr(value, name), f"{path}/{name}") for name in names}


def _plain(value: object, path: str) -> object:
    """``value`` en types JSON."""
    match value:
        case None | bool():
            return value
        case Enum():  # avant str et int : les énumérations du noyau en dérivent
            return _plain(value.value, path)
        case str() | int():
            return value
        case float():
            return _number(value)
        case Decimal():
            return _amount(value, path)
        case Mapping():
            return {
                _key(key, path): _plain(item, f"{path}/{_key(key, path)}")
                for key, item in value.items()
            }
        case frozenset():
            return sorted((_plain(item, path) for item in value), key=repr)
        case tuple() | list():
            return [_plain(item, f"{path}/{index}") for index, item in enumerate(value)]
        case _:
            return _members(value, path)


def _key(key: object, path: str) -> str:
    text = key.value if isinstance(key, Enum) else key
    if not isinstance(text, str):
        raise DecisionError(f"situation non sérialisable : clé {key!r} en {path or '/'}")
    return text


def _number(value: float) -> float | int | str:
    """Flottant en nombre JSON : un entier s'il en a la valeur (``-0.0`` compris), pour que deux
    valeurs égales n'aient qu'une graphie ; un non fini en texte."""
    if not math.isfinite(value):
        return repr(float(value))
    return int(value) if value.is_integer() else float(value)


def _amount(value: Decimal, path: str) -> str:
    """Montant en texte, au centime, le quantum du Ledger."""
    try:
        cents = q(value)
    except ValueError as exc:  # non fini, ou hors de la précision décimale
        raise DecisionError(f"situation non sérialisable : montant {value} en {path}") from exc
    if cents != value:
        raise DecisionError(f"situation non sérialisable : montant {value} en {path}")
    return format(cents.copy_abs() if cents.is_zero() else cents, "f")
