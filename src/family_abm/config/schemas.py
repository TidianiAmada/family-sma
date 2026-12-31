"""Modèles Pydantic v2 de la configuration (ODD Annexe C, 03 pour la mécanique).

Tous les modèles sont ``frozen=True`` et ``extra="forbid"`` : une clé inconnue est une
faute de frappe, refusée au chargement. Les bornes déclarées ici sont **structurelles**
(une probabilité est dans [0, 1], un montant est ≥ 0, K ≥ 1) ; les valeurs du modèle vivent
dans ``config/*.yaml``. Chaque bloc peut porter ``provenance`` et ``source``.

``SimulationConfig`` est l'arbre résolu unique : les clés de ``simulation.yaml`` à la racine,
puis un espace de noms par fichier (``profile_schedule``, ``household`` ; les fichiers des
lots suivants s'ajoutent de même). Un chemin pointé de surcharge s'y applique donc tel quel.
Les briques communes sont dans ``config.base``, les conventions de la mesure NTA dans
``config.nta``.
"""

from datetime import date
from enum import StrEnum
from itertools import pairwise
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from family_abm.config.base import (
    Amount,
    ConfigModel,
    Share,
    Table,
    ValueProvenance,
    checked_table,
)
from family_abm.config.inference import InferenceSettings, PromptTemplates
from family_abm.config.nta import NTAConventions
from family_abm.core.types import (
    MONTHS_PER_YEAR,
    DecisionDomain,
    DeliberationRegime,
    RoleLabel,
    Sector,
    Sex,
    Status,
)
from family_abm.protocol.actions import AllocationStructure, EducationOwnTier, TieredStructure

# --- types de base


class Treatment(StrEnum):
    """Traitement d'un paramètre dans le registre : FIXÉ, DIRECT, CALIBRÉ, EXPLORÉ (ODD §0)."""

    CALIBRATE = "CALIBRATE"
    FIX = "FIX"
    FIX_LIT = "FIX_LIT"
    EXPLORE = "EXPLORE"
    DIRECT = "DIRECT"


ModelVersion = Literal["v1", "v2", "v3"]
MODEL_VERSIONS: tuple[str, ...] = get_args(ModelVersion)
"""Versions (couches) du modèle, dans l'ordre (S8, ODD §0)."""

Age = Annotated[float, Field(ge=0.0)]
MAX_EDUC_YEARS = 20.0  # années d'études accomplies, bornées à [0, 20] (ODD §2.2)


def _unique[T](items: tuple[T, ...]) -> tuple[T, ...]:
    if len(set(items)) != len(items):
        raise ValueError(f"doublons : {list(items)}")
    return items


class Toggle(ConfigModel):
    enabled: bool


# --- simulation.yaml


class ModelSettings(ConfigModel):
    version: ModelVersion  # niveau cognitif (SM20) : couches actives jusqu'à celle-ci


class DemographySettings(ConfigModel):
    mode: Literal["fixed_cohort"]  # D-24 — cohorte fixe


class DataSettings(ConfigModel):
    # Ici ``source`` est la source de données (Q6), pas la métadonnée de provenance.
    source: Literal["synthetic", "nta_profiles", "ehcvm"]


class LoopsSettings(ConfigModel):
    b2: Toggle
    b3: Toggle


class CognitionSettings(ConfigModel):
    bdi: Toggle
    memory: Toggle
    discounting: Toggle


class DeliberationSettings(ConfigModel):
    """Régime de délibération du run, le même pour tous les esprits (ODD v2 SM6.3, J71)."""

    regime: DeliberationRegime


class SituationSettings(ConfigModel):
    """Contenu des situations rendu par ``LLMMind`` (ODD v2 §1.4 ; J82 (D1), J85)."""

    # projections des options de référence dans le prompt d'allocation (bras A et B de M2 ;
    # faux : bras C) ; lu par LLMMind (phase 2), sans effet sur le témoin
    outlooks: bool


class ChecksSettings(ConfigModel):
    invariants: bool
    invariant_run_sample_rate: float = Field(gt=0.0, le=1.0)
    invariant_period_unsampled: int = Field(ge=1)

    @field_validator("invariants")
    @classmethod
    def _never_disabled(cls, value: bool) -> bool:
        if not value:
            raise ValueError(
                "les invariants ne peuvent pas être désactivés (règle 5 ; réduire "
                "invariant_run_sample_rate après la porte V1)"
            )
        return value


class CollectSettings(ConfigModel):
    person_steps: bool
    household_steps: bool
    ledger: bool
    decisions: Literal["all", "sample", "none"]
    decisions_sample_households: int = Field(ge=0)
    situations: bool  # situation de chaque délibération, colonne de ``mind_traces`` (J86)
    nta: bool


class OutputSettings(ConfigModel):
    dir: str
    collect: CollectSettings


# --- profile_schedule.yaml (ODD §2.3, SM1)

Anchor = tuple[Age, float]


