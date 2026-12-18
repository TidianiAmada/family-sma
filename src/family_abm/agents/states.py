"""États passifs des agents (ODD §2.2, §2.4).

Tous les états sont des ``@dataclass(slots=True)`` mutables mais **passifs** : aucune
méthode métier. La logique vit dans ``cognition/``, ``world/``, ``economy/`` et ``decision/``. Les
champs V2/V3 portent leur valeur neutre tant que leur couche est inactive. Les champs
``*_cached`` sont des caches du ``Ledger`` (seule source de vérité), tenus à jour par
abonnement et vérifiés par invariant à partir du lot L2.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from family_abm.core.types import (
    Emotion,
    HouseholdRegime,
    IntentionStatus,
    Money,
    NeedKind,
    PersonId,
    Sector,
    Status,
    Step,
)

# --- objets cognitifs [V2] (SM7–SM9)


@dataclass(slots=True)
class Intention:
    goal: str
    plan_id: str
    step_index: int  # étape courante du corps du plan
    failures: int
    status: IntentionStatus
    adopted_step: Step


# --- états de la personne (ODD §2.2)


@dataclass(slots=True)
class EconomicState:
    status: Status
    sector: Sector
    educ_years: float  # années d'études accomplies, 0–20
    enrolled: bool  # inscrit pour l'année scolaire en cours (décision annuelle, SM10)
    hours: float  # offre de travail en fraction d'un temps plein
    yl: Money = Decimal(0)  # revenu du travail acquis au pas t (encaissé en t+1)
    purse_cached: Money = Decimal(0)  # bourse personnelle (cache du Ledger)
    personal_debt_cached: Money = Decimal(0)  # dette d'études, montant dû (cache du Ledger)
    last_wage: Money = Decimal(0)  # dernier salaire mensuel (w × heures), base de la pension
    pension: Money = Decimal(0)  # pension mensuelle d'un retraité du formel (SM2)


@dataclass(slots=True)
class PhysicalState:
    health: float  # h ∈ [0, 1] ; h₀ = h*(âge) (§5.1)
    work_capacity: float  # wc = h × g(a) ∈ [0, 1] (SM3)
    sick: bool = False
    severity: float = 0.0  # gravité de l'épisode en cours, [0, 1]
    new_episode: bool = False  # épisode survenu à l'étape 0.2 du pas courant


@dataclass(slots=True)
class NeedsState:
    consumption: dict[NeedKind, Money] = field(default_factory=dict)  # x[k] réalisé au pas
    satisfaction: dict[NeedKind, float] = field(default_factory=dict)  # s[k] ∈ [0, 1]
    ration_ratio: float = 1.0  # part de la demande accordée au pas précédent


@dataclass(slots=True)
class CognitiveState:
    aspiration: dict[NeedKind, float]  # seuils A_k ; fixes en V1 (A₀(âge) à t = 0)
    # option retenue au pas précédent, par domaine : statu quo du moteur (SM6, J53)
    last_choice: dict[str, str] = field(default_factory=dict)
    beliefs: dict[str, float] = field(default_factory=dict)  # V2
    desires: list[str] = field(default_factory=list)  # V2
    intention: Intention | None = None  # V2
    memory: list[object] = field(default_factory=list)  # V2 : épisodes (SM8)


@dataclass(slots=True)
class AffectiveState:
    emotions: dict[Emotion, float] = field(default_factory=dict)  # V3, [0, 1]
    mood: float = 0.0  # V3, [−1, 1]


# --- état du foyer (ODD §2.4)


@dataclass(slots=True)
class HouseholdState:
    head_id: PersonId  # chef de ménage : décide l'allocation, possède le pot (convention NTA)
    pooling: dict[PersonId, float]  # part du revenu de chaque membre versée au pot
    cash_cached: Money = Decimal(0)  # trésorerie commune (cache du Ledger)
    assets_cached: Money = Decimal(0)  # épargne et actifs financiers
    debt_cached: Money = Decimal(0)  # dette collective, montant dû (cache du Ledger)
    # part impayée du service dû, comprise dans la dette : pas un compte du Ledger (J44)
    arrears: Money = Decimal(0)
    credit_limit: Money | None = None  # L = κ·Ȳ₁₂ (SM12), fixé au TEMPS 2 de chaque pas
    last_template: str | None = None  # gabarit retenu au pas précédent (statu quo du chef)
    # gabarits évalués, gabarit retenu, raison (journal de la décision du chef)
    alloc_log: list[dict[str, str]] = field(default_factory=list)
    bargaining: dict[PersonId, float] = field(default_factory=dict)  # V2
    regime: HouseholdRegime = HouseholdRegime.COMMON  # V3
