"""Exceptions du moteur (01 §2, 10 §1, 40 §6).

L'absence de plan applicable est un ÉVÉNEMENT, pas une exception. Une ``InvariantViolation``
arrête le run : elle n'est jamais convertie en avertissement.
"""

from family_abm.core.types import HouseholdId, Step


class FamilyAbmError(Exception):
    """Base de toutes les erreurs du moteur."""


class ConfigError(FamilyAbmError):
    """Configuration invalide (bornes, références inconnues, schéma)."""


class LedgerError(FamilyAbmError):
    """Écriture refusée par le ``Ledger`` (02 §8.2)."""


class AllocationError(FamilyAbmError):
    """Entrée incohérente pour ``allocate()``."""


class DecisionError(FamilyAbmError):
    """Problème de décision mal posé (aucune option, profil non défini à cet âge), ou esprit
    qui rend une action d'un autre domaine que sa situation (ODD v2 SM13)."""


class ProtocolError(FamilyAbmError):
    """Demande hors du langage d'actions (domaine qui n'a pas encore d'action, ODD v2 SM6)."""


class NTAError(FamilyAbmError):
    """Entrée incohérente pour la mesure NTA (écriture mal formée, foyer ou membre inconnu)."""


class OutputError(FamilyAbmError):
    """Sortie refusée : ligne non conforme au schéma, répertoire de run déjà utilisé."""


class InferenceError(FamilyAbmError):
    """Appel au modèle de langage impossible ou mal formé (ODD v2 SM18) ; dans les tests, requête
    à laquelle le LLM simulé n'a pas de réponse."""


class JournalError(InferenceError):
    """Rejeu infidèle au run enregistré : requête absente du journal, contexte qui diffère de
    l'enregistrement, réponse non lue, empreinte qui ne correspond plus à sa requête (ODD v2
    SM18 ; J93 (2)). Erreur dure : ni repli ni appel au serveur."""


class RunStateError(FamilyAbmError, RuntimeError):
    """Le modèle ne peut pas avancer : il est fermé, ou un pas qui fait délibérer est lancé
    depuis une boucle d'événements déjà en cours (un notebook, par exemple) ; passer alors par
    la commande ``run`` (J96)."""


class NotInV1Error(FamilyAbmError):
    """Fonctionnalité demandée qui n'existe pas dans la version de modèle active."""


class InvariantViolation(FamilyAbmError):  # noqa: N818 — nom normatif (01 §2)
    """Violation d'un invariant ``I1``–``I7`` (ODD SM13) : arrêt dur du run."""

    def __init__(
        self, inv_id: str, step: Step, household_id: HouseholdId | None, detail: str
    ) -> None:
        self.inv_id = inv_id
        self.step = step
        self.household_id = household_id
        self.detail = detail
        super().__init__(f"{inv_id} au pas {step}, foyer {household_id} : {detail}")

    def __reduce__(self) -> tuple[type["InvariantViolation"], tuple[str, Step, str | None, str]]:
        # Picklable : l'erreur doit traverser les processus des campagnes parallèles.
        return (type(self), (self.inv_id, self.step, self.household_id, self.detail))


class CalibrationLeakError(FamilyAbmError, RuntimeError):
    """Un pattern dont le rôle n'est pas ``calibration`` entre dans la perte (40 §6)."""


class TreatmentCalibrationError(FamilyAbmError, RuntimeError):
    """Une variable de traitement d'une expérience figure parmi les paramètres libres (40 §6)."""
