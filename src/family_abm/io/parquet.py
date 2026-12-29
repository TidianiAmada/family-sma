"""Schémas Arrow des tables de sortie et écriture Parquet par blocs (04 §1–2).

Seul point d'écriture des résultats (CLAUDE.md : jamais de CSV), et de leur relecture
(``read_rows`` : rejeu d'un run enregistré, ODD v2 SM18, J93). Une table par fichier ; les
lignes s'accumulent en colonnes (listes Python) et partent en un groupe de lignes Parquet à
chaque ``flush`` (un bloc de 12 pas, 04 §1). Une ligne dont les clés diffèrent du schéma est
refusée (``OutputError``) : aucune colonne ne devient nulle par mégarde. Un fichier s'écrit
sous ``<table>.parquet.partial`` et ne prend son nom définitif qu'une fois fermé : le
catalogue ne voit jamais de fichier inachevé, même pendant une campagne en parallèle.
``json`` = chaîne contenant du JSON ; ``cat`` = dictionnaire Arrow.

Le journal d'un enregistrement (``journal/step=NNNN.parquet``, schéma de ``llm_calls``) s'écrit
pas par pas, chaque fichier sous un nom provisoire puis renommé : un fichier présent est
complet, et un run coupé se reprend depuis ses pas achevés (``read_journal`` ; ODD v2 SM18,
*Reprise d'un run coupé* ; J101 (7)).
"""

import json
import math
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from family_abm.core.errors import OutputError
from family_abm.core.types import Emotion, NeedKind, RunId

STR = pa.string()
JSON = pa.string()
I32 = pa.int32()
I64 = pa.int64()
F64 = pa.float64()
BOOL = pa.bool_()
CAT = pa.dictionary(pa.int32(), pa.string())

_NEEDS = tuple(kind.value for kind in NeedKind)
_EMOTIONS = tuple(emotion.value for emotion in Emotion)
NTA_STEP_COLUMNS = (
    "age_years",
    "c",
    "cf",
    "cf_paid",
    "cg",
    "yl",
    "lcd",
    "tau_in_intra",
    "tau_out_intra",
    "tau_in_pub",
    "tau_out_pub",
    "tau_in_inter",
    "tau_out_inter",
    "ya",
    "s",
    "residual",
    "residual_imputed",
    "tau_net_behav",
    "tau_net_imputed",
    "tau_gap",
)
"""Colonnes de mesure de ``nta_person_steps`` (04 §2.8 ; ``cf_paid`` et ``residual_imputed``,
J78), champs de ``NTAStepRecord``."""
NTA_PROFILE_COLUMNS = (
    "c",
    "cf",
    "cf_paid",
    "cg",
    "yl",
    "lcd",
    "tau_net_intra",
    "tau_net_pub",
    "tau_net_inter",
    "ya_minus_s",
    "tau_net_imputed",
)
"""Colonnes de valeurs de ``nta_age_profile`` (04 §2.10), suivies de leurs ``*_norm``."""


def _schema(*fields: tuple[str, pa.DataType]) -> pa.Schema:
    return pa.schema([pa.field(name, kind) for name, kind in fields])


