"""Règles dures 1 et 3 vérifiées par analyse statique de ``src/`` (J72 (6c) ; T-119, J77).

Règle 1 : un seul ``PersonAgent``, jamais de branchement sur le rôle.

- aucune classe ne dérive de ``PersonAgent``, ni sous un autre nom d'import, ni à l'exécution ;
- l'étiquette de rôle (D-01) ne fait que passer : un attribut ``role`` n'est lu que pour être
  transmis tel quel, en argument nommé ``role=`` ou en valeur de la clé ``"role"`` d'une ligne
  de sortie, et le nom ``role`` seulement dans ``role=role`` ou ``self.role = role`` ; aucun
  ``getattr(…, "role")`` ;
- hors de la classe ``RoleLabel`` et de la documentation, aucun de ses membres n'est nommé et
  aucune chaîne n'est égale à une étiquette de rôle : ni comparaison, ni clé, ni motif
  ``match`` sur un rôle ; ``RoleLabel`` n'est importé que là où l'étiquette est déclarée.

Règle 3 : aucun nombre du modèle ni texte de prompt dans ``src/``.

- un nombre autre que 0, 1 et −1, littéral (signe compris) ou écrit en texte dans ``Decimal``,
  ``float``, ``int`` ou ``Fraction``, doit figurer dans la liste blanche ``ALLOWED_NUMBERS``,
  avec son module, son nombre d'occurrences et la raison pour laquelle ce n'est pas un nombre
  du modèle ; une entrée qui ne sert plus, ou dont le compte change, fait échouer le test ;
- dans ``minds/`` et ``inference/``, hors documentation, aucun texte de plus de ``MAX_STRING``
  caractères ni sur plusieurs lignes (seule la chaîne ``"\\n"`` est admise) ; un texte est une
  chaîne, une f-string reconstituée (chaque valeur insérée comptée ``{}``), une concaténation
  de chaînes par ``+`` ou un ``join`` d'une liste de chaînes. Un texte de prompt vit dans
  ``config/prompts/``. Un prompt construit autrement (lecture de ``__doc__``, boucle) relève de
  la revue humaine.
"""

import ast
import importlib
import pkgutil
from collections import Counter
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path

import family_abm
from family_abm.agents.person import PersonAgent
from family_abm.core.types import NeedKind, RoleLabel

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "family_abm"
PROMPT_FREE = ("minds", "inference", "config/inference.py")  # où un prompt serait écrit en dur
MAX_STRING = 80  # au-delà, une chaîne est une phrase de prompt, pas un message ou une clé
TRIVIAL = frozenset({"0", "1", "-1", "0.0", "1.0", "-1.0"})  # neutre, unité, dernier élément
NUMBER_PARSERS = frozenset({"Decimal", "float", "int", "Fraction"})
REFLECTION = frozenset({"getattr", "setattr", "hasattr", "attrgetter"})
LABELS = frozenset(label.value for label in RoleLabel) - {kind.value for kind in NeedKind}
"""Étiquettes de rôle ; « other », qui est aussi un besoin (AUTRES), ne dit rien du rôle."""
ROLE_LABEL_IMPORTERS = frozenset({"agents/person.py", "config/schemas.py"})
"""Modules qui déclarent l'étiquette (personne, schéma du foyer stylisé), sans la lire."""

