"""Actions des agents : écritures du Ledger et grandeurs dérivées (10 §3–§4, §6, §9).

- T-007 : versement du revenu du travail (``LABOR_INCOME`` → ``TAX``) et mise en commun
  (``POOLING``). Un montant nul ne produit aucune écriture (le Ledger refuse tout montant
  ≤ 0).
- T-008 : exigences monétaires des besoins, satisfactions et niveaux lissés, échelle
  d'équivalence et parts du logement, machine à états de la scolarité. Fonctions pures,
  appliquées par le foyer.
- T-011 : écritures de consommation privée du Temps 3, payées par le pot ou par le
  portefeuille, toujours au bénéfice nominatif d'une personne (10 §9).
"""

from collections.abc import Mapping
from decimal import Decimal

from family_abm.config.schemas import (
    ConsumptionRequirements,
    EquivalenceWeights,
    Needs,
    RestNeed,
    SchoolingParams,
    lookup_by_age,
)
from family_abm.core.errors import AllocationError
from family_abm.core.types import (
    HouseholdId,
    Money,
    NeedKind,
    PersonId,
    SchoolStatus,
    Step,
    q,
)
from family_abm.economy.accounts import AccountId, AccountKind, FlowCategory
from family_abm.economy.ledger import Ledger


def _wallet(person_id: PersonId) -> AccountId:
    return AccountId(AccountKind.PERSON_WALLET, person_id)


def post_labor_income(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    person_id: PersonId,
    gross: Money,
    tax: Money,
) -> None:
    """``LABOR_INCOME`` employeur → portefeuille, puis ``TAX`` portefeuille → État."""
    if gross > 0:
        employer = AccountId(AccountKind.EMPLOYER, None)
        ledger.post(
            step,
            household_id,
            employer,
            _wallet(person_id),
            gross,
            FlowCategory.LABOR_INCOME,
            initiator=person_id,
        )
    if tax > 0:
        gov = AccountId(AccountKind.GOV, None)
        ledger.post(
            step,
            household_id,
            _wallet(person_id),
            gov,
            tax,
            FlowCategory.TAX,
            initiator=person_id,
        )


def post_pooling(
    ledger: Ledger, step: Step, household_id: HouseholdId, person_id: PersonId, amount: Money
) -> None:
    """``POOLING`` portefeuille → pot commun du foyer."""
    if amount > 0:
        pot = AccountId(AccountKind.HOUSEHOLD_POT, household_id)
        ledger.post(
            step,
            household_id,
            _wallet(person_id),
            pot,
            amount,
            FlowCategory.POOLING,
            initiator=person_id,
        )


def post_consumption(
    ledger: Ledger,
    step: Step,
    household_id: HouseholdId,
    *,
    payer: PersonId | None,
    beneficiary: PersonId,
    need: NeedKind,
    amount: Money,
    ref: str | None = None,
) -> None:
    """``PRIVATE_CONSUMPTION`` vers le marché, payée par le pot (``payer`` None) ou par le
    portefeuille de ``payer`` ; un montant nul n'est pas écrit."""
    if amount <= 0:
        return
    src = AccountId(AccountKind.HOUSEHOLD_POT, household_id) if payer is None else _wallet(payer)
    ledger.post(
        step,
        household_id,
        src,
        AccountId(AccountKind.MARKET, None),
        amount,
        FlowCategory.PRIVATE_CONSUMPTION,
        need=need,
        beneficiary=beneficiary,
        initiator=payer or household_id,
        ref=ref,
    )


def personal_complement(
    *, requested: Money, granted: Money, divisible: bool, wallet: Money
) -> Money:
    """Complément payé depuis le portefeuille pour une demande partielle ou refusée (10 §9) :
    un indivisible n'est complété que si le manque est payable en entier ; un divisible
    l'est à hauteur du portefeuille."""
    missing = requested - granted
    if missing <= 0 or wallet <= 0:
        return Decimal(0)
    if not divisible:
        return missing if wallet >= missing else Decimal(0)
    return min(missing, wallet)


