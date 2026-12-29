"""Règles dures 2 et 7 : un seul point polymorphe, et le monde ne lit pas l'état d'un esprit
(ODD v2 SM13, SM21 ; J70 ; T-113).

Analyse statique du paquet :

- la seule classe abstraite de ``src/`` est ``Mind`` (``minds/mind.py``) ; toute classe qui
  définit ``deliberate`` en hérite directement, et aucune classe ne dérive d'un esprit concret :
  aucun autre point de variation (règle 2) ;
- hors des esprits (``minds``, ``baseline``), un esprit n'est atteint que par ``deliberate`` :
  toute lecture de ``x.mind`` doit être suivie de ``.deliberate`` (ce qui écarte les alias,
  ``getattr`` et ``vars``), et aucun ``getattr(…, "mind")`` (règle 7). Les contrats d'import
  (C6, C10) interdisent en plus au monde et aux agents d'importer le témoin ;
- hors des esprits, seul le cycle de délibération (``model/deliberation.py``) fait délibérer un
  esprit : ni le foyer, ni le reste du modèle (T-128, J84), ni l'inférence, que ``LLMMind``
  appelle et qui ne connaît pas les esprits (J95 (1), J96) ;
- nulle part, ``__self__`` n'est lu : la méthode ``deliberate`` que porte une requête ne sert
  pas à remonter à l'esprit ;
- les plans ne viennent que de ``Mind.deliberate`` : le modèle résout par ``resolve_together``,
  et aucun appel de ``src/`` ne lui passe d'autre résolveur (J84, J96) ;
- le témoin ne tire rien au hasard : ``baseline/`` n'importe ni ``numpy``, ni ``random``, ni les
  flux de tirage, ni la présentation des options, que le monde lui remet déjà faite (J88) ;
- parmi les esprits, seul ``minds/llm_mind.py`` importe l'inférence (règle dure 15 ; J99) : les
  contrats C11, C12, C21 et C24 le tiennent module par module, ce test vaut aussi pour les
  modules à venir.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "family_abm"
INTERFACE = ("minds/mind.py", "Mind")
DELIBERATION_CYCLE = "model/deliberation.py"
MODEL = "model/family_model.py"
ABSTRACT_BASES = frozenset({"ABC", "ABCMeta", "Protocol"})
MIND_OWNERS = frozenset({"minds", "baseline"})  # paquets des esprits
INFERENCE = "family_abm.inference"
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


def _deliberate_reads(tree: ast.Module) -> Iterator[int]:
    """Lignes où l'attribut ``deliberate`` est lu, par un appel, un alias ou ``getattr``."""
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "deliberate"
            and isinstance(node.ctx, ast.Load)
        ) or (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in REFLECTION
            and any(isinstance(a, ast.Constant) and a.value == "deliberate" for a in node.args)
        ):
            yield node.lineno


def test_only_the_deliberation_cycle_makes_a_mind_deliberate() -> None:
    callers = {
        module
        for module, tree in _modules()
        if module.split("/")[0] not in MIND_OWNERS and any(True for _ in _deliberate_reads(tree))
    }
    assert callers == {DELIBERATION_CYCLE}


def _self_reads(tree: ast.Module) -> Iterator[int]:
    """Lignes qui remontent d'une méthode liée à son objet (``__self__``)."""
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and node.attr == "__self__") or (
            isinstance(node, ast.Constant) and node.value == "__self__"
        ):
            yield node.lineno


def _resolver_arguments(tree: ast.Module) -> Iterator[int]:
    """Lignes où un appel passe un résolveur (argument ``resolver=``)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and any(kw.arg == "resolver" for kw in node.keywords):
            yield node.lineno


def _default_resolver() -> str:
    """Valeur par défaut du paramètre ``resolver`` de ``FamilyModel.__init__``, telle qu'écrite."""
    tree = dict(_modules())[MODEL]
    model = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FamilyModel")
    init = next(n for n in model.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    arguments = init.args
    defaults = dict(zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True))
    default = next(value for arg, value in defaults.items() if arg.arg == "resolver")
    return ast.unparse(default) if default is not None else ""


def test_plans_only_come_from_the_common_resolver() -> None:
    """Le paramètre ``resolver`` du modèle sert aux tests ; dans ``src/``, aucun appel ne le
    passe, et le modèle résout par ``resolve_together``, qui ne fait que lancer les
    ``deliberate`` des requêtes (J84, J96)."""
    offenders = [
        (module, line) for module, tree in _modules() for line in _resolver_arguments(tree)
    ]
    assert offenders == []
    assert _default_resolver() == "resolve_together"
    assert sorted(_resolver_arguments(ast.parse("f(resolver=r)\nf(r)\n"))) == [1]


def test_no_code_climbs_from_deliberate_back_to_its_mind() -> None:
    offenders = [(module, line) for module, tree in _modules() for line in _self_reads(tree)]
    assert offenders == []
    source = "request.deliberate.__self__\ngetattr(ask, '__self__')\nself.mind\n"
    assert sorted(_self_reads(ast.parse(source))) == [1, 2]


def test_the_deliberate_detector_sees_calls_aliases_and_reflection() -> None:
    source = (
        "person.mind.deliberate(situation)\n"
        "ask = person.mind.deliberate\n"
        "getattr(mind, 'deliberate')\n"
        "'deliberate'\n"
        "deliberate(situation)\n"
    )
    assert sorted(_deliberate_reads(ast.parse(source))) == [1, 2, 3]


WITNESS = "baseline"
DRAWING = ("numpy", "random", "family_abm.core.rng", "family_abm.world.presentation")


def _imports(tree: ast.Module) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            yield node.module
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def test_the_witness_draws_nothing() -> None:
    """J88 : l'ordre et la longueur de la liste examinée viennent du monde ; le témoin ne tire
    rien et ne lit pas le calendrier d'échafaudage (``cognition``)."""
    forbidden = (*DRAWING, "family_abm.cognition")
    found = [
        (module, name)
        for module, tree in _modules()
        if module.split("/")[0] == WITNESS
        for name in _imports(tree)
        if any(name == f or name.startswith(f + ".") for f in forbidden)
    ]
    assert found == []
    assert list(_imports(ast.parse("import numpy as np\nfrom family_abm.core import rng\n"))) == [
        "numpy",
        "family_abm.core",
        "family_abm.core.rng",
    ]


def test_among_the_minds_only_llm_mind_imports_the_inference() -> None:
    reaching = {
        module
        for module, tree in _modules()
        if module.split("/")[0] == "minds"
        and any(name == INFERENCE or name.startswith(INFERENCE + ".") for name in _imports(tree))
    }
    assert reaching == {"minds/llm_mind.py"}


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
