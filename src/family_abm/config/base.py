"""Briques communes des schémas de configuration : modèle de base, provenance, types bornés et
tables par âge (ODD Annexe C). Elles ne dépendent que du noyau, pour que chaque schéma puisse
les importer sans les autres (``config.nta``, contrat C15 ; J85)."""

from enum import StrEnum
from itertools import pairwise
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class Provenance(StrEnum):
    PLACEHOLDER = "PLACEHOLDER"
    DIRECT = "DIRECT"
    CALIBRATED = "CALIBRATED"
    FIX_LIT = "FIX_LIT"
    EXPLORED = "EXPLORED"


Share = Annotated[float, Field(ge=0.0, le=1.0)]
Amount = Annotated[float, Field(ge=0.0)]


class ConfigModel(BaseModel):
    """Base : immuable, clés inconnues refusées, provenance optionnelle."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", populate_by_name=True, allow_inf_nan=False
    )

    provenance: Provenance | None = None
    source: str | None = None


class ValueProvenance(ConfigModel):
    """Provenance d'une valeur isolée d'un bloc (J3) : traitement et source citée."""

    provenance: Provenance
    source: str


# --- tables par âge (courbes partagées, core/curves.py)

Table = tuple[tuple[float, float], ...]
"""``[[abscisse, valeur], …]`` à abscisses strictement croissantes."""


def checked_table(
    table: Table,
    name: str,
    *,
    low: float = 0.0,
    high: float | None = None,
    start: float | None = None,
) -> Table:
    """La table, si elle n'est pas vide, si ses abscisses croissent strictement, à partir de
    ``start`` s'il est donné (sans palier, une abscisse plus basse vaudrait 0 en silence), et si
    ses valeurs sont dans [``low``, ``high``] ; ``ValueError`` sinon."""
    if not table:
        raise ValueError(f"{name} : table vide")
    xs = [x for x, _ in table]
    if start is not None and xs[0] != start:
        raise ValueError(f"{name} : premier palier à {xs[0]}, attendu à {start}")
    if any(later <= earlier for earlier, later in pairwise(xs)):
        raise ValueError(f"{name} : abscisses non strictement croissantes {xs}")
    values = [y for _, y in table]
    if any(y < low or (high is not None and y > high) for y in values):
        raise ValueError(f"{name} : valeurs {values} hors de [{low}, {high}]")
    return table
