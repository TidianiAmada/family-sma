"""Relecture des raisons du premier run de la phase 4, déclarée avant le run (J107 ⚑ (f) ;
J113 ; ``docs/essais/run_phase4_protocole_relecture.md``).

Quatre étapes, chacune une commande :

1. ``draw <run> <dossier>`` : tire l'échantillon (strates groupe × domaine × changement ou
   maintien, quotas et graine ci-dessous), numérote les fiches après mélange et les répartit,
   pour chacune des deux passes de lecture, en lots tirés séparément ; écrit les fiches et la
   consigne de chaque lot, **sans aucune clé** ;
2. ``keys <run> <dossier>`` : vérifie que les fiches sont celles du tirage, réunit les
   classements de chaque passe, en prend l'empreinte, puis seulement recalcule les clés
   (groupe, domaine, strate, pas, délibérant) par le même tirage déterministe ;
3. ``typing <run> <dossier> <lecture de la phase 3>`` : prépare les lots du typeur, les marques
   « fait faux ou absent » des deux passes et celles de la phase 3 mêlées, sans dire d'où
   elles viennent ;
4. ``tally <run> <dossier> <lecture de la phase 3>`` : vérifie que les éléments sont ceux du
   typage, puis compte, par groupe, domaine et strate, les catégories, les marques, les types,
   le drapeau E et les marques contestées de chaque passe, leur accord brut et leur table
   croisée ; les comptes de la phase 3 (le père) sont rapportés à part, situés et non
   comparés, sans le drapeau E.

Les groupes se lisent dans la situation montrée au délibérant (``percept.is_head`` et
``percept.age_years``), jamais sur le rôle. La population est celle des délibérations de
``LLMMind`` dont la sortie a été acceptée (``llm_choice``) ; la fiche montre l'essai accepté,
et tout l'échange d'une délibération reprise. Le tirage se refait à l'identique sous la même
version de Python (3.12, celle du projet).
"""

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

HERE = str(Path(__file__).resolve().parent)  # check_phase4, son voisin
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import check_phase4 as phase4  # noqa: E402

from family_abm.io.parquet import RESOLVED_CONFIG  # noqa: E402
from family_abm.minds.llm_mind import LLM_CHOICE  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ESSAYS_DIR = ROOT / "docs" / "essais"
READER_INSTRUCTIONS = ESSAYS_DIR / "run_phase4_consigne_lecteurs.md"
TYPER_INSTRUCTIONS = ESSAYS_DIR / "run_phase4_consigne_typeur.md"
# déclaré avant le run (J113)
SEED = 20270101
TYPING_SEED = SEED + 1  # mélange des éléments du typeur
QUOTAS = {"chef": (10, 5), "adulte": (5, 5), "mineur": (5, 5)}  # changements, maintiens
ADULT_AGE = 18.0  # âge au pas, dans la situation montrée ; âge du budget exact (SM5, A1)
LOT_SIZE = 15  # fiches ou éléments par lot, au plus
READERS = (1, 2)  # passes de lecture ; la passe 1 est mise en regard de la phase 3
TYPES = ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9")
ELEMENTS = (
    *(f"P{index}" for index in range(1, 14)),
    "P13v",
    "P14",
    "P15",
    "P16",
    "A1",
    "A1e",
)
CATEGORIES = ("a", "b", "c")
MARKS = ("fait_faux_ou_absent", "invoque_ordre_ou_statu_quo")
# clés de la sortie des lecteurs (consigne de la phase 3, inchangée)
CLASSIFICATION_KEYS = ("n", "categorie", *MARKS, "justification")
DOMAIN_NAMES = {
    "allocation": "allocation",
    "demand": "demande",
    "enrollment": "inscription",
    "time_use": "usage du temps",
    "care": "soins",
}
CHANGE, KEPT = "changement", "maintien"
CARD_HEADER = re.compile(r"^## Fiche (\d+) — ", re.MULTILINE)
REFUSED_LABEL = "Réponse précédente du modèle (refusée, à ne pas classer)"


class ReadingError(Exception):
    """Entrée absente, incomplète ou non conforme : la commande s'arrête (code 2)."""


