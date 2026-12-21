"""Témoin ``RuleMind`` (ODD v2 SM21) : le satisficing de l'ODD v1.0 (SM6) et le choix du chef
(SM10), adaptés au langage d'actions et derrière ``Mind.deliberate()``.

- ``rule_mind`` : l'esprit témoin et son état (ses aspirations ; le statu quo est un fait du
  monde, J88), ses traces envoyées au collecteur injecté (J72 (2)) ;
- ``satisficing`` : le moteur de satisficing et le vocabulaire des problèmes de décision ;
- ``domains`` : les domaines de décision (options, critères, valeurs lues dans la situation) et
  les préférences du chef.

Les gabarits G1–G6 sont des options de référence de la configuration, que le monde projette et
met dans la situation du chef (``world.projection``, J85) : le témoin n'importe ni l'allocation
ni sa projection (contrat C19). Seul le modèle construit un témoin ; le monde et les agents ne
connaissent que l'interface ``Mind`` (contrat C10). Le témoin n'écrit pas au Ledger (contrat
C8).
"""