class ScheduledParameter(ConfigModel):
    """Ancres ``[âge en années, valeur]`` à âges strictement croissants (SM1).

    Interpolation linéaire entre ancres, valeur constante après la dernière ; avant la
    première ancre, le paramètre n'est pas défini à cet âge (« — » du tableau de l'ODD).
    ``integer`` : paramètre entier, arrondi stochastiquement à chaque usage (D-03).
    """

    anchors: tuple[Anchor, ...] = Field(min_length=1)
    integer: bool = False
    active_since: ModelVersion

    @field_validator("anchors")
    @classmethod
    def _increasing(cls, anchors: tuple[Anchor, ...]) -> tuple[Anchor, ...]:
        ages = [age for age, _ in anchors]
        if any(later <= earlier for earlier, later in pairwise(ages)):
            raise ValueError(f"âges d'ancrage non strictement croissants : {ages}")
        return anchors

    def bounded(self, name: str, low: float, high: float | None = None) -> Self:
        values = [value for _, value in self.anchors]
        if any(value < low or (high is not None and value > high) for value in values):
            raise ValueError(f"{name} : valeurs {values} hors de [{low}, {high}]")
        return self


class PerceptionAges(ConfigModel):
    """Filtres de perception par âge (ODD §4.1 Sensing, SM5)."""

    budget_signal_age: Age  # avant : rien du budget du foyer
    budget_exact_age: Age  # à partir de : budget exact ; entre les deux : « serré / normal »
    debt_age: Age  # dette du foyer perçue à partir de cet âge
    # « serré » si couverture moyenne du pas précédent < seuil ; seuil aussi du déclencheur
    # « coverage » sur la part servie de chaque membre (ODD v2 SM6.3, J71)
    tight_coverage_threshold: Share

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.budget_signal_age > self.budget_exact_age:
            raise ValueError("budget_signal_age doit précéder budget_exact_age")
        return self


class AspirationAdaptation(ConfigModel):
    """Adaptation de l'aspiration à l'expérience [V2] (Simon 1955 ; ODD SM6, J41).

    Après ``failures_before_lowering`` échecs consécutifs, l'aspiration baisse de
    ``step_down`` ; après un résultat particulièrement satisfaisant, elle monte de
    ``step_up``. Bornes : [A_min, 1 + α_asp] (SM6).
    """

    active_since: ModelVersion
    step_down: Share  # pas_baisse
    step_up: Share  # pas_hausse
    failures_before_lowering: int = Field(ge=1)  # k_echecs


INTEGER_PARAMETERS = frozenset({"max_alternatives", "memory_capacity", "reconsideration_period"})
"""Paramètres entiers, arrondis stochastiquement à chaque usage (SM1 : K, M, R). H est réel,
le dernier mois projeté étant pondéré par sa partie fractionnaire (SM6, J40)."""
DEFINED_FROM_BIRTH = frozenset(
    {"max_alternatives", "planning_horizon", "aspiration_init", "impulsivity", "memory_capacity"}
)
"""Paramètres sans « — » dans le tableau du §2.3 : leur première ancre est à 0 an."""
SCAFFOLD_PARAMETERS = frozenset(
    {
        "max_alternatives",
        "planning_horizon",
        "impulsivity",
        "memory_capacity",
        "reconsideration_period",
    }
)
"""Paramètres d'échafaudage, les mêmes pour les deux esprits : le monde applique K et ι à la
liste présentée et R à l'échéance des plans, et remet H dans les situations (ODD v2 SM13 ; J72
(5), J88) ; M bornera la mémoire de l'esprit, par une voie à définir en phase 5 (⚑ J88 (j)).
Liste explicite : un test exige que chaque paramètre du
calendrier soit classé ici, dans ``WITNESS_PREFERENCES`` ou dans
``INITIALIZATION_PARAMETERS``."""
WITNESS_PREFERENCES = frozenset(
    {"restraint", "present_bias", "discount_factor", "stress_sensitivity"}
)
"""Paramètres du calendrier qui sont des préférences du seul témoin (θ_ret, β, δ, ς ; J82 (2),
J88) : ni remis aux esprits, ni appliqués par le monde ; ``LLMMind`` n'en reçoit aucun
équivalent explicite (ODD v2 §2.4, SM13). En V1, seul θ_ret est actif."""
INITIALIZATION_PARAMETERS = frozenset({"aspiration_init"})
"""Paramètres du calendrier qui ne servent qu'à l'initialisation : A₀ (§5.1, J41), lu par le
modèle et passé au constructeur du témoin, jamais remis aux esprits (J72 (5))."""
ACTIVE_FROM_THE_START = INITIALIZATION_PARAMETERS | {
    "max_alternatives",
    "planning_horizon",
    "impulsivity",
    "restraint",
}
"""Paramètres actifs dès la v1 : A₀ (A_k = A₀ dès la v1, J41) ; K, H et ι, que le monde
applique dès la v1 ; θ_ret, que lit le satisficing de la v1 (SM6, SM20 ; J88)."""


