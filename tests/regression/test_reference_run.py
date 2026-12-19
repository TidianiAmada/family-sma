"""Empreintes figées du run de référence (J69 (8), J70 ; T-113).

Le run de référence (``config/``, graine de la configuration, 240 mois) doit produire au Ledger
les mêmes écritures, et ses témoins les mêmes décisions, au bit près, tant qu'aucun ticket ne
change délibérément le comportement du modèle. Une refonte (déplacement de modules, nouvelle
interface) qui change une empreinte est une régression ; un changement voulu met à jour les
constantes dans un commit ``GOLDEN:`` justifié, avec l'entrée du journal des décisions qui
l'explique.

- Ledger : SHA-256 de ``repr(entrée)`` pour chaque écriture, dans l'ordre du Ledger (J66).
- Décisions : SHA-256, membre par membre, de chaque décision du journal du témoin (pas,
  domaine, option retenue, raison, candidats évalués avec leurs valeurs et critères passés, K).
  Le Ledger réagit peu aux décisions en fin de run, quand le foyer garde le même gabarit : cette
  seconde empreinte voit un changement de choix que la première laisserait passer. Elle a été
  fixée après la vérification, décision par décision, que les décisions de ce run sont celles
  du code d'avant T-113 (J70).
"""

import hashlib

import pytest

from family_abm.baseline.rule_mind import RuleMind
from family_abm.config.schemas import SimulationConfig
from family_abm.model.family_model import FamilyModel

REFERENCE_ENTRIES = 1869
REFERENCE_SHA256 = "8214d6a4dd53be605db6c578aaa4173cb364c0ace0914fa098737ad39946141e"
REFERENCE_DECISIONS = 1680  # 240 pas × (6 demandes + 1 allocation)
DECISIONS_SHA256 = "504aa06ab61185c808de7988a6b6a07772a992a504368dd3ef12ca4cb0770631"


@pytest.fixture(scope="module")
def reference(baseline_config: SimulationConfig) -> FamilyModel:
    model = FamilyModel(baseline_config)
    result = model.run()
    assert result.status == "completed", result.failure
    return model


def test_reference_run_reproduces_the_frozen_ledger(reference: FamilyModel) -> None:
    entries = reference.ledger.all_entries()
    digest = hashlib.sha256()
    for entry in entries:
        digest.update(repr(entry).encode("utf-8"))
    assert (len(entries), digest.hexdigest()) == (REFERENCE_ENTRIES, REFERENCE_SHA256)


def test_reference_run_reproduces_the_frozen_decisions(reference: FamilyModel) -> None:
    digest = hashlib.sha256()
    count = 0
    for household in reference.households:
        for person in household.members:
            assert isinstance(person.mind, RuleMind)  # observé par le test, jamais par le monde
            for d in person.mind.journal:
                evaluated = [(e.label, e.values, e.passed) for e in d.evaluated]
                record = (
                    person.person_id,
                    d.step,
                    d.domain.value,
                    d.label,
                    d.reason,
                    evaluated,
                    d.k,
                )
                digest.update(repr(record).encode("utf-8"))
                count += 1
    assert (count, digest.hexdigest()) == (REFERENCE_DECISIONS, DECISIONS_SHA256)
