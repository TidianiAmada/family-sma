"""Mesure NTA comportementale (ODD v1.0 SM14 ; J49, J78) sur un pas écrit à la main.

Foyer de trois personnes : le chef (45 ans), un membre actif (40 ans, pensionné) et un enfant
de 2 ans. Chaque montant attendu est calculé à la main dans les commentaires ; l'identité I3
boucle pour chacun, la TVA (18 % sur AUTRES seul) passe de ``Cf_payé`` à ``τg⁻``, et la
charge de logement est répartie selon l'échelle NTA (1 ; 1 ; 0,4).
"""

from decimal import Decimal

import pytest
from tests.nta_step import (
    ADULT,
    CASH,
    CHILD,
    FACTS,
    HEAD,
    MARKET,
    STATE,
    H,
    K,
    account,
    step_entries,
)

from family_abm.config.nta import NTAConventions
from family_abm.config.schemas import SimulationConfig
from family_abm.core.errors import InvariantViolation, NTAError
from family_abm.core.types import NeedKind, q
from family_abm.nta.accounts import (
    BENEFICIARY_RULES,
    RULES,
    HouseholdFacts,
    PersonAccounts,
    household_accounts,
    housing_shares,
)
from family_abm.nta.imputation import impute
from family_abm.nta.measure import imputation_inputs
from family_abm.world.accounts import ALLOWED, BENEFICIARY_REQUIRED_CATEGORIES, FlowCategory
from family_abm.world.ledger import Ledger, LedgerEntry


@pytest.fixture
def conventions(baseline_config: SimulationConfig) -> NTAConventions:
    return baseline_config.nta


def _by_person(conventions: NTAConventions) -> dict[str, PersonAccounts]:
    accounts = household_accounts(0, FACTS, step_entries(), conventions)
    return {p.person_id: p for p in accounts.persons}


def test_every_pair_the_ledger_admits_has_a_rule() -> None:
    """Un couple (source, destination) ajouté au plan de comptes doit être classé ici avant
    d'être écrit ; la table ne classe rien que le Ledger n'admette."""
    admitted = {
        (category, src, dst)
        for category, pairs in ALLOWED.items()
        if category is not FlowCategory.OPENING_BALANCE
        for src, dst in pairs
    }
    assert set(RULES) == admitted


def test_the_rules_with_a_beneficiary_are_those_the_ledger_requires_one_for() -> None:
    with_beneficiary = {c for (c, _, _), rule in RULES.items() if rule in BENEFICIARY_RULES}
    without = {c for (c, _, _), rule in RULES.items() if rule not in BENEFICIARY_RULES}
    assert with_beneficiary == BENEFICIARY_REQUIRED_CATEGORIES
    assert not with_beneficiary & without


def test_income_consumption_and_public_flows(conventions: NTAConventions) -> None:
    persons = _by_person(conventions)
    head, adult, child = persons[HEAD], persons[ADULT], persons[CHILD]
    assert (head.yl, adult.yl, child.yl) == (q(1000), q(600), q(0))
    # Cf_payé : AUTRES 236 + logement 100 ; ALIM 300 + AUTRES 118 + 59 + logement 100 ; 150 + 40
    assert (head.cf_paid, adult.cf_paid, child.cf_paid) == (q(336), q(577), q(190))
    # hors taxe : 236 / 1,18 = 200 ; 177 / 1,18 = 150 ; ALIM et logement exonérés
    assert (head.cf, adult.cf, child.cf) == (q(300), q(550), q(190))
    assert (head.tau_out_pub, adult.tau_out_pub, child.tau_out_pub) == (q(36), q(27), q(0))
    assert (head.cg, adult.cg, child.cg) == (q(10), q(10), q(10))
    assert (head.tau_in_pub, adult.tau_in_pub, child.tau_in_pub) == (q(10), q(310), q(10))
    assert (head.tau_in_inter, adult.tau_in_inter) == (q(100), q(0))


def test_intra_household_transfers_follow_the_holders(conventions: NTAConventions) -> None:
    accounts = household_accounts(0, FACTS, step_entries(), conventions)
    # membre → chef : revenu mis en commun 400 et pension versée à la trésorerie 300 ;
    # chef → membre : allocation 500 nette du retour 82, et part du logement 100 ;
    # chef → enfant : allocation 200 nette du retour 50, et part du logement 40
    assert accounts.transfers == {
        (ADULT, HEAD): q(700),
        (HEAD, ADULT): q(518),
        (HEAD, CHILD): q(190),
    }
    persons = {p.person_id: p for p in accounts.persons}
    assert (persons[HEAD].tau_in_intra, persons[HEAD].tau_out_intra) == (q(700), q(708))
    assert (persons[ADULT].tau_in_intra, persons[ADULT].tau_out_intra) == (q(518), q(700))
    assert (persons[CHILD].tau_in_intra, persons[CHILD].tau_out_intra) == (q(190), q(0))


def test_assets_and_saving_stay_with_their_holders(conventions: NTAConventions) -> None:
    persons = _by_person(conventions)
    # chef : Ya = 5 − 7 ; S = trésorerie 661 + actifs 100 − dette 7 (créance et compte nuls)
    assert (persons[HEAD].ya, persons[HEAD].s) == (q(-2), q(754))
    # membre : sa bourse garde 200 − 59
    assert (persons[ADULT].ya, persons[ADULT].s) == (q(0), q(141))
    assert (persons[CHILD].ya, persons[CHILD].s) == (q(0), q(0))


def test_the_behavioural_identity_holds_for_each_person(conventions: NTAConventions) -> None:
    persons = _by_person(conventions)
    assert {p: a.lcd for p, a in persons.items()} == {HEAD: q(-690), ADULT: q(-40), CHILD: q(200)}
    assert all(a.residual == 0 for a in persons.values())