# --- population et tirage


def stratum(detail: dict[str, Any]) -> str:
    """Définition de la phase 3 : maintien si le choix est le statu quo (un statu quo d'un
    niveau vaut pour les deux postes d'une demande), changement sinon, délibération sans statu
    quo comprise."""
    quo, chosen = detail["status_quo"], detail["chosen"]
    kept = bool(quo) and chosen == (quo * len(chosen) if len(quo) == 1 else quo)
    return KEPT if kept else CHANGE


def group(situation: dict[str, Any]) -> str:
    """Groupe du délibérant au pas, lu dans la situation qui lui est montrée."""
    percept = situation["percept"]
    if percept["is_head"]:
        return "chef"
    return "adulte" if percept["age_years"] >= ADULT_AGE else "mineur"


def population(run: Path) -> list[dict[str, Any]]:
    """Délibérations de ``LLMMind`` à sortie acceptée, dans l'ordre (pas, délibérant, domaine,
    membre), chacune avec l'essai accepté (le dernier) et sa strate."""
    calls: dict[tuple[int, str, str, str], dict[str, Any]] = {}
    for call in phase4.read_table(run, "llm_calls"):
        key = (call["step"], call["person_id"], call["domain"], call["member"])
        if key not in calls or call["attempt"] > calls[key]["attempt"]:
            calls[key] = call
    found = []
    seen: set[tuple[int, str, str, str]] = set()
    for trace in phase4.read_table(run, "mind_traces"):
        if trace["mind"] != "llm" or trace["reason"] != LLM_CHOICE:
            continue
        key = (trace["step"], trace["person_id"], trace["domain"], trace["member"])
        if key in seen:
            raise ReadingError(f"délibération en double dans mind_traces : {key}")
        seen.add(key)
        accepted = calls.get(key)
        if accepted is None:
            raise ReadingError(f"délibération sans appel dans llm_calls : {key}")
        detail = json.loads(trace["detail"])
        where = f"(pas {key[0]}, {key[1]}, {key[2]})"
        found.append(
            {
                "step": key[0],
                "person_id": key[1],
                "domain": key[2],
                "member": key[3],
                "group": group(phase4.situation_in_messages(accepted["messages"], where)),
                "stratum": stratum(detail),
                "status_quo": detail["status_quo"],
                "chosen": detail["chosen"],
                "messages": json.loads(accepted["messages"]),
                "answer": accepted["text"],
            }
        )
    if not found:
        raise ReadingError(f"{run} : aucune délibération de LLMMind à sortie acceptée")
    return sorted(found, key=lambda d: (d["step"], d["person_id"], d["domain"], d["member"]))


