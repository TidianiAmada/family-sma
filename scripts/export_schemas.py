"""Exporte les schémas JSON du protocole (ODD v2 SM6.1, SM16) dans ``docs/schemas/``.

Les fichiers sont produits à partir du code (``family_abm.protocol``) : langage d'actions
(``actions.schema.json``) et plans compilés (``plans.schema.json``). Les tests
``tests/unit/test_protocol_actions.py`` et ``test_protocol_plans.py`` échouent s'ils ne le
suivent plus. Usage : ``python scripts/export_schemas.py``.
"""

from collections.abc import Callable
from pathlib import Path

from family_abm.protocol.actions import render_action_schema
from family_abm.protocol.plans import render_plan_schema

TARGETS: dict[str, Callable[[], str]] = {
    "actions.schema.json": render_action_schema,
    "plans.schema.json": render_plan_schema,
}
DIRECTORY = Path(__file__).resolve().parents[1] / "docs" / "schemas"


def main() -> None:
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, render in TARGETS.items():
        target = DIRECTORY / name
        target.write_text(render(), encoding="utf-8", newline="\n")
        print(f"schéma écrit : {target}")


if __name__ == "__main__":
    main()