class ProfileScheduleSettings(ConfigModel):
    """Calendrier de maturation (ODD §2.3) : un paramètre = ses ancres d'âge."""

    max_alternatives: ScheduledParameter  # K
    planning_horizon: ScheduledParameter  # H (mois)
    aspiration_init: ScheduledParameter  # A₀ (initialisation des aspirations, §5.1)
    impulsivity: ScheduledParameter  # ι
    restraint: ScheduledParameter  # θ_ret : retenue de la demande, défini dès 12 ans (J53)
    memory_capacity: ScheduledParameter  # M [V2]
    reconsideration_period: ScheduledParameter  # R (mois) : échéance des plans (v2 SM6.3, J71)
    present_bias: ScheduledParameter  # β [V2]
    discount_factor: ScheduledParameter  # δ mensuel [V2]
    stress_sensitivity: ScheduledParameter  # ς [V3]
    aspiration_adaptation: AspirationAdaptation  # [V2]
    perception: PerceptionAges

    @model_validator(mode="after")
    def _structural_bounds(self) -> Self:
        self.max_alternatives.bounded("max_alternatives", 1.0)
        self.planning_horizon.bounded("planning_horizon", 0.0)
        self.aspiration_init.bounded("aspiration_init", 0.0)
        self.impulsivity.bounded("impulsivity", 0.0, 1.0)
        self.restraint.bounded("restraint", 0.0)
        self.memory_capacity.bounded("memory_capacity", 0.0)
        self.reconsideration_period.bounded("reconsideration_period", 1.0)
        self.present_bias.bounded("present_bias", 0.0, 1.0)
        self.discount_factor.bounded("discount_factor", 0.0, 1.0)
        self.stress_sensitivity.bounded("stress_sensitivity", 0.0)
        return self

    @model_validator(mode="after")
    def _model_properties(self) -> Self:
        """Propriétés fixées par l'ODD, pas des paramètres : entiers, définition dès 0 an,
        activité dès la v1."""
        for name, parameter in self.parameters().items():
            if parameter.integer != (name in INTEGER_PARAMETERS):
                expected = "entier" if name in INTEGER_PARAMETERS else "réel"
                raise ValueError(f"{name} : paramètre {expected} (ODD SM1), integer mal déclaré")
            if name in DEFINED_FROM_BIRTH and parameter.anchors[0][0] != 0:
                raise ValueError(f"{name} : première ancre attendue à 0 an (ODD §2.3)")
            if name in ACTIVE_FROM_THE_START and parameter.active_since != MODEL_VERSIONS[0]:
                raise ValueError(f"{name} : paramètre actif dès la v1 (SM6, SM20 ; J41)")
        return self

    def parameters(self) -> dict[str, ScheduledParameter]:
        """Paramètres du calendrier, par nom (hors filtres de perception)."""
        return {name: value for name, value in self if isinstance(value, ScheduledParameter)}


# --- household.yaml (ODD §2.4, §5.1)


class MemberSpec(ConfigModel):
    """Un membre du foyer stylisé à t = 0 (ODD §5.1)."""

    key: str
    role: RoleLabel  # étiquette seulement (D-01)
    age: int = Field(ge=0)  # années révolues à t = 0 ; age_m = 12 × age exactement
    sex: Sex
    status: Status
    sector: Sector
    educ_years: float = Field(ge=0.0, le=MAX_EDUC_YEARS)
    hours: Share  # offre de travail en fraction d'un temps plein
    pooling: Share  # part du revenu versée au pot commun
    personal_debt: Amount = 0.0  # dette d'études (aîné)

    @model_validator(mode="after")
    def _activity_matches_status(self) -> Self:
        working = {Status.EMPLOYED, Status.STUDENT_WORKER}
        if self.status in working and self.sector is Sector.NONE:
            raise ValueError(f"{self.key} : statut {self.status} sans secteur")
        if self.status not in working | {Status.RETIRED} and self.sector is not Sector.NONE:
            raise ValueError(f"{self.key} : secteur {self.sector} pour le statut {self.status}")
        if self.status not in working and self.hours > 0:
            raise ValueError(f"{self.key} : {self.hours} temps plein pour le statut {self.status}")
        if self.status is Status.RETIRED:  # pension initiale inconnue avant la V3 (J51)
            raise ValueError(f"{self.key} : statut retired refusé à t = 0 (J51)")
        return self


class InitialStocks(ConfigModel):
    """Stocks du foyer à t = 0 (ODD §5.1)."""

    cash_months: Amount  # trésorerie = n mois de dépenses de référence
    assets: Amount
    debt: Amount