def test_housing_is_shared_by_the_nta_scale_and_the_head_takes_the_rest(
    conventions: NTAConventions,
) -> None:
    facts = HouseholdFacts(H, HEAD, {HEAD: 45.0, ADULT: 12.0, CHILD: 2.0})
    shares = housing_shares(q(100), facts, conventions)
    # poids 1 ; 0,4 + 0,6·(12 − 4)/16 = 0,7 ; 0,4 → total 2,1
    assert shares[ADULT] == Decimal(70) / Decimal("2.1")
    assert shares[CHILD] == Decimal(40) / Decimal("2.1")
    assert sum(shares.values(), Decimal(0)) == q(100)


def test_an_unclassified_entry_breaks_the_identity(conventions: NTAConventions) -> None:
    opening = LedgerEntry(0, 0, H, account(K.FINANCE), CASH, q(5), FlowCategory.OPENING_BALANCE)
    with pytest.raises(InvariantViolation, match="I3.*non classée"):
        household_accounts(0, FACTS, [opening], conventions)


@pytest.mark.parametrize(
    "entry",
    [
        # un revenu d'une catégorie d'entrée, mais venu d'un compte interne
        LedgerEntry(0, 0, H, CASH, account(K.RECEIVABLE, HEAD), q(5), FlowCategory.LABOR_INCOME),
        # un bénéficiaire sur une catégorie qui n'en prévoit pas
        LedgerEntry(
            0, 0, H, account(K.FINANCE), CASH, q(5), FlowCategory.ASSET_INCOME, beneficiary=ADULT
        ),
    ],
)
def test_an_entry_outside_the_rules_breaks_the_identity(
    conventions: NTAConventions, entry: LedgerEntry
) -> None:
    with pytest.raises(InvariantViolation, match="I3.*non classée"):
        household_accounts(0, FACTS, [entry], conventions)


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (
            LedgerEntry(
                0,
                0,
                H,
                STATE,
                MARKET,
                q(5),
                FlowCategory.PUBLIC_INKIND,
                need=NeedKind.HEALTH,
                beneficiary="h0001-p9",
            ),
            "h0001-p9 n'en est pas membre",
        ),
        (
            LedgerEntry(
                0,
                0,
                H,
                account(K.PURSE, "h0001-p9"),
                MARKET,
                q(5),
                FlowCategory.PRIVATE_CONSUMPTION,
                need=NeedKind.FOOD,
                beneficiary="h0001-p9",
            ),
            "personne hors du foyer",
        ),
        (
            LedgerEntry(
                0, 0, H, account(K.CASH, "h0002"), MARKET, q(5), FlowCategory.HOUSING_CHARGE
            ),
            "d'un autre foyer",
        ),
    ],
)
def test_an_entry_that_reaches_outside_the_household_is_an_error(
    conventions: NTAConventions, entry: LedgerEntry, message: str
) -> None:
    with pytest.raises(NTAError, match=message):
        household_accounts(0, FACTS, [entry], conventions)


def test_the_head_must_be_a_member() -> None:
    with pytest.raises(NTAError, match="chef h0001-p0 absent"):
        HouseholdFacts(H, HEAD, {ADULT: 40.0})


def test_a_return_beyond_the_allocation_of_the_step_is_a_transfer_to_the_head(
    conventions: NTAConventions,
) -> None:
    """J49 admet un compte de passage non nul en fin de pas : rendu au pas suivant, il n'est
    pas une allocation négative mais un transfert du membre au chef."""
    ledger = Ledger()
    member = account(K.MEMBER, ADULT)
    ledger.post(0, H, account(K.FINANCE), CASH, q(200), FlowCategory.ASSET_INCOME)
    ledger.post(0, H, CASH, member, q(80), FlowCategory.ALLOCATION)
    ledger.post(1, H, CASH, member, q(30), FlowCategory.ALLOCATION)
    ledger.post(1, H, member, CASH, q(50), FlowCategory.ALLOCATION_RETURN)
    accounts = household_accounts(1, FACTS, ledger.entries(1), conventions)
    assert accounts.transfers == {(ADULT, HEAD): q(20)}
    persons = {p.person_id: p for p in accounts.persons}
    assert (persons[ADULT].tau_out_intra, persons[HEAD].tau_in_intra) == (q(20), q(20))
    assert all(p.residual == 0 for p in persons.values())


def test_a_lone_head_bears_the_whole_housing_charge(conventions: NTAConventions) -> None:
    ledger = Ledger()
    ledger.post(0, H, account(K.FINANCE), CASH, q(500), FlowCategory.ASSET_INCOME)
    ledger.post(0, H, CASH, MARKET, q(240), FlowCategory.HOUSING_CHARGE)
    facts = HouseholdFacts(H, HEAD, {HEAD: 70.0})
    accounts = household_accounts(0, facts, ledger.entries(0), conventions)
    (head,) = accounts.persons
    assert (head.cf_paid, head.cf, head.ya, head.s) == (q(240), q(240), q(500), q(260))
    assert accounts.transfers == {}
    assert head.residual == 0


def test_the_head_bears_the_asset_reallocations_the_household_makes(
    conventions: NTAConventions,
) -> None:
    """Réallocation imputée au chef, ``D − S``, égale à ``Σ (Ya − S)`` observé : rattache I4
    au Ledger sans import croisé (C3)."""
    accounts = household_accounts(0, FACTS, step_entries(), conventions)
    imputed = impute(HEAD, imputation_inputs(accounts))
    observed = sum((p.ya - p.s for p in accounts.persons), Decimal(0))
    assert observed == q(-897)  # (−2 − 754) + (0 − 141) + 0
    assert abs(imputed[0].asset_reallocation - observed) < Decimal("1e-20")
