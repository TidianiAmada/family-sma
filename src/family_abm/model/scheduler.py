"""Les étapes d'un pas mensuel, explicitement nommées (ODD §3.1, D-06).

Ordre normatif : ÉTAPE 0 (environnement et horloge : vieillissement et maturation, chocs,
encaissement des revenus acquis en t−1) → TEMPS 1 (perception et demande, synchrone) →
TEMPS 2 (arbitrage par le chef de ménage) → TEMPS 3 (actions, puis clôture du foyer :
finance, Ledger, invariants) → mesure NTA → collecte. Règle fermée : aucun agent ne
consomme avant l'allocation du foyer (TEMPS 2).

Le lot L1 n'implémente que l'étape 0.1 ; chaque lot remplit les étapes de son
sous-modèle (``docs/PLAN_ALIGNEMENT_ODD.md``).
"""

from enum import StrEnum

from family_abm.agents.household import HouseholdAgent


class Phase(StrEnum):
    ENVIRONMENT = "environment"  # étape 0 : âge et maturation, chocs, encaissements
    TIME1 = "time1"  # perception et demande (synchrone sur l'état figé de t−1)
    TIME2 = "time2"  # arbitrage : le chef décide, le foyer exécute
    TIME3 = "time3"  # actions (ordre aléatoire, sans effet)
    CLOSE = "close"  # finance, clôture du Ledger, invariants I1, I2, I6, I7
    MEASURE = "measure"  # couche NTA (SM14, SM15), invariants I3–I5
    COLLECT = "collect"  # observation


def grow_older(household: HouseholdAgent) -> None:
    """Étape 0.1 : chaque membre vieillit d'un mois et son profil est recalculé (SM1)."""
    for person in household.members:
        person.grow_older()