def _lots(numbers: list[int]) -> list[list[int]]:
    """``numbers`` en lots de ``LOT_SIZE`` au plus, de tailles égales à une près."""
    count = -(-len(numbers) // LOT_SIZE)
    size, extra = divmod(len(numbers), count) if count else (0, 0)
    lots, start = [], 0
    for index in range(count):
        end = start + size + (index < extra)
        lots.append(numbers[start:end])
        start = end
    return lots


def selection(
    deliberations: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[int, list[list[int]]]]:
    """Fiches tirées dans ``deliberations`` (la population, dans son ordre), numérotées de 1 à
    N dans l'ordre de la liste, et lots de chaque passe. Déterministe : ``keys`` et ``tally``
    refont le tirage de ``draw``."""
    strata: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for deliberation in deliberations:
        strata[deliberation["group"], deliberation["domain"], deliberation["stratum"]].append(
            deliberation
        )
    rng = random.Random(SEED)
    picked: list[dict[str, Any]] = []
    for key in sorted(strata):
        changes, kept = QUOTAS[key[0]]
        quota = changes if key[2] == CHANGE else kept
        picked += rng.sample(strata[key], min(quota, len(strata[key])))
    rng.shuffle(picked)
    lots = {}
    for reader in READERS:
        order = list(range(1, len(picked) + 1))
        rng.shuffle(order)
        lots[reader] = _lots(order)
    return picked, lots


# --- fiches et consignes


def _block(label: str, text: str) -> list[str]:
    return [f"{label} :", "", "```", text, "```", ""]


def _card(number: int, deliberation: dict[str, Any]) -> list[str]:
    """Fiche de la phase 3 : message système, message utilisateur, réponse acceptée ; pour un
    second essai, la réponse refusée et le message de reprise entre les deux."""
    name = DOMAIN_NAMES.get(deliberation["domain"], deliberation["domain"])
    lines = [f"## Fiche {number} — {name}", ""]
    users = 0
    for message in deliberation["messages"]:
        if message["role"] == "system":
            lines += _block("Message système", message["content"])
        elif message["role"] == "user":
            label = "Message utilisateur" if users == 0 else "Message utilisateur (reprise)"
            lines += _block(label, message["content"])
            users += 1
        else:
            lines += _block(REFUSED_LABEL, message["content"])
    return lines + _block("Réponse du modèle (choix et raison)", deliberation["answer"])


def _cards_text(lot: list[int], picked: list[dict[str, Any]]) -> str:
    return "\n".join(line for n in lot for line in _card(n, picked[n - 1]))


def _instructions(path: Path, **values: str) -> str:
    """Corps d'une consigne (après la ligne ``---``), ses champs ``[[nom]]`` remplis."""
    parts = path.read_text(encoding="utf-8").split("\n---\n", 1)
    if len(parts) != 2:
        raise ReadingError(f"{path} : ligne --- absente")
    body = parts[1].strip() + "\n"
    for name, value in values.items():
        body = body.replace(f"[[{name}]]", value)
    if "[[" in body:
        raise ReadingError(f"{path} : champ non rempli")
    return body


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())


def _lot_dir(out: Path, reader: int, index: int) -> Path:
    return out / f"lecteur{reader}" / f"lot{index:02d}"


def _check_adult_age(run: Path) -> None:
    """Le groupe des mineurs est celui dont la situation porte les valeurs de A1 : l'âge du
    budget exact du run doit être ``ADULT_AGE``."""
    resolved = yaml.safe_load((run / RESOLVED_CONFIG).read_text(encoding="utf-8"))
    exact = resolved["profile_schedule"]["perception"]["budget_exact_age"]
    if exact != ADULT_AGE:
        raise ReadingError(f"{run} : budget exact à {exact} ans, groupes déclarés à {ADULT_AGE}")


def draw(run: Path, out: Path) -> str:
    """Étape 1 : fiches et consignes de chaque lot de chaque passe, sans clé."""
    if any((out / f"lecteur{reader}").exists() for reader in READERS):
        raise ReadingError(f"{out} : fiches déjà tirées")
    _check_adult_age(run)
    picked, lots = selection(population(run))
    for reader in READERS:
        for index, lot in enumerate(lots[reader], start=1):
            folder = _lot_dir(out, reader, index)
            _write(folder / "fiches.md", _cards_text(lot, picked))
            instructions = _instructions(
                READER_INSTRUCTIONS,
                fiches=(folder / "fiches.md").as_posix(),
                nombre=str(len(lot)),
                sortie=(folder / "classe.jsonl").as_posix(),
            )
            _write(folder / "consigne.md", instructions)
    counts = ", ".join(f"lecteur {r} : {len(lots[r])} lots" for r in READERS)
    return f"{len(picked)} fiches ; {counts}"


# --- classements, empreintes, clés


def _jsonl(path: Path) -> Iterator[Any]:
    if not path.is_file():
        raise ReadingError(f"{path} : absent")
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                yield json.loads(line)
            except ValueError as error:
                raise ReadingError(f"{path}:{number} : JSON illisible ({error})") from error


