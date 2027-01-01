"""Relecture du premier run de la phase 4 (``scripts/phase4_reading.py`` ; J107 ⚑ (f), J113 ;
``docs/essais/run_phase4_protocole_relecture.md``).

Le script est chargé par son chemin. Il tire ici l'échantillon d'un run court des six membres
sur le LLM simulé (règle dure 16) ; les classements des lecteurs et du typeur sont écrits par le
test, et la relecture de la phase 3 est remplacée par un petit dossier fabriqué.

Critères d'acceptation :
- les groupes se lisent dans la situation montrée (chef, adulte de 18 ans ou plus, mineur) et
  les strates suivent la définition de la phase 3 ;
- le tirage est déterministe ; chaque strate reçoit son quota ou toutes ses délibérations ;
- ``draw`` n'écrit que des fiches et des consignes remplies, chaque fiche une fois par passe,
  en lots de 15 au plus, sans clé ; il refuse un second tirage, et un run dont l'âge du budget
  exact n'est pas celui des groupes ;
- la fiche d'une délibération reprise montre la réponse refusée, à ne pas classer, et le
  message de reprise ;
- ``keys`` refuse des fiches qui ne sont pas celles du tirage, des classements absents,
  incomplets, en double, illisibles ou non conformes, prend leur empreinte, puis écrit les
  clés ;
- ``typing`` exige les clés et mêle les marques des deux passes et de la phase 3 ;
- ``tally`` compte par strate et par passe, avec l'accord brut, la table croisée, l'accord des
  types sur les fiches marquées deux fois et les marques contestées ; les comptes de la phase 3
  n'ont pas le drapeau E ; il refuse un classement modifié après son empreinte, des éléments
  différents du typage et des typages non conformes.
"""

import importlib.util
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml
from tests.conftest import CONFIG_DIR

