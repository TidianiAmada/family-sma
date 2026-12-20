"""Fixtures partagées."""

from pathlib import Path

import pytest

from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, PersonId
from family_abm.minds.mind import TimeUseSituation
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import TimeUseAction

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
# foyer stylisé, régime monthly : l'usage du temps du père, de la mère et de l'aîné (21 ans,
# étudiant), six demandes et l'allocation du chef (J79)
DELIBERATIONS_PER_STEP = 10


def keep_time_use(situation: TimeUseSituation) -> TimeUseAction:
    """Usage du temps d'un esprit scripté : l'option courante, ou la première option ouverte
    si l'occupation n'en réalise aucune."""
    menu = situation.menu
    option = menu.options[0] if menu.current is None else menu.current
    return TimeUseAction(kind="time_use", option=option)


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


@pytest.fixture(scope="session")
def baseline_config() -> SimulationConfig:
    return load_config(CONFIG_DIR)
