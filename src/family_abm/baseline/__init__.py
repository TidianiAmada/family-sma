"""Témoin ``RuleMind`` (ODD v2 SM21) : le satisficing de l'ODD v1.0 (SM6) et le choix du
gabarit par le chef (SM10), adaptés au langage d'actions et derrière ``Mind.deliberate()``.

- ``rule_mind`` : l'esprit témoin et son état (aspirations, statu quo), ses traces envoyées au
  collecteur injecté (J72 (2)) ;
- ``satisficing`` : le moteur de satisficing et le vocabulaire des problèmes de décision ;
- ``domains`` : les domaines « demande » et « allocation » ;
- ``templates`` : les gabarits G1–G6, leur compilation dans l'action ``allocate`` et la
  projection du chef.

Seul le modèle construit un témoin ; le monde et les agents ne connaissent que l'interface
``Mind`` (contrat C10). Le témoin n'écrit pas au Ledger (contrat C8).
"""
