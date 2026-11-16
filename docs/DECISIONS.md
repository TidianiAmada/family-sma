# 00 — Décisions d'architecture et de modélisation

> **Statut :** référence normative, **subordonnée à l'ODD consolidé** (`odd/ODD_modele_famille_SMA.md`) depuis le 2026-11-16. Le registre du §0 fait foi ; les §1–§3 sont l'historique.
> Une décision n'est rouverte que si une expérience la contredit ; dans ce cas, on la modifie ICI, dans le même commit que le code et l'ODD.
>
> Légende de provenance (reprise de la feuille de route) : 【DOC】 proposition de sujet · 【LIT】 littérature · 【RECO】 recommandation de conception · 【HYP】 hypothèse à tester · 【SPEC】 tranché dans ce dossier de spécifications.

---

## 0. Registre de référence — ODD consolidé, Annexe A (fait foi depuis le 2026-11-16)

> Ce registre reprend l'Annexe A de `odd/ODD_modele_famille_SMA.md`, qui prime sur tout ce qui suit. Les sections 1 à 3 sont conservées pour l'historique ; la table de correspondance ci-dessous dit, ligne par ligne, ce qui reste en vigueur.

| # | Décision retenue | Alternatives écartées |
|---|---|---|
| D-01 | Un seul `PersonAgent` ; le rôle est une étiquette | Sous-classes par membre ; rôle comme clé de comportement |
| D-02 | Maturation continue par ancres interpolées, contenu cognitif persistant | Paliers par stade ; apprentissage par l'expérience ; recréation d'agent par stade |
| D-03 | Arrondi stochastique des paramètres entiers | Arrondi déterministe |
| D-04 | Satisficing conjonctif, moteur unique pour tous les domaines | MAUT ; heuristiques par âge ; apprentissage par renforcement |
| D-05 | Allocation décidée par le chef via SM6 sur gabarits | Paliers puis poids fixes (gardé en G1 et en bras de E6) ; poids fixes ; optimisation Pareto ; mandataire « mère » |
| D-06 | Ordonnancement en 3 temps, TEMPS 1 synchrone | Asynchrone aléatoire ; action avant allocation |
| D-07 | Revenu acquis à t, encaissé à t+1 | Revenu disponible dans le même pas |
| D-08 | Exigences par échelle d'équivalence calibrée sur P3 | Profil NTA de consommation injecté |
| D-09 | P3 comparé sur Cf seul | Cf + Cg |
| D-10 | P2 : salaires DIRECT, participation endogène | Profil Yl injecté |
| D-11 | BDI dégradé, engagement single-minded, intention = ordre des candidats | BDI complet ; blind ; open-minded |
| D-12 | Mémoire à activation ACT-R, capacité M | Mémoire illimitée ; ACT-R complet |
| D-13 | Bibliothèque de 13 plans + replanification | HTN, GOAP ; synthèse de plans |
| D-14 | β-δ naïf + plans d'engagement pour la sophistication | Équilibre intrapersonnel complet |
| D-15 | NTA en mesure seule, deux modules | Règle NTA comme mécanisme |
| D-16 | Ledger en partie double, invariants bloquants | Instantanés d'état ; avertissements |
| D-17 | Affect = modulation continue des paramètres | Utilité affective ; commutation de mode |
| D-18 | Appraisal simplifié à 5 émotions + humeur | OCC 22 types ; EMA complet |
| D-19 | CPT sur 4 décisions binaires | CPT général |
| D-20 | Retraite formelle à l'âge légal + pension ; informel par déclin de wc | Ignorer la retraite |
| D-21 | Transferts entre ménages exogènes (DIRECT) | Les ignorer |
| D-22 | Population tirée de l'EHCVM, compositions réelles | IPF ; copies du foyer stylisé |
| D-23 | ⚑ Aucune interaction entre foyers (provisoire, J37) | Réseau de parenté ou tontines minimales |
| D-24 | Cohorte fixe : pas de naissance, de décès ni de départ de l'aîné | Démographie endogène ; départ en V3 |
| D-25 | Un seul document ODD balisé par couche | Quatre ODD séparés |

### Correspondance avec les anciennes décisions

| Ancienne | Statut | Remplacée par / commentaire |
|---|---|---|
| D1 (`CognitiveProfile` chargé par profil) | **Modifiée** | D-01, D-02 : `ProfileSchedule(âge)` ; plus de capacités ni de profils nommés |
| D2 (NTA ex post, lecture seule) | En vigueur | D-15 |
| D3 (satisficing à seuil adaptatif) | En vigueur, précisée | D-04 ; aspiration fixe en V1, adaptative en V2 |
| D4 (pas de HTN ni GOAP) | En vigueur | D-13 |
| D5 (emprunt ACT-R unique) | En vigueur | D-12 ; `A = ln Σ (t − tⱼ + 1)^(−d)` |
| D6 (l'affect ne produit pas d'utilité) | En vigueur | D-17 |
| D7 (Chiappori = repère) | En vigueur | SM10, E8 |
| D8 (Python 3.12 + Mesa 3) | En vigueur | Annexe C |
| D9 (ODD par version, en parallèle du code) | **Modifiée** | D-25 : un seul ODD balisé |
| D10 (POM, calibration/validation séparées) | En vigueur | ODD §1.3 |
| D11 (pas mensuel) | En vigueur | ODD §2.6 |
| D12 (horizon variable ; « retraite non couverte à 20 ans ») | **Corrigée** | ODD §2.6 et D-20 : 240 pas, la retraite est dans l'horizon |
| D13 (départ du jeune adulte paramétrable) | **Abandonnée** | D-24 : cohorte fixe, pas de départ |
| Q5 (cohorte fixe) | En vigueur | D-24 |
| Q6 (trois sources de données) | En vigueur, à préciser | ODD §5.2, §6 ; données manquantes provisoires (J36) |
| Q7 (objectif méthodologique, option C) | En vigueur | ODD §1.2 |
| Q8 (FastAPI + React) | En vigueur | Hors ODD |
| Q9 (FCFA, `Decimal` au Ledger) | En vigueur, précisée | ODD §2.6 : FCFA constants de 2021 ; tolérance de SM13 (J38) |
| S1 (un seul point polymorphe ; allocation = fonction paramétrée) | **Modifiée** | Polymorphisme sur le niveau cognitif (SM20) ; allocation décidée par le chef avec SM6 (D-05), plus une fonction paramétrée |
| S2–S7, S9, S10 | En vigueur | Annexe C |
| S8 (bascules de version par configuration) | En vigueur | SM20 `cognitive_level` |

