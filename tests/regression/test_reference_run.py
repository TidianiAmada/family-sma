"""Empreintes figées du run de référence (J69 (8), J70 ; T-113).

Le run de référence (``config/``, graine de la configuration, 240 mois) doit produire au Ledger
les mêmes écritures, et ses témoins les mêmes décisions, au bit près, tant qu'aucun ticket ne
change délibérément le comportement du modèle. Une refonte (déplacement de modules, nouvelle
interface) qui change une empreinte est une régression ; un changement voulu met à jour les
constantes dans un commit ``GOLDEN:`` justifié, avec l'entrée du journal des décisions qui
l'explique.

- Ledger : SHA-256 de ``repr(entrée)`` pour chaque écriture, dans l'ordre du Ledger (J66).
- Décisions : SHA-256, membre par membre, de chaque décision du témoin (pas, domaine, membre
  concerné, option retenue, raison, candidats évalués avec leurs valeurs et critères passés,
  K). Le Ledger réagit
  peu aux décisions en fin de run, quand le foyer garde le même gabarit : cette seconde empreinte
  voit un changement de choix que la première laisserait passer. Elle a été fixée après la
  vérification, décision par décision, que les décisions de ce run sont celles du code d'avant
  T-113 (J70). Depuis T-115, elle est recalculée sur les traces que le modèle rend à chaque pas
  (J72 (2)), et non plus sur le journal du témoin, supprimé : même valeur.

T-105 (J78, ``GOLDEN:``) : le monde écrit désormais ``Cg`` au Ledger (ÉTAT → MARCHÉ, 9 écritures
par pas), d'où 4 029 écritures au lieu de 1 869 ; hors de ces écritures, le Ledger est celui
d'avant au bit près, et l'empreinte des décisions n'a pas changé
(``tests/integration/test_model_public.py``).

T-106 (J79, ``GOLDEN:``) : chaque membre à qui une option est ouverte décide de son usage du
temps au TEMPS 1.5, avant sa demande (le père, la mère et l'aîné du foyer stylisé : 720
décisions ``time_use``, d'où 2 400 décisions au lieu de 1 680). Le travail de subsistance
(``w_sub``) et les heures choisies changent les revenus du travail, donc tout ce qui en dépend :
5 249 écritures au lieu de 4 029 (revenu du travail 238 → 509, encaissements 312 → 852,
consommation privée 324 → 636, allocations 222 → 264, charges de logement 184 → 232 ; ``Cg``
inchangé, 2 160). Les décisions de demande et d'allocation changent avec les revenus.

T-107 (J80, ``GOLDEN:``) : chaque membre perçu malade fait l'objet d'une décision de soins au
TEMPS 1.5, après la demande, prise par lui-même à partir de 18 ans, par le chef avant (151
décisions ``care`` : 146 « se soigner », 5 « reporter », toutes cinq du chef pour le bébé),
d'où 2 551 décisions. L'empreinte des décisions compte désormais le membre concerné. Les
délibérations de soins tirent dans le flux ``cognition`` du décideur, ce qui décale ses
décisions suivantes sans changer le Ledger de ce run ; en régime ``on_trigger``, l'échéance
d'un plan de soins est aussi tirée dans le flux ``plans`` du décideur (⚑ J80 (e)). Les cinq
reports changent la demande SANTÉ du bébé : 5 262 écritures au lieu de 5 249 (consommation
privée 636 → 642, allocations 264 → 270, emprunts 5 → 6). Avec le témoin forcé à « se
soigner » mais gardant ses tirages, le Ledger est celui de T-106 au bit près (J80 (15)).
"""

import hashlib

import pytest
from tests.conftest import observed_model, traces_of

from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import MindKind
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel

REFERENCE_ENTRIES = 5262
REFERENCE_SHA256 = "e64c49a829c0fafd79cf8f57158546cd98866fa48233d035cda7d2bfcaa5a0c7"
# 240 pas × (3 usages du temps + 6 demandes + 1 allocation), plus 151 décisions de soins
REFERENCE_DECISIONS = 2551
DECISIONS_SHA256 = "8f49335878cca03520a953d15f641e80b85421cf568ffe7b4225d7f98c5d6efd"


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
                    trace.member,
                    trace.label,
                    trace.reason,
                    evaluated,
                    detail["k"],
                )
                digest.update(repr(record).encode("utf-8"))
                count += 1
    assert (count, digest.hexdigest()) == (REFERENCE_DECISIONS, DECISIONS_SHA256)
