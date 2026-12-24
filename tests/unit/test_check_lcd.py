"""Contrôle du signe du LCD par âge (``scripts/check_lcd.py`` ; J73 (2), J90).

Le script n'est pas un module du paquet : il est chargé par son chemin. Seules ses fonctions
pures sont testées ici (années-personnes et écarts) ; le rejeu passe par ``FamilyModel``.
"""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_lcd.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_lcd", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_lcd"] = module  # les dataclasses résolvent leur module
    spec.loader.exec_module(module)
    return module


check_lcd = _load()


def _rows(person: str, age0: float, lcd: list[float]) -> list[dict[str, object]]:
    return [
        {"step": t, "person_id": person, "age_years": age0 + t / 12, "lcd": v}
        for t, v in enumerate(lcd)
    ]


def _employed(person: str, n: int, out: frozenset[int] = frozenset()) -> dict:
    """Statut en fin de pas : ``employed`` sauf aux pas de ``out`` ; début = fin du pas d'avant."""
    end = [t not in out for t in range(n)]
    return {(t, person): (end[t - 1] if t else end[0], end[t]) for t in range(n)}


def test_an_annual_mean_is_taken_over_twelve_steps_at_the_age_of_the_first() -> None:
    rows = _rows("a", 24.95, [-120.0] * 12 + [-60.0] * 12 + [-1.0] * 6)
    years = check_lcd.person_years(rows, _employed("a", 30))
    assert [(py.year, py.age, py.lcd) for py in years] == [(0, 24, -120.0), (1, 25, -60.0)]
    # l'année 2 n'a que 6 pas : ignorée


def test_a_worker_in_surplus_and_a_child_in_deficit_pass() -> None:
    rows = _rows("a", 30.0, [-100.0] * 12) + _rows("b", 14.5, [50.0] * 12)
    employed = {**_employed("a", 12), **_employed("b", 12, frozenset(range(12)))}
    assert check_lcd.gaps(1000, check_lcd.person_years(rows, employed)) == []


@pytest.mark.parametrize("lcd", [0.0, -5.0])
def test_a_child_without_deficit_is_a_gap(lcd: float) -> None:
    rows = _rows("b", 8.0, [lcd] * 12)
    found = check_lcd.gaps(1000, check_lcd.person_years(rows, _employed("b", 12, frozenset())))
    assert [(g.person_id, g.age, g.lcd) for g in found] == [("b", 8, lcd)]


def test_a_worker_in_deficit_over_the_year_is_a_gap() -> None:
    lcd = [-100.0] * 11 + [2000.0]  # moyenne annuelle : +75
    found = check_lcd.gaps(1000, check_lcd.person_years(_rows("a", 30.0, lcd), _employed("a", 12)))
    assert [(g.person_id, g.year, g.age, g.lcd) for g in found] == [("a", 0, 30, 75.0)]


def test_a_month_out_of_work_takes_the_year_out_of_the_rule() -> None:
    rows = _rows("a", 40.0, [500.0] * 12)
    years = check_lcd.person_years(rows, _employed("a", 12, frozenset({5})))
    assert not years[0].employed_end and not years[0].employed_start
    assert check_lcd.gaps(1000, years) == []
    assert check_lcd.gaps(1000, years, at_start=True) == []


def test_the_start_of_step_variant_reads_the_status_before_the_step() -> None:
    rows = _rows("a", 40.0, [500.0] * 12)
    employed = _employed("a", 12)
    employed[(0, "a")] = (False, True)  # embauché au premier pas
    years = check_lcd.person_years(rows, employed)
    assert len(check_lcd.gaps(1000, years)) == 1
    assert check_lcd.gaps(1000, years, at_start=True) == []


def test_ages_outside_both_rules_are_not_checked() -> None:
    rows = _rows("e", 20.0, [900.0] * 12) + _rows("r", 60.0, [900.0] * 12)
    employed = {**_employed("e", 12), **_employed("r", 12)}
    assert check_lcd.gaps(1000, check_lcd.person_years(rows, employed)) == []


def test_a_measured_step_without_status_fails() -> None:
    with pytest.raises(KeyError):
        check_lcd.person_years(_rows("a", 30.0, [-1.0] * 12), _employed("a", 11))