# --- besoins (10 §4)


def monthly_requirements(
    age_years: float,
    *,
    school_enrolled: bool,
    price_index: Decimal,
    requirements: ConsumptionRequirements,
) -> dict[NeedKind, Money]:
    """Exigences r_k(âge) × P_t des besoins de consommation individuels (10 §4).

    FOOD, HEALTH (soins de routine ; le coût d'un épisode est ``care_need``) et EDUCATION
    pour une personne inscrite. Le logement est un engagement du foyer
    (``housing_shares``) ; REST n'est pas monétaire ; SECURITY dépend de l'épargne du foyer.
    """
    tables = {
        NeedKind.FOOD: requirements.food.by_age,
        NeedKind.HEALTH: requirements.health.routine_by_age,
    }
    if school_enrolled:
        tables[NeedKind.EDUCATION] = requirements.education.by_age
    return {
        need: q(Decimal(repr(lookup_by_age(table, age_years))) * price_index)
        for need, table in tables.items()
    }


def smooth_level(previous: float, satisfaction: float, persistence: float) -> float:
    """``level_t = ρ·level_t−1 + (1 − ρ)·sat_t``."""
    return persistence * previous + (1 - persistence) * satisfaction


def ratio_satisfaction(spent: Money, required: Money) -> float:
    """``min(1, dépensé / exigé)`` ; une exigence nulle est satisfaite."""
    if required <= 0:
        return 1.0
    return min(1.0, float(spent / required))


def health_satisfaction(
    *, sick: bool, cared: bool, routine_ratio: float, untreated_factor: float
) -> float:
    """Hors épisode : ratio de routine ; en épisode : 1 si soigné, sinon facteur × ratio."""
    if not sick:
        return routine_ratio
    return 1.0 if cared else untreated_factor * routine_ratio


def education_satisfaction(paid_in_full: bool) -> float:
    """Frais indivisibles : 1 s'ils sont intégralement payés, 0 sinon."""
    return 1.0 if paid_in_full else 0.0


def rest_satisfaction(labor_supply: float, fatigue: float, rest: RestNeed) -> float:
    """``clip(1 − slope·max(0, labor_supply − threshold) − fatigue, 0, 1)``."""
    overwork = max(0.0, labor_supply - rest.labor_threshold)
    return min(1.0, max(0.0, 1 - rest.labor_slope * overwork - fatigue))


def security_satisfaction(savings: Money, spend_avg: Money, target_buffer_months: float) -> float:
    """``min(1, épargne / (target_buffer_months × dépense moyenne))`` — valeur du foyer."""
    target = spend_avg * Decimal(repr(target_buffer_months))
    if target <= 0:
        return 1.0
    return min(1.0, max(0.0, float(savings / target)))


def school_satisfaction(status: SchoolStatus, *, fees_paid: bool) -> float:
    """Éducation (10 §4, J21) : inscrit ⇒ 1 si les frais du mois sont payés en entier, 0
    sinon ; abandon ⇒ 0 ; avant l'âge scolaire ou après la fin d'études ⇒ 1."""
    if status is SchoolStatus.ENROLLED:
        return education_satisfaction(fees_paid)
    return 0.0 if status is SchoolStatus.DROPPED_OUT else 1.0


