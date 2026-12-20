"""Tables de la mesure NTA (04 §2.8–2.10 ; ODD v1.0 SM14, SM15 ; J78).

Le modèle remet la mesure de chaque pas (``StepMeasure``) à un observateur ``on_measure``.
``NTATables`` en est un : il ajoute les lignes du pas à ``nta_person_steps`` et accumule, sans
retenir les lignes mensuelles, le profil par âge et la matrice annuelle des transferts, que
``finish`` écrit dans ``nta_age_profile`` et ``nta_transfer_matrix`` à la fin du run, une
seule fois. Chaque table n'est écrite que si le ``RunWriter`` la tient ; le rythme des blocs
Parquet, l'appel de ``finish`` et la fermeture des tables restent à qui pilote le run (T-118).
"""

from collections.abc import Callable

from family_abm.core.errors import OutputError
from family_abm.core.types import RunId
from family_abm.io.parquet import NTA_STEP_COLUMNS, Row, RunWriter
from family_abm.nta.measure import NTAStepRecord, StepMeasure
from family_abm.nta.profiles import (
    AgeProfileAccumulator,
    AgeProfileRow,
    AnnualTransfer,
    AnnualTransferAccumulator,
)

type MeasureObserver = Callable[[StepMeasure], None]
"""Reçoit la mesure NTA de chaque pas, à la collecte."""


def nta_step_row(run_id: RunId, record: NTAStepRecord) -> Row:
    """Une ligne de ``nta_person_steps`` : montants convertis en ``float``."""
    row: dict[str, object] = {
        "run_id": run_id,
        "step": record.step,
        "household_id": record.household_id,
        "person_id": record.person_id,
    }
    row.update({name: float(getattr(record, name)) for name in NTA_STEP_COLUMNS})
    return row


def age_profile_row(run_id: RunId, profile: AgeProfileRow) -> Row:
    """Une ligne de ``nta_age_profile``, valeurs puis valeurs normalisées ``*_norm``."""
    row: dict[str, object] = {
        "run_id": run_id,
        "age": profile.age,
        "person_years": profile.person_years,
    }
    row.update(profile.values)
    row.update({f"{name}_norm": value for name, value in profile.normalized.items()})
    return row


def transfer_row(run_id: RunId, transfer: AnnualTransfer) -> Row:
    """Une ligne de ``nta_transfer_matrix``."""
    return {
        "run_id": run_id,
        "year": transfer.year,
        "household_id": transfer.household_id,
        "src_person": transfer.src_person,
        "dst_person": transfer.dst_person,
        "amount": transfer.amount,
    }


class NTATables:
    """Observateur ``on_measure`` qui écrit les tables NTA du run."""

    def __init__(self, writer: RunWriter, run_id: RunId) -> None:
        self._writer = writer
        self._run_id = run_id
        self._profile = AgeProfileAccumulator()
        self._transfers = AnnualTransferAccumulator()
        self._steps = "nta_person_steps" in writer
        self._finished = False

    def __call__(self, measure: StepMeasure) -> None:
        if self._finished:
            raise OutputError(f"tables NTA déjà closes : pas {measure.step} reçu après finish()")
        for household in measure.households:
            self._profile.add(household.records)
            self._transfers.add(measure.step, household.household_id, household.transfers)
            if self._steps:
                self._writer.table("nta_person_steps").extend(
                    nta_step_row(self._run_id, record) for record in household.records
                )

    def finish(self) -> None:
        """Écrit le profil par âge et la matrice annuelle des transferts du run ; lève
        ``OutputError`` au second appel, qui dupliquerait les lignes."""
        if self._finished:
            raise OutputError("tables NTA déjà closes : finish() appelé deux fois")
        self._finished = True
        if "nta_age_profile" in self._writer:
            self._writer.table("nta_age_profile").extend(
                age_profile_row(self._run_id, row) for row in self._profile.rows()
            )
        if "nta_transfer_matrix" in self._writer:
            self._writer.table("nta_transfer_matrix").extend(
                transfer_row(self._run_id, row) for row in self._transfers.rows()
            )