SCHEMAS: Mapping[str, pa.Schema] = MappingProxyType(
    {
        "person_steps": _schema(  # 04 §2.2
            ("run_id", STR),
            ("step", I32),
            ("household_id", STR),
            ("person_id", STR),
            ("role", CAT),
            ("profile_key", CAT),
            ("age_years", F64),
            ("employment", CAT),
            ("school_status", CAT),
            ("labor_supply", F64),
            ("yl", F64),
            ("cf", F64),
            ("cg", F64),
            ("wallet", F64),
            ("health", F64),
            ("sick", BOOL),
            ("labor_capacity", F64),
            *((f"need_level_{k}", F64) for k in _NEEDS),
            *((f"need_sat_{k}", F64) for k in _NEEDS),
            *((f"aspiration_{k}", F64) for k in _NEEDS),
            ("intention_goal", STR),
            ("plan_id", STR),
            ("n_beliefs_active", I32),
            ("memory_size", I32),
            ("stress", F64),
            ("mood", F64),
            *((f"emo_{e}", F64) for e in _EMOTIONS),
            ("horizon_eff", I32),
            ("alternatives_eff", I32),
            ("beta_eff", F64),
            ("fatigue", F64),
            ("in_household", BOOL),
        ),
        "household_steps": _schema(  # 04 §2.3
            ("run_id", STR),
            ("step", I32),
            ("household_id", STR),
            ("regime", CAT),
            ("n_members", I32),
            ("pot", F64),
            ("savings", F64),
            ("debt", F64),
            ("net_worth", F64),
            ("income_labor", F64),
            ("income_total", F64),
            ("consumption_private", F64),
            ("consumption_public", F64),
            ("commitments", F64),
            ("borrowing", F64),
            ("repayment", F64),
            ("interest_paid", F64),
            ("credit_limit", F64),
            ("arrears_months", I32),
            ("demands_n", I32),
            ("demands_partial_n", I32),
            ("demands_refused_n", I32),
            ("essential_unmet", F64),
            ("debt_to_income", F64),
            ("savings_rate_12m", F64),
            ("rav_per_eq", F64),
            ("eq_size", F64),
            ("parent_stress_mean", F64),
        ),
        "ledger": _schema(  # 04 §2.4
            ("run_id", STR),
            ("entry_id", I64),
            ("step", I32),
            ("household_id", STR),
            ("src_kind", CAT),
            ("src_owner", STR),
            ("dst_kind", CAT),
            ("dst_owner", STR),
            ("amount", F64),
            ("category", CAT),
            ("need", CAT),
            ("beneficiary", STR),
            ("initiator", STR),
            ("ref", STR),
        ),
        "demands": _schema(  # 04 §2.5
            ("run_id", STR),
            ("step", I32),
            ("household_id", STR),
            ("demand_id", STR),
            ("person_id", STR),
            ("need", CAT),
            ("tier", I32),
            ("action", CAT),
            ("requested", F64),
            ("amount_min", F64),
            ("priority", I32),
            ("divisible", BOOL),
            ("plan_id", STR),
            ("granted", F64),
            ("status", CAT),
            ("reason", CAT),
        ),
        "decisions": _schema(  # 04 §2.6
            ("run_id", STR),
            ("step", I32),
            ("person_id", STR),
            ("rule", CAT),
            ("chosen_id", STR),
            ("chosen_description", STR),
            ("n_considered", I32),
            ("considered", JSON),
            ("aspiration", JSON),
            ("profile_eff", JSON),
            ("intention_goal", STR),
            ("plan_id", STR),
            ("cpt", JSON),
        ),
        "mind_traces": _schema(  # ODD v2 SM13, J72 (2) : une ligne par délibération
            ("run_id", STR),
            ("step", I32),
            ("person_id", STR),  # le délibérant
            ("domain", CAT),
            ("member", STR),  # membre concerné : le délibérant, le soigné (J80) ou l'inscrit (J87)
            ("mind", CAT),
            ("label", STR),
            ("reason", CAT),
            ("detail", JSON),
            # JSON canonique de la situation remise ; nul sans output.collect.situations (J86)
            ("situation", JSON),
        ),
        "plans": _schema(  # ODD v2 SM6.3, J71 (5) : une ligne par plan adopté
            ("run_id", STR),
            ("step", I32),  # pas d'adoption
            ("household_id", STR),
            ("person_id", STR),  # le décideur
            ("domain", CAT),
            ("member", STR),  # membre concerné (J80)
            ("expires_at", I32),
            ("plan", JSON),
            ("triggers", JSON),  # motifs de la délibération, tels que détectés
        ),
        "llm_calls": _schema(  # ODD v2 SM18, J93 : une ligne par appel au modèle de langage
            ("run_id", STR),
            ("step", I32),
            ("person_id", STR),  # le délibérant
            ("domain", CAT),
            ("member", STR),  # membre concerné (J80, J87)
            ("attempt", I32),  # 1, puis 2 pour la reprise (SM18)
            ("fingerprint", STR),  # SHA-256 de la requête canonique
            ("rank", I32),  # rang parmi les requêtes de même empreinte du run (J93 (2))
            ("model", STR),
            ("revision", STR),
            ("thinking", BOOL),  # mode réflexion (SM18, bloc C)
            ("messages", JSON),
            ("temperature", F64),
            ("top_p", F64),
            ("top_k", I32),
            ("max_tokens", I32),
            ("seed", I64),
            ("response_schema", JSON),  # JSON compact, clés dans leur ordre (J98) ; nul : libre
            ("text", STR),
            ("finish_reason", CAT),
            ("prompt_tokens", I32),
            ("completion_tokens", I32),
            ("latency_s", F64),  # hors de l'empreinte ; recopiée au rejeu
        ),
        "events": _schema(  # 04 §2.7
            ("run_id", STR),
            ("step", I32),
            ("household_id", STR),
            ("person_id", STR),
            ("type", CAT),
            ("origin", CAT),
            ("payload", JSON),
        ),
        "nta_person_steps": _schema(  # 04 §2.8
            ("run_id", STR),
            ("step", I32),
            ("household_id", STR),
            ("person_id", STR),
            *((name, F64) for name in NTA_STEP_COLUMNS),
        ),
        "nta_transfer_matrix": _schema(  # 04 §2.9
            ("run_id", STR),
            ("year", I32),
            ("household_id", STR),
            ("src_person", STR),
            ("dst_person", STR),
            ("amount", F64),
        ),
        "nta_age_profile": _schema(  # 04 §2.10
            ("run_id", STR),
            ("age", I32),
            ("person_years", F64),
            *((name, F64) for name in NTA_PROFILE_COLUMNS),
            *((f"{name}_norm", F64) for name in NTA_PROFILE_COLUMNS),
        ),
        "metrics": _schema(  # 04 §2.11
            ("run_id", STR),
            ("scope", CAT),
            ("household_id", STR),
            ("metric", CAT),
            ("value", F64),
        ),
    }
)
"""Schéma exact de chaque table de run (04 §2.2–2.11)."""

