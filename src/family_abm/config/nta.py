"""Conventions de la mesure NTA (``config/nta.yaml`` ; ODD v1.0 SM14, SM15 ; J49, J78).

Module à part de ``config.schemas`` : la mesure ne lit que ses conventions, et ne dépend donc
pas du schéma complet, qui porte les structures du langage d'actions (contrat C15 ; J85)."""

from typing import Self

from pydantic import Field, model_validator

from family_abm.config.base import ConfigModel, Share, Table, ValueProvenance, checked_table
from family_abm.core.types import NeedKind


class NTAConventions(ConfigModel):
    """Conventions de la mesure NTA, lues par ``nta/`` seulement : elles ne changent aucune
    trajectoire (ODD v1.0 SM14 ; J49, J78)."""

    vat_by_need: dict[NeedKind, Share]  # tva_k : taux de TVA contenu dans le prix payé, par besoin
    housing_vat: Share  # taux de TVA contenu dans F_house
    housing_scale: Table  # e(a) : poids de la part de F_house, interpolé linéairement par âge
    provenance_by_path: dict[str, ValueProvenance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _complete(self) -> Self:
        missing = set(NeedKind) - self.vat_by_need.keys()
        if missing:
            raise ValueError(f"nta.vat_by_need : besoins sans taux {sorted(missing)}")
        checked_table(self.housing_scale, "nta.housing_scale")
        if self.housing_scale[0][0] != 0.0 or any(w <= 0.0 for _, w in self.housing_scale):
            raise ValueError("nta.housing_scale : poids > 0 exigés dès l'âge 0")
        return self
