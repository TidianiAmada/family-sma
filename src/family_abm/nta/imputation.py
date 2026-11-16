"""Couche NTA, module ``imputation`` : règle du manuel ONU (ODD SM15).

Réécrit au lot L5 : revenu disponible, déficits, entrées imputées, sorties au prorata des
surplus, reliquat financé par le chef. Calculé indépendamment de la mesure comportementale ;
l'écart entre les deux est un résultat étudié (M15).

Ne doit jamais importer ``nta.accounts`` (contrat C3).
"""