RUN_JSON = "run.json"
RESOLVED_CONFIG = "config.resolved.yaml"
RUNS_DIR = "runs"
PARTIAL_SUFFIX = ".partial"
_RUN_ID = re.compile(r"[0-9A-HJKMNP-TV-Z]{26}")
RUN_DIR_PREFIX = "run_id="
JOURNAL_DIR = "journal"  # journal d'un enregistrement, un fichier par pas achevé (J101 (7))
JOURNAL_TABLE = "llm_calls"  # schéma des fichiers du journal

type Row = Mapping[str, Any]


def _plain(value: object, path: str, where: str) -> object:
    """``value`` en types JSON : mappings à clés textuelles en objets, tuples et listes en
    tableaux, flottants non finis en texte (``"inf"``, ``"-inf"``, ``"nan"``)."""
    match value:
        case bool() | int() | str() | None:
            return value
        case float():
            return value if math.isfinite(value) else repr(value)
        case Mapping():
            plain: dict[str, object] = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise OutputError(f"{where} : clé non textuelle {key!r} en {path or '/'}")
                plain[key] = _plain(item, f"{path}/{key}", where)
            return plain
        case tuple() | list():
            return [_plain(item, f"{path}/{index}", where) for index, item in enumerate(value)]
        case _:
            kind = type(value).__name__
            raise OutputError(f"{where} : valeur non sérialisable en JSON ({kind}) en {path}")


def to_json(value: object, *, where: str = "colonne json") -> str:
    """Texte d'une colonne ``json`` : du JSON strict, lisible par un lecteur qui refuse
    ``Infinity`` et ``NaN`` (DuckDB). Lève ``OutputError``, avec ``where`` et le chemin de la
    valeur fautive, si une valeur n'est pas sérialisable ou si une clé n'est pas textuelle."""
    return json.dumps(_plain(value, "", where), ensure_ascii=False, allow_nan=False)


def run_dir(results_dir: Path, run_id: RunId) -> Path:
    """Répertoire d'un run : ``<results>/runs/run_id=<ULID>`` (04 §1). Refuse un identifiant
    qui n'est pas un ULID, qui pourrait sortir de ``runs/``."""
    if not _RUN_ID.fullmatch(run_id):
        raise OutputError(f"identifiant de run invalide (ULID attendu) : {run_id!r}")
    return results_dir / RUNS_DIR / f"{RUN_DIR_PREFIX}{run_id}"


def run_id_of(directory: Path) -> RunId:
    """Identifiant du run dont ``directory`` est le répertoire (``run_id=<ULID>``) ; lève
    ``OutputError`` pour un autre nom."""
    run_id = directory.name.removeprefix(RUN_DIR_PREFIX)
    if not directory.name.startswith(RUN_DIR_PREFIX) or not _RUN_ID.fullmatch(run_id):
        raise OutputError(f"{directory} : pas un répertoire de run (run_id=<ULID>)")
    return run_id