def _classification(row: Any, where: str) -> dict[str, Any]:
    """Un classement conforme à la consigne : clés attendues, catégorie de la grille, marques
    booléennes, justification non vide pour une réponse marquée « fait faux ou absent »."""
    valid = (
        isinstance(row, dict)
        and set(CLASSIFICATION_KEYS) <= set(row)
        and type(row["n"]) is int
        and row["categorie"] in CATEGORIES
        and all(type(row[mark]) is bool for mark in MARKS)
        and isinstance(row["justification"], str)
        and (bool(row["justification"].strip()) or not row["fait_faux_ou_absent"])
    )
    if not valid:
        raise ReadingError(f"{where} : classement non conforme : {row}")
    result: dict[str, Any] = row
    return result


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _same_cards(out: Path, picked: list[dict[str, Any]], lots: dict[int, list[list[int]]]) -> None:
    """Les fiches du dossier sont celles du tirage, à l'octet près (même run, même dossier)."""
    for reader in READERS:
        found = sorted((out / f"lecteur{reader}").glob("lot*"))
        if len(found) != len(lots[reader]):
            raise ReadingError(
                f"{out} : lots du lecteur {reader} différents du tirage (autre run ?)"
            )
        for index, lot in enumerate(lots[reader], start=1):
            path = _lot_dir(out, reader, index) / "fiches.md"
            if not path.is_file() or path.read_bytes() != _cards_text(lot, picked).encode():
                raise ReadingError(
                    f"{path} : fiches absentes ou différentes du tirage (autre run ?)"
                )


def keys(run: Path, out: Path) -> str:
    """Étape 2 : classements réunis par passe et leur empreinte, puis les clés."""
    if (out / "cles.jsonl").exists():
        raise ReadingError(f"{out} : clés déjà écrites")
    picked, lots = selection(population(run))
    _same_cards(out, picked, lots)
    fingerprints = {}
    for reader in READERS:
        rows: dict[int, dict[str, Any]] = {}
        for index, lot in enumerate(lots[reader], start=1):
            path = _lot_dir(out, reader, index) / "classe.jsonl"
            for raw in _jsonl(path):
                row = _classification(raw, str(path))
                if row["n"] in rows or row["n"] not in lot:
                    raise ReadingError(f"{path} : fiche {row['n']} en double ou hors du lot")
                rows[row["n"]] = row
        if sorted(rows) != list(range(1, len(picked) + 1)):
            raise ReadingError(f"lecteur {reader} : fiches non classées")
        merged = out / f"classe_r{reader}.jsonl"
        lines = [json.dumps(rows[n], ensure_ascii=False) + "\n" for n in sorted(rows)]
        _write(merged, "".join(lines))
        fingerprints[merged.name] = _sha256(merged)
    _write(out / "empreintes.json", json.dumps(fingerprints, indent=1))
    lines = []
    for n, deliberation in enumerate(picked, start=1):
        fields = ("group", "domain", "stratum", "step", "person_id", "member")
        key = {"n": n, **{name: deliberation[name] for name in fields}}
        key |= {"status_quo": deliberation["status_quo"], "chosen": deliberation["chosen"]}
        lines.append(json.dumps(key, ensure_ascii=False) + "\n")
    _write(out / "cles.jsonl", "".join(lines))
    return f"{len(picked)} fiches ; empreintes {fingerprints}"


def _classified(out: Path, reader: int) -> dict[int, dict[str, Any]]:
    """Classements réunis d'une passe, contrôlés contre leur empreinte."""
    prints = out / "empreintes.json"
    if not prints.is_file():
        raise ReadingError(f"{prints} : absent (étape keys)")
    recorded = json.loads(prints.read_text(encoding="utf-8"))
    path = out / f"classe_r{reader}.jsonl"
    if not path.is_file() or _sha256(path) != recorded.get(path.name):
        raise ReadingError(f"{path} : absent ou modifié depuis son empreinte")
    return {row["n"]: _classification(row, str(path)) for row in _jsonl(path)}


# --- typage


def phase3_cards(folder: Path) -> dict[int, str]:
    """Fiches de la relecture de la phase 3, par numéro, telles que ses lecteurs les ont lues."""
    cards: dict[int, str] = {}
    for path in sorted(folder.glob("fiches_lot*.md")):
        text = path.read_text(encoding="utf-8")
        starts = list(CARD_HEADER.finditer(text))
        for index, match in enumerate(starts):
            end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
            if int(match[1]) in cards:
                raise ReadingError(f"{path} : fiche {match[1]} de la phase 3 en double")
            cards[int(match[1])] = text[match.start() : end].strip()
    if not cards:
        raise ReadingError(f"{folder} : aucune fiche de la phase 3")
    return cards


