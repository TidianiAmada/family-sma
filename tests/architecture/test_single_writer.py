"""Écrivain unique du Ledger (règle dure 4 ; ODD v2 SM6.2, T-112).

Seul ``world/executor.py`` écrit au Ledger : les esprits émettent des actions typées et
l'exécuteur les traduit en écritures, de même que les processus du monde (ouverture,
encaissement, revenus acquis, pensions, transferts, clôture financière).

Deux contrôles complémentaires :

- **statique** : dans l'arbre syntaxique de chaque module de ``src/family_abm`` autre que
  l'exécuteur et le Ledger, aucune référence à un attribut ``post`` (appelé ou non, ce qui
  couvre ``partial(ledger.post, …)`` et les alias), aucun ``getattr(…, "post")``, aucun accès
  aux stocks internes du Ledger. Un ``.post`` sans rapport avec le Ledger est exclu par une
  liste explicite, au compte près (``HTTP_POSTS`` : le transport HTTP de T-130) ;
- **dynamique** : pendant quelques mois du run de référence, chaque appel de ``Ledger.post``
  vient du module de l'exécuteur.
"""

import ast
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from family_abm.config.schemas import SimulationConfig
from family_abm.model.family_model import FamilyModel
from family_abm.world.ledger import Ledger

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "family_abm"
WRITER = PACKAGE / "world" / "executor.py"
LEDGER = PACKAGE / "world" / "ledger.py"
LEDGER_INTERNALS = frozenset({"_entries", "_by_step", "_balances"})
HTTP_POSTS: dict[str, tuple[int, str]] = {
    "inference/client.py": (1, "POST /v1/chat/completions du transport HTTP (T-130, J101)"),
}
"""``.post`` sans rapport avec le Ledger, par module : compte exact et raison."""
WRITER_MODULE = "family_abm.world.executor"


def _writes(path: Path) -> Iterator[tuple[int, str]]:
    """Références qui permettraient d'écrire au Ledger hors de l'exécuteur."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "post":
            yield node.lineno, ".post"
        elif isinstance(node, ast.Attribute) and node.attr in LEDGER_INTERNALS:
            yield node.lineno, node.attr
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"getattr", "setattr"}
            and any(isinstance(a, ast.Constant) and a.value == "post" for a in node.args)
        ):
            yield node.lineno, f'{node.func.id}(…, "post")'


def test_package_is_found() -> None:
    assert WRITER.is_file() and LEDGER.is_file()


def _unexcused(path: Path) -> list[tuple[int, str]]:
    """Écritures possibles de ``path``, moins ses ``.post`` HTTP, s'ils sont au compte exact
    de ``HTTP_POSTS``."""
    found = list(_writes(path))
    relative = path.relative_to(PACKAGE).as_posix()
    posts = [write for write in found if write[1] == ".post"]
    if relative in HTTP_POSTS and len(posts) == HTTP_POSTS[relative][0]:
        return [write for write in found if write[1] != ".post"]
    return found


def test_no_module_but_the_executor_writes_to_the_ledger() -> None:
    offenders = {
        str(path.relative_to(PACKAGE)): found
        for path in sorted(PACKAGE.rglob("*.py"))
        if path not in {WRITER, LEDGER} and (found := _unexcused(path))
    }
    assert offenders == {}, f"écritures possibles hors de world/executor.py : {offenders}"


def test_every_excused_http_post_is_still_there() -> None:
    for relative, (count, _) in HTTP_POSTS.items():
        posts = [write for write in _writes(PACKAGE / relative) if write[1] == ".post"]
        assert len(posts) == count, f"{relative} : {len(posts)} .post au lieu de {count}"


def test_the_static_scan_sees_the_executor_writes() -> None:
    """Garde-fou du test lui-même : la détection voit bien les écritures de l'exécuteur."""
    assert any(kind == ".post" for _, kind in _writes(WRITER))


def test_every_post_of_a_run_comes_from_the_executor(
    baseline_config: SimulationConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    callers: set[str] = set()
    original = Ledger.post

    def spy(self: Ledger, *args: Any, **kwargs: Any) -> Any:
        callers.add(sys._getframe(1).f_globals["__name__"])
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Ledger, "post", spy)
    FamilyModel(baseline_config.model_copy(update={"horizon_months": 13})).run()
    assert callers == {WRITER_MODULE}