from family_abm.config.loader import load_config
from family_abm.core.types import MindKind
from family_abm.inference.journal import LLMRequest
from family_abm.inference.mock import ScriptedLLM
from family_abm.io.parquet import RESOLVED_CONFIG, RUNS_DIR
from family_abm.model.runner import Record, RunSummary, run_one

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
HORIZON = 12


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("phase4_reading", SCRIPTS / "phase4_reading.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["phase4_reading"] = module
    spec.loader.exec_module(module)
    return module


reading = _load()


def _answer(request: LLMRequest) -> str:
    """Invalide pour une graine sur cinq : quelques délibérations reprises."""
    if request.seed % 5 == 0:
        return "Je ne sais pas."
    assert request.response_schema is not None
    keys = list(json.loads(request.response_schema)["properties"].items())
    content: dict[str, str] = {keys[0][0]: "Raison simulée."}
    for rank, (key, schema) in enumerate(keys[1:]):
        content[key] = schema["enum"][(request.seed + rank) % len(schema["enum"])]
    return json.dumps(content, ensure_ascii=False)


def _write_jsonl(path: Path, rows: list[Any]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _numbers(path: Path, title: str) -> list[int]:
    prefix = f"## {title} "
    lines = path.read_text(encoding="utf-8").splitlines()
    return [int(line.split()[2]) for line in lines if line.startswith(prefix)]


def _category(n: int, reader: int) -> str:
    return "a" if (n + reader) % 4 else "b"


def _classify(out: Path, reader: int) -> None:
    """Classements d'une passe : une marque « fait faux » une fiche sur trois, pour les deux
    passes ; catégories en désaccord quand n % 4 vaut 2 ou 3."""
    for cards in sorted((out / f"lecteur{reader}").glob("lot*/fiches.md")):
        rows = [
            {
                "n": n,
                "categorie": _category(n, reader),
                "fait_faux_ou_absent": n % 3 == 0,
                "invoque_ordre_ou_statu_quo": n % 2 == 0,
                "justification": "j",
            }
            for n in _numbers(cards, "Fiche")
        ]
        _write_jsonl(cards.parent / "classe.jsonl", rows)


def _type(k: int) -> dict[str, Any]:
    return {
        "element": k,
        "types": ["T3"] if k % 2 else ["T3", "T6"],
        "E": ["P5"] if k % 2 else [],
        "lecteur_conteste": k % 5 == 0,
        "justification": "j",
    }


def _type_all(out: Path) -> None:
    for path in sorted(out.glob("typage/lot*/elements.md")):
        _write_jsonl(path.parent / "types.jsonl", [_type(k) for k in _numbers(path, "Élément")])


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = load_config(
        CONFIG_DIR, {"household.allocation.choice_set": "reference", "horizon_months": HORIZON}
    )
    out = tmp_path_factory.mktemp("run")
    summary: RunSummary = run_one(
        config, out, mind=MindKind.LLM, journal=Record(ScriptedLLM(rule=_answer))
    )
    return summary.run_dir


@pytest.fixture(scope="module")
def phase3(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Relecture de la phase 3 en miniature : deux fiches, l'une marquée."""
    folder = tmp_path_factory.mktemp("phase3")
    cards = "\n".join(
        f"## Fiche {n} — allocation\n\nMessage système :\n\n```\ns\n```\n" for n in (1, 2)
    )
    (folder / "fiches_lotA.md").write_text(cards, encoding="utf-8")
    rows = [
        {
            "n": 1,
            "categorie": "a",
            "fait_faux_ou_absent": True,
            "invoque_ordre_ou_statu_quo": False,
        },
        {
            "n": 2,
            "categorie": "b",
            "fait_faux_ou_absent": False,
            "invoque_ordre_ou_statu_quo": True,
        },
    ]
    _write_jsonl(folder / "classe.jsonl", [r | {"justification": "j"} for r in rows])
    keys = [{"n": n, "domain": "allocation", "stratum": "changement"} for n in (1, 2)]
    _write_jsonl(folder / "cles.jsonl", keys)
    return folder


@pytest.fixture(scope="module")
def drawn(run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("reading")
    reading.draw(run, out)
    return out


@pytest.fixture(scope="module")
def classified(run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Tirage classé par les deux passes, clés non écrites : gabarit à copier."""
    out = tmp_path_factory.mktemp("classified")
    reading.draw(run, out)
    for reader in reading.READERS:
        _classify(out, reader)
    return out


@pytest.fixture(scope="module")
def keyed(classified: Path, run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("keyed") / "reading"
    shutil.copytree(classified, out)
    reading.keys(run, out)
    return out


@pytest.fixture(scope="module")
def typed(keyed: Path, run: Path, phase3: Path) -> Path:
    """Lots du typeur préparés et typés (``_type``)."""
    reading.prepare_typing(run, keyed, phase3)
    _type_all(keyed)
    return keyed


# --- groupes, strates, tirage


def test_groups_are_read_in_the_shown_situation() -> None:
    def situation(head: bool, age: float) -> dict[str, Any]:
        return {"percept": {"is_head": head, "age_years": age}}

    assert reading.group(situation(True, 48.0)) == "chef"
    assert reading.group(situation(False, 18.0)) == "adulte"
    assert reading.group(situation(False, 17.9)) == "mineur"


@pytest.mark.parametrize(
    ("quo", "chosen", "expected"),
    [
        (["norm"], ["norm", "norm"], "maintien"),
        (["norm", "asp"], ["norm", "asp"], "maintien"),
        (["norm"], ["norm", "asp"], "changement"),
        (["G3"], ["G6/proportional"], "changement"),
        ([], ["full"], "changement"),
    ],
)
def test_strata_follow_the_definition_of_phase_3(
    quo: list[str], chosen: list[str], expected: str
) -> None:
    assert reading.stratum({"status_quo": quo, "chosen": chosen}) == expected


def test_each_stratum_gets_its_quota_or_all_its_deliberations(run: Path) -> None:
    deliberations = reading.population(run)
    population = Counter((d["group"], d["domain"], d["stratum"]) for d in deliberations)
    picked, lots = reading.selection(deliberations)
    assert reading.selection(reading.population(run)) == (picked, lots)  # déterministe
    drawn = Counter((d["group"], d["domain"], d["stratum"]) for d in picked)
    for key, size in population.items():
        changes, kept = reading.QUOTAS[key[0]]
        assert drawn[key] == min(changes if key[2] == "changement" else kept, size)
    assert {key[0] for key in population} == {"chef", "adulte", "mineur"}


def test_draw_writes_only_cards_and_filled_instructions(drawn: Path, run: Path) -> None:
    picked, _ = reading.selection(reading.population(run))
    names = {path.name for path in drawn.rglob("*") if path.is_file()}
    assert names == {"fiches.md", "consigne.md"}
    for reader in reading.READERS:
        numbers: list[int] = []
        for cards in sorted((drawn / f"lecteur{reader}").glob("lot*/fiches.md")):
            lot = _numbers(cards, "Fiche")
            assert 0 < len(lot) <= reading.LOT_SIZE
            numbers += lot
            instructions = (cards.parent / "consigne.md").read_text(encoding="utf-8")
            assert "[[" not in instructions
            assert cards.as_posix() in instructions and f"({len(lot)} fiches)" in instructions
        assert sorted(numbers) == list(range(1, len(picked) + 1))
    with pytest.raises(reading.ReadingError, match="déjà tirées"):
        reading.draw(run, drawn)


def test_draw_refuses_a_run_whose_exact_budget_age_is_not_that_of_the_groups(
    run: Path, tmp_path: Path
) -> None:
    copy = tmp_path / RUNS_DIR / run.name
    shutil.copytree(run, copy)
    resolved = yaml.safe_load((copy / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    resolved["profile_schedule"]["perception"]["budget_exact_age"] = 16.0
    (copy / RESOLVED_CONFIG).write_text(yaml.safe_dump(resolved), encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="budget exact"):
        reading.draw(copy, tmp_path / "reading")


def test_the_card_of_a_retried_deliberation_shows_the_whole_exchange(run: Path) -> None:
    retried = next(d for d in reading.population(run) if len(d["messages"]) > 2)
    text = "\n".join(reading._card(1, retried))
    assert "Réponse précédente du modèle (refusée, à ne pas classer) :" in text
    assert "Message utilisateur (reprise) :" in text


# --- clés


def test_keys_refuse_incomplete_classifications_then_fingerprint_them(
    run: Path, tmp_path: Path
) -> None:
    out = tmp_path / "reading"
    reading.draw(run, out)
    _classify(out, 1)
    with pytest.raises(reading.ReadingError, match="absent"):
        reading.keys(run, out)  # passe 2 sans classement
    _classify(out, 2)
    first = sorted((out / "lecteur2").glob("lot*/classe.jsonl"))[0]
    rows = first.read_text(encoding="utf-8").splitlines()
    first.write_text("\n".join([*rows, rows[0]]) + "\n", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="en double"):
        reading.keys(run, out)
    first.write_text("\n".join(rows[1:]) + "\n", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="fiches non classées"):
        reading.keys(run, out)
    first.write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert not (out / "cles.jsonl").exists()
    reading.keys(run, out)
    fingerprints = json.loads((out / "empreintes.json").read_text(encoding="utf-8"))
    assert set(fingerprints) == {"classe_r1.jsonl", "classe_r2.jsonl"}
    keys = _read_jsonl(out / "cles.jsonl")
    assert {"n", "group", "domain", "stratum", "step", "person_id"} <= set(keys[0])
    with pytest.raises(reading.ReadingError, match="déjà écrites"):
        reading.keys(run, out)


@pytest.mark.parametrize(
    ("corrupt", "message"),
    [
        (lambda row: row | {"categorie": "d"}, "non conforme"),
        (lambda row: row | {"fait_faux_ou_absent": "oui"}, "non conforme"),
        (lambda row: {k: v for k, v in row.items() if k != "justification"}, "non conforme"),
        (lambda row: row | {"fait_faux_ou_absent": True, "justification": " "}, "non conforme"),
        (lambda row: row | {"n": "1"}, "non conforme"),
        (lambda row: 5, "non conforme"),
        (lambda row: "{illisible", "JSON illisible"),
    ],
)
def test_keys_refuse_a_non_conformant_classification(
    classified: Path, run: Path, tmp_path: Path, corrupt: Any, message: str
) -> None:
    out = tmp_path / "reading"
    shutil.copytree(classified, out)
    path = sorted((out / "lecteur1").glob("lot*/classe.jsonl"))[0]
    rows = _read_jsonl(path)
    changed = corrupt(rows[0])
    lines = [changed if isinstance(changed, str) else json.dumps(changed)]
    lines += [json.dumps(row) for row in rows[1:]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match=message):
        reading.keys(run, out)
    assert not (out / "cles.jsonl").exists()


def test_keys_refuse_cards_that_are_not_those_of_the_draw(
    classified: Path, run: Path, tmp_path: Path
) -> None:
    out = tmp_path / "reading"
    shutil.copytree(classified, out)
    cards = out / "lecteur2" / "lot01" / "fiches.md"
    cards.write_text(cards.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="différentes du tirage"):
        reading.keys(run, out)


# --- typage et comptes


def test_typing_requires_the_keys(drawn: Path, run: Path, phase3: Path) -> None:
    with pytest.raises(reading.ReadingError, match="clés non écrites"):
        reading.prepare_typing(run, drawn, phase3)


def _items(run: Path, out: Path, phase3: Path) -> list[dict[str, Any]]:
    picked, _ = reading.selection(reading.population(run))
    passes = {reader: reading._classified(out, reader) for reader in reading.READERS}
    found: list[dict[str, Any]] = reading.items(picked, passes, phase3)
    return found


def test_typing_mixes_the_marks_of_both_passes_and_of_phase_3(
    typed: Path, run: Path, phase3: Path
) -> None:
    found = _items(run, typed, phase3)
    marked = sum(
        row["fait_faux_ou_absent"]
        for reader in reading.READERS
        for row in _read_jsonl(typed / f"classe_r{reader}.jsonl")
    )
    assert len(found) == marked + 1  # plus la marque de la phase 3
    assert Counter(item["source"] for item in found)["phase3"] == 1
    paths = sorted(typed.glob("typage/lot*/elements.md"))
    elements = [k for path in paths for k in _numbers(path, "Élément")]
    assert sorted(elements) == list(range(1, len(found) + 1))
    text = "".join(path.read_text(encoding="utf-8") for path in paths)
    assert "phase3" not in text and "## Fiche" not in text
    with pytest.raises(reading.ReadingError, match="déjà préparé"):
        reading.prepare_typing(run, typed, phase3)


def test_tally_counts_each_pass_and_their_agreement(typed: Path, run: Path, phase3: Path) -> None:
    report = reading.tally(run, typed, phase3)
    keys = _read_jsonl(typed / "cles.jsonl")
    found = _items(run, typed, phase3)
    element = {(i["source"], i["reader"], i["n"]): k for k, i in enumerate(found, start=1)}
    assert sum(row["read"] for row in report["strata"]) == len(keys)
    for row in report["strata"]:
        numbers = [
            key["n"]
            for key in keys
            if (key["group"], key["domain"], key["stratum"])
            == (row["group"], row["domain"], row["stratum"])
        ]
        assert row["read"] == len(numbers) and row["in_run"] >= row["read"]
        agreement = row["agreement"]
        assert agreement["raw"]["categorie"] == sum(n % 4 in (0, 1) for n in numbers)
        assert agreement["raw"]["fait_faux_ou_absent"] == row["read"]  # même règle, n % 3
        assert sum(agreement["crossed"]["categorie"].values()) == row["read"]
        both = [n for n in numbers if n % 3 == 0]
        same = sum(
            _type(element["phase4", 1, n])["types"] == _type(element["phase4", 2, n])["types"]
            for n in both
        )
        assert agreement["types_on_pairs"] == {"both_marked": len(both), "same_types": same}
        for reader, counts in row["readers"].items():
            assert counts["a"] + counts["b"] + counts["c"] == row["read"]
            assert counts["types"]["T3"] == counts["fait_faux_ou_absent"] == len(both)
            contested = sum(
                _type(element["phase4", int(reader), n])["lecteur_conteste"] for n in both
            )
            assert counts["contested"] == contested
            assert "E" in counts
    father = report["phase3_father"][0]
    assert (father["read"], father["fait_faux_ou_absent"], father["types"]["T3"]) == (2, 1, 1)
    assert "E" not in father  # fiches antérieures à T-132
    assert set(report["phase3_inputs"]) == {"classe.jsonl", "cles.jsonl", "fiches_lotA.md"}


def _typed_copy(typed: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "copy"
    shutil.copytree(typed, copy)
    return copy


def test_tally_refuses_a_classification_modified_after_its_fingerprint(
    typed: Path, run: Path, phase3: Path, tmp_path: Path
) -> None:
    copy = _typed_copy(typed, tmp_path)
    merged = copy / "classe_r1.jsonl"
    merged.write_text(merged.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="empreinte"):
        reading.tally(run, copy, phase3)


def test_tally_refuses_elements_that_are_not_those_of_the_typing(
    typed: Path, run: Path, phase3: Path, tmp_path: Path
) -> None:
    copy = _typed_copy(typed, tmp_path)
    shown = copy / "typage" / "lot01" / "elements.md"
    shown.write_text(shown.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(reading.ReadingError, match="différents du typage"):
        reading.tally(run, copy, phase3)


@pytest.mark.parametrize(
    ("corrupt", "message"),
    [
        (lambda rows: [rows[0] | {"types": []}, *rows[1:]], "non conforme"),
        (lambda rows: [rows[0] | {"types": ["T10"]}, *rows[1:]], "non conforme"),
        (lambda rows: [rows[0] | {"E": ["P99"]}, *rows[1:]], "non conforme"),
        (
            lambda rows: [{k: v for k, v in rows[0].items() if k != "lecteur_conteste"}, *rows[1:]],
            "non conforme",
        ),
        (lambda rows: [*rows, rows[0]], "en double"),
        (lambda rows: rows[1:], "non typés"),
    ],
)
def test_tally_refuses_a_non_conformant_typing(
    typed: Path, run: Path, phase3: Path, tmp_path: Path, corrupt: Any, message: str
) -> None:
    copy = _typed_copy(typed, tmp_path)
    path = copy / "typage" / "lot01" / "types.jsonl"
    _write_jsonl(path, corrupt(_read_jsonl(path)))
    with pytest.raises(reading.ReadingError, match=message):
        reading.tally(run, copy, phase3)


def test_the_command_refuses_a_tally_before_the_keys(
    drawn: Path, run: Path, phase3: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert reading.main(["tally", str(run), str(drawn), str(phase3)]) == 2
    assert "entrée refusée" in capsys.readouterr().err