def journal_step_path(run_dir: Path, step: int) -> Path:
    """Fichier du journal d'un pas : ``journal/step=NNNN.parquet``."""
    return run_dir / JOURNAL_DIR / f"step={step:04d}.parquet"


def read_journal(run_dir: Path) -> tuple[int, list[dict[str, Any]]]:
    """Nombre m de pas achevés d'un enregistrement et leurs appels, dans l'ordre des pas : les
    fichiers du journal des pas 0 à m − 1. Un fichier provisoire (pas en cours d'écriture à la
    coupure) est ignoré.

    Raises
    ------
    OutputError
        Pas de journal ; fichier qui n'est pas celui d'un pas ; journal troué ; fichier
        illisible, d'un autre schéma que ``llm_calls``, ou qui porte un appel d'un autre pas.

    Référence : ODD v2 SM18, *Reprise d'un run coupé* ; J101 (2), (7).
    """
    directory = run_dir / JOURNAL_DIR
    if not directory.is_dir():
        raise OutputError(f"pas de journal des appels : {directory}")
    paths: dict[int, Path] = {}
    for path in directory.iterdir():
        if path.name.endswith(PARTIAL_SUFFIX):
            continue
        number = path.name.removeprefix("step=").removesuffix(".parquet")
        if not number.isdecimal() or path != journal_step_path(run_dir, int(number)):
            raise OutputError(f"{path} : pas un fichier du journal (step=NNNN.parquet)")
        paths[int(number)] = path
    steps = 0
    while steps in paths:
        steps += 1
    if len(paths) != steps:
        later = min(set(paths) - set(range(steps)))
        raise OutputError(f"{directory} : journal troué, pas {later} sans le pas {steps}")
    rows: list[dict[str, Any]] = []
    for step in range(steps):
        try:
            data = pq.read_table(paths[step])
        except (OSError, pa.ArrowException) as error:
            raise OutputError(f"{paths[step]} : fichier du journal illisible ({error})") from error
        if not data.schema.equals(SCHEMAS[JOURNAL_TABLE], check_metadata=False):
            raise OutputError(f"{paths[step]} : schéma différent de celui de {JOURNAL_TABLE}")
        found: list[dict[str, Any]] = data.to_pylist()
        if any(row["step"] != step for row in found):
            raise OutputError(f"{paths[step]} : appel d'un autre pas que {step}")
        rows.extend(found)
    return steps, rows


def read_rows(run_dir: Path, table: str) -> list[dict[str, Any]]:
    """Lignes d'une table écrite d'un run, dans l'ordre du fichier, ses colonnes ``cat`` en
    texte. Lève ``OutputError`` si la table manque ou si son schéma n'est pas celui de
    ``SCHEMAS``."""
    if table not in SCHEMAS:
        raise ValueError(f"table inconnue : {table}")
    path = run_dir / f"{table}.parquet"
    if not path.is_file():
        raise OutputError(f"table absente : {path}")
    data = pq.read_table(path)
    if not data.schema.equals(SCHEMAS[table], check_metadata=False):
        raise OutputError(f"{path.name} : schéma différent de celui de la table {table}")
    rows: list[dict[str, Any]] = data.to_pylist()
    return rows


def read_run_json(run_dir: Path) -> dict[str, Any]:
    """Métadonnées ``run.json`` d'un run écrit, que ``RunWriter.write_run_json`` a écrites.
    Lève ``OutputError`` si le fichier manque, ne se lit pas en JSON ou n'est pas un objet."""
    path = run_dir / RUN_JSON
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise OutputError(f"{path} illisible ({error})") from error
    if not isinstance(meta, dict):
        raise OutputError(f"{path} : un objet JSON attendu")
    return meta


def check_row(name: str, keys: frozenset[str], row: Row) -> None:
    """Lève ``OutputError`` si les clés de ``row`` diffèrent de ``keys``, colonnes de la table
    ``name``."""
    if row.keys() != keys:
        missing = sorted(keys - row.keys())
        unknown = sorted(row.keys() - keys)
        raise OutputError(
            f"{name} : ligne non conforme (manquantes {missing}, inconnues {unknown})"
        )


