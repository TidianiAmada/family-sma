"""``HouseholdAgent`` — collectif imposé : budget commun, actifs, dette (ODD §2.1, §2.4).

Le foyer porte les stocks ; la décision d'allocation est prise par le chef de ménage avec
son propre moteur de décision (SM10, lot L4). Le foyer dispose de ses propres flux
aléatoires, dérivés de son indice : il produit la même trajectoire seul ou en population.
"""

import mesa

from family_abm.agents.person import PersonAgent
from family_abm.agents.states import HouseholdState
from family_abm.core.rng import RngStreams
from family_abm.core.types import HouseholdId, PersonId, Step
from family_abm.economy import actions, finance
from family_abm.economy.accounts import AccountKind
from family_abm.economy.ledger import Ledger, LedgerEntry


class HouseholdAgent(mesa.Agent):
    """Un foyer : ses membres, son état, ses flux aléatoires, le Ledger commun."""

    def __init__(
        self,
        model: mesa.Model,
        *,
        household_id: HouseholdId,
        index: int,
        state: HouseholdState,
        streams: RngStreams,
        ledger: Ledger,
    ) -> None:
        super().__init__(model)
        self.household_id = household_id
        self.index = index
        self.state = state
        self.streams = streams
        self.ledger = ledger
        self.members: list[PersonAgent] = []
        ledger.subscribe(household_id, self._sync_caches)

    def add_member(self, person: PersonAgent) -> None:
        self.members.append(person)

    def member(self, person_id: PersonId) -> PersonAgent:
        for person in self.members:
            if person.person_id == person_id:
                return person
        raise KeyError(f"{person_id} n'est pas membre de {self.household_id}")

    @property
    def head(self) -> PersonAgent:
        """Chef de ménage (convention NTA) : décide l'allocation (SM10)."""
        return self.member(self.state.head_id)

    def encash_receivables(self, step: Step) -> None:
        """Étape 0.3 : encaissement des revenus acquis au pas précédent (ODD §3.3, SM11)."""
        for person in self.members:
            actions.encash(
                self.ledger,
                step,
                self.household_id,
                person.person_id,
                self.state.pooling[person.person_id],
            )

    # --- caches du Ledger (règle 4), vérifiés par I1

    def _sync_caches(self, entry: LedgerEntry) -> None:
        """Met à jour les caches d'état touchés par une écriture de ce foyer."""
        for account in (entry.src, entry.dst):
            balance = self.ledger.balance(account)
            kind = account.kind
            if kind is AccountKind.CASH:
                self.state.cash_cached = balance
            elif kind is AccountKind.ASSETS:
                self.state.assets_cached = balance
            elif kind is AccountKind.DEBT:
                self.state.debt_cached = finance.owed(balance)
            elif kind is AccountKind.PURSE and account.owner is not None:
                self.member(account.owner).econ.purse_cached = balance
            elif kind is AccountKind.PERSONAL_DEBT and account.owner is not None:
                self.member(account.owner).econ.personal_debt_cached = finance.owed(balance)
