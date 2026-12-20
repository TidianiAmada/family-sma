"""Mesure NTA d'un pas (ODD v1.0 SM14, SM15 ; §3.1, 3.7 ; J78).

Réunit, pour chaque foyer, les comptes comportementaux (``nta.accounts``) et les transferts
imputés par la règle du manuel (``nta.imputation``), calculés indépendamment l'un de l'autre à
partir des mêmes écritures, en une ligne ``nta_person_steps`` par personne (04 §2.8). La règle
ne reçoit des comptes que les grandeurs qu'elle utilise (revenu du travail, transferts publics
monétaires, TVA, transferts inter-ménages, consommation hors taxe), jamais les transferts
observés. Les identités I3–I5 sont contrôlées par ``nta/invariants.py``.

La mesure est calculée dans le contexte décimal ``NTA_CONTEXT`` (28 chiffres significatifs),
quel que soit celui du fil d'exécution.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, localcontext

from family_abm.config.schemas import NTAConventions
from family_abm.core.types import NTA_CONTEXT, HouseholdId, PersonId, Step
from family_abm.nta.accounts import (
    HouseholdAccounts,
    HouseholdFacts,
    PersonAccounts,
    TransferMatrix,
    household_accounts,
)
from family_abm.nta.imputation import ImputationInput, ImputedTransfers, impute
from family_abm.world.ledger import LedgerEntry


@dataclass(frozen=True, slots=True)
class NTAStepRecord:
    """Une ligne de ``nta_person_steps`` (04 §2.8, J78), avant conversion en ``float``.

    ``cf`` est hors taxe, ``cf_paid`` au prix payé (J49) ; ``residual`` est le résidu de I3,
    ``residual_imputed`` celui de I4 ; ``tau_net_behav`` et ``tau_net_imputed`` sont les
    transferts intra-ménage nets des deux modules, ``tau_gap`` leur écart."""

    step: Step
    household_id: HouseholdId
    person_id: PersonId
    age_years: float
    c: Decimal
    cf: Decimal
    cf_paid: Decimal
    cg: Decimal
    yl: Decimal
    lcd: Decimal
    tau_in_intra: Decimal
    tau_out_intra: Decimal
    tau_in_pub: Decimal
    tau_out_pub: Decimal
    tau_in_inter: Decimal
    tau_out_inter: Decimal
    ya: Decimal
    s: Decimal
    residual: Decimal
    residual_imputed: Decimal
    tau_net_behav: Decimal
    tau_net_imputed: Decimal
    tau_gap: Decimal


@dataclass(frozen=True, slots=True)
class HouseholdMeasure:
    """Mesure d'un foyer au pas : lignes par personne et transferts intra-ménage observés."""

    household_id: HouseholdId
    records: tuple[NTAStepRecord, ...]
    transfers: TransferMatrix


@dataclass(frozen=True, slots=True)
class StepMeasure:
    """Mesure NTA d'un pas, foyer par foyer, dans l'ordre des foyers."""

    step: Step
    households: tuple[HouseholdMeasure, ...]


def imputation_inputs(accounts: HouseholdAccounts) -> tuple[ImputationInput, ...]:
    """Les grandeurs que la règle du manuel utilise, sans les transferts observés."""
    return tuple(
        ImputationInput(
            person_id=p.person_id,
            yl=p.yl,
            public_cash=p.public_cash,
            taxes=p.tau_out_pub,
            inter_net=p.tau_in_inter - p.tau_out_inter,
            cf=p.cf,
        )
        for p in accounts.persons
    )


def _record(
    step: Step,
    household_id: HouseholdId,
    age_years: float,
    person: PersonAccounts,
    imputed: ImputedTransfers,
) -> NTAStepRecord:
    behav = person.tau_in_intra - person.tau_out_intra
    public = person.tau_in_pub - person.tau_out_pub
    inter = person.tau_in_inter - person.tau_out_inter
    residual_imputed = person.lcd - (public + inter + imputed.net + imputed.asset_reallocation)
    return NTAStepRecord(
        step=step,
        household_id=household_id,
        person_id=person.person_id,
        age_years=age_years,
        c=person.cf + person.cg,
        cf=person.cf,
        cf_paid=person.cf_paid,
        cg=person.cg,
        yl=person.yl,
        lcd=person.lcd,
        tau_in_intra=person.tau_in_intra,
        tau_out_intra=person.tau_out_intra,
        tau_in_pub=person.tau_in_pub,
        tau_out_pub=person.tau_out_pub,
        tau_in_inter=person.tau_in_inter,
        tau_out_inter=person.tau_out_inter,
        ya=person.ya,
        s=person.s,
        residual=person.residual,
        residual_imputed=residual_imputed,
        tau_net_behav=behav,
        tau_net_imputed=imputed.net,
        tau_gap=behav - imputed.net,
    )


def measure_household(
    step: Step,
    facts: HouseholdFacts,
    entries: Iterable[LedgerEntry],
    conventions: NTAConventions,
) -> HouseholdMeasure:
    """Mesure NTA d'un foyer au pas (FCFA, sans arrondi), à partir des écritures du pas de ce
    foyer, dans l'ordre du Ledger, et dans le contexte décimal ``NTA_CONTEXT``.

    Lève ``InvariantViolation("I3")`` pour une écriture non classée, ``NTAError`` pour une
    écriture qui touche un compte ou un bénéficiaire hors du foyer.

    Référence : ODD v1.0 SM14, SM15, §3.1 TEMPS 3.7 (J78)."""
    with localcontext(NTA_CONTEXT):
        accounts = household_accounts(step, facts, entries, conventions)
        imputed = impute(accounts.head_id, imputation_inputs(accounts))
        records = tuple(
            _record(step, facts.household_id, facts.ages[person.person_id], person, transfers)
            for person, transfers in zip(accounts.persons, imputed, strict=True)
        )
    return HouseholdMeasure(facts.household_id, records, accounts.transfers)
