"""Perception bornée : l'objet ``Percept`` que lit l'esprit (ODD SM5).

Seuils d'âge et de couverture lus dans ``profile_schedule.perception`` :

- état propre, prix, statut d'emploi et ``ration_ratio`` du pas précédent : exacts ;
- budget du foyer : rien avant ``budget_signal_age`` ; signal « serré / normal » ensuite,
  « serré » si la couverture moyenne du pas précédent est sous ``tight_coverage_threshold`` ;
  exact à partir de ``budget_exact_age`` ;
- dette du foyer : à partir de ``debt_age`` ;
- chef de ménage : budget et dette exacts quel que soit son âge ; il voit aussi toutes les
  demandes du pas au TEMPS 2, en niveaux et en montants (SM10, lot L4), et l'état financier du
  foyer relu par l'exécuteur (``AllocationView``, SM6.2 ; J70).

Aucune distorsion par l'affect (SM5) ; aucun bruit de perception. La perception (1.1) précède
la mise à jour de la santé (1.2) : le ``Percept`` porte l'état de santé d'avant celle-ci.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from family_abm.config.schemas import PerceptionAges
from family_abm.core.types import Money, NeedKind, PersonId, Sector, Status, Step
from family_abm.protocol.actions import DemandAction
from family_abm.world.allocation import DemandRecord, HouseholdFinances, MemberDemand


@dataclass(frozen=True, slots=True)
class HouseholdView:
    """Ce que le foyer expose à la perception de ses membres, figé à la fin du pas précédent
    pour les grandeurs du TEMPS 1 synchrone (§3.2)."""

    cash: Money
    debt: Money
    mean_coverage: float  # couverture moyenne (ration_ratio) des membres au pas précédent
    head_id: PersonId


@dataclass(frozen=True, slots=True)
class Percept:
    """Perception d'une personne au TEMPS 1.1 (lecture seule)."""

    step: Step
    person_id: PersonId
    age_years: float
    is_head: bool
    status: Status
    sector: Sector
    educ_years: float
    enrolled: bool
    health: float
    sick: bool
    severity: float
    work_capacity: float
    purse: Money
    personal_debt: Money
    ration_ratio: float
    requirements: Mapping[NeedKind, Money]
    price_index: float
    budget: Money | None  # trésorerie du foyer, exacte (≥ 18 ans ou chef)
    budget_tight: bool | None  # signal « serré » (de 12 à 17 ans) ; None sinon
    household_debt: Money | None  # dette du foyer (≥ 18 ans ou chef)


def household_signals(
    age_years: float, is_head: bool, view: HouseholdView, ages: PerceptionAges
) -> tuple[Money | None, bool | None, Money | None]:
    """``(budget, budget_tight, household_debt)`` selon l'âge et le rôle de chef (SM5)."""
    if is_head or age_years >= ages.budget_exact_age:
        budget: Money | None = view.cash
        tight: bool | None = None
    elif age_years >= ages.budget_signal_age:
        budget, tight = None, view.mean_coverage < ages.tight_coverage_threshold
    else:
        budget, tight = None, None
    debt = view.debt if is_head or age_years >= ages.debt_age else None
    return budget, tight, debt


@dataclass(frozen=True, slots=True)
class RequestView:
    """Ce que le chef perçoit de la demande d'un membre (SM5, SM10 de la v1.0) : les niveaux
    demandés, leurs montants, la part vitale et l'âge, sans la base qui les a traduits
    (exigences, état de maladie ; J70). ⚑ La part vitale contient la santé quand le membre est
    malade et ne reporte pas ses soins : la maladie s'en déduit dans ce cas (J75, J80)."""

    action: DemandAction
    demand: MemberDemand  # montants figés (``world.allocation.member_demand``)

    @property
    def person_id(self) -> PersonId:
        return self.demand.person_id

    @classmethod
    def of(cls, record: DemandRecord) -> "RequestView":
        return cls(record.action, record.demand)


@dataclass(frozen=True, slots=True)
class AllocationView:
    """Ce que le chef perçoit au TEMPS 2 pour allouer (SM5, perception exacte du chef ; SM6.2 ;
    J70) : l'état financier du foyer (stocks relus dans le Ledger par l'exécuteur, arriérés et
    plafond de crédit du foyer : ``world.executor.household_finances``), le revenu mis en
    commun du pas, ``F_house`` aux prix du pas, la dépense de référence du coussin (SM9), et la
    demande de chaque membre, dans l'ordre du foyer."""

    finances: HouseholdFinances
    income: Money  # revenu mis en commun du pas (Ȳ du dernier mois)
    housing: Money  # F_house aux prix du pas
    reference_spending: Money  # dépense mensuelle de référence (coussin c_buf, SM9)
    requests: tuple[RequestView, ...]
