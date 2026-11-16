"""Courbes par âge : interpolation linéaire entre ancres, ou valeurs par paliers.

Fonctions pures partagées par la maturation (SM1), la capacité de travail (SM3) et les
besoins (SM4). Les ancres ``(x, y)`` sont triées par ``x`` strictement croissant ; la
validation en est faite au chargement de la configuration.
"""

from collections.abc import Sequence
from itertools import pairwise

type Points = Sequence[tuple[float, float]]


def piecewise_linear(points: Points, x: float) -> float | None:
    """Interpolation linéaire entre ancres, constante après la dernière ; ``None`` avant la
    première (non défini à cette abscisse)."""
    first_x, _ = points[0]
    if x < first_x:
        return None
    for (low_x, low_y), (high_x, high_y) in pairwise(points):
        if x <= high_x:
            weight = (x - low_x) / (high_x - low_x)  # dans [0, 1], même pour des écarts minuscules
            return low_y + (high_y - low_y) * weight
    return points[-1][1]


def step_lookup(points: Points, x: float, below: float = 0.0) -> float:
    """Valeur par paliers : celle du dernier seuil ≤ ``x`` ; ``below`` avant le premier."""
    value = below
    for threshold, entry in points:
        if threshold > x:
            break
        value = entry
    return value
