"""Imputation des transferts intra-ménage selon le manuel ONU (ODD v1.0 SM15 ; J78).

Formules de l'annexe E du manuel : taux uniforme ``θ = min(1, D/S)`` sur les surplus, déficits
couverts, reliquat ``max(0, D − S)`` financé par le chef sur ses actifs, surplus restant des
non-chefs versé au chef et épargné.
"""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from family_abm.core.errors import NTAError
from family_abm.core.types import NTA_CONTEXT
from family_abm.nta.imputation import ImputationInput, impute

HEAD, ADULT, CHILD = "h0001-p0", "h0001-p1", "h0001-p2"
D = Decimal
TOLERANCE = D(10) ** (8 - NTA_CONTEXT.prec)
"""Tolérance relative : 10⁸ unités du dernier chiffre significatif de ``NTA_CONTEXT``."""


def _member(
    person: str, yl: int, cf: int, *, cash: int = 0, taxes: int = 0, inter: int = 0
) -> ImputationInput:
    return ImputationInput(person, D(yl), D(cash), D(taxes), D(inter), D(cf))


def test_surpluses_fund_deficits_at_a_uniform_rate_and_the_rest_is_saved_by_the_head() -> None:
    # X : chef 1000 − 36 + 100 − 300 = 764 ; membre 600 + 300 − 27 − 550 = 323 ; enfant −190
    members = [
        _member(HEAD, 1000, 300, taxes=36, inter=100),
        _member(ADULT, 600, 550, cash=300, taxes=27),
        _member(CHILD, 0, 190),
    ]
    head, adult, child = impute(HEAD, members)
    rate = D(190) / D(1087)
    assert (child.inflow, child.outflow) == (D(190), D(0))
    # le membre verse θ·323 pour la consommation et le reste, (1 − θ)·323, au chef
    assert abs(adult.outflow - D(323)) < TOLERANCE and adult.inflow == 0
    assert abs(head.outflow - rate * 764) < TOLERANCE
    assert abs(head.inflow - (1 - rate) * 323) < TOLERANCE
    assert abs(head.net - D(133)) < TOLERANCE
    # réallocations par les actifs du chef : D − S = 190 − 1087
    assert abs(head.asset_reallocation - D(-897)) < TOLERANCE
    assert adult.asset_reallocation == child.asset_reallocation == 0


def test_the_head_funds_the_shortfall_on_assets() -> None:
    # X : chef 100 ; membre −250 ; enfant −150 → D = 400, S = 100, θ = 1, reliquat 300
    head, adult, child = impute(
        HEAD, [_member(HEAD, 400, 300), _member(ADULT, 50, 300), _member(CHILD, 0, 150)]
    )
    assert (adult.inflow, child.inflow) == (D(250), D(150))
    assert (head.inflow, head.outflow) == (D(0), D(400))
    assert head.asset_reallocation == D(300)


def test_a_head_in_deficit_is_funded_like_the_others() -> None:
    # X : chef −200 ; membre 500 → θ = 0,4 ; le membre verse 200 au chef, et le reste, 300
    head, adult = impute(HEAD, [_member(HEAD, 0, 200), _member(ADULT, 600, 100)])
    assert (head.inflow, head.outflow) == (D(200) + D(300), D(0))
    assert (adult.inflow, adult.outflow) == (D(0), D(500))
    assert head.asset_reallocation == D(-300)


def test_the_head_must_be_among_the_members() -> None:
    with pytest.raises(NTAError, match="chef h0001-p0 absent"):
        impute(HEAD, [_member(ADULT, 100, 50)])


amounts = st.integers(min_value=0, max_value=10**7)


@given(
    st.lists(st.tuples(amounts, amounts, amounts, amounts), min_size=1, max_size=8),
    st.integers(min_value=0, max_value=7),
)
def test_imputed_transfers_balance_and_close_each_identity(
    values: list[tuple[int, int, int, int]], head_index: int
) -> None:
    members = [
        _member(f"h0001-p{i}", yl, cf, cash=cash, taxes=taxes)
        for i, (yl, cf, cash, taxes) in enumerate(values)
    ]
    head = members[head_index % len(members)].person_id
    imputed = impute(head, members)
    resources = sum((m.own_resources for m in members), D(0))
    # précision décimale (28 chiffres) relative à l'ampleur des montants
    tolerance = TOLERANCE * (1 + sum(sum(row) for row in values))
    assert abs(sum((t.net for t in imputed), D(0))) < tolerance  # I5
    for member, transfers in zip(members, imputed, strict=True):
        assert transfers.person_id == member.person_id
        assert transfers.inflow >= 0 and transfers.outflow >= 0
        if member.person_id == head:
            # le chef porte les réallocations du foyer : D − S = −Σ X
            assert abs(transfers.asset_reallocation + resources) < tolerance
        else:
            assert abs(transfers.net + member.own_resources) < tolerance  # un non-chef : −X
            assert transfers.asset_reallocation == 0