class StylizedHousehold(ConfigModel):
    head: str  # clé du chef de ménage (convention NTA)
    members: tuple[MemberSpec, ...] = Field(min_length=1)
    initial_stocks: InitialStocks
    # clés des membres qui ont LLMMind dans un run --mind llm ; les autres ont le témoin
    # (ODD v2 SM13, Esprit par membre ; J101 (1)) : par identifiant, jamais par rôle
    llm_members: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _references(self) -> Self:
        keys = tuple(m.key for m in self.members)
        _unique(keys)
        if self.head not in keys:
            raise ValueError(f"head {self.head!r} n'est pas un membre ({list(keys)})")
        _unique(self.llm_members)
        unknown = [key for key in self.llm_members if key not in keys]
        if unknown:
            raise ValueError(f"llm_members {unknown} : pas des membres ({list(keys)})")
        return self


HeadCriterion = Literal["vital", "schooling", "debt", "own_needs", "buffer"]


class ReferenceOption(ConfigModel):
    """Option de référence de l'allocation : une structure de l'action ``allocate`` (ODD v2
    SM6.1) et son identifiant stable, repris dans les traces. Le monde la projette sans
    connaître les gabarits de la v1.0, dont les identifiants gardent les noms (J85)."""

    id: str = Field(min_length=1)
    structure: AllocationStructure

    @model_validator(mode="after")
    def _priority_after_the_slash(self) -> Self:
        """Ce qui suit la barre oblique d'un identifiant, s'il y en a une, est la ``priority`` du
        palier propre aux études : la consigne de l'allocation le dit au modèle de langage
        (J107 (1)), et un identifiant qui le démentirait mettrait un fait faux dans le prompt."""
        _, slash, suffix = self.id.partition("/")
        if not slash:
            return self
        structure = self.structure
        education = structure.education if isinstance(structure, TieredStructure) else None
        if not isinstance(education, EducationOwnTier) or suffix != education.priority:
            raise ValueError(
                f"identifiant {self.id!r} : après la barre oblique, la priority du palier propre"
                " aux études (J107 (1))"
            )
        return self


class AllocationSettings(ConfigModel):
    """Allocation du foyer par le chef (ODD v2 SM6.1, SM13, SM21 ; v1.0 SM10).

    - ``reference_options`` et ``debt_income_months`` : ce que le monde projette et remet aux deux
      esprits (J85) ;
    - ``choice_set`` : structures que le chef peut choisir (bras de M2, §1.4) : ``reference``,
      les seules options de référence présentées ; ``free``, toute structure de l'action
      ``allocate``. Sans effet sur le témoin, qui choisit toujours dans la liste présentée ;
    - ``criteria_order``, ``debt_tolerance`` et ``buffer_months`` : préférences du témoin.

    ρ_x et s_res, lus à l'exécution d'une structure, sont dans ``Finance`` (J69).
    """

    reference_options: tuple[ReferenceOption, ...] = Field(min_length=1)
    debt_income_months: int = Field(ge=1)  # 12 : dénominateur de C3, en mois de revenu (SM10)
    choice_set: Literal["reference", "free"]
    criteria_order: tuple[HeadCriterion, ...]  # priorité des critères (Annexe D, Q-E)
    debt_tolerance: float = Field(ge=0.0)  # D_tol : dette / (12 × revenu mis en commun), C3
    buffer_months: float = Field(ge=0.0)  # b_buf : trésorerie résiduelle en mois de dépenses, C5

    @model_validator(mode="after")
    def _criteria(self) -> Self:
        if sorted(self.criteria_order) != sorted(get_args(HeadCriterion)):
            raise ValueError(f"criteria_order : C1 à C5, une fois chacun ({self.criteria_order})")
        _unique(tuple(option.id for option in self.reference_options))
        # deux options de même structure auraient les mêmes projections : elles compteraient
        # deux fois dans la liste présentée, bornée à K options (J88)
        _unique(tuple(option.structure for option in self.reference_options))
        return self


class HouseholdSettings(ConfigModel):
    stylized: StylizedHousehold
    allocation: AllocationSettings
    provenance_by_path: dict[str, ValueProvenance] = Field(default_factory=dict)


# --- economic_params.yaml (ODD SM2, SM3, SM4 : F_house)


class Earnings(ConfigModel):
    """Équation de gains (SM2), salaire mensuel équivalent temps plein :
    ``ln w = b₀ + b_e·educ + b_x·exp + b_x2·exp² + b_F·[F] + b_inf·[informel]``,
    ``exp = max(0, a − educ − school_start_age)``."""

    intercept: float  # b₀
    education: float  # b_e
    experience: float  # b_x
    experience_squared: float  # b_x2
    female: float  # b_F
    informal: float  # b_inf
    school_start_age: Age


class EmploymentGroup(ConfigModel):
    """Taux d'emploi e et part informelle d'un groupe âge × sexe × éducation (SM2, DIRECT)."""

    sex: Sex
    age: tuple[Age, Age]  # [min, max[
    educ_years: tuple[float, float]  # [min, max[
    employment_rate: float = Field(gt=0.0, lt=1.0)
    informal_share: Share


class LossRates(ConfigModel):
    """Probabilité mensuelle de perte d'emploi par secteur (SM2, EXPLORÉ)."""

    formal: Share
    informal: Share


