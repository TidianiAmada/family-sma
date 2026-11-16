"""Fixtures partagées."""

from pathlib import Path

import pytest

from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


@pytest.fixture(scope="session")
def baseline_config() -> SimulationConfig:
    return load_config(CONFIG_DIR)