## 1. Décisions fermées (D1–D13) — historique, voir la correspondance §0

| # | Décision | Conséquence directe pour l'implémentation |
|---|---|---|
| D1 | **Un seul `PersonAgent` générique** ; l'hétérogénéité vient d'un `CognitiveProfile` chargé depuis `config/cognitive_profiles.yaml` | Interdit : `BabyAgent`, `ParentAgent`, `if role == "baby"` dans la logique. Les capacités (`capabilities`) et les paramètres décident. |
| D2 | **Les NTA sont une couche de mesure ex post**, en lecture seule | `nta/` ne lit que le `Ledger` et les états ; aucun module de `agents/`, `decision/`, `economy/` n'importe `nta/`. Vérifié par un test d'architecture (import-linter). |
| D3 | **Satisficing à seuil d'aspiration adaptatif** (Simon 1955), non compensatoire | `decision/satisficing.py`. Aucune fonction d'utilité scalaire agrégeant des besoins hétérogènes. |
| D4 | **Pas de HTN, pas de GOAP** | Bibliothèque de plans BDI (V2) dans `decision/plans.py`. |
| D5 | ACT-R/SOAR/CLARION en état de l'art ; **emprunt unique : activation décroissante de la mémoire** | `cognition/memory.py` implémente l'activation de niveau de base `A = ln Σ (t − tⱼ)^(−d)`. |
| D6 | **L'affect ne produit pas d'utilité** : il module les paramètres du processus de décision | `cognition/modulation.py` produit un `EffectiveCognitiveProfile` ; le moteur de décision ne lit jamais une émotion directement. |
| D7 | Modèles collectifs du ménage (Chiappori) = **cadre théorique et repère**, pas mécanisme | Le repère d'efficacité (E8) est calculé ex post dans `analysis/efficiency.py`. |
| D8 | **Python 3.12 + Mesa 3** pour tout le moteur | Agents.jl = perspective (Chap. 9). |
| D9 | **ODD construit en parallèle du code**, version par version | `odd/ODD_v{0..3}_*.md`. Règle dure : aucun sous-modèle codé avant d'être décrit dans l'ODD. |
| D10 | **Validation par Pattern-Oriented Modeling**, séparation stricte calibration / validation | `config/patterns.yaml` avec rôle figé + empreinte (hash) ; le `CalibrationEngine` refuse un pattern de rôle `validation` dans sa fonction de perte. |
| D11 | **Pas de temps mensuel** | `step` = 1 mois ; l'âge avance d'1 an tous les 12 pas. |
| D12 | **Horizon simulé variable** : 10 ans / 20 ans (défaut) / cycle de vie | `simulation.horizon_months` ∈ {120, 240, N}. Défaut 240. La retraite n'est pas couverte à 20 ans — à assumer. |
| D13 | **Départ du jeune adulte : paramétrable** (oui / non) | `household_rules.young_adult_can_leave: bool` (défaut `false`). Si `true`, voir V2 §« Départ du foyer » : l'agent quitte le foyer et devient un foyer d'une personne (pas de nouveau type). |

## 2. Questions ouvertes de la feuille de route — tranchées pour l'implémentation 【SPEC】