class Labour(ConfigModel):
    """Transitions d'emploi mensuelles (SM2, flux ``labour``)."""

    p_loss: LossRates  # occupé → chômeur, par secteur
    groups: tuple[EmploymentGroup, ...] = Field(min_length=1)
    min_work_age: Age  # travail des enfants exclu avant cet âge (Q-G)

    @model_validator(mode="after")
    def _groups_tile_the_population(self) -> Self:
        """Pour chaque sexe, les tranches d'âge se suivent sans trou ni chevauchement à
        partir de ``min_work_age`` ; dans chaque tranche, les tranches d'études couvrent
        [0, 20] ans de la même façon. Chaque personne en âge de travailler a ainsi un et un
        seul groupe."""
        for sex in Sex:
            groups = [g for g in self.groups if g.sex is sex]
            ages = sorted({g.age for g in groups})
            if not ages or ages[0][0] > self.min_work_age:
                raise ValueError(
                    f"labour.groups : âges non couverts dès {self.min_work_age} ({sex})"
                )
            _contiguous(ages, f"labour.groups ({sex}) : âges")
            for band in ages:
                educ = sorted(g.educ_years for g in groups if g.age == band)
                _contiguous(educ, f"labour.groups ({sex}, {band}) : années d'études")
                if educ[0][0] > 0 or educ[-1][1] <= MAX_EDUC_YEARS:
                    raise ValueError(
                        f"labour.groups ({sex}, {band}) : années d'études {educ} ne couvrent "
                        f"pas [0, {MAX_EDUC_YEARS}]"
                    )
        return self


def _contiguous(bands: list[tuple[float, float]], name: str) -> None:
    """Intervalles ``[min, max[`` non vides, triés, qui se suivent exactement."""
    if any(low >= high for low, high in bands):
        raise ValueError(f"{name} : intervalle vide dans {bands}")
    if any(earlier[1] != later[0] for earlier, later in pairwise(bands)):
        raise ValueError(f"{name} : trou ou chevauchement dans {bands}")


class Retirement(ConfigModel):
    formal_age: Age  # a_ret, âge légal (secteur formel)
    pension_rate: Share  # τ_pens × dernier salaire


class Severity(ConfigModel):
    low: float = Field(gt=0.0, le=1.0)  # ξ_min > 0 : un épisode a toujours une gravité
    high: Share  # ξ_max

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.low > self.high:
            raise ValueError("severity : low > high")
        return self


class HealthParams(ConfigModel):
    """Santé et capacité de travail (SM2 chocs, SM3 dynamique)."""

    p_sick_by_age: Table  # Bernoulli mensuelle, par paliers d'âge
    severity: Severity  # U(ξ_min, ξ_max)
    old_age_decline: float = Field(ge=0.0)  # η_old : h*(a) = 1 − η_old·max(0, a − decline_from)
    decline_from: Age
    convergence: Share  # ρ_h
    care_gain: Share  # γ_care
    untreated_loss: Share  # κ_U
    malnutrition_loss: Share  # κ_F
    recovery_treated: Share  # p_rec_T
    recovery_untreated: Share  # p_rec_U
    care_cost: float = Field(gt=0.0)  # c_care, FCFA par unité de gravité
    capacity_by_age: Table  # g(a), interpolée ; 0 avant la première ancre
    care_decision_age: Age  # un malade décide de ses soins dès cet âge ; avant, le chef (J80)

    @model_validator(mode="after")
    def _tables(self) -> Self:
        checked_table(self.p_sick_by_age, "p_sick_by_age", high=1.0)
        checked_table(self.capacity_by_age, "capacity_by_age", high=1.0)
        if self.recovery_untreated > self.recovery_treated:
            raise ValueError("p_rec_U doit être < p_rec_T (SM3)")
        return self


class Remittances(ConfigModel):
    """Transferts reçus d'autres ménages, versés au chef (SM2, DIRECT)."""

    p_monthly: Share
    amounts: Table  # [[montant, poids], …] : distribution observée

    @model_validator(mode="after")
    def _weights(self) -> Self:
        checked_table(self.amounts, "remittances.amounts")
        if sum(w for _, w in self.amounts) <= 0:
            raise ValueError("remittances.amounts : poids tous nuls")
        if any(amount <= 0 for amount, _ in self.amounts):
            raise ValueError("remittances.amounts : montant nul ou négatif")
        return self


class Prices(ConfigModel):
    base_index: float = Field(gt=0.0)  # P_t en baseline (prix constants, FCFA 2021)


class Finance(ConfigModel):
    """Épargne, actifs et dette (SM11 coussin, SM12) ; taux mensuels."""

    asset_rate: Share  # r_a : revenu des actifs
    debt_rate: Share  # r_d : intérêt débiteur
    min_repayment: Share  # m : remboursement minimal, part de la dette
    credit_multiple: float = Field(ge=0.0)  # κ : plafond L = κ·Ȳ₁₂
    income_window: int = Field(ge=1)  # mois de la moyenne Ȳ du revenu mis en commun (12)
    cash_buffer_months: float = Field(ge=0.0)  # c_buf : au-delà, la trésorerie va aux actifs
    student_debt_rate: Share  # r_s : intérêt de la dette d'études
    student_min_repayment: Share  # m_s : remboursement minimal de la dette d'études
    extra_repayment_share: Share  # ρ_x : remboursement supplémentaire (allocate), part de la dette
    savings_reserve_share: Share  # s_res : réserve d'épargne (allocate), part de la trésorerie


