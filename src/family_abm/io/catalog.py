"""Catalogue DuckDB des runs : une vue par table, sur les fichiers de tous les runs (04 §1).

Les vues lisent ``runs/*/<table>.parquet`` (et ``runs/*/run.json`` pour la vue ``runs``) ;
une table absente de tous les runs (collecte désactivée) n'a pas de vue. Le catalogue ne
copie aucune donnée : il suffit de le reconstruire quand des runs s'ajoutent. Les vues
gardent des chemins absolus : déplacer les résultats demande de reconstruire le catalogue.
"""

from pathlib import Path

import duckdb

from family_abm.io.parquet import RUN_JSON, RUNS_DIR, SCHEMAS

CATALOG_FILE = "catalog.duckdb"


def _literal(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


def attach_views(connection: duckdb.DuckDBPyConnection, results_dir: Path) -> list[str]:
    """Crée ou remplace les vues sur ``results_dir`` ; rend les noms des vues créées."""
    runs = results_dir / RUNS_DIR
    views: list[str] = []
    if any(runs.glob(f"*/{RUN_JSON}")):
        source = _literal(runs / "*" / RUN_JSON)
        connection.execute(
            f"CREATE OR REPLACE VIEW runs AS "
            f"SELECT * FROM read_json_auto({source}, union_by_name = true)"
        )
        views.append("runs")
    for table in SCHEMAS:
        if not any(runs.glob(f"*/{table}.parquet")):
            continue
        source = _literal(runs / "*" / f"{table}.parquet")
        connection.execute(
            f"CREATE OR REPLACE VIEW {table} AS "
            f"SELECT * FROM read_parquet({source}, union_by_name = true, hive_partitioning = false)"
        )
        views.append(table)
    return views


def build_catalog(results_dir: Path, db_path: Path | None = None) -> Path:
    """Écrit le catalogue ``catalog.duckdb`` (par défaut à côté de ``results_dir``)."""
    target = db_path if db_path is not None else results_dir.parent / CATALOG_FILE
    with duckdb.connect(str(target)) as connection:
        attach_views(connection, results_dir.resolve())
    return target


def connect(results_dir: Path) -> duckdb.DuckDBPyConnection:
    """Connexion en mémoire avec les vues du catalogue, pour une lecture ponctuelle."""
    connection = duckdb.connect()
    attach_views(connection, results_dir.resolve())
    return connection