| # | Question | Choix retenu | Paramètre / bascule |
|---|---|---|---|
| Q5 | Démographie | **Cohorte fixe, vieillissement seul.** Pas de naissances ni de décès. | `demography.mode: fixed_cohort` (seule valeur implémentée ; l'enum existe pour la perspective) |
| Q6 | Source de calibration | **Trois sources interchangeables derrière une même interface** : `synthetic` (défaut, toujours disponible), `nta_profiles` (profils NTA Sénégal, CREFAT), `ehcvm` (microdonnées). | `data.source: synthetic \| nta_profiles \| ehcvm`. Le code n'échoue jamais faute de données réelles : repli sur `synthetic` avec avertissement explicite dans les métadonnées du run. |
| Q7 | Question de recherche n°5 | **Option C** : objectif méthodologique du chapitre Validation. | Aucun impact code ; impacte `40_SPEC_VALIDATION_CALIBRATION.md`. |
| Q8 | Application web | **FastAPI + React (TypeScript, Vite)** pour la plateforme complète. **Solara (visualisation native de Mesa 3)** autorisé comme démonstrateur léger de soutenance, sans API. | Voir `60_SPEC_API.md`, `70_SPEC_UX_UI.md`. |
| Q9 | Unité monétaire | **FCFA** mensuels (entiers en centimes interdits : FCFA n'a pas de subdivision usuelle). Montants stockés en `Decimal` côté `Ledger`, convertis en `float64` pour l'analyse. | `economic_params.currency: XOF`. Si `data.source = synthetic`, les valeurs par défaut sont des **placeholders** marqués `provenance: PLACEHOLDER`. |

### Pourquoi `Decimal` dans le Ledger
La conservation des flux est un critère binaire (V-2). Les flottants accumulent des erreurs d'arrondi qui produisent des « fuites » fantômes de l'ordre de 1e-9 × montant × pas. Le `Ledger` stocke donc des `Decimal` quantifiés à 0,01 FCFA ; ε de bouclage = 0,01 FCFA par compte et par pas. Les tables d'analyse (Parquet) utilisent `float64`.

## 3. Décisions logicielles complémentaires 【SPEC】

| # | Décision | Justification |
|---|---|---|
| S1 | **Un seul point polymorphe : `DecisionEngine`**. Tout le reste (allocation du foyer, profils, plans, scénarios) est de la donnée ou une fonction paramétrée. | Traduction logicielle de D1. L'allocation du foyer (unitaire / poids fixes / poids variables / sphères séparées) est **une seule fonction paramétrée**, pas une hiérarchie de stratégies. |
| S2 | **`Ledger` en double entrée, source unique de vérité** | Les identités NTA deviennent des agrégations ; les invariants deviennent triviaux. |
| S3 | **Configuration YAML validée par Pydantic v2** (modèles `frozen=True`) | Reproductibilité, bornes vérifiées au chargement, analyse de sensibilité sans toucher au code. |
| S4 | **Toute aléa passe par `numpy.random.Generator`** issu d'un `SeedSequence` racine ; un sous-flux nommé par usage (`rng.income_shocks`, `rng.health`, …) | Déterminisme par seed **et** stabilité des flux quand on ajoute un usage aléatoire (ajouter un tirage dans la santé ne décale pas les chocs de revenu). |
| S5 | **Sorties Parquet**, catalogue **DuckDB** ; métadonnées des runs en **SQLite** (API uniquement) | Données analytiques, pas transactionnelles. |
| S6 | **Le moteur reste exécutable sans API, sans frontend, sans base** (`python -m family_abm run …`) | Règle de survie du mémoire : le jury doit pouvoir reproduire. |
| S7 | **Le service de simulation (API) ne contient aucune logique de modélisation** ; React ne calcule aucun indicateur | Un seul endroit où corriger un bug ; le mémoire décrit le modèle qui tourne. |
| S8 | **Bascules de version par configuration** : `model.version: v1 \| v2 \| v3` + drapeaux fins (`cognition.bdi.enabled`, `affect.enabled`, …) | Permet E2 (V1 vs V2), E4 (appraisal on/off), E9 (dégradation contrôlée) sans brancher le code. |
| S9 | **Gestion de paquets : `uv`** ; lint `ruff` ; typage `mypy --strict` sur `src/` ; tests `pytest` + `hypothesis` | Outillage standard, rapide. |
| S10 | **Frontend : React 18 + TypeScript + Vite, TanStack Query, Zustand, Observable Plot (+ D3 pour graphes sur mesure), Tailwind CSS** | Observable Plot gère nativement petits multiples à échelles partagées et export SVG — exigences UX §17. |

## 4. Ordre de construction et portes (rappel normatif)

```
V1 (baseline économique) ──[porte V1]──► V2 (cognitive) ──[porte V2]──► V3 (affective + population)
                                                          │
     └──[porte V1]──► API (FastAPI) ──► UI (React)   (en parallèle de V2/V3 ; les vues s'enrichissent avec les colonnes produites)
```

- Une case non cochée d'une porte **bloque** la suite (feuille de route §24).
- La plateforme (piste B) dépend uniquement des tables de sortie du moteur (`04_DATA_MODEL.md`) : elle peut démarrer dès que la porte V1 est verte et progresser en parallèle de V2/V3. Elle ne modifie jamais le moteur (S6, S7).

## 5. Journal des décisions de l'auteur (vivant)

| ID | Date | Décision | Raison | Effet |
|---|---|---|---|---|
| J1 | 2026-10-28 | Les membres sans `wage_key` ni entrée `pooling` reçoivent les valeurs d'une clé désignée **dans la configuration** : `economic_params.default_wage_key` et `household_rules.default_pooling_key` (valeur `young_adult`). | 10 §20.3 prescrit « valeurs `young_adult` » ; l'écrire dans le code y introduirait un nom de profil (règle 1). Option A retenue parmi A (clé de configuration), B (clés obligatoires par membre), C (valeur nulle). | Ajoute deux clés à 03 §4 et §6 ; ODD-V1 §5. |
| J2 | 2026-10-28 | Taux de pauvreté de la cible P6 mesuré **sur la consommation par tête** avec le seuil national EHCVM (`economic_params.poverty_line_per_capita_annual` = 333 440 FCFA/an) ; `poverty_line_per_eq` reste réservé au reste-à-vivre par équivalent-adulte. | L'EHCVM 2018/2019 mesure le bien-être par la consommation du ménage divisée par sa taille, sans échelle d'équivalence (p. 20) : une mesure identique est une condition nécessaire de comparabilité. | **Amende 04** (le taux de pauvreté y est défini par `rav_per_eq < poverty_line_per_eq`) : à valider par l'auteur ; l'indicateur par tête est défini avec T-017. Ajoute une clé (03 §6). |
| J3 | 2026-10-28 | Provenance déclarée valeur par valeur dans `economic_params.provenance_by_path` ; quatre groupes de valeurs EHCVM 2018/2019 passent en DIRECT : salaires du père (public) et de la mère (privé), frais d'éducation, coût du logement, seuil de pauvreté par tête. | 03 §1 ne permettait la provenance que par bloc ; les salaires sont des valeurs isolées dans un bloc resté PLACEHOLDER. Correspondance rôle → secteur (père : public ; mère : privé) retenue par l'auteur malgré l'absence de revenu informel publié. Valeurs de la colonne Ensemble, arrondies au franc, en FCFA 2018/2019 non déflatés ; logement = valeur dérivée. **Limite à écrire (RV-14)** : ces paramètres directs et la cible de validation P6 viennent de la même enquête ; P6 n'est donc pas indépendante de la paramétrisation (pas de calibration pour autant). | Hors empreinte de configuration ; chemins vérifiés au chargement ; le run reste illustratif. Les tests de la trace numérique de 10 §15 devront fixer explicitement les valeurs de la trace. |
| J4 | 2026-10-28 | Profils NTA CREFAT (données 2011) : seuls les âges de bascule publiés en texte servent, comme repère de contexte pour le contrôle qualitatif P1q (signe du LCD par membre, 40 §3.1) ; aucune numérisation des courbes ; cibles P1–P3 en attente des séries par âge du CREFAT. | Le diaporama ne publie les profils par âge qu'en graphique. Repères nationaux, de 2011, confrontés à un seul foyer : jamais réutilisés comme âge de bascule observé `a*_obs` de P4. | `data/processed/targets/nta_lcd_crossing_ages.json`. |
| J5 | 2026-10-28 | Morbidité EHCVM (23,5 % de malades ou blessés sur 30 jours) : **borne de vraisemblance**, pas paramètre ; `p_episode_monthly_by_age` reste PLACEHOLDER. | Un épisode du modèle (soin coûteux, perte de santé, jusqu'à 6 mois) est un sous-ensemble des maladies déclarées ; reprendre 23,5 % multiplierait la fréquence par 4 à 12, hors des bornes de sensibilité (× 0,5 à × 2). | `data/processed/targets/ehcvm_morbidity_bound.json` ; test de la fréquence simulée des épisodes avec T-008. |
| J6 | 2026-10-28 | Salaires de référence pris dans les colonnes par sexe du Tableau VII-12 (EHCVM 2018/2019, p. 82) : père = hommes salariés de l'État/collectivités (258 918 FCFA/mois), mère = femmes salariées du privé (76 963). | Les rôles du foyer sont sexués ; la colonne nationale mélange hommes et femmes. | Remplace les valeurs « Ensemble » de J3 (247 202 et 94 140) ; ODD V1 §6 mis à jour. |
| J7 | 2026-10-28 | L'auteur valide les amendements aux specs : J1–J3 complètent 03 (`default_wage_key`, `default_pooling_key`, `poverty_line_per_capita_annual`, `provenance_by_path`) ; J2 remplace, pour la cible P6, la définition de la pauvreté de 04 (reste-à-vivre par équivalent-adulte) par la consommation par tête au seuil EHCVM. `specs/` reste inchangé ; ce journal fait foi. | Validation explicite de l'auteur. | T-017 implémentera l'indicateur de pauvreté par tête. |
| J8 | 2026-10-28 | Les deux PDF sources (CREFAT 2016 ; ANSD 2021) sont versionnés dans `docs/`. | Traçabilité des valeurs DIRECT et des repères ; documents publics, non identifiants. | `docs/NTA_SENEGAL_2016.pdf`, `docs/Rapport-final-EHCVM-vf-Senegal_2021.pdf`. |
| J9 | 2026-10-28 | « Éligible au travail seulement si `work` ∈ capabilities » (10 §3) est lu ainsi : sans `work`, un chômeur ne trouve jamais d'emploi (pas d'événement `job_found`) et aucun revenu n'est versé ; les tirages aléatoires sont faits quand même. **À valider par l'auteur.** | Sans cette lecture, un adolescent déscolarisé deviendrait « employé » sans revenu (emplois fantômes dans `events` et le taux d'emploi). | `economy/labor.py` (`can_work`) ; ODD V1 §7.2. |
| J10 | 2026-10-28 | Champ `EconomicState.last_sector` (secteur du dernier emploi, `None` si jamais employé) ajouté aux états, absent de 02 §4.1. **À valider par l'auteur** (02 fait foi sur 10). | 10 §3 tire le retour à l'emploi selon le « secteur du dernier emploi » : il faut le mémoriser. | Champ passif ; ODD V1 §7.2. |
| J11 | 2026-10-28 | Inscription scolaire au premier mois où l'âge atteint `entry_age`, frais demandés dès ce mois (10 §6), et non « âge atteint **et** frais alloués » (02 §10.4). **Contradiction 02/10, à valider par l'auteur** (02 fait foi). | Lecture littérale de 02 impossible en V1 : une personne non inscrite ne peut pas demander de frais d'éducation (10 §7.2), donc jamais « frais alloués » avant inscription. Les refus de frais conduisent ensuite à l'abandon (m_drop). | `economy/actions.py` (`school_status_by_age`) ; ODD V1 §3, §7.6. |
| J12 | 2026-10-28 | Capacité de travail recalculée à chaque pas, y compris aux pas de survenue et de guérison d'un épisode. **À valider par l'auteur.** | Le pseudo-code de 10 §5 sort de la fonction avant ce calcul dans ces deux cas ; 02 §4.2 définit `labor_capacity` comme fonction de la santé : 02 fait foi. | `health/health.py` ; ODD V1 §7.4. |
| J13 | 2026-10-28 | Le soin d'épisode est une dimension du panier distincte de la routine de santé ; la perception reçoit son coût (`care_need`, > 0 au premier mois seulement) ; deux demandes : `…-health` (OTHER, divisible) et `…-health_episode` (ESSENTIAL, indivisible). **Choix de l'auteur.** | 10 §7.1 inclut l'épisode « dans » les exigences HEALTH, 10 §7.5 émet deux demandes de paliers différents : la seconde lecture est retenue. | `decision/alternatives.py` ; ODD V1 §7.7. |
| J14 | 2026-10-28 | Score projeté de la santé = satisfaction de 10 §4 appliquée au panier (en épisode : 1 si soigné ou soin demandé et attendu en entier, sinon `sat_untreated_factor` × ratio de routine), et non la formule générique de 10 §7.4. **Choix de l'auteur.** | Ce que l'agent anticipe est ce qui sera mesuré. | `decision/satisficing.py` ; ODD V1 §7.7. |
| J15 | 2026-10-28 | `needs.health` (`tier: essential`, `divisible: false`) décrit le soin d'épisode ; la routine de santé est divisible (minimum 0) et au palier OTHER (10 §7.5). **À valider par l'auteur.** | 10 §7.3 range « HEALTH routine : 0 » dans la branche divisible et donne ses niveaux {r, 0,7·r, 0} ; le commentaire de `needs.yaml` rattache l'indivisibilité à l'épisode. | `decision/alternatives.py` (`is_divisible`). |
| J16 | 2026-10-28 | `Percept` complété (10 §7.1) : `care_need`, `sick`, `cared`, `employed`, `savings`, `savings_target`, `last_satisfaction`. Montants minimaux calculés par le moteur (10 §7.3), pas par la perception. **À valider par l'auteur.** | Grandeurs exigées par 10 §7.3–7.5 (projection SECURITY, santé, offre de travail, besoins non demandables) mais absentes de l'interface de 10 §7.1. | `decision/engine.py`, `agents/person.py`. |
| J17 | 2026-10-28 | **Contradiction 10 §8.3 / 90 §2.5 signalée.** 90 §2.5 exige « budget ↑ ⇒ aucun montant accordé ↓ » ; l'algorithme de 10 §8.3 (qui prime) ne la garantit que dans un palier, pour des demandes divisibles sans plancher ni engagement. Contre-exemples trouvés par hypothesis : un indivisible qui devient finançable, une demande qui repasse au-dessus de son minimum, un logement qui devient payable en entier, ou des centimes d'arrondi qu'un palier cesse de laisser au suivant, réduisent une part. Le test de propriété est restreint à ce domaine. **À trancher par l'auteur** : accepter la restriction, ou modifier l'algorithme. | Tests `tests/invariants/test_property_allocation.py`. | 90 §2.5 à amender si la restriction est retenue. |
| J18 | 2026-10-28 | Plafond de crédit : moyenne de `income_total` (Yl + Ya⁺ + transferts reçus, 04 §2) des 12 pas **précédents** ; au pas 0, revenu du travail du mois (10 §8.1). Échéance sur la dette du mois précédent plus l'intérêt du mois. | Seule lecture qui reproduit la trace 10 §15 (3 × 370 000). Au pas 0, revenu du travail **réalisé** (tirage informel m compris), égal au revenu « attendu » quand m = 1. | `economy/credit.py`, `agents/household.py`. |
| J19 | 2026-10-28 | Détails de 10 §8.3 : indivisibles examinés un à un (un indivisible trop cher n'arrête pas l'examen des suivants) ; parts proportionnelles et logement au prorata arrondis au **centime inférieur** (les centimes restants restent au pot) ; une part proportionnelle qui atteint la demande est plafonnée et l'excédent redistribué aux autres ; les demandes sous leur minimum sont retirées **une à une**, la plus éloignée de son minimum d'abord ; palier sans ressources ⇒ refus `budget_exhausted` ; mode unitaire : décideur repéré par sa clé de configuration (erreur s'il manque) ; extension de 10 §8.2 : `AllocationResult.credit_limit_hit`, vrai quand un palier qui peut emprunter (engagements, essentiel) demandait plus que ses ressources marge comprise (emprunt plafonné, 10 §8.4). | Garantir Σ accordé ≤ ressources au centime près ; « accorder en entier tant que ≤ reste » lu demande par demande. | `agents/allocation.py`. |
| J20 | 2026-10-28 | Retour d'information pour la perception (10 §7.1, §7.3) : habitude = montants demandés au pas précédent (soin d'épisode exclu) ; ê_k = Σ accordé / Σ demandé du besoin k au pas précédent (soin d'épisode compris dans la santé) ; enveloppe = Σ accordé au pas précédent + portefeuille. | Définitions de 10 §7.1–7.3 précisées pour les demandes multiples d'un même besoin. | `agents/allocation.py` (`feedback`), `agents/person.py`. |
| J21 | 2026-10-30 | Scolarité au Temps 3 : seuls les **refus** comptent pour l'abandon — frais demandés et payés en entier (pot ou portefeuille) ⇒ compteur à 0 ; demandés et non payés ⇒ +1 ; mois sans demande ⇒ compteur inchangé. Satisfaction d'éducation : inscrit ⇒ 1 si les frais du mois sont payés en entier, 0 sinon ; abandon ⇒ 0 ; avant l'âge scolaire ou après la fin d'études ⇒ 1. **Choix de l'auteur** (règle d'abandon). | 10 §6 : « +1 si refusée, remis à 0 si accordée » ; le cas « non demandé » n'y est pas traité. | `economy/actions.py` (`school_status_after_fees`), `agents/household.py` ; ODD V1 §7.6. |
| J22 | 2026-10-30 | Enveloppe de 10 §7.3 ramenée aux prix du mois : `E_t = (accordé_t−1 + portefeuille) × P_t / P_t−1`. **Choix de l'auteur.** | En francs du mois précédent, l'enveloppe est toujours dépassée de quelques francs par le panier indexé sur P_t : les agents qui anticipent (H ≥ 1) examinaient d'abord des paniers sans frais de scolarité (diagnostic du run de référence, T-011). | `agents/person.py`, `agents/household.py` (`price_ratio`) ; ODD V1 §7.7. |
| J23 | 2026-10-30 | **Contradiction 95 (T-011) / 10 §9 signalée.** Le critère « argent de poche » de T-011 contredit 10 §9 (« ALLOCATION_CASH n'est pas émis par la V1 ; catégorie disponible pour V2 »). 10 prime : aucun argent de poche en V1. | Ordre de priorité des specs (CLAUDE.md). | Critère reporté en V2. |
| J24 | 2026-10-30 | `spend_avg_12m` (10 §4) = moyenne des consommations privées du foyer sur les 12 derniers pas **disponibles** : la satisfaction SECURITY mesurée au Temps 3 du pas t inclut la consommation du pas t ; la cible perçue au Temps 1 du pas t+1 repose sur la même moyenne. Avant le premier Temps 3 : dépense initiale. | 10 §4 ne précise pas si le pas courant compte ; la mesure suit les écritures disponibles. | `agents/household.py` (`spend_avg`, `savings_target`) ; ODD V1 §7.7. |
| J25 | 2026-11-10 | **Tension 04 §2.8 / contrat C3 signalée.** `nta_person_steps` est dite « sortie de `NTACalculator` » et contient `tau_net_imputed`, mais `nta.accounts` ne peut pas importer `nta.imputation`. Le modèle passe la règle d'imputation en paramètre au calculateur ; elle ne reçoit que les écritures, les Δwallet, les membres et le chef, et ne voit aucune grandeur comportementale. | Respecte les deux textes sans module supplémentaire ; les deux calculs restent indépendants. | `nta/accounts.py` (`Imputer`), `model/family_model.py`. |
| J26 | 2026-11-10 | Normalisation de `nta_age_profile` (04 §2.10) : référence = **moyenne simple** de `yl` sur les lignes d'âge 30 à 49 présentes, bornes incluses, chaque âge pesant une fois quel que soit son effectif. Sans référence (aucun de ces âges, ou revenu moyen nul) : colonnes `*_norm` à null. Année de `nta_transfer_matrix` = `step // 12`, à partir de 0. **À vérifier par l'auteur contre UN (2013)**, comme 04 §2.10 le demande. | « Moyenne de `yl` sur les âges 30–49 » lue sur la table par âge. La pondération par les effectifs est l'alternative écartée. Les bornes 30 et 49 restent une constante nommée (`NORMALIZATION_AGES`), hors YAML : elles définissent une colonne de sortie (04 §2.10, 40 §3), sans effet sur les trajectoires, et un réglage par run rendrait simulation et cible incomparables. **Classement accepté par l'auteur** (règle dure 3, 2026-11-10). | `nta/profiles.py` ; ODD V1 §7.10. |
| J27 | 2026-11-10 | **Écart 10 §11.2 / 02 §9 signalé.** La docstring de `transfer_matrix` en 10 §11.2 cite les « flux pot↔extérieur » ; 02 §9 les classe en `τ∓inter` attribués aux propriétaires, hors de la matrice. 02 prime. Point laissé ouvert pour T-028 et les tickets V3 de mutuelle et de tontine (30 §15) : la formule YD de 10 §11.3 ignore `INTER_HOUSEHOLD_TRANSFER`, donc un transfert inter-ménages depuis un portefeuille de non-chef serait imputé comme intra-ménage ; sans effet en V1, où ces flux valent 0. | Ordre de priorité des specs (CLAUDE.md). | `nta/attribution.py`, `nta/imputation.py`. |
| J28 | 2026-11-10 | Échantillonnage des invariants (01 §4, 03 §2) : un tirage par run dans un nouveau flux nommé `invariant_sampling`, absent de la liste de 01 §7 ; run non échantillonné vérifié aux pas `N − 1`, `2N − 1`, etc., et toujours à son dernier pas. | « Tout aléa passe par `RngStreams` » ; un flux dérivé de son nom ne décale pas les autres (S4). Le dernier pas garantit qu'aucun run n'échappe aux invariants, même d'horizon inférieur à N (03 §2). | `core/rng.py`, `nta/invariants.py`, `model/family_model.py`. |
| J29 | 2026-11-10 | INV-08 à deux niveaux : `Ledger.post` lève `LedgerError` (10 §10, 10 §16) pour les champs manquants, mais ne vérifie que le format de l'identifiant ; l'appartenance réelle au foyer est contrôlée en fin de pas et lève `InvariantViolation`. INV-09 vérifie en plus que le dépôt égale l'épargne accordée. INV-12 est écrit et testé ici, et sera appelé par la collecte (T-014), qui n'existe pas encore. | 10 §12 place INV-08 « à `post` », où la composition du foyer n'est pas connue. | `nta/invariants.py`. |
| J30 | 2026-11-11 | **Tension 01 §3–4 et 10 §13 / 10 §12 signalée.** 01 et 10 §13 placent les invariants après `compute`, en fin de Temps 3 ; 10 §12 demande INV-07 et INV-09 en fin de Temps 2. Vérification en trois points : fin de Temps 2 (INV-07, INV-09), fin de Temps 3 avant `compute` (INV-01, 02, 03, 08, 10), après `compute` (INV-04, 05, 06, 11). La borne d'INV-09 s'écrit `borrowing ≤ max(0, credit_limit − debt)` : à la lettre de 10 §12, une dette au-delà du plafond sans aucun emprunt lèverait à tort. | INV-09 lit le pot de fin de Temps 2, que le Temps 3 consomme ; une écriture fautive doit sortir en `InvariantViolation` avant que la mesure n'échoue sur elle. Ces appels ne font que lire : aucun effet sur les trajectoires. | `nta/invariants.py`, `model/family_model.py` ; ODD V1 §3, §7.12. |
| J31 | 2026-11-15 | **Tension 10 §14 / 04 (en-tête) signalée et tranchée par l'auteur.** 10 §14 demande à la collecte d'écrire `metrics` ; 04 veut les indicateurs calculés « dans `analysis/indicators.py` et nulle part ailleurs ». **Choix de l'auteur** : la collecte n'écrit pas `metrics` ; le point d'entrée de T-016 l'écrira après appel d'`analysis/indicators.py` (T-017), seul écrivain de la table. Les ratios par pas que 04 §2.3 place dans `household_steps` (`debt_to_income`, `savings_rate_12m`, `rav_per_eq`) sont calculés par la collecte selon 04 §3.1 ; le catalogue de T-017 renverra à ces colonnes, sans seconde implémentation. | Une seule définition et un seul écrivain par grandeur. | `model/collectors.py` ; T-016, T-017. |
| J32 | 2026-11-15 | Détails de la collecte : fenêtres de 12 pas pas courant compris (premiers pas : pas disponibles), lues au Ledger ; ratio nul (`null`) si son dénominateur est ≤ 0 ; `commitments` = logement dû + échéance minimale due ; `essential_unmet` = essentiel demandé moins payé, pot et portefeuille compris ; besoin inactif ⇒ `need_level_k` et `need_sat_k` nuls ; demande d'épargne ⇒ `need` nul ; événements du vieillissement écrits à la collecte suivante avec leur propre pas ; soldes d'ouverture (pas −1) inclus dans `ledger` ; une année incomplète de `nta_transfer_matrix` (horizon non multiple de 12, run interrompu) somme les mois disponibles ; INV-12 est vérifié après la collecte, sur les valeurs écrites, quand `person_steps` est collecté ; `scenario_id` nul jusqu'aux scénarios (T-015) ; `run_id` ULID tiré de l'aléa système, hors `RngStreams` (ce n'est pas une grandeur du modèle), refusé s'il n'est pas un ULID ; un répertoire de run déjà utilisé est refusé. | 04 §2–3 ne précise pas ces cas limites. | `model/collectors.py`, `model/family_model.py`, `io/parquet.py`, `core/types.py`. |
| J33 | 2026-11-15 | `interest_paid` (04 §2.3) = part de l'échéance imputée d'abord à l'intérêt du mois : `min(remboursement, intérêt couru)`. La V1 capitalise l'intérêt dans la dette et ne sépare pas intérêt et principal dans `DEBT_REPAYMENT`. **Choix de l'auteur.** | « Intérêt payé » au sens du nom de colonne ; l'intérêt couru reste lisible dans `ledger` (`interest_accrued`). | `model/collectors.py`. |
| J34 | 2026-11-15 | **Tension 04 §2.1 / 10 §13 signalée et tranchée par l'auteur.** `failure` = union des deux formats : `{type, message, inv_id, step, household_id, detail}` ; le « compte » de 04 est porté par `detail`. Un run arrêté par une violation garde des tables d'état cohérentes jusqu'au dernier pas complet, et `ledger.parquet` reçoit en plus les écritures du pas fautif, pour le diagnostic. **Choix de l'auteur.** Toute autre erreur est consignée de même dans `run.json`, puis relancée ; une erreur d'écriture n'empêche jamais `run.json` (clé `collector_error`). | 04 prime sur 10 pour le schéma ; le diagnostic d'une violation commence par les écritures du pas fautif. | `model/family_model.py`, `model/collectors.py`. |
| J35 | 2026-11-16 | **L'ODD consolidé (`odd/ODD_modele_famille_SMA.md`, version 1.0 du 15 novembre 2026) devient la seule référence du modèle.** Les quatre ODD par version sont archivés (`odd/archive/`). Les specs restent la référence pour ce que l'ODD ne couvre pas et portent un bandeau d'amendement là où elles le contredisent ; `00_DECISIONS` est réaligné sur l'Annexe A. Le code est réécrit par lots (`docs/PLAN_ALIGNEMENT_ODD.md`). **Choix de l'auteur.** | Décision D-25 de l'ODD ; une description unique et complète du modèle (Grimm et al. 2020). | CLAUDE.md, `specs/00_DECISIONS.md`, bandeaux des specs, plan de réalignement. |
| J36 | 2026-11-16 | Valeurs que l'ODD tire des microdonnées EHCVM 2021-2022 (DIRECT) : valeur du rapport EHCVM 2018/2019 quand il la publie, sinon valeur provisoire explicite marquée `provenance: PLACEHOLDER` ; les runs sont alors `illustrative`. Le marqueur `TODO_EHCVM` reste refusé au chargement (ODD §5.1) : aucune valeur implicite. **Choix de l'auteur.** | Le dépôt ne contient pas les microdonnées ; sans valeur explicite, le modèle ne pourrait pas démarrer. | Configuration (L1), `run.json` (`illustrative`). |
| J37 | 2026-11-16 | Décisions ouvertes de l'ODD (Annexe D) : valeurs proposées appliquées **à titre provisoire** — Q-A aucune interaction entre foyers (SQ4 reformulée en « phénomènes qui apparaissent à l'agrégation ») ; Q-B travail domestique hors NTA standard ; Q-C sexes M, F, M, F ; Q-D père et mère occupés dans l'informel ; Q-E critères du chef : vital > scolarisation > dette > propres besoins > coussin ; Q-F ± 2 ans sur les bascules, distance quadratique ≤ 0,15 ; Q-G pas de travail avant 15 ans ; Q-H rentrée en octobre ; Q-I aspirations symétriques. **Choix de l'auteur**, chaque point restant à trancher. | Permettre l'implémentation sans figer ces choix. | Configuration et sous-modèles concernés. |
| J38 | 2026-11-16 | **Points de l'ODD signalés à l'auteur** (`docs/PLAN_ALIGNEMENT_ODD.md` §4) : (1) invariants au 3.6 avant la couche NTA du 3.7, alors que I3–I5 sont des identités NTA : I1, I2, I6, I7 au 3.6, I3–I5 juste après le calcul NTA ; (2) arriérés « ajoutés à la dette » mais soustraits séparément dans I2 : compte `arrears` distinct, non ajouté à `debt` ; (3) EHCVM 2021-2022 citée, seul le rapport 2018/2019 est disponible ; (4) tolérance relative `1e−9 × flux` de SM13 au lieu de 0,01 FCFA ; (5) morbidité déclarée comme `p_sick(a)`, que J5 jugeait trop fréquente ; (6) patterns dits figés, `config/patterns.yaml` absent. Lectures (1) et (2) appliquées sauf avis contraire. | Ne pas trancher en silence une tension de la référence. | L2 à L5. |

## 6. Statut du journal face à l'ODD consolidé (2026-11-16)

« Conforme » : l'entrée reste en vigueur. « Caduque » : le sous-modèle qu'elle précisait est remplacé ; l'entrée reste ici pour l'historique. « À revoir » : à réexaminer quand le lot indiqué réécrira le sous-modèle (`docs/PLAN_ALIGNEMENT_ODD.md`).

| Entrée | Statut | Motif |
|---|---|---|
| J1 (clés de salaire et de mise en commun par défaut) | Caduque | Équation de gains (SM2) ; `pooling` par membre (§5.1) |
| J2 (pauvreté par tête pour P6) | Conforme | P6 : reste-à-vivre par personne (§1.3) |
| J3 (provenance par valeur) | Conforme | Mécanisme conservé ; valeurs à reprendre en L1 |
| J4 (profils CREFAT 2011, signes seulement) | Conforme | §1.3 : P1 qualitatif à l'échelle d'un foyer ; cibles 2011 |
| J5 (morbidité EHCVM comme borne) | À revoir (L3) | SM2 tire `p_sick(a)` de la morbidité déclarée (J38, point 5) |
| J6 (salaires par sexe, Tableau VII-12) | Caduque | Équation de gains avec `b_F` (SM2) ; valeurs reprises comme repères provisoires (J36) |
| J7 (amendements aux specs validés) | Caduque | L'ODD fait foi (J35) |
| J8 (PDF sources versionnés) | Conforme | — |
| J9 (capacité `work`) | Caduque | Plus de capacités ; domaine « usage du temps » dès 15 ans (SM6) |
| J10 (`last_sector`) | Caduque | Variable `sector` ; `p_find` par groupe (SM2) |
| J11 (inscription à `entry_age`) | Caduque | Décision d'inscription du chef en octobre (SM10) |
| J12 (capacité de travail à chaque pas) | Caduque | `wc = h × g(a)` (SM3) |
| J13 à J16 (paniers, score de santé, routine, `Percept`) | Caduques | Domaines et critères de SM6, perception de SM5 |
| J17 (monotonie de l'allocation) | Caduque | `allocate()` remplacée par la décision du chef (SM10) ; la propriété sera reformulée pour les gabarits (L4) |
| J18 (plafond de crédit) | Caduque | `L = κ·Ȳ₁₂` sur le revenu mis en commun (SM12) |
| J19 (détails des paliers) | Caduque | Gabarits G1–G6 (SM10) ; arrondis à reprendre en L4 |
| J20 (retour d'information, enveloppe) | Caduque | `ration_ratio` (SM10) ; anticipations naïves (§4.1) |
| J21 (abandon après refus) | Caduque | Décision annuelle d'inscription (SM10) |
| J22 (enveloppe indexée) | Caduque | Prix constants en baseline (SM2) |
| J23 (pas d'argent de poche en V1) | Caduque | Bourse personnelle `purse_i` et virement à `member_i` (SM11) |
| J24 (`spend_avg_12m`) | Caduque | Critère C5 du chef : coussin en mois de dépenses (SM10) |
| J25 (imputation injectée, C3) | Conforme | SM14 et SM15 « jamais fusionnés » |
| J26 (normalisation 30–49) | Conforme | SM14, agrégation |
| J27 (flux pot ↔ extérieur) | Caduque | Transferts inter-ménages attribués au chef (SM14) |
| J28 (flux `invariant_sampling`) | Conforme | Ajout d'un flux sans effet sur les autres (§4.1) |
| J29 (INV-08 à deux niveaux, INV-09, INV-12) | À revoir (L2) | Invariants I1–I7 de SM13 |
| J30 (trois points de vérification) | À revoir (L2) | §3.1 : clôture du Ledger puis NTA (J38, point 1) |
| J31 (`metrics` écrit par le point d'entrée) | Conforme | §4.1 Observation : patterns calculés hors modèle |
| J32 (détails de la collecte) | À revoir (L5) | Colonnes selon §2.2 et §2.4 |
| J33 (`interest_paid` = part payée) | À revoir (L4) | Service de la dette de SM10 : `DS = min(cash, intérêts + m·debt)` |
| J34 (`failure`, pas fautif) | Conforme | — |
