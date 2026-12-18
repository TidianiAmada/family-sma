"""Gabarits d'allocation du chef (ODD v1.0 SM10), en attente de répartition.

Depuis T-110, les modules du monde sont dans ``world/``. ``allocation`` mêle l'ordre de
financement d'un déficit, le service de la dette et l'exécution des paliers (monde, SM6, SM9)
et les gabarits G1–G6 du chef (témoin ``RuleMind``). J67 a tranché J64 (1) : les gabarits sont
compilés dans l'action ``allocate`` (``Template.structure``) ; l'exécution des paliers ira à
l'exécuteur du monde (T-112), les gabarits et la projection du chef à ``baseline/`` (T-113).
"""