ALLOWED_NUMBERS: Mapping[tuple[str, str], tuple[int, str]] = {
    ("agents/household.py", "2"): (
        3,
        "nombre de tirages uniformes d'un flux par pas (début et fin d'un état : emploi, "
        "santé, transferts) : structure de l'algorithme, pas un paramètre",
    ),
    ("config/schemas.py", "20.0"): (
        1,
        "borne de validation de educ_years, fixée par l'ODD v1.0 §2.2 (0–20 ans d'études)",
    ),
    ("core/types.py", "12"): (1, "calendrier : mois par an"),
    ("core/types.py", "'0.01'"): (1, "quantum monétaire du Ledger, au centime (CLAUDE.md)"),
    ("core/types.py", "28"): (
        1,
        "précision décimale de la mesure NTA : celle de Python par défaut, rendue explicite "
        "(convention de calcul, J78)",
    ),
    ("core/types.py", "48"): (1, "format ULID des identifiants de run : bits de l'horodatage"),
    ("core/types.py", "10"): (1, "format ULID : octets aléatoires"),
    ("core/types.py", "26"): (1, "format ULID : longueur en caractères"),
    ("core/types.py", "5"): (1, "format ULID : bits par caractère"),
    ("core/types.py", "8"): (1, "bits par octet"),
    ("core/types.py", "1000000"): (1, "conversion des nanosecondes en millisecondes"),
    ("core/rng.py", "2"): (1, "borne des mots de la clé de dérivation de SeedSequence : 2³²"),
    ("core/rng.py", "32"): (1, "borne des mots de la clé de dérivation de SeedSequence : 2³²"),
    ("inference/client.py", "300"): (
        1,
        "longueur de l'extrait d'une réponse en erreur repris dans un message d'erreur (T-130)",
    ),
    ("io/parquet.py", "2"): (1, "indentation du JSON de run.json"),
    ("model/runner.py", "10"): (
        1,
        "délai en secondes des appels à git pour la provenance de run.json : outillage, pas un "
        "paramètre du modèle",
    ),
    ("nta/invariants.py", "'1e-9'"): (
        1,
        "tolérance relative ε des identités en flottant, fixée par l'ODD v1.0 SM13 (règle 5)",
    ),
    ("nta/invariants.py", "3"): (1, "compte des contrôles passés : I1, I2 et I7 par foyer"),
    ("nta/profiles.py", "30"): (
        1,
        "âges de normalisation des profils, 30–49 ans, fixés par l'ODD v1.0 SM14 (convention "
        "NTA) ; en configuration, la normalisation des patterns deviendrait un réglage",
    ),
    ("nta/profiles.py", "49"): (1, "idem"),
    ("protocol/actions.py", "2"): (1, "indentation du schéma JSON exporté"),
    ("protocol/plans.py", "2"): (1, "indentation du schéma JSON exporté"),
}
"""(module, nombre tel qu'écrit) → (occurrences, raison pour laquelle ce n'est pas un nombre
du modèle)."""


