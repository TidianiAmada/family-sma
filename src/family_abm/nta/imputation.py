"""Couche NTA, module ``imputation`` : règle du manuel ONU (ODD v1.0 SM15 ; J78).

Le module ne lit pas les transferts observés : il impute les transferts intra-ménage selon le
manuel (United Nations 2013, §7.4.1–7.4.3, pp. 146–149, et formules de l'annexe E,
pp. 193–195), à partir de la consommation mesurée de chaque membre, qui est elle-même le
résultat de l'allocation réelle :

1. ressource propre de chaque membre :
   ``X_i = Yl_i + transferts publics monétaires_i − taxes_i + inter-ménages nets_i − Cf_i``,
   où les taxes sont la TVA contenue dans sa consommation (``τg⁻``, SM14) ;
2. ``surplus_i = max(0, X_i)``, ``déficit_i = max(0, −X_i)`` ; ``S = Σ surplus``,
   ``D = Σ déficit`` ;
3. taux uniforme ``θ = min(1, D / S)`` (nul si ``S = 0``) et reliquat ``R = max(0, D − S)`` ;
4. consommation : chaque membre en déficit reçoit son déficit ; chaque non-chef verse
   ``θ·surplus_i`` ; le chef verse ``θ·surplus_chef + R − déficit_chef`` s'il est positif, et
   reçoit l'opposé sinon ; le reliquat ``R`` est financé par le chef au moyen de réallocations
   par les actifs ;
5. épargne : le surplus restant de chaque non-chef, ``(1 − θ)·surplus_i``, est versé au chef
   et épargné.

Le chef reçoit donc, en plus de son éventuel déficit net, l'épargne versée par les autres
membres : c'est la contrepartie qu'exige la nullité des transferts nets (I5), le manuel ne
donnant que les flux sortants (§7.4.1). Il porte toutes les réallocations par les actifs du
foyer, ``R − (1 − θ)·S = D − S``.

Conséquence de construction, qui borne l'interprétation de l'écart ``Δτ`` (J78 ⚑ (f)) : pour
un membre autre que le chef, I3 et I4 donnent ``τ_comportemental − τ_imputé = S_i − Ya_i``,
son épargne propre ; l'écart du chef est l'opposé de la somme de ceux des autres membres.

L'identité I4 et la nullité des transferts nets (I5) sont contrôlées par ``nta/invariants.py``.

Ne doit jamais importer ``nta.accounts`` (contrat C3).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from family_abm.core.errors import NTAError
from family_abm.core.types import PersonId

ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class ImputationInput:
    """Grandeurs d'une personne au pas qu'utilise la règle (FCFA), sans les transferts
    observés."""

    person_id: PersonId
    yl: Decimal
    public_cash: Decimal  # transferts publics monétaires reçus (pension, allocation)
    taxes: Decimal  # TVA contenue dans sa consommation
    inter_net: Decimal  # transferts inter-ménages nets
    cf: Decimal  # consommation privée hors taxe

    @property
    def own_resources(self) -> Decimal:
        """``X_i`` : revenu disponible moins consommation."""
        return self.yl + self.public_cash - self.taxes + self.inter_net - self.cf


@dataclass(frozen=True, slots=True)
class ImputedTransfers:
    """Transferts intra-ménage imputés d'une personne au pas, et réallocations par les actifs
    que la règle lui attribue (non nulles pour le chef seulement), en FCFA."""

    person_id: PersonId
    inflow: Decimal
    outflow: Decimal
    asset_reallocation: Decimal

    @property
    def net(self) -> Decimal:
        return self.inflow - self.outflow


def impute(head_id: PersonId, members: Sequence[ImputationInput]) -> tuple[ImputedTransfers, ...]:
    """Transferts imputés de chaque membre, dans l'ordre de ``members`` (FCFA, sans arrondi).

    Lève ``NTAError`` si le chef ne figure pas parmi les membres.

    Référence : ODD v1.0 SM15 (J78 (5))."""
    resources = {m.person_id: m.own_resources for m in members}
    if head_id not in resources:
        raise NTAError(f"chef {head_id} absent des membres imputés {sorted(resources)}")
    surplus = {p: max(ZERO, x) for p, x in resources.items()}
    deficit = {p: max(ZERO, -x) for p, x in resources.items()}
    total_surplus = sum(surplus.values(), ZERO)
    total_deficit = sum(deficit.values(), ZERO)
    rate = min(Decimal(1), total_deficit / total_surplus) if total_surplus > 0 else ZERO
    shortfall = max(ZERO, total_deficit - total_surplus)
    saved = {p: (1 - rate) * s for p, s in surplus.items() if p != head_id}
    head_balance = rate * surplus[head_id] + shortfall - deficit[head_id]
    result = []
    for member in members:
        person = member.person_id
        if person == head_id:
            inflow = max(ZERO, -head_balance) + sum(saved.values(), ZERO)
            outflow = max(ZERO, head_balance)
            reallocation = total_deficit - total_surplus  # = R − (1 − θ)·S, sans arrondi de θ
        else:
            inflow = deficit[person]
            outflow = rate * surplus[person] + saved[person]
            reallocation = ZERO
        result.append(ImputedTransfers(person, inflow, outflow, reallocation))
    return tuple(result)
