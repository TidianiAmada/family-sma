"""Fixtures partagées."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, PersonId
from family_abm.minds.mind import (
    CareSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    CareAction,
    CareOption,
    EnrollmentAction,
    EnrollmentOption,
    ProrataStructure,
    TieredStructure,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan
from family_abm.world.presentation import Presentation

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
REFERENCE_STRUCTURES: dict[str, TieredStructure | ProrataStructure] = {
    option.id: option.structure
    for option in load_config(CONFIG_DIR).household.allocation.reference_options
}
"""Options de référence de l'allocation par identifiant (``G1/younger_first``, ``G3``, …)."""


def reference_structure(kind: str, priority: str) -> TieredStructure | ProrataStructure:
    """Structure d'un gabarit de la v1.0 pour une priorité scolaire ; G2 et G3, où elle est sans
    effet, n'en ont qu'une (J88)."""
    unique = REFERENCE_STRUCTURES.get(kind)
    return REFERENCE_STRUCTURES[f"{kind}/{priority}"] if unique is None else unique


def shown[T](*options: T, status_quo: tuple[T, ...] = ()) -> Presentation[T]:
    """Liste présentée écrite à la main, dans l'ordre donné."""
    return Presentation(options, status_quo)


def keep_time_use(situation: TimeUseSituation) -> TimeUseAction:
    """Usage du temps d'un esprit scripté : le statu quo, premier de la liste présentée, ou la
    première option présentée si l'occupation n'en réalise aucune."""
    return TimeUseAction(kind="time_use", option=situation.presented.options[0])


def seek_care(situation: CareSituation) -> CareAction:
    """Soins d'un esprit scripté : se soigner, ce qui laisse la demande du malade telle
    qu'avant le domaine des soins (J80)."""
    return CareAction(kind="care", member=situation.member, option=CareOption.SEEK)


def keep_enrollment(situation: EnrollmentSituation) -> EnrollmentAction:
    """Inscription d'un esprit scripté : l'inscription actuelle du membre, reconduite (J87)."""
    enrolled = situation.menu.entry.enrolled
    option = EnrollmentOption.ENROLL if enrolled else EnrollmentOption.NOT_ENROLL
    return EnrollmentAction(kind="enrollment", member=situation.member, option=option)


class Enrolling(Mind):
    """Décide les inscriptions par ``choose`` et délègue le reste à l'esprit d'origine ; garde
    les situations d'inscription reçues."""

    def __init__(
        self, inner: Mind, choose: Callable[[EnrollmentSituation], EnrollmentAction]
    ) -> None:
        self._inner = inner
        self.choose = choose  # peut être remplacé en cours de run
        self.enrollments: list[EnrollmentSituation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, EnrollmentSituation):
            self.enrollments.append(situation)
            return Plan(action=self.choose(situation))
        return await self._inner.deliberate(situation)


def observed_model(config: SimulationConfig) -> tuple[FamilyModel, list[MindTrace]]:
    """Un modèle dont les traces des esprits, rendues à chaque pas (J72 (2)), sont gardées
    dans la liste rendue avec lui, dans l'ordre des délibérations."""
    traces: list[MindTrace] = []
    model = FamilyModel(config, on_traces=lambda collected: traces.extend(collected.traces))
    return model, traces


def traces_of(
    traces: list[MindTrace], person: PersonId, domain: DecisionDomain | None = None
) -> list[MindTrace]:
    """Traces d'une personne, dans un domaine ou dans tous, dans l'ordre des délibérations."""
    return [t for t in traces if t.person_id == person and domain in (None, t.domain)]


@pytest.fixture(autouse=True)
def _close_models(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Ferme, à la fin de chaque test, les modèles construits pendant le test, et leur boucle
    d'événements (J96). Un modèle construit par une fixture de module se ferme lui-même, par
    ``run`` ou par un bloc ``with``."""
    built: list[FamilyModel] = []
    build = FamilyModel.__init__

    def tracked(self: FamilyModel, *args: Any, **kwargs: Any) -> None:
        build(self, *args, **kwargs)
        built.append(self)

    monkeypatch.setattr(FamilyModel, "__init__", tracked)
    yield
    for model in built:
        model.close()


@pytest.fixture(scope="session")
def baseline_config() -> SimulationConfig:
    return load_config(CONFIG_DIR)