def phase3_classified(folder: Path) -> list[dict[str, Any]]:
    """Classements de la phase 3, contrôlés comme ceux du run."""
    path = folder / "classe.jsonl"
    return [_classification(row, str(path)) for row in _jsonl(path)]


def items(
    picked: list[dict[str, Any]],
    classified: dict[int, dict[int, dict[str, Any]]],
    phase3_dir: Path,
) -> list[dict[str, Any]]:
    """Éléments du typeur, mélangés : chaque marque « fait faux ou absent » des deux passes et
    de la phase 3, avec sa fiche et la justification du lecteur."""
    found = []
    for reader in READERS:
        for n, row in sorted(classified[reader].items()):
            if row["fait_faux_ou_absent"]:
                found.append(
                    {
                        "source": "phase4",
                        "reader": reader,
                        "n": n,
                        "card": "\n".join(_card(n, picked[n - 1])).strip(),
                        "justification": row["justification"],
                    }
                )
    cards = phase3_cards(phase3_dir)
    for row in phase3_classified(phase3_dir):
        if row["fait_faux_ou_absent"]:
            if row["n"] not in cards:
                raise ReadingError(f"{phase3_dir} : fiche {row['n']} de la phase 3 absente")
            found.append(
                {
                    "source": "phase3",
                    "reader": 1,
                    "n": row["n"],
                    "card": cards[row["n"]],
                    "justification": row["justification"],
                }
            )
    random.Random(TYPING_SEED).shuffle(found)
    return found


def _element(number: int, item: dict[str, Any]) -> list[str]:
    body = CARD_HEADER.sub(f"## Élément {number} — ", item["card"], count=1)
    return [body, "", "Justification du lecteur :", "", item["justification"], "", ""]


def _elements_text(lot: list[int], found: list[dict[str, Any]]) -> str:
    return "\n".join(line for k in lot for line in _element(k, found[k - 1]))


def _typing_dir(out: Path, index: int) -> Path:
    return out / "typage" / f"lot{index:02d}"


def _typed_input(run: Path, out: Path, phase3_dir: Path) -> dict[str, Any]:
    """Ce que le typage et les comptes partagent : population, tirage, classements, éléments."""
    deliberations = population(run)
    picked, _ = selection(deliberations)
    classified = {reader: _classified(out, reader) for reader in READERS}
    return {
        "population": deliberations,
        "picked": picked,
        "classified": classified,
        "items": items(picked, classified, phase3_dir),
    }


def prepare_typing(run: Path, out: Path, phase3_dir: Path) -> str:
    """Étape 3 : lots du typeur et leurs consignes, sans dire la source des éléments."""
    if not (out / "cles.jsonl").exists():
        raise ReadingError(f"{out} : clés non écrites (étape 2)")
    if (out / "typage").exists():
        raise ReadingError(f"{out} : typage déjà préparé")
    found = _typed_input(run, out, phase3_dir)["items"]
    lots = _lots(list(range(1, len(found) + 1)))
    for index, lot in enumerate(lots, start=1):
        folder = _typing_dir(out, index)
        _write(folder / "elements.md", _elements_text(lot, found))
        instructions = _instructions(
            TYPER_INSTRUCTIONS,
            elements=(folder / "elements.md").as_posix(),
            nombre=str(len(lot)),
            sortie=(folder / "types.jsonl").as_posix(),
        )
        _write(folder / "consigne.md", instructions)
    return f"{len(found)} éléments ; {len(lots)} lots"


