"""``Cg`` dans le modèle (ODD v1.0 SM14, TEMPS 3.1 ; J78, J87) : chaque membre reçoit la santé
publique, chaque élève inscrit l'éducation publique du niveau que donnent ses années validées,
et ces écritures ne changent aucune trajectoire."""

import dataclasses

from tests.conftest import Enrolling, keep_enrollment, observed_model

from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import NeedKind
from family_abm.model.family_model import FamilyModel
from family_abm.world import environment
from family_abm.world.accounts import FlowCategory
from family_abm.world.ledger import LedgerEntry

HORIZON = 36
LEVEL_CHANGE = 48  # l'enfant valide sa sixième année d'études à la rentrée du pas 45


def _short(config: SimulationConfig) -> SimulationConfig:
    return config.model_copy(update={"horizon_months": HORIZON})


def test_each_member_receives_public_services_every_step(baseline_config: SimulationConfig) -> None:
    """L'attendu est calculé après le pas, avec l'inscription et les années validées du TEMPS
    3.1 (la rentrée a lieu à l'étape 0.1) et le prix du pas. Le chef reconduit les inscriptions,
    et l'horizon couvre un changement de niveau scolaire."""
    config = baseline_config.model_copy(update={"horizon_months": LEVEL_CHANGE})
    model = FamilyModel(config)
    household = model.households[0]
    household.head.mind = Enrolling(household.head.mind, keep_enrollment)
    params = config.economic_params
    levels: dict[str, set[object]] = {}
    for step in range(LEVEL_CHANGE):
        model.step()
        expected = {
            (person.person_id, need): amount
            for person in household.members
            for need, amount in environment.public_inkind(
                enrolled=person.econ.enrolled,
                educ_years=person.econ.educ_years,
                params=params.public_inkind,
                price_index=environment.price_index(params),
            ).items()
            if amount > 0
        }
        written = {
            (e.beneficiary, e.need): e.amount
            for e in model.ledger.entries(step)
            if e.category is FlowCategory.PUBLIC_INKIND
        }
        assert written == expected
        assert all(need in {NeedKind.HEALTH, NeedKind.EDUCATION} for _, need in written)
        for (person, need), amount in written.items():
            if need is NeedKind.EDUCATION:
                levels.setdefault(str(person), set()).add(amount)
    assert any(len(amounts) > 1 for amounts in levels.values())  # un niveau a changé


def _without_public_services(entries: list[LedgerEntry]) -> list[LedgerEntry]:
    """Écritures hors ``Cg``, sans leur numéro d'ordre (décalé par les écritures retirées)."""
    return [
        dataclasses.replace(e, entry_id=0)
        for e in entries
        if e.category is not FlowCategory.PUBLIC_INKIND
    ]


def test_public_services_change_no_trajectory(baseline_config: SimulationConfig) -> None:
    """Sans ``Cg`` (montants nuls), le reste du Ledger et toutes les décisions sont les mêmes :
    ``Cg`` ne touche aucun compte du foyer."""
    config = _short(baseline_config)
    params = config.economic_params
    nothing = params.public_inkind.model_copy(
        update={"education_by_years": ((0.0, 0.0),), "health_per_capita": 0.0}
    )
    without = config.model_copy(
        update={"economic_params": params.model_copy(update={"public_inkind": nothing})}
    )
    runs = []
    for variant in (config, without):
        model, traces = observed_model(variant)
        assert model.run().status == "completed"
        runs.append((model.ledger.all_entries(), traces))
    (entries, traces), (entries_without, traces_without) = runs
    assert any(e.category is FlowCategory.PUBLIC_INKIND for e in entries)
    assert not any(e.category is FlowCategory.PUBLIC_INKIND for e in entries_without)
    assert _without_public_services(entries) == _without_public_services(entries_without)
    assert traces == traces_without
