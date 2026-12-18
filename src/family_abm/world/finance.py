"""Épargne, actifs et dette (ODD v1.0 SM12 ; v2 SM9) : calculs purs.

Plafond de crédit et montant dû d'un compte de passif. Les écritures (stocks initiaux,
mouvements de trésorerie, d'actifs et de dette, dettes d'études) sont passées par l'exécuteur
du monde (``world.executor``, T-112) ; le financement d'un déficit (trésorerie → actifs →
emprunt) est calculé par ``world.allocation``.
"""

from collections.abc import Sequence
from decimal import Decimal

from family_abm.core.types import Money, q


def owed(balance: Money) -> Money:
    """Montant dû d'un compte de passif (solde ≤ 0) ; zéro sans signe."""
    return -balance if balance else balance.copy_abs()


def credit_limit(pooled_income: Sequence[Money], multiple: float, window: int) -> Money:
    """Plafond ``L = κ·Ȳ``, Ȳ moyenne mensuelle du revenu mis en commun sur ``window`` mois
    (ou sur les mois disponibles en début de simulation, J53)."""
    recent = list(pooled_income)[-window:]
    if not recent:
        return q(0)
    mean = sum(recent, q(0)) / len(recent)
    return q(mean * Decimal(repr(multiple)))