def _type_row(row: Any, where: str) -> dict[str, Any]:
    """Un typage conforme à la consigne : types non vides de la liste, éléments de J107,
    contestation booléenne, justification."""
    valid = (
        isinstance(row, dict)
        and type(row.get("element")) is int
        and isinstance(row.get("types"), list)
        and bool(row["types"])
        and all(isinstance(name, str) and name in TYPES for name in row["types"])
        and isinstance(row.get("E"), list)
        and all(isinstance(name, str) and name in ELEMENTS for name in row["E"])
        and type(row.get("lecteur_conteste")) is bool
        and isinstance(row.get("justification"), str)
    )
    if not valid:
        raise ReadingError(f"{where} : typage non conforme : {row}")
    result: dict[str, Any] = row
    return result


def _types(out: Path, found: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Typages de tous les éléments, lot par lot, après contrôle que les éléments sont ceux du
    typage préparé (même dossier de la phase 3, même ordre)."""
    typed: dict[int, dict[str, Any]] = {}
    for index, lot in enumerate(_lots(list(range(1, len(found) + 1))), start=1):
        folder = _typing_dir(out, index)
        shown = folder / "elements.md"
        if not shown.is_file() or shown.read_bytes() != _elements_text(lot, found).encode():
            raise ReadingError(f"{shown} : éléments absents ou différents du typage préparé")
        path = folder / "types.jsonl"
        for raw in _jsonl(path):
            row = _type_row(raw, str(path))
            if row["element"] in typed or row["element"] not in lot:
                raise ReadingError(f"{path} : élément {row['element']} en double ou hors du lot")
            typed[row["element"]] = row
    if sorted(typed) != list(range(1, len(found) + 1)):
        raise ReadingError("éléments non typés")
    return typed


# --- comptes


def _label(value: Any) -> str:
    return str(value).lower()


def _counts(
    rows: list[dict[str, Any]], typed: dict[int, dict[str, Any]], flags: bool = True
) -> dict[str, Any]:
    """Comptes d'un lecteur sur une strate : catégories, marques, et, sur les réponses
    marquées « fait faux ou absent », types (une réponse peut en porter plusieurs), marques
    contestées par le typeur et, si ``flags``, drapeau E."""
    types: Counter[str] = Counter()
    elements: Counter[str] = Counter()
    contested = 0
    for row in rows:
        if row["fait_faux_ou_absent"]:
            types.update(typed[row["n"]]["types"])
            elements.update(typed[row["n"]]["E"])
            contested += typed[row["n"]]["lecteur_conteste"]
    counts = {
        **{category: sum(row["categorie"] == category for row in rows) for category in CATEGORIES},
        "fait_faux_ou_absent": sum(row["fait_faux_ou_absent"] for row in rows),
        "ordre_ou_statu_quo": sum(row["invoque_ordre_ou_statu_quo"] for row in rows),
        "types": {name: types[name] for name in TYPES},
        "contested": contested,
    }
    if flags:
        counts["E"] = {name: elements[name] for name in ELEMENTS if elements[name]}
    return counts


def _agreement(
    numbers: list[int],
    classified: dict[int, dict[int, dict[str, Any]]],
    typed: dict[tuple[str, int, int], dict[str, Any]],
) -> dict[str, Any]:
    """Accord des deux passes sur une strate : accord brut et table croisée par champ, et,
    sur les fiches marquées par les deux, fiches dont les deux éléments ont les mêmes types."""
    one, two = ([classified[r][n] for n in numbers] for r in READERS)
    fields = ("categorie", *MARKS)
    both = [n for n in numbers if all(classified[r][n]["fait_faux_ou_absent"] for r in READERS)]
    same = sum(
        set(typed["phase4", READERS[0], n]["types"]) == set(typed["phase4", READERS[1], n]["types"])
        for n in both
    )
    return {
        "raw": {
            field: sum(a[field] == b[field] for a, b in zip(one, two, strict=True))
            for field in fields
        },
        "crossed": {
            field: dict(
                sorted(
                    Counter(
                        f"{_label(a[field])}|{_label(b[field])}"
                        for a, b in zip(one, two, strict=True)
                    ).items()
                )
            )
            for field in fields
        },
        "types_on_pairs": {"both_marked": len(both), "same_types": same},
    }


def _strata_rows(
    data: dict[str, Any], typed: dict[tuple[str, int, int], dict[str, Any]]
) -> list[dict[str, Any]]:
    in_run = Counter((d["group"], d["domain"], d["stratum"]) for d in data["population"])
    strata: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for n, deliberation in enumerate(data["picked"], start=1):
        strata[deliberation["group"], deliberation["domain"], deliberation["stratum"]].append(n)
    classified = data["classified"]
    rows = []
    for key in sorted(strata):
        numbers = strata[key]
        readers = {}
        for r in READERS:
            marked = {n: typed["phase4", r, n] for n in numbers if ("phase4", r, n) in typed}
            readers[str(r)] = _counts([classified[r][n] for n in numbers], marked)
        rows.append(
            {
                "group": key[0],
                "domain": key[1],
                "stratum": key[2],
                "in_run": in_run[key],
                "read": len(numbers),
                "readers": readers,
                "agreement": _agreement(numbers, classified, typed),
            }
        )
    return rows


def _phase3_rows(
    phase3_dir: Path, typed: dict[tuple[str, int, int], dict[str, Any]]
) -> list[dict[str, Any]]:
    """Comptes retypés du père de la phase 3, par domaine et strate, sans le drapeau E : ses
    fiches ne portent que les champs antérieurs à T-132."""
    earlier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    keys3 = {row["n"]: row for row in _jsonl(phase3_dir / "cles.jsonl")}
    for row in phase3_classified(phase3_dir):
        if row["n"] not in keys3:
            raise ReadingError(f"{phase3_dir} : clé de la fiche {row['n']} absente")
        earlier[keys3[row["n"]]["domain"], keys3[row["n"]]["stratum"]].append(row)
    return [
        {
            "domain": domain,
            "stratum": kind,
            "read": len(rows),
            **_counts(
                rows,
                {r["n"]: typed["phase3", 1, r["n"]] for r in rows if r["fait_faux_ou_absent"]},
                flags=False,
            ),
        }
        for (domain, kind), rows in sorted(earlier.items())
    ]


def tally(run: Path, out: Path, phase3_dir: Path) -> dict[str, Any]:
    """Étape 4 : comptes par groupe, domaine et strate, pour chaque passe, et leur accord ;
    comptes de la phase 3 à part (situés, non comparés)."""
    data = _typed_input(run, out, phase3_dir)
    found = data["items"]
    typed_items = _types(out, found)
    typed = {
        (item["source"], item["reader"], item["n"]): typed_items[k]
        for k, item in enumerate(found, start=1)
    }
    inputs = [phase3_dir / "classe.jsonl", phase3_dir / "cles.jsonl"]
    inputs += sorted(phase3_dir.glob("fiches_lot*.md"))
    return {
        "seed": SEED,
        "typing_seed": TYPING_SEED,
        "phase3_inputs": {path.name: _sha256(path) for path in inputs},
        "quotas": QUOTAS,
        "strata": _strata_rows(data, typed),
        "phase3_father": _phase3_rows(phase3_dir, typed),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    steps = parser.add_subparsers(dest="step", required=True)
    for name in ("draw", "keys", "typing", "tally"):
        step = steps.add_parser(name)
        step.add_argument("run", type=Path, help="runs/run_id=<ULID> du premier run complet")
        step.add_argument("out", type=Path, help="dossier de la relecture")
        if name in ("typing", "tally"):
            step.add_argument("phase3_dir", type=Path, help="dossier de la relecture de la phase 3")
    args = parser.parse_args(argv)
    run, out = args.run.resolve(), args.out.resolve()  # chemins absolus dans les consignes
    try:
        if args.step == "draw":
            print(draw(run, out))
        elif args.step == "keys":
            print(keys(run, out))
        elif args.step == "typing":
            print(prepare_typing(run, out, args.phase3_dir.resolve()))
        else:
            report = tally(run, out, args.phase3_dir.resolve())
            _write(out / "comptes.json", json.dumps(report, ensure_ascii=False, indent=1))
            print(f"{len(report['strata'])} strates ; comptes.json écrit")
    except (ReadingError, phase4.InputError, KeyError, ValueError, TypeError, OSError) as error:
        print(f"entrée refusée : {error!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
