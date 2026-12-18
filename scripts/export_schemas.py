"""Exporte le schéma JSON du langage d'actions (ODD v2 SM6) dans ``docs/schemas/``.

Le fichier est produit à partir du code (``family_abm.protocol.actions``) ; le test
``tests/unit/test_protocol_actions.py`` échoue s'il ne le suit plus. Usage :
``python scripts/export_schemas.py``.
"""

from pathlib import Path

from family_abm.protocol.actions import render_action_schema

TARGET = Path(__file__).resolve().parents[1] / "docs" / "schemas" / "actions.schema.json"


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render_action_schema(), encoding="utf-8", newline="\n")
    print(f"schéma écrit : {TARGET}")


if __name__ == "__main__":
    main()
