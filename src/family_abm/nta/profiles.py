"""Profils NTA par âge et matrice annuelle des transferts (10 §11.4, 04 §2.9–2.10).

Agrégation par âge entier : moyennes **annuelles** par tête, ``Σ mensuel × 12 / mois-personnes``.
Les colonnes normalisées divisent chaque valeur par la moyenne de ``yl`` des âges 30–49,
moyenne simple des âges présents dans la table ; sans référence (aucun de ces âges, ou
revenu nul), elles sont nulles.
"""

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from family_abm.core.types import MONTHS_PER_YEAR, HouseholdId, PersonId, Step
from family_abm.nta.accounts import TransferMatrix
from family_abm.nta.measure import NTAStepRecord

NORMALIZATION_AGES = (30, 49)
"""Tranche d'âge de référence, bornes incluses : convention de mesure NTA (ODD v1.0 SM14,
agrégation ; 04 §2.10)."""

_COLUMNS: Mapping[str, Callable[[NTAStepRecord], Decimal]] = MappingProxyType(
    {
        "c": lambda r: r.c,
        "cf": lambda r: r.cf,
        "cf_paid": lambda r: r.cf_paid,
        "cg": lambda r: r.cg,
        "yl": lambda r: r.yl,
        "lcd": lambda r: r.lcd,
        "tau_net_intra": lambda r: r.tau_in_intra - r.tau_out_intra,
        "tau_net_pub": lambda r: r.tau_in_pub - r.tau_out_pub,
        "tau_net_inter": lambda r: r.tau_in_inter - r.tau_out_inter,
        "ya_minus_s": lambda r: r.ya - r.s,
        "tau_net_imputed": lambda r: r.tau_net_imputed,
    }
)


@dataclass(frozen=True, slots=True)
class AgeProfileRow:
    """Une ligne de ``nta_age_profile`` ; ``normalized`` porte les colonnes ``*_norm``."""

    age: int
    person_years: float
    values: Mapping[str, float]
    normalized: Mapping[str, float | None]


@dataclass(frozen=True, slots=True)
class AnnualTransfer:
    """Une ligne de ``nta_transfer_matrix`` : montant annuel d'un donneur vers un receveur."""

    year: int
    household_id: HouseholdId
    src_person: PersonId
    dst_person: PersonId
    amount: float


class AgeProfileAccumulator:
    """Profil par âge construit au fil du run, sans retenir les lignes mensuelles."""

    def __init__(self) -> None:
        self._totals: dict[int, dict[str, Decimal]] = {}
        self._months: dict[int, int] = {}

    def add(self, records: Iterable[NTAStepRecord]) -> None:
        for record in records:
            age = math.floor(record.age_years)
            total = self._totals.setdefault(age, dict.fromkeys(_COLUMNS, Decimal(0)))
            for name, value in _COLUMNS.items():
                total[name] += value(record)
            self._months[age] = self._months.get(age, 0) + 1

    def rows(self) -> list[AgeProfileRow]:
        """Profil par âge entier, trié par âge."""
        months = self._months
        means = {
            age: {name: float(x * MONTHS_PER_YEAR / months[age]) for name, x in total.items()}
            for age, total in self._totals.items()
        }
        low, high = NORMALIZATION_AGES
        reference_ages = [means[age]["yl"] for age in means if low <= age <= high]
        reference = math.fsum(reference_ages) / len(reference_ages) if reference_ages else 0.0
        return [
            AgeProfileRow(
                age=age,
                person_years=months[age] / MONTHS_PER_YEAR,
                values=means[age],
                normalized={
                    name: value / reference if reference else None
                    for name, value in means[age].items()
                },
            )
            for age in sorted(means)
        ]


def nta_age_profile(records: Iterable[NTAStepRecord]) -> list[AgeProfileRow]:
    """Profil par âge entier, trié par âge, à partir des lignes mensuelles déjà gardées.

    Le run passe par ``AgeProfileAccumulator`` (``model/nta_tables.py``) ; cette enveloppe
    sert l'analyse de lignes relues (``analysis/``, phase 9)."""
    accumulator = AgeProfileAccumulator()
    accumulator.add(records)
    return accumulator.rows()


class AnnualTransferAccumulator:
    """Matrice des transferts intra-ménage sommée par année simulée au fil du run, sans retenir
    les matrices mensuelles."""

    def __init__(self) -> None:
        self._totals: dict[tuple[int, HouseholdId, PersonId, PersonId], Decimal] = {}

    def add(self, step: Step, household_id: HouseholdId, matrix: TransferMatrix) -> None:
        for (giver, receiver), amount in matrix.items():
            key = (step // MONTHS_PER_YEAR, household_id, giver, receiver)
            self._totals[key] = self._totals.get(key, Decimal(0)) + amount

    def rows(self) -> list[AnnualTransfer]:
        """Lignes triées par année, foyer et personnes."""
        return [
            AnnualTransfer(*key, amount=float(self._totals[key])) for key in sorted(self._totals)
        ]


def annual_transfer_matrix(
    monthly: Iterable[tuple[Step, HouseholdId, TransferMatrix]],
) -> list[AnnualTransfer]:
    """Somme les matrices mensuelles par année simulée, triée par année, foyer et personnes.

    Le run passe par ``AnnualTransferAccumulator`` (``model/nta_tables.py``) ; cette enveloppe
    sert l'analyse de matrices relues (``analysis/``, phase 9)."""
    accumulator = AnnualTransferAccumulator()
    for step, household_id, matrix in monthly:
        accumulator.add(step, household_id, matrix)
    return accumulator.rows()
