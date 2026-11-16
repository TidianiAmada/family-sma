"""Couche NTA, module ``accounts`` : transferts comportementaux (ODD SM14).

Réécrit au lot L5 sur le plan de comptes de SM13 (le chef possède le pot commun, TVA en
transfert public sortant). Ce module ne garde d'ici là que la structure d'une ligne de
mesure, que consomment les profils par âge.

Ne doit jamais importer ``nta.imputation`` (contrat C3).
"""

from dataclasses import dataclass
from decimal import Decimal

from family_abm.core.types import HouseholdId, PersonId, Step

type TransferMatrix = dict[tuple[PersonId, PersonId], Decimal]
"""Transferts intra-ménage d'un pas : ``(donneur, receveur) → montant > 0``."""


@dataclass(frozen=True, slots=True)
class NTAStepRecord:
    """Une ligne de ``nta_person_steps`` (04 §2.8), avant conversion en ``float``."""

    step: Step
    household_id: HouseholdId
    person_id: PersonId
    age_years: float
    c: Decimal
    cf: Decimal
    cg: Decimal
    yl: Decimal
    lcd: Decimal
    tau_in_intra: Decimal
    tau_out_intra: Decimal
    tau_in_pub: Decimal
    tau_out_pub: Decimal
    tau_in_inter: Decimal
    tau_out_inter: Decimal
    ya: Decimal
    s: Decimal
    residual: Decimal
    tau_net_behav: Decimal
    tau_net_imputed: Decimal
    tau_gap: Decimal
