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
  liste présentée et statu quo ; K jusqu'à T-124). Le Ledger réagit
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

T-118 (J83) : la commande ``run`` lance le même run ; ses tables ``ledger`` et ``mind_traces``
redonnent, ligne à ligne, les écritures et les décisions du modèle lancé directement. Les
empreintes ci-dessus sont toutes en régime ``monthly``, où aucun plan ne s'applique sans
délibération : le même run en régime ``on_trigger`` a ses propres empreintes (Ledger, décisions,
compte des consultations par domaine et par déclencheur), figées avant T-128, qui réorganise le
cycle de délibération et l'application des plans.

T-108 (J87, ``GOLDEN:``) : le chef décide des inscriptions le mois qui précède chaque rentrée
(37 décisions ``enrollment`` en 20 rentrées, toutes ``not_enroll`` dans ce run : après le pas 1,
l'allocation n'accorde plus rien à l'éducation), et la décision prend effet à la rentrée. Les
trois inscrits du foyer stylisé quittent l'école au pas 9 ; les membres hors de l'école entrent
sur le marché du travail à 15 ans, d'où 1 181 décisions ``time_use`` au lieu de 720 et 3 049
décisions au lieu de 2 551. Au Ledger, 5 686 écritures au lieu de 5 262 : revenu du travail
509 → 774, encaissements 852 → 1 120, consommation privée 642 → 984, allocations 270 → 318,
remboursements 35 → 229, ``Cg`` 2 160 → 1 467 (trois élèves de moins pendant 231 mois). Sans
rentrée ni entrée sur le marché du travail, les décisions et le Ledger hors ``Cg`` sont ceux
d'avant T-108 au bit près, dans les deux régimes : le reste du ticket ne change rien.

T-124 (J88, ``GOLDEN:``) : le monde présente à chaque délibération la liste des options à
examiner, statu quo en tête, sous les bornes K et ι du délibérant, la même pour les deux
esprits ; le témoin ne tire plus rien et parcourt cette liste. Les tirages de la présentation
viennent d'un générateur propre à chaque délibération, dérivé du flux ``attention`` de la
personne (et non plus du flux ``cognition``, tiré à la suite), et le chef n'a plus que quatorze
options de référence (G2 et G3 une fois chacun) : les listes examinées ne sont donc plus les
mêmes, et les décisions changent sans que leur répartition change de forme (allocation : G6 par
repli aux 240 pas, comme avant ; usage du temps : 599 « full » au lieu de 566, 188
« subsistence » au lieu de 213). Le nombre de décisions est inchangé en régime ``monthly``
(3 049) ; au Ledger, 5 730 écritures au lieu de 5 686 (revenu du travail 774 → 782,
encaissements 1 120 → 1 136, consommation privée 984 → 991, allocations 318 → 324, charges de
logement 232 → 238, remboursements 229 → 230). L'empreinte des décisions compte désormais la
liste présentée et le statu quo de chaque décision, à la place de K.
"""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from tests.conftest import CONFIG_DIR, observed_model, traces_of

from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DeliberationRegime, MindKind
from family_abm.io.parquet import RUN_JSON, to_json
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel
from family_abm.model.runner import DeliberationCounter, run_one
from family_abm.model.traces import StepTraces
from family_abm.world.ledger import LedgerEntry

REFERENCE_ENTRIES = 5730
REFERENCE_SHA256 = "497ef6d2f6335907b55b197c71322d4917b0d0f7096cc9134bcf9048c1913857"
# 240 pas × (6 demandes + 1 allocation), 1 181 usages du temps, 151 soins et 37 inscriptions
REFERENCE_DECISIONS = 3049
DECISIONS_SHA256 = "f77bfae71eca37c244ac5c36884f5b62522a89796d85c379ba161c6c262b7d6b"

# même run en régime on_trigger (T-118, J83)
ON_TRIGGER_ENTRIES = 5733
ON_TRIGGER_SHA256 = "740e01208ba896cc673adba4879cdc6910b18e1b2193299f5229c93bc90f416b"
ON_TRIGGER_DECISIONS = 1446
ON_TRIGGER_DECISIONS_SHA256 = "8a0dce687ac31e9fdbdea1701a86f7c04995cadc244963295f7e75c96f158e3c"
ON_TRIGGER_COUNTS = {  # domaine : consultations, délibérations, déclencheurs détectés
    "demand": (
        1440,
        735,
        {"coverage": 6, "expired": 676, "health": 77, "no_plan": 6, "status": 22},
    ),
    "allocation": (
        240,
        127,
        {"coverage": 6, "demand": 62, "expired": 39, "health": 77, "no_plan": 1, "status": 22},
    ),
    "time_use": (
        1181,
        477,
        {"coverage": 3, "expired": 413, "health": 61, "no_plan": 6, "options": 27, "status": 18},
    ),
    "care": (151, 70, {"demand": 2, "expired": 26, "health": 3, "no_plan": 37, "status": 4}),
    "enrollment": (37, 37, {"no_plan": 37}),
}


@pytest.fixture(scope="module")
def observed(baseline_config: SimulationConfig) -> tuple[FamilyModel, list[MindTrace]]:
    model, traces = observed_model(baseline_config)
    result = model.run()
    assert result.status == "completed", result.failure
    return model, traces


def _ledger_fingerprint(entries: Sequence[LedgerEntry]) -> tuple[int, str]:
    digest = hashlib.sha256()
    for entry in entries:
        digest.update(repr(entry).encode("utf-8"))
    return len(entries), digest.hexdigest()


def _decisions_fingerprint(model: FamilyModel, traces: list[MindTrace]) -> tuple[int, str]:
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
                    detail["presented"],
                    detail["status_quo"],
                )
                digest.update(repr(record).encode("utf-8"))
                count += 1
    return count, digest.hexdigest()


def test_reference_run_reproduces_the_frozen_ledger(
    observed: tuple[FamilyModel, list[MindTrace]],
) -> None:
    fingerprint = _ledger_fingerprint(observed[0].ledger.all_entries())
    assert fingerprint == (REFERENCE_ENTRIES, REFERENCE_SHA256)


def test_reference_run_reproduces_the_frozen_decisions(
    observed: tuple[FamilyModel, list[MindTrace]],
) -> None:
    assert _decisions_fingerprint(*observed) == (REFERENCE_DECISIONS, DECISIONS_SHA256)


def test_the_on_trigger_reference_run_reproduces_its_frozen_fingerprints() -> None:
    config = load_config(CONFIG_DIR, {"deliberation.regime": DeliberationRegime.ON_TRIGGER.value})
    traces: list[MindTrace] = []
    counter = DeliberationCounter()

    def observe(collected: StepTraces) -> None:
        traces.extend(collected.traces)
        counter.add(collected.consultations)

    model = FamilyModel(config, on_traces=observe)
    assert model.run().status == "completed"
    assert _ledger_fingerprint(model.ledger.all_entries()) == (
        ON_TRIGGER_ENTRIES,
        ON_TRIGGER_SHA256,
    )
    assert _decisions_fingerprint(model, traces) == (
        ON_TRIGGER_DECISIONS,
        ON_TRIGGER_DECISIONS_SHA256,
    )
    counts = {
        domain: (count["consultations"], count["deliberations"], count["triggers"])
        for domain, count in counter.summary().items()
    }
    assert counts == ON_TRIGGER_COUNTS


def test_the_run_command_writes_the_reference_run(
    baseline_config: SimulationConfig,
    observed: tuple[FamilyModel, list[MindTrace]],
    tmp_path: Path,
) -> None:
    """La commande ``run`` (T-118) lance le même run : une ligne de ``ledger`` par écriture,
    ouverture comprise, et une ligne de ``mind_traces`` par délibération comptée, qui redonnent
    celles du run de référence. Le run écrit aussi la situation de chaque délibération (T-127) :
    la garder ne change ni le Ledger ni les décisions, valeurs des critères comprises."""
    model, traces = observed
    output = baseline_config.output
    collect = output.collect.model_copy(update={"situations": True})
    config = baseline_config.model_copy(
        update={"output": output.model_copy(update={"collect": collect})}
    )
    summary = run_one(config, tmp_path)
    assert summary.status == "completed", summary.failure
    meta = json.loads((summary.run_dir / RUN_JSON).read_text(encoding="utf-8"))
    assert meta["tables"]["ledger"] == REFERENCE_ENTRIES
    assert meta["tables"]["mind_traces"] == REFERENCE_DECISIONS
    deliberations = sum(count["deliberations"] for count in summary.deliberation.values())
    assert deliberations == REFERENCE_DECISIONS
    ledger = pq.read_table(summary.run_dir / "ledger.parquet").to_pylist()
    assert [
        (r["entry_id"], r["step"], r["src_kind"], r["src_owner"], r["dst_kind"], r["dst_owner"])
        + (r["category"], r["amount"])
        for r in ledger
    ] == [
        (e.entry_id, e.step, e.src.kind.value, e.src.owner, e.dst.kind.value, e.dst.owner)
        + (e.category.value, float(e.amount))
        for e in model.ledger.all_entries()
    ]
    written = pq.read_table(summary.run_dir / "mind_traces.parquet").to_pylist()
    assert [
        (r["step"], r["person_id"], r["domain"], r["member"], r["label"], r["detail"])
        for r in written
    ] == [
        (t.step, t.person_id, t.domain.value, t.member, t.label, to_json(t.detail)) for t in traces
    ]
    assert all(r["situation"] for r in written)
