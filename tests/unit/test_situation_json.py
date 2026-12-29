"""Sérialisation canonique des situations (ODD v2 SM13 ; T-127, J86).

Critères d'acceptation :
- même situation, mêmes octets : quels que soient l'ordre des mappings, la graphie des montants
  et le hachage des chaînes (``PYTHONHASHSEED``), pour les situations d'un run entier ;
- rien n'est perdu et rien n'est ajouté : le texte porte le domaine et tous les champs ;
- le texte est du JSON strict, montants en texte et flottants non finis en texte ;
- une valeur d'un type non prévu est refusée, avec son chemin.
"""

import json
import math
import os
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass, replace
from decimal import Decimal
from enum import Enum
from pathlib import Path

import pytest
from pydantic import BaseModel
from tests.conftest import CONFIG_DIR

from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import DecisionError
from family_abm.core.types import DecisionDomain, NeedKind
from family_abm.minds.mind import AllocationSituation, CareSituation, DemandSituation, Situation
from family_abm.minds.situation_json import to_canonical_json
from family_abm.model.deliberation import DeliberationRequest, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.plans import Plan

STEPS = 12  # une année simulée : les quatre domaines y délibèrent


@pytest.fixture(scope="module")
def situations(baseline_config: SimulationConfig) -> list[Situation]:
    """Les situations remises aux esprits pendant la première année du run de référence."""
    seen: list[Situation] = []

    async def resolver(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        seen.extend(request.situation for request in requests)
        return await resolve_together(requests)

    with FamilyModel(baseline_config, resolver=resolver) as model:  # fixture de module (J96)
        for _ in range(STEPS):
            model.step()
    assert {s.domain for s in seen} == set(DOMAINS)
    return seen


DOMAINS = (
    DecisionDomain.TIME_USE,
    DecisionDomain.DEMAND,
    DecisionDomain.CARE,
    DecisionDomain.ALLOCATION,
    DecisionDomain.ENROLLMENT,
)


def _first[S: Situation](situations: list[Situation], kind: type[S]) -> S:
    return next(s for s in situations if isinstance(s, kind))


def _refuse_constant(name: str) -> object:
    raise AssertionError(f"JSON non strict : {name}")


def _matches(value: object, read: object, path: str = "") -> None:
    """``read``, relu du JSON, porte exactement ``value`` : contrôle indépendant du module
    testé, champ par champ."""
    if isinstance(value, BaseModel):
        value = {name: getattr(value, name) for name in type(value).model_fields}
    elif is_dataclass(value):
        value = {field.name: getattr(value, field.name) for field in fields(value)}
    if isinstance(value, Mapping):
        assert isinstance(read, dict), path
        plain = {key.value if isinstance(key, Enum) else key: v for key, v in value.items()}
        assert plain.keys() == read.keys(), path
        for key, item in plain.items():
            _matches(item, read[key], f"{path}/{key}")
    elif isinstance(value, frozenset):
        assert read == sorted(value), path
    elif isinstance(value, tuple):
        assert isinstance(read, list) and len(read) == len(value), path
        for index, item in enumerate(value):
            _matches(item, read[index], f"{path}/{index}")
    elif isinstance(value, Decimal):
        assert isinstance(read, str) and Decimal(read) == value, path
    elif isinstance(value, Enum):
        assert read == value.value, path
    elif isinstance(value, float) and not math.isfinite(value):
        assert read == repr(value), path
    else:
        assert read == value and isinstance(read, bool) == isinstance(value, bool), path


def test_nothing_is_lost_and_nothing_is_added(situations: list[Situation]) -> None:
    """Le JSON strict relu porte le domaine et tous les champs de la situation, avec leurs
    valeurs, et rien d'autre."""
    for situation in situations:
        read = json.loads(to_canonical_json(situation), parse_constant=_refuse_constant)
        assert read.pop("domain") == situation.domain.value
        _matches(situation, read)


def test_the_text_is_canonical(situations: list[Situation]) -> None:
    """Clés triées à tous les niveaux, sans espace, sur une ligne : relire puis réécrire sous la
    même convention redonne les mêmes octets."""
    for situation in situations:
        text = to_canonical_json(situation)
        again = json.dumps(
            json.loads(text), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        assert text == again
        assert "\n" not in text


def _reversed(values: Mapping[NeedKind, Decimal]) -> dict[NeedKind, Decimal]:
    return dict(reversed(list(values.items())))


def test_equal_situations_give_the_same_bytes(situations: list[Situation]) -> None:
    """Ni l'ordre d'insertion d'un mapping, ni la graphie d'un montant ou d'un zéro ne changent
    le texte de deux situations égales."""
    situation = _first(situations, DemandSituation)
    percept = situation.percept
    twin = replace(
        situation,
        percept=replace(
            percept,
            requirements={
                need: amount.normalize() for need, amount in _reversed(percept.requirements).items()
            },
            purse=percept.purse + Decimal("0.000"),
        ),
    )
    assert twin == situation
    assert to_canonical_json(twin) == to_canonical_json(situation)
    zeros = [Decimal(0), Decimal("0.00"), Decimal("-0.00"), Decimal("0E+3")]
    texts = {
        to_canonical_json(replace(situation, percept=replace(percept, purse=zero, severity=sign)))
        for zero in zeros
        for sign in (0.0, -0.0)
    }
    assert len(texts) == 1


def test_an_integer_and_an_equal_float_are_written_alike(situations: list[Situation]) -> None:
    """Un champ flottant peut recevoir un entier : les deux situations sont égales."""
    situation = _first(situations, DemandSituation)
    texts = {
        to_canonical_json(replace(situation, percept=replace(situation.percept, severity=one)))
        for one in (1, 1.0)
    }
    assert len(texts) == 1 and '"severity":1,' in texts.pop()


@pytest.mark.parametrize("amount", ["1.234", "1.2340", "NaN", "Infinity", "1E+30"])
def test_an_amount_finer_than_a_cent_is_refused(situations: list[Situation], amount: str) -> None:
    """Rien n'est arrondi en silence : le quantum du Ledger est le centime."""
    situation = _first(situations, DemandSituation)
    broken = replace(situation, percept=replace(situation.percept, purse=Decimal(amount)))
    with pytest.raises(DecisionError, match=re.escape(f"montant {amount} en /percept/purse")):
        to_canonical_json(broken)


def test_a_difference_changes_the_bytes(situations: list[Situation]) -> None:
    """Un centime, le dernier bit d'un flottant ou l'ordre d'un n-uplet se voient."""
    demand = _first(situations, DemandSituation)
    percept = demand.percept
    changed = [
        replace(demand, percept=replace(percept, purse=percept.purse + Decimal("0.01"))),
        replace(demand, percept=replace(percept, health=math.nextafter(percept.health, 0.0))),
    ]
    care = _first(situations, CareSituation)
    turned = replace(care, menu=replace(care.menu, entries=care.menu.entries[::-1]))
    assert to_canonical_json(turned) != to_canonical_json(care)
    assert all(to_canonical_json(other) != to_canonical_json(demand) for other in changed)


def test_amounts_and_infinite_ratios_are_written_as_text(situations: list[Situation]) -> None:
    """Montants au centime, sans exposant ; une dette sans revenu en face, infinie, en texte
    (J85, J76 (4))."""
    situation = _first(situations, AllocationSituation)
    option = situation.outlooks[0]
    month = replace(option.months[0], debt_to_income=math.inf)
    endless = replace(situation, outlooks=(replace(option, months=(month,)),))
    read = json.loads(to_canonical_json(endless), parse_constant=_refuse_constant)
    assert read["outlooks"][0]["months"][0]["debt_to_income"] == "inf"
    big = replace(situation, view=replace(situation.view, income=Decimal("1.5E+5")))
    assert json.loads(to_canonical_json(big))["view"]["income"] == "150000.00"


def test_an_unexpected_type_is_refused_with_its_path(situations: list[Situation]) -> None:
    situation = _first(situations, DemandSituation)
    broken = replace(situation, percept=replace(situation.percept, status=object()))  # type: ignore[arg-type]
    with pytest.raises(DecisionError, match=r"object en /percept/status"):
        to_canonical_json(broken)
    keyed = replace(situation, percept=replace(situation.percept, requirements={1: Decimal(0)}))  # type: ignore[dict-item]
    with pytest.raises(DecisionError, match=r"clé 1 en /percept/requirements"):
        to_canonical_json(keyed)


HASH_SEEDS = ("0", "1", "4242")
DIGEST = """
import hashlib, sys
from family_abm.config.loader import load_config
from family_abm.minds.situation_json import to_canonical_json
from family_abm.model.deliberation import resolve_together
from family_abm.model.family_model import FamilyModel

digest = hashlib.sha256()

async def resolver(requests):
    for request in requests:
        digest.update(to_canonical_json(request.situation).encode("utf-8"))
    return await resolve_together(requests)

model = FamilyModel(load_config(sys.argv[1]), resolver=resolver)
for _ in range(int(sys.argv[2])):
    model.step()
print(digest.hexdigest())
"""


def test_the_bytes_do_not_depend_on_string_hashing() -> None:
    """Trois processus, trois ``PYTHONHASHSEED`` (lancés ensemble) : les ensembles et mappings
    d'une situation s'y parcourent dans des ordres différents, le texte est le même."""
    source = Path(__file__).resolve().parents[2] / "src"
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", DIGEST, str(CONFIG_DIR), "3"],
            env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(source)},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for seed in HASH_SEEDS
    ]
    try:
        results = [process.communicate(timeout=120) for process in processes]
    finally:
        for process in processes:
            process.kill()  # sans effet sur un processus terminé
    assert all(process.returncode == 0 for process in processes), [err for _, err in results]
    digests = {out.strip() for out, _ in results}
    assert len(digests) == 1 and all(digests)