class TableWriter:
    """Un fichier Parquet, écrit groupe de lignes par groupe de lignes."""

    def __init__(self, path: Path, schema: pa.Schema) -> None:
        self.path = path
        self.schema = schema
        self._partial = path.with_name(path.name + PARTIAL_SUFFIX)
        self._names: tuple[str, ...] = tuple(schema.names)
        self._keys = frozenset(self._names)
        self._columns: dict[str, list[Any]] = {name: [] for name in self._names}
        self._pending = 0
        self._writer: pq.ParquetWriter | None = None
        self.rows_written = 0

    def check(self, row: Row) -> None:
        """Lève ``OutputError`` si les clés de ``row`` diffèrent des colonnes du schéma."""
        check_row(self.path.name, self._keys, row)

    def add(self, row: Row) -> None:
        self.check(row)
        for name in self._names:
            self._columns[name].append(row[name])
        self._pending += 1

    def extend(self, rows: Iterable[Row]) -> None:
        for row in rows:
            self.add(row)

    def flush(self) -> None:
        """Écrit les lignes accumulées en un groupe de lignes (rien si aucune ligne). En cas
        d'échec, le bloc est abandonné : il ne sera pas réécrit à la fermeture."""
        if not self._pending:
            return
        columns, pending = self._columns, self._pending
        self._columns = {name: [] for name in self._names}
        self._pending = 0
        table = pa.Table.from_pydict(columns, schema=self.schema)
        self._open().write_table(table)
        self.rows_written += pending

    def close(self) -> None:
        """Dernier bloc puis fermeture ; le fichier prend son nom définitif même si le
        dernier bloc échoue, avec les blocs déjà écrits."""
        try:
            self.flush()
        finally:
            self._open().close()
            os.replace(self._partial, self.path)

    def _open(self) -> pq.ParquetWriter:
        if self._writer is None:
            self._writer = pq.ParquetWriter(self._partial, self.schema)
        return self._writer


class RunWriter:
    """Les fichiers d'un run, sous ``run_dir`` (04 §1), qui doit être neuf ou vide."""

    def __init__(self, run_dir: Path, tables: Sequence[str]) -> None:
        unknown = set(tables) - set(SCHEMAS)
        if unknown:
            raise ValueError(f"tables inconnues : {sorted(unknown)}")
        if run_dir.exists() and any(run_dir.iterdir()):
            raise OutputError(f"répertoire de run déjà utilisé : {run_dir}")
        run_dir.mkdir(parents=True, exist_ok=True)
        self.run_dir = run_dir
        self.tables = {
            name: TableWriter(run_dir / f"{name}.parquet", SCHEMAS[name]) for name in tables
        }

    def __contains__(self, table: str) -> bool:
        return table in self.tables

    def table(self, name: str) -> TableWriter:
        return self.tables[name]

    def flush(self) -> None:
        for writer in self.tables.values():
            writer.flush()

    def close(self) -> None:
        """Ferme chaque table, même si l'une échoue ; relève la première erreur."""
        errors: list[Exception] = []
        for writer in self.tables.values():
            try:
                writer.close()
            except Exception as error:  # toutes les tables doivent être fermées
                errors.append(error)
        if errors:
            raise errors[0]

    def write_config(self, text: str) -> None:
        (self.run_dir / RESOLVED_CONFIG).write_text(text, encoding="utf-8")

    def open_journal(self) -> None:
        """Crée le journal du run, vide : un run coupé avant la fin de son premier pas se
        reprend alors depuis le pas 0 (J101 (2))."""
        (self.run_dir / JOURNAL_DIR).mkdir(exist_ok=True)

    def write_journal_step(self, step: int, rows: Sequence[Row]) -> None:
        """Appels du pas achevé ``step`` dans le journal du run, même sans appel : écrit sous
        un nom provisoire, renommé une fois complet (J101 (7)). Lève ``OutputError`` pour une
        ligne dont les clés diffèrent du schéma de ``llm_calls``."""
        path = journal_step_path(self.run_dir, step)
        schema = SCHEMAS[JOURNAL_TABLE]
        keys = frozenset(schema.names)
        for row in rows:
            check_row(path.name, keys, row)
        columns = {name: [row[name] for row in rows] for name in schema.names}
        path.parent.mkdir(exist_ok=True)
        partial = path.with_name(path.name + PARTIAL_SUFFIX)
        pq.write_table(pa.Table.from_pydict(columns, schema=schema), partial)
        os.replace(partial, path)

    def write_run_json(self, metadata: Mapping[str, Any]) -> None:
        text = json.dumps(metadata, ensure_ascii=False, indent=2)
        (self.run_dir / RUN_JSON).write_text(text + "\n", encoding="utf-8")