class PublicInKind(ConfigModel):
    """Consommation publique en nature ``Cg`` (ODD v1.0 SM14, J78) : services publics
    d'éducation et de santé consommés par la personne, FCFA/mois aux prix de base."""

    # coût public par élève inscrit, par paliers d'années d'études validées (niveau, J87)
    education_by_years: Table
    health_per_capita: Amount  # santé publique, même montant pour chacun

    @model_validator(mode="after")
    def _table(self) -> Self:
        checked_table(self.education_by_years, "public_inkind.education_by_years", start=0)
        return self


class TimeUseHours(ConfigModel):
    """Heures, en fraction d'un temps plein, des options d'usage du temps qui font travailler
    (ODD v1.0 SM6 ; v2 SM6.1) ; les autres options ne font travailler aucune heure."""

    full: Share
    reduced: Share
    subsistence: Share
    study_work: Share
    drop_out: Share
    light_work: Share

    @model_validator(mode="after")
    def _options_are_distinguishable(self) -> Self:
        """L'option courante d'une personne se lit dans ses heures (``current_time_use``) :
        ``0 < reduced < full``, sans quoi temps plein, temps réduit et repos se confondent ; une
        option qui fait travailler a des heures, sans quoi elle se confond avec le repos."""
        if not 0 < self.reduced < self.full:
            raise ValueError(f"heures : il faut 0 < reduced ({self.reduced}) < full ({self.full})")
        working = {
            "subsistence": self.subsistence,
            "study_work": self.study_work,
            "drop_out": self.drop_out,
            "light_work": self.light_work,
        }
        idle = [name for name, hours in working.items() if hours <= 0]
        if idle:
            raise ValueError(f"heures nulles pour des options qui font travailler : {idle}")
        if self.drop_out != self.subsistence:
            # l'étudiant qui abandonne devient chômeur au travail de subsistance : relu dans
            # son état, c'est l'option ``subsistence``, qui doit avoir les mêmes heures (J79)
            raise ValueError(
                f"heures : drop_out ({self.drop_out}) doit valoir subsistence ({self.subsistence})"
            )
        return self


class TimeUse(ConfigModel):
    """Usage du temps (ODD v1.0 SM2, SM6 ; v2 SM6.1, SM6.2 ; J79) : faits du monde."""

    hours: TimeUseHours
    subsistence_wage_ratio: Share  # ω_sub : w_sub = ω_sub × w_inf (PLACEHOLDER, J79 (3))
    subsistence_min_capacity: Share  # travail de subsistance ouvert si wc > ce seuil (SM2)
    student_decision_age: Age  # un étudiant décide de son usage du temps à partir de cet âge


Month = Annotated[int, Field(ge=1, le=MONTHS_PER_YEAR)]
"""Mois civil : 1 = janvier, 12 = décembre."""


class Schooling(ConfigModel):
    """Scolarité (ODD v1.0 SM1, SM10, SM11 ; v2 SM6.1, SM6.2 ; J87) : faits du monde."""

    opening_month: Month  # mois de la rentrée (Q-H)
    first_age: int = Field(ge=0)  # âge révolu à la rentrée à partir duquel on peut être inscrit
    last_age: int = Field(ge=0)  # dernier âge révolu à la rentrée où l'on peut l'être
    validation_months: int = Field(ge=1, le=MONTHS_PER_YEAR)  # inscription qui valide l'année
    higher_education_years: float = Field(gt=0.0, le=MAX_EDUC_YEARS)  # étudiant dès ce niveau
    max_years: float = Field(gt=0.0, le=MAX_EDUC_YEARS)  # années validées au plus

    @model_validator(mode="after")
    def _ordered_ages(self) -> Self:
        if self.first_age > self.last_age:
            raise ValueError(f"schooling : first_age {self.first_age} > last_age {self.last_age}")
        return self