def satisfactions(
    *,
    spent: Mapping[NeedKind, Money],
    paid_episode: Money,
    required: Mapping[NeedKind, Money],
    housing_due: Money,
    school_status: SchoolStatus,
    sick: bool,
    cared: bool,
    labor_supply: float,
    fatigue: float,
    security: float,
    needs: Needs,
) -> dict[NeedKind, float]:
    """sat_k du pas pour chaque besoin (10 §4), à partir des dépenses privées du pas (la
    consommation publique en nature n'y entre pas) ; la routine de santé exclut le soin
    d'épisode ; SECURITY est la valeur commune du foyer."""
    zero = Decimal(0)
    routine = spent.get(NeedKind.HEALTH, zero) - paid_episode
    fee = required.get(NeedKind.EDUCATION, zero)
    return {
        NeedKind.FOOD: ratio_satisfaction(
            spent.get(NeedKind.FOOD, zero), required.get(NeedKind.FOOD, zero)
        ),
        NeedKind.HEALTH: health_satisfaction(
            sick=sick,
            cared=cared,
            routine_ratio=ratio_satisfaction(routine, required.get(NeedKind.HEALTH, zero)),
            untreated_factor=needs.health.sat_untreated_factor,
        ),
        NeedKind.EDUCATION: school_satisfaction(
            school_status, fees_paid=spent.get(NeedKind.EDUCATION, zero) >= fee
        ),
        NeedKind.HOUSING: ratio_satisfaction(spent.get(NeedKind.HOUSING, zero), housing_due),
        NeedKind.REST: rest_satisfaction(labor_supply, fatigue, needs.rest),
        NeedKind.SECURITY: security,
    }


def equivalence_weights(
    ages: Mapping[PersonId, float], head_id: PersonId, weights: EquivalenceWeights
) -> dict[PersonId, float]:
    """Échelle OCDE modifiée : le chef ``first_adult`` ; autres membres d'au moins
    ``adult_age`` ans ``other_adult`` ; plus jeunes ``child``."""
    return {
        person_id: weights.first_adult
        if person_id == head_id
        else weights.other_adult
        if age >= weights.adult_age
        else weights.child
        for person_id, age in ages.items()
    }


def housing_shares(cost: Money, weights: Mapping[PersonId, float]) -> dict[PersonId, Money]:
    """Parts ``e_i / Σe`` du coût du logement, au centime ; le dernier bénéficiaire reçoit
    le résidu d'arrondi, de sorte que ``Σ parts = coût`` (10 §9).

    L'ordre est celui de ``weights`` : le foyer le fournit dans l'ordre de ses membres,
    c'est-à-dire de l'indice des identifiants ``{foyer}-p{i}`` (le tri lexicographique
    placerait ``p10`` avant ``p2``).
    """
    order = list(weights)
    exact = {person_id: Decimal(repr(weights[person_id])) for person_id in order}
    total = sum(exact.values(), Decimal(0))
    if not order or total <= 0:
        raise AllocationError(f"logement : poids d'équivalence vides ou nuls {dict(weights)}")
    shares = {person_id: q(cost * exact[person_id] / total) for person_id in order[:-1]}
    shares[order[-1]] = cost - sum(shares.values(), Decimal(0))
    return shares


# --- scolarité (10 §6, 02 §10.4)


def school_status_by_age(
    status: SchoolStatus, age_years: float, schooling: SchoolingParams
) -> SchoolStatus:
    """Transitions liées à l'âge, appliquées au début du Temps 1 : inscription au premier
    mois où l'âge atteint ``entry_age`` (frais demandés dès ce mois) ; fin d'études à
    ``exit_age.tertiary`` (poursuite automatique après le secondaire en V1)."""
    if status is SchoolStatus.NOT_SCHOOL_AGE and age_years >= schooling.entry_age:
        return SchoolStatus.ENROLLED
    if status is SchoolStatus.ENROLLED and age_years >= schooling.exit_age.tertiary:
        return SchoolStatus.COMPLETED
    return status


def school_status_after_fees(
    status: SchoolStatus, refused_months: int, *, paid: bool | None, schooling: SchoolingParams
) -> tuple[SchoolStatus, int]:
    """Après l'exécution du mois : une demande de frais refusée (non payée) compte, une
    demande payée remet le compteur à 0, un mois sans demande (``paid`` None) le laisse
    inchangé (10 §6, décision J21) ; abandon à ``drop_after_refused_months`` refus
    consécutifs."""
    if status is not SchoolStatus.ENROLLED or paid is None:
        return status, refused_months
    months = 0 if paid else refused_months + 1
    if months >= schooling.drop_after_refused_months:
        return SchoolStatus.DROPPED_OUT, months
    return status, months
