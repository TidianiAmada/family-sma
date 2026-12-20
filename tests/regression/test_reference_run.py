"""Empreintes figées du run de référence (J69 (8), J70 ; T-113).

Le run de référence (``config/``, graine de la configuration, 240 mois) doit produire au Ledger
les mêmes écritures, et ses témoins les mêmes décisions, au bit près, tant qu'aucun ticket ne
change délibérément le comportement du modèle. Une refonte (déplacement de modules, nouvelle
interface) qui change une empreinte est une régression ; un changement voulu met à jour les
constantes dans un commit ``GOLDEN:`` justifié, avec l'entrée du journal des décisions qui
l'explique.

- Ledger : SHA-256 de ``repr(entrée)`` pour chaque écriture, dans l'ordre du Ledger (J66).
- Décisions : SHA-256, membre par membre, de chaque décision du témoin (pas, domaine, option
  retenue, raison, candidats évalués avec leurs valeurs et critères passés, K). Le Ledger réagit
  peu aux décisions en fin de run, quand le foyer garde le même gabarit : cette seconde empreinte
  voit un changement de choix que la première laisserait passer. Elle a été fixée après la
  vérification, décision par décision, que les décisions de ce run sont celles du code d'avant
  T-113 (J70). Depuis T-115, elle est recalculée sur les traces que le modèle rend à chaque pas
  (J72 (2)), et non plus sur le journal du témoin, supprimé : même valeur.

T-105 (J78, ``GOLDEN:``) : le monde écrit désormais ``Cg`` au Ledger (ÉTAT → MARCHÉ, 9 écritures
par pas), d'où 4 029 écritures au lieu de 1 869 ; hors de ces écritures, le Ledger est celui
d'avant au bit près, et l'empreinte des décisions n'a pas changé
(``tests/integration/test_model_public.py``).
"""

import hashlib

import pytest
from tests.conftest import observed_model, traces_of

from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import MindKind
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel

REFERENCE_ENTRIES = 4029
REFERENCE_SHA256 = "c1970d7d360d108b5aa85be4420edc37239496fa8f09bf2bb6cd4fe6915c1677"
REFERENCE_DECISIONS = 1680  # 240 pas × (6 demandes + 1 allocation)
DECISIONS_SHA256 = "504aa06ab61185c808de7988a6b6a07772a992a504368dd3ef12ca4cb0770631"


@pytest.fixture(scope="module")
def observed(baseline_config: SimulationConfig) -> tuple[FamilyModel, list[MindTrace]]:
    model, traces = observed_model(baseline_config)
    result = model.run()
    assert result.status == "completed", result.failure
    return model, traces


def test_reference_run_reproduces_the_frozen_ledger(
    observed: tuple[FamilyModel, list[MindTrace]],
) -> None:
    entries = observed[0].ledger.all_entries()
    digest = hashlib.sha256()
    for entry in entries:
        digest.update(repr(entry).encode("utf-8"))
    assert (len(entries), digest.hexdigest()) == (REFERENCE_ENTRIES, REFERENCE_SHA256)


def test_reference_run_reproduces_the_frozen_decisions(
    observed: tuple[FamilyModel, list[MindTrace]],
) -> None:
    model, traces = observed
    digest = hashlib.sha256()
    count = 0
    for household in model.households:
        for person in household.members:
            for trace in traces_of(traces, person.person_id):
                assert trace.mind_kind is MindKind.RULE
                detail = trace.detail
                evaluated = [(e["label"], e["values"], e["passed"]) for e in detail["evaluated"]]
                record = (
                    person.person_id,
                    trace.step,
                    trace.domain.value,
                    trace.label,
                    trace.reason,
                    evaluated,
                    detail["k"],
                )
                digest.update(repr(record).encode("utf-8"))
                count += 1
    assert (count, digest.hexdigest()) == (REFERENCE_DECISIONS, DECISIONS_SHA256)
