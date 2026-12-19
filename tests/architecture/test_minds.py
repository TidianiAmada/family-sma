"""Règles dures 2 et 7 : un seul point polymorphe, et le monde ne lit pas l'état d'un esprit
(ODD v2 SM13, SM21 ; J70 ; T-113).

Analyse statique du paquet :

- la seule classe abstraite de ``src/`` est ``Mind`` (``minds/mind.py``) ; toute classe qui
  définit ``deliberate`` en hérite directement, et aucune classe ne dérive d'un esprit concret :
  aucun autre point de variation (règle 2) ;
- hors des esprits (``minds``, ``baseline``, puis ``inference``), un esprit n'est atteint que
  par ``deliberate`` : toute lecture de ``x.mind`` doit être suivie de ``.deliberate`` (ce qui
  écarte les alias, ``getattr`` et ``vars``), et aucun ``getattr(…, "mind")`` (règle 7). Les
  contrats d'import (C6, C10) interdisent en plus au monde et aux agents d'importer le témoin.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "family_abm"
INTERFACE = ("minds/mind.py", "Mind")
ABSTRACT_BASES = frozenset({"ABC", "ABCMeta", "Protocol"})
MIND_OWNERS = frozenset({"minds", "baseline", "inference"})  # paquets des esprits
REFLECTION = frozenset({"getattr", "setattr", "delattr", "hasattr"})
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _modules() -> Iterator[tuple[str, ast.Module]]:
    for path in sorted(PACKAGE.rglob("*.py")):
        relative = path.relative_to(PACKAGE).as_posix()
        yield relative, ast.parse(path.read_text(encoding="utf-8"), filename=relative)


def _classes() -> Iterator[tuple[str, ast.ClassDef]]:
    for module, tree in _modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                yield module, node


def _name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _name(node.value)
    return ""


def _is_abstract(cls: ast.ClassDef) -> bool:
    if any(_name(base) in ABSTRACT_BASES for base in cls.bases):
        return True
    if any(_name(kw.value) == "ABCMeta" for kw in cls.keywords if kw.arg == "metaclass"):
        return True
    return any(
        isinstance(item, FUNCTIONS)
        and any(_name(d) == "abstractmethod" for d in item.decorator_list)
        for item in cls.body
    )


def _defines_deliberate(cls: ast.ClassDef) -> bool:
    return any(isinstance(item, FUNCTIONS) and item.name == "deliberate" for item in cls.body)


def test_mind_is_the_only_abstract_class() -> None:
    found = [(module, cls.name) for module, cls in _classes() if _is_abstract(cls)]
    assert found == [INTERFACE]


def test_every_deliberate_implements_mind() -> None:
    offenders = [
        (module, cls.name)
        for module, cls in _classes()
        if (module, cls.name) != INTERFACE
        and _defines_deliberate(cls)
        and "Mind" not in {_name(base) for base in cls.bases}
    ]
    assert offenders == []


def test_no_class_derives_from_a_concrete_mind() -> None:
    """Une sous-classe du témoin qui redéfinirait ses méthodes internes serait un second point
    de variation (règle 2) ; ``RuleMind`` est aussi marqué ``@final`` pour mypy."""
    concrete = {
        cls.name
        for _, cls in _classes()
        if "Mind" in {_name(base) for base in cls.bases} and not _is_abstract(cls)
    }
    offenders = [
        (module, cls.name)
        for module, cls in _classes()
        if concrete & {_name(base) for base in cls.bases}
    ]
    assert concrete and offenders == []


def _mind_reads(tree: ast.Module) -> Iterator[tuple[int, str]]:
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "mind"
            and isinstance(node.ctx, ast.Load)
        ):
            parent = parents.get(node)
            if not (isinstance(parent, ast.Attribute) and parent.attr == "deliberate"):
                yield node.lineno, ast.unparse(parent if parent is not None else node)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in REFLECTION
            and any(isinstance(a, ast.Constant) and a.value == "mind" for a in node.args)
        ):
            yield node.lineno, ast.unparse(node)


def test_outside_the_minds_a_mind_is_only_asked_to_deliberate() -> None:
    offenders = [
        (module, line, code)
        for module, tree in _modules()
        if module.split("/")[0] not in MIND_OWNERS
        for line, code in _mind_reads(tree)
    ]
    assert offenders == []


def test_the_detector_sees_aliases_and_reflection() -> None:
    source = (
        "m = person.mind\n"
        "getattr(person.mind, 'journal')\n"
        "vars(person.mind)\n"
        "getattr(person, 'mind')\n"
        "person.mind.journal\n"
        "person.mind.deliberate(situation)\n"
        "self.mind = mind\n"
    )
    found = sorted(line for line, _ in _mind_reads(ast.parse(source)))
    assert found == [1, 2, 3, 4, 5]
