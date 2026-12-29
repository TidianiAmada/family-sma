"""Compilation du plan de ``LLMMind`` : des options choisies à l'action (ODD v2 SM16, SM13 ;
J99 ; T-121).

Le modèle de langage ne donne que des identifiants d'options, pris dans la liste présentée
(``situation.presented``) : une option, ou, pour la demande, un niveau par poste, l'alimentation
puis les autres besoins (J99 (1)). Ce module en fait le plan de la phase 1, une seule règle
inconditionnelle (SM16) : l'action de l'option choisie, que l'esprit reprend de la situation.
Aucun champ de l'action n'est rempli librement, et aucun montant (règle dure 4).

Dans l'allocation, seul le bras A de M2 est admis (J99 (2)) : la structure de l'option de
référence choisie, et pour chaque membre les niveaux qu'il a demandés (``requested_grants``),
comme chez le témoin.

Le cycle cognitif complet (mémoire, réflexion, appraisal) viendra en phase 5. Ce module
n'importe pas l'inférence (contrat C24) : il ne connaît que la situation et les options
choisies.
"""

from collections.abc import Sequence

from family_abm.core.errors import DecisionError
from family_abm.minds.mind import (
    AllocationSituation,
    CareSituation,
    DemandSituation,
    EnrollmentSituation,
    Situation,
    TimeUseSituation,
    requested_grants,
)
from family_abm.protocol.actions import (
    Action,
    AllocationAction,
    CareAction,
    DemandAction,
    EnrollmentAction,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan
from family_abm.world.presentation import Presentation


def compile_plan(situation: Situation, chosen: Sequence[str]) -> Plan:
    """Plan à une règle dont l'action est celle des options choisies.

    Parameters
    ----------
    situation
        La situation de la délibération, en lecture seule.
    chosen
        Les options choisies, par leur identifiant dans la forme écrite de la situation : une
        pour l'usage du temps, les soins, l'allocation et l'inscription ; deux pour la demande,
        l'alimentation puis les autres besoins.

    Returns
    -------
    Plan
        Une règle inconditionnelle : l'action de l'option choisie, pour le membre concerné.

    Raises
    ------
    DecisionError
        Nombre de choix autre que celui du domaine, option hors de la liste présentée,
        allocation à structure libre (bras B et C de M2), option de référence sans projection.

    Référence : ODD v2 SM16 (plan de ``LLMMind``), SM13 ; J99.
    """
    where = _where(situation)
    action: Action
    match situation, tuple(chosen):
        case TimeUseSituation(), (option,):
            action = TimeUseAction(
                kind="time_use", option=_presented(situation.presented, option, where)
            )
        case DemandSituation(), (food, other):
            presented = situation.presented
            action = DemandAction(
                kind="demand",
                food=_presented(presented, food, where),
                other=_presented(presented, other, where),
            )
        case CareSituation(), (option,):
            action = CareAction(
                kind="care",
                member=situation.member,
                option=_presented(situation.presented, option, where),
            )
        case AllocationSituation(), (option,):
            action = _allocation(situation, option, where)
        case EnrollmentSituation(), (option,):
            action = EnrollmentAction(
                kind="enrollment",
                member=situation.member,
                option=_presented(situation.presented, option, where),
            )
        case _:
            raise DecisionError(f"{where} : {len(chosen)} choix, que ce domaine n'admet pas")
    return Plan(action=action)


def single_option(situation: Situation) -> tuple[str, ...] | None:
    """Les choix que donne une liste d'une seule option : cette option, ou, pour la demande, le
    même niveau pour les deux postes ; None si la liste en présente plusieurs.

    Référence : ODD v2 SM13 (``LLMMind`` en phase 2, étape 1) ; J99 (4).
    """
    options = situation.presented.options
    if len(options) != 1:
        return None
    only = str(options[0])
    return (only, only) if isinstance(situation, DemandSituation) else (only,)


def _allocation(situation: AllocationSituation, chosen: str, where: str) -> AllocationAction:
    """Bras A : la structure de l'option de référence choisie, les niveaux demandés."""
    if situation.free_structure:
        raise DecisionError(f"{where} : structure libre (bras B ou C de M2), refusée (J99 (2))")
    option_id = _presented(situation.presented, chosen, where)
    for outlook in situation.outlooks:
        if outlook.option_id == option_id:
            return AllocationAction(
                kind="allocate", granted=requested_grants(situation), structure=outlook.structure
            )
    raise DecisionError(f"{where} : option {option_id!r} présentée sans projection")


def _presented[T](presentation: Presentation[T], chosen: str, where: str) -> T:
    """L'option présentée dont l'identifiant est ``chosen``."""
    for option in presentation.options:
        if str(option) == chosen:
            return option
    raise DecisionError(f"{where} : option {chosen!r} hors de la liste présentée")


def _where(situation: Situation) -> str:
    percept = situation.percept
    return f"pas {percept.step}, {percept.person_id}, {situation.domain.value}"
