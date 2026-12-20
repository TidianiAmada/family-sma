"""Un pas NTA écrit à la main (ODD v1.0 SM14, SM15) : foyer de trois personnes, chef de
45 ans, membre actif pensionné de 40 ans, enfant de 2 ans ; montants attendus dans
``tests/unit/test_nta_accounts.py``."""

from family_abm.core.types import NeedKind, q
from family_abm.nta.accounts import HouseholdFacts
from family_abm.world.accounts import AccountId, AccountKind, FlowCategory
from family_abm.world.ledger import Ledger, LedgerEntry

H = "h0001"
HEAD, ADULT, CHILD = "h0001-p0", "h0001-p1", "h0001-p2"
FACTS = HouseholdFacts(H, HEAD, {HEAD: 45.0, ADULT: 40.0, CHILD: 2.0})
K = AccountKind


def account(kind: AccountKind, owner: str | None = None) -> AccountId:
    return AccountId(kind, owner)


CASH, ASSETS, DEBT = account(K.CASH, H), account(K.ASSETS, H), account(K.DEBT, H)
STATE, MARKET = account(K.STATE), account(K.MARKET)


def step_entries() -> list[LedgerEntry]:
    ledger = Ledger()

    def post(
        src: AccountId,
        dst: AccountId,
        amount: int,
        category: FlowCategory,
        need: NeedKind | None = None,
        beneficiary: str | None = None,
    ) -> None:
        ledger.post(0, H, src, dst, q(amount), category, need=need, beneficiary=beneficiary)

    for person, wage in ((HEAD, 1000), (ADULT, 600)):
        post(account(K.EMPLOYERS), account(K.RECEIVABLE, person), wage, FlowCategory.LABOR_INCOME)
    post(account(K.RECEIVABLE, HEAD), CASH, 1000, FlowCategory.ENCASHMENT)
    post(account(K.RECEIVABLE, ADULT), CASH, 400, FlowCategory.ENCASHMENT)  # mis en commun
    post(account(K.RECEIVABLE, ADULT), account(K.PURSE, ADULT), 200, FlowCategory.ENCASHMENT)
    post(STATE, CASH, 300, FlowCategory.PUBLIC_CASH_TRANSFER, beneficiary=ADULT)  # pension
    post(
        account(K.OTHER_HOUSEHOLDS),
        CASH,
        100,
        FlowCategory.INTER_HOUSEHOLD_TRANSFER,
        beneficiary=HEAD,
    )
    post(CASH, MARKET, 240, FlowCategory.HOUSING_CHARGE)  # parts 100, 100, 40
    for person, grant in ((HEAD, 300), (ADULT, 500), (CHILD, 200)):
        post(CASH, account(K.MEMBER, person), grant, FlowCategory.ALLOCATION)
    consumption = (
        (K.MEMBER, ADULT, NeedKind.FOOD, 300),
        (K.MEMBER, ADULT, NeedKind.OTHER, 118),
        (K.PURSE, ADULT, NeedKind.OTHER, 59),
        (K.MEMBER, CHILD, NeedKind.FOOD, 150),
        (K.MEMBER, HEAD, NeedKind.OTHER, 236),
    )
    for kind, person, need, amount in consumption:
        post(
            account(kind, person),
            MARKET,
            amount,
            FlowCategory.PRIVATE_CONSUMPTION,
            need=need,
            beneficiary=person,
        )
    for person, rest in ((HEAD, 64), (ADULT, 82), (CHILD, 50)):
        post(account(K.MEMBER, person), CASH, rest, FlowCategory.ALLOCATION_RETURN)
    for person in (HEAD, ADULT, CHILD):
        post(
            STATE, MARKET, 10, FlowCategory.PUBLIC_INKIND, need=NeedKind.HEALTH, beneficiary=person
        )
    post(account(K.FINANCE), CASH, 5, FlowCategory.ASSET_INCOME)
    post(DEBT, account(K.LENDERS), 7, FlowCategory.INTEREST_ACCRUED)
    post(CASH, ASSETS, 100, FlowCategory.SAVING_DEPOSIT)
    return list(ledger.entries(0))
