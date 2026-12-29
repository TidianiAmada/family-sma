"""Jeu de données du code pour le noyau Kaggle (T-130 ; ``kaggle/README.md``).

Écrit dans ``<répertoire>`` l'archive git du commit courant (``family-sma.tar.gz`` : seuls les
fichiers commités, donc sans ``.env`` ni sorties), son identifiant (``COMMIT``) et les
métadonnées du jeu de données privé (``dataset-metadata.json``, licence ``other`` : Kaggle
refuse ``copyright-authors``, retour de T-129). Refuse un arbre de travail modifié sous ``src/``,
``config/`` ou ``kaggle/`` : l'archive ne porterait pas ce qu'on croit lancer.

usage : python kaggle/bundle.py <répertoire> --username <compte Kaggle>
"""

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "family-sma.tar.gz"
WATCHED = ("src", "config", "kaggle", "pyproject.toml", "uv.lock")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def bundle(directory: Path, username: str) -> str:
    """Écrit le jeu de données dans ``directory`` et rend le commit archivé."""
    changed = git("status", "--porcelain", "--", *WATCHED)
    if changed:
        raise SystemExit(f"arbre de travail modifié, à commiter d'abord :\n{changed}")
    commit = git("rev-parse", "HEAD")
    directory.mkdir(parents=True, exist_ok=True)
    git("archive", "--format=tar.gz", "-o", str(directory / ARCHIVE), commit)
    (directory / "COMMIT").write_text(commit + "\n", encoding="utf-8", newline="\n")
    template = (ROOT / "kaggle" / "dataset-metadata.template.json").read_text(encoding="utf-8")
    metadata = json.loads(template.replace("{username}", username))
    (directory / "dataset-metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return commit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--username", required=True)
    args = parser.parse_args()
    print(f"commit archivé : {bundle(args.directory, args.username)}")


if __name__ == "__main__":
    main()