@cache
def _modules() -> tuple[tuple[str, ast.Module], ...]:
    return tuple(
        (path.relative_to(PACKAGE).as_posix(), ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(PACKAGE.rglob("*.py"))
    )


def _documentation(tree: ast.AST) -> set[int]:
    """Identités des chaînes de documentation : toute chaîne posée seule comme instruction
    (docstrings de module, de classe, de fonction, et celles qui suivent une constante)."""
    return {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }


def _parents(tree: ast.AST) -> dict[int, ast.AST]:
    return {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}


def _inside_class(tree: ast.AST, class_name: str) -> set[int]:
    """Identités des nœuds de la classe ``class_name`` (sa définition est permise)."""
    return {
        id(node)
        for cls in ast.walk(tree)
        if isinstance(cls, ast.ClassDef) and cls.name == class_name
        for node in ast.walk(cls)
    }


# --- règle 1


def _person_agent_subclasses(tree: ast.AST) -> Iterator[tuple[int, str]]:
    names = {"PersonAgent"} | {
        alias.asname
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name == "PersonAgent" and alias.asname
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                target = base.value if isinstance(base, ast.Subscript) else base
                if ast.unparse(target).split(".")[-1] in names:
                    yield node.lineno, node.name


def test_no_class_derives_from_person_agent() -> None:
    offenders = [
        (module, line, name)
        for module, tree in _modules()
        for line, name in _person_agent_subclasses(tree)
    ]
    assert offenders == [], "règle dure 1 : un seul PersonAgent ; varier le profil, pas la classe"


def test_no_subclass_of_person_agent_exists_at_run_time() -> None:
    for module in pkgutil.walk_packages(family_abm.__path__, "family_abm."):
        importlib.import_module(module.name)
    assert PersonAgent.__subclasses__() == []


def test_the_subclass_detector_sees_aliases_and_generics() -> None:
    source = (
        "from family_abm.agents.person import PersonAgent as Agent\n"
        "class A(PersonAgent): pass\n"
        "class B(Agent): pass\n"
        "class C(person.PersonAgent[int]): pass\n"
        "class D(Mind): pass\n"
    )
    assert [line for line, _ in _person_agent_subclasses(ast.parse(source))] == [2, 3, 4]


def _passed_through(node: ast.expr, parents: Mapping[int, ast.AST]) -> bool:
    """La lecture ne fait que transmettre l'étiquette : ``role=…`` dans un appel,
    ``{"role": …}`` dans une ligne de sortie, ou ``self.role = role``."""
    parent = parents.get(id(node))
    if isinstance(parent, ast.keyword):
        return parent.arg == "role"
    if isinstance(parent, ast.Dict):
        keys = [k for k, v in zip(parent.keys, parent.values, strict=True) if v is node]
        return bool(keys) and all(isinstance(k, ast.Constant) and k.value == "role" for k in keys)
    if isinstance(parent, ast.Assign) and parent.value is node:
        return all(
            isinstance(t, ast.Attribute) and t.attr == "role" and ast.unparse(t.value) == "self"
            for t in parent.targets
        )
    return False


def _role_reads(tree: ast.AST, module: str = "") -> Iterator[tuple[int, str]]:
    parents = _parents(tree)
    allowed = _inside_class(tree, "RoleLabel") | _documentation(tree)
    for node in ast.walk(tree):
        if id(node) in allowed:
            continue
        reads_role = (
            isinstance(node, ast.Attribute)
            and node.attr == "role"
            and isinstance(node.ctx, ast.Load)
        ) or (isinstance(node, ast.Name) and node.id == "role" and isinstance(node.ctx, ast.Load))
        if (
            reads_role
            and not _passed_through(node, parents)
            or (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "RoleLabel"
            )
        ):
            yield node.lineno, ast.unparse(node)
        elif isinstance(node, ast.Constant) and node.value in LABELS:
            yield node.lineno, repr(node.value)
        elif (
            isinstance(node, ast.Call)
            and ast.unparse(node.func).split(".")[-1] in REFLECTION
            and any(isinstance(a, ast.Constant) and a.value == "role" for a in node.args)
        ) or (
            isinstance(node, ast.ImportFrom)
            and any(alias.name == "RoleLabel" for alias in node.names)
            and module not in ROLE_LABEL_IMPORTERS
        ):
            yield node.lineno, ast.unparse(node)


def test_no_logic_reads_the_role() -> None:
    """D-01, règle 1 : l'hétérogénéité vient du profil d'échafaudage, des dotations et du statut."""
    offenders = [
        (module, line, code)
        for module, tree in _modules()
        if module != "core/types.py"  # définition de RoleLabel, examinée par le test suivant
        for line, code in _role_reads(tree, module)
    ]
    assert offenders == [], "règle dure 1 : lire le profil, les dotations ou le statut, pas le rôle"


def test_the_role_label_module_only_defines_the_labels() -> None:
    (tree,) = [tree for module, tree in _modules() if module == "core/types.py"]
    found = [(line, code) for line, code in _role_reads(tree, "core/types.py")]
    assert found == []


def test_the_role_detector_sees_comparisons_keys_relays_and_reflection() -> None:
    source = (
        "if person.role == 'father': pass\n"  # 1
        "weights[member.role]\n"  # 2
        "RoleLabel.MOTHER\n"  # 3
        "x = 'child' in labels\n"  # 4
        "match label:\n"
        "    case 'adolescent': pass\n"  # 6
        "PersonAgent(role=member.role)\n"
        "row = {'role': person.role}\n"
        "table = {member.role: 1.0}\n"  # 9
        "def f(role): return TABLE[role]\n"  # 10
        "class P:\n"
        "    def __init__(self, role): self.role = role\n"
        "g(role=role)\n"
        "ELDERS = ('eldest', 'other')\n"  # 14
        "getattr(person, 'role')\n"  # 15
        "from family_abm.core.types import RoleLabel as R\n"  # 16
    )
    found = sorted({line for line, _ in _role_reads(ast.parse(source), "world/x.py")})
    assert found == [1, 2, 3, 4, 6, 9, 10, 14, 15, 16]


# --- règle 3


def _numbers(tree: ast.AST) -> Iterator[tuple[int, str]]:
    """Nombres tels qu'écrits : littéraux (signe compris), et textes passés à un constructeur
    de nombre (``Decimal("0.01")``)."""
    parents = _parents(tree)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, (int, float, complex))
            and not isinstance(node.value, bool)
        ):
            parent = parents.get(id(node))
            negative = isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.USub)
            written = repr(-node.value if negative else node.value)
            if written not in TRIVIAL:
                yield node.lineno, written
        if (
            isinstance(node, ast.Call)
            and ast.unparse(node.func).split(".")[-1] in NUMBER_PARSERS
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
            and node.args[0].value.strip() not in TRIVIAL
        ):
            yield node.lineno, repr(node.args[0].value)


def test_every_number_outside_zero_and_one_is_whitelisted() -> None:
    lines: dict[tuple[str, str], list[int]] = {}
    for module, tree in _modules():
        for line, written in _numbers(tree):
            lines.setdefault((module, written), []).append(line)
    found = Counter({key: len(at) for key, at in lines.items()})
    allowed = Counter({key: count for key, (count, _) in ALLOWED_NUMBERS.items()})
    unlisted = {key: lines[key] for key in found if found[key] != allowed.get(key, 0)}
    stale = sorted(key for key in allowed if key not in found)
    assert unlisted == {}, (
        "nombre du modèle écrit en dur, ou compte changé : le mettre en configuration, ou "
        "mettre à jour ALLOWED_NUMBERS avec sa raison"
    )
    assert stale == [], "entrée de la liste blanche qui ne sert plus"