class EconomicParams(ConfigModel):
    earnings: Earnings
    labour: Labour
    time_use: TimeUse  # usage du temps (SM6, J79)
    schooling: Schooling  # rentrée, inscription, année validée (SM10, SM11 ; J87)
    retirement: Retirement
    health: HealthParams
    remittances: Remittances
    prices: Prices
    housing_cost: Amount  # F_house, charge fixe mensuelle du foyer (SM4)
    public_inkind: PublicInKind  # Cg (SM14)
    finance: Finance
    poverty_line_per_capita_annual: Amount  # seuil national par tête (P6, J2)
    provenance_by_path: dict[str, ValueProvenance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _one_threshold_of_higher_education(self) -> Self:
        """L'étudiant est au coût public du supérieur, l'élève à celui des niveaux d'avant : le
        seuil du statut est un palier du barème de ``Cg`` (J87)."""
        threshold = self.schooling.higher_education_years
        steps = [years for years, _ in self.public_inkind.education_by_years]
        if threshold not in steps:
            raise ValueError(
                f"schooling.higher_education_years ({threshold}) n'est pas un palier de"
                f" public_inkind.education_by_years {steps}"
            )
        return self


# --- needs.yaml (ODD SM4)


class ScaledNeed(ConfigModel):
    """Besoin dont l'exigence suit l'échelle d'équivalence paramétrique (ALIM, AUTRES)."""

    reference: Amount  # r_k^ref d'un adulte, FCFA/mois (DIRECT)
    child_share: Share  # e0_k (CALIBRÉ sur P3)


class Needs(ConfigModel):
    """Exigences par âge ``r_k(a) = r_k^ref × e_k(a)`` (SM4)."""

    food: ScaledNeed
    other: ScaledNeed
    adult_age: float = Field(gt=0.0)  # a_ad
    old_age: Age  # début de la décroissance (60 ans dans l'ODD)
    old_age_decline: float = Field(ge=0.0)  # e_old
    health_routine_by_age: Table  # r_routine(a), FCFA/mois, par paliers
    education_cost_by_years: Table  # coût de scolarité du niveau, par années d'études accomplies
    subsistence_share: Share  # φ_sub : part vitale de r_ALIM
    aspiration_margin: float = Field(ge=0.0)  # α_asp : niveau de demande « asp » = 1 + α_asp
    provenance_by_path: dict[str, ValueProvenance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _tables(self) -> Self:
        checked_table(self.health_routine_by_age, "health_routine_by_age")
        checked_table(self.education_cost_by_years, "education_cost_by_years", start=0)
        if self.old_age < self.adult_age:
            raise ValueError("needs : old_age < adult_age (échelle d'équivalence discontinue)")
        return self


# --- arbre complet


class SimulationConfig(ConfigModel):
    """Configuration résolue d'un run : clés de ``simulation.yaml`` + espaces de noms."""

    model: ModelSettings
    start_month: Month  # mois civil du pas 0 (calendrier scolaire, J87)
    horizon_months: int = Field(ge=1)
    seed: int = Field(ge=0)
    demography: DemographySettings
    data: DataSettings
    loops: LoopsSettings
    cognition: CognitionSettings
    deliberation: DeliberationSettings
    situation: SituationSettings
    checks: ChecksSettings
    output: OutputSettings
    profile_schedule: ProfileScheduleSettings
    household: HouseholdSettings
    economic_params: EconomicParams
    needs: Needs
    nta: NTAConventions
    inference: InferenceSettings  # LLMMind (ODD v2 SM18, bloc C ; T-122)
    prompts: PromptTemplates  # gabarits de LLMMind (SM18, bloc D ; J98)

    @model_validator(mode="after")
    def _reconsideration_active_on_trigger(self) -> Self:
        """Régime ``on_trigger`` : l'échéance des plans est R du profil d'échafaudage, qui doit
        être actif dans la version simulée (ODD v2 SM6.3, J71)."""
        active_since = self.profile_schedule.reconsideration_period.active_since
        if self.deliberation.regime is DeliberationRegime.ON_TRIGGER and MODEL_VERSIONS.index(
            active_since
        ) > MODEL_VERSIONS.index(self.model.version):
            raise ValueError(
                f"régime on_trigger : reconsideration_period actif depuis {active_since},"
                f" inactif en {self.model.version}"
            )
        return self

    @model_validator(mode="after")
    def _studies_match_validated_years(self) -> Self:
        """À t = 0, qui étudie a le statut de son niveau : étudiant à partir de
        ``higher_education_years`` années validées, élève avant. Sinon, la première rentrée
        changerait ce statut, et ôterait son emploi à un étudiant-travailleur, sans événement
        (J87)."""
        threshold = self.economic_params.schooling.higher_education_years
        higher = {Status.STUDENT: True, Status.STUDENT_WORKER: True, Status.PUPIL: False}
        for member in self.household.stylized.members:
            expected = higher.get(member.status)
            if expected is not None and expected != (member.educ_years >= threshold):
                raise ValueError(
                    f"{member.key} : statut {member.status} avec {member.educ_years} années"
                    f" validées (supérieur à partir de {threshold})"
                )
        return self

    @model_validator(mode="after")
    def _arm_of_m2(self) -> Self:
        """Choisir parmi les options de référence sans leurs projections n'est pas un bras de M2
        (ODD v2 §1.4, J85)."""
        if self.household.allocation.choice_set == "reference" and not self.situation.outlooks:
            raise ValueError(
                "household.allocation.choice_set reference exige situation.outlooks true"
                " (bras de M2, ODD v2 §1.4)"
            )
        return self


# --- registre des paramètres


class ParameterSpec(ConfigModel):
    path: str
    bounds: tuple[float, float] | None = None
    scale_bounds: tuple[float, float] | None = None
    treatment: Treatment
    sa: bool
    treatment_variable_of: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _one_kind_of_bounds(self) -> Self:
        if (self.bounds is None) == (self.scale_bounds is None):
            raise ValueError(f"{self.path} : exactement un de bounds / scale_bounds")
        bounds = self.bounds if self.bounds is not None else self.scale_bounds
        assert bounds is not None
        low, high = bounds
        if low > high:
            raise ValueError(f"{self.path} : bornes invalides {bounds}")
        return self


class ParametersRegistry(ConfigModel):
    parameters: tuple[ParameterSpec, ...]

    @model_validator(mode="after")
    def _unique_paths(self) -> Self:
        _unique(tuple(p.path for p in self.parameters))
        return self


# --- registre des hypothèses comportementales (décision C4, J59, J65 ; ODD v2 Annexe C)


PatternId = Literal["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11"]
"""Patterns de l'ODD v2 §1.3."""

NonBlank = Annotated[str, Field(min_length=1, pattern=r"\S")]
ALL_DOMAINS = "*"
"""Portée sur tous les domaines de décision ; sinon des noms de ``DecisionDomain`` (J67)."""
DOMAIN_NAMES = frozenset(d.value for d in DecisionDomain)


class HypothesisStatus(StrEnum):
    """Seule une hypothèse ``ACTIVE`` est injectée dans les prompts."""

    PROPOSED = "proposed"
    ACTIVE = "active"
    INACTIVE = "inactive"
    RETIRED = "retired"


class SourceCheck(StrEnum):
    """``TO_VERIFY`` : pas de fiche de lecture ni de passage vérifié (RV-17)."""

    TO_VERIFY = "to_verify"
    VERIFIED = "verified"


class HypothesisNature(StrEnum):
    THEORETICAL = "theoretical"  # tirée de la littérature
    OBSERVED = "observed"  # tirée de données


class RegistryModel(BaseModel):
    """Base sans ``provenance`` ni ``source`` (le champ ``citation`` en tient lieu) pour le
    registre des hypothèses : immuable, clés inconnues refusées."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Citation(RegistryModel):
    reference: NonBlank
    location: NonBlank | None  # page ou section du passage qui fonde l'hypothèse
    check: SourceCheck


class HypothesisScope(RegistryModel):
    """Esprits couverts : domaines de décision et bornes d'âge incluses, jamais un rôle."""

    domains: tuple[str, ...] = Field(min_length=1)
    min_age_years: Age | None
    max_age_years: Age | None

    @field_validator("domains")
    @classmethod
    def _domain_names(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if ALL_DOMAINS in value and len(value) > 1:
            raise ValueError(f"{ALL_DOMAINS!r} désigne tous les domaines et s'écrit seul")
        bad = [d for d in value if d != ALL_DOMAINS and d not in DOMAIN_NAMES]
        if bad:
            raise ValueError(f"domaines inconnus {bad} (attendus : {sorted(DOMAIN_NAMES)})")
        return _unique(value)

    @model_validator(mode="after")
    def _ordered_ages(self) -> Self:
        low, high = self.min_age_years, self.max_age_years
        if low is not None and high is not None and low > high:
            raise ValueError(f"bornes d'âge inversées : {low} > {high}")
        return self


class Hypothesis(RegistryModel):
    """Une hypothèse comportementale : texte exact injecté dans le prompt et sa source."""

    id: str = Field(pattern=r"^H-\d{2,}$")
    title: NonBlank
    text: NonBlank
    citation: Citation
    nature: HypothesisNature
    scope: HypothesisScope
    patterns: tuple[PatternId, ...]
    status: HypothesisStatus
    status_date: date
    decision: Annotated[str, Field(pattern=r"^J\d+$")] | None
    note: str | None = None

    @field_validator("patterns")
    @classmethod
    def _unique_patterns(cls, value: tuple[PatternId, ...]) -> tuple[PatternId, ...]:
        return _unique(value)

    @model_validator(mode="after")
    def _active_needs_checked_source(self) -> Self:
        if self.status is not HypothesisStatus.ACTIVE:
            return self
        if self.citation.check is not SourceCheck.VERIFIED:
            raise ValueError(f"{self.id} active : la source doit être vérifiée (RV-17)")
        if self.citation.location is None:
            raise ValueError(f"{self.id} active : le passage cité doit être localisé")
        return self


class HypothesisRegistry(RegistryModel):
    version: int = Field(ge=1)
    hypotheses: tuple[Hypothesis, ...]

    @model_validator(mode="after")
    def _unique_ids(self) -> Self:
        _unique(tuple(h.id for h in self.hypotheses))
        return self

    def active(self) -> tuple[Hypothesis, ...]:
        """Hypothèses actives, dans l'ordre du registre."""
        return tuple(h for h in self.hypotheses if h.status is HypothesisStatus.ACTIVE)