def test_the_whitelist_says_why() -> None:
    assert all(count > 0 and reason.strip() for count, reason in ALLOWED_NUMBERS.values())


def test_the_number_detector_sees_signs_texts_and_complexes() -> None:
    source = (
        "a = 0\nb = 1.0\nc = 0.85\nd = -2\ne = True\nf = x[3]\n"
        "g = Decimal('0.01')\nh = Decimal('1')\ni = 2j\nj = x[-1]\n"
    )
    assert sorted(_numbers(ast.parse(source))) == [
        (3, "0.85"),
        (4, "-2"),
        (6, "3"),
        (7, "'0.01'"),
        (9, "2j"),
    ]


def _text(node: ast.AST) -> str | None:
    """Texte que produit ``node`` s'il est fait de chaînes écrites : chaîne, f-string (chaque
    valeur insérée comptée ``{}``), concaténation par ``+`` ou ``join`` d'une liste de chaînes."""
    match node:
        case ast.Constant(value=str() as value):
            return value
        case ast.JoinedStr(values=parts):
            return "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in parts)
        case ast.BinOp(left=left, op=ast.Add(), right=right):
            texts = (_text(left), _text(right))
            return None if None in texts else "".join(t for t in texts if t is not None)
        case ast.Call(
            func=ast.Attribute(value=separator, attr="join"),
            args=[ast.List() | ast.Tuple() as items],
        ):
            sep = _text(separator)
            parts = [_text(item) for item in items.elts]
            if sep is None or any(p is None for p in parts):
                return None
            return sep.join(p for p in parts if p is not None)
        case _:
            return None


def _long_strings(tree: ast.AST) -> Iterator[tuple[int, str]]:
    documentation = _documentation(tree)
    for node in ast.walk(tree):
        if id(node) in documentation:
            continue
        text = _text(node)
        if text is None:
            continue
        if len(text) > MAX_STRING or ("\n" in text and text != "\n"):
            yield node.lineno, text[:40]


def test_no_prompt_text_is_written_in_the_minds_or_the_inference() -> None:
    offenders = [
        (module, line, start)
        for module, tree in _modules()
        if any(module == place or module.startswith(f"{place}/") for place in PROMPT_FREE)
        for line, start in _long_strings(tree)
    ]
    assert offenders == [], "règle dure 3 : un texte de prompt va dans config/prompts/"


def test_only_the_inference_client_calls_the_journal() -> None:
    """Règle dure 15 : tout appel au modèle de langage passe par ``inference/client.py``, seul
    module qui nomme ``complete``, la méthode du journal qui envoie une requête (J98)."""
    offenders = [
        (module, node.lineno)
        for module, tree in _modules()
        if module != "inference/client.py"
        for node in ast.walk(tree)
        if (isinstance(node, ast.Attribute) and node.attr == "complete")
        or (isinstance(node, ast.Constant) and node.value == "complete")
    ]
    assert offenders == [], "règle dure 15 : un appel au modèle passe par inference/client.py"


def test_the_prompt_detector_sees_long_multiline_templated_and_assembled_texts() -> None:
    sentence = "Tu es le chef d'un foyer sénégalais de six personnes ; ce mois-ci, tu répartis "
    halves = ("a" * 45, "b" * 45)
    source = (
        '"""Documentation longue, ' + "x" * 100 + '"""\n'  # 1 : documentation, admise
        f"PROMPT = {sentence + 'le revenu'!r}\n"  # 2
        "TEMPLATE = 'Situation :\\n'\n"  # 3 : une ligne de gabarit
        "message = f'refus au pas {step}'\n"  # 4 : court, admis
        "ASK = f'Revenu : {income}\\nDépenses : {spending}'\n"  # 5
        "LONG = f'" + "y" * 40 + "{a}" + "z" * 40 + "'\n"  # 6 : 82 caractères avec {}
        f"SUM = {halves[0]!r} + {halves[1]!r}\n"  # 7
        f"JOINED = ' '.join([{halves[0]!r}, {halves[1]!r}])\n"  # 8
        "NEWLINE = '\\n'\n"  # 9 : admis
    )
    found = sorted({line for line, _ in _long_strings(ast.parse(source))})
    assert found == [2, 3, 5, 6, 7, 8]
