# Plan de réalignement du code sur l'ODD consolidé

> **Clos le 2026-12-05 (J56 à J62).** L'architecture à agents LLM de la feuille de route v3 remplace ce plan à partir du lot L4a, dernier lot réalisé ; son code est conservé sur la branche `backup/architecture-explicite` (`f0da139`). Les lots L4b, L5 et L6 ne sont pas réalisés ; leur répartition dans les phases de la feuille de route v3 : L4b en T-106 à T-108, la mesure NTA de L5 en T-105, la collecte en T-115, la commande `run` de L6 en T-118, tous en phase 1 (J72, J73) ; les scénarios de L6 restent à placer. Ce document reste lisible pour l'historique.

> Référence : `odd/ODD_modele_famille_SMA.md` (version 1.0 du 15 novembre 2026), adopté comme seule référence le 2026-11-16 (journal J35). Ce plan remplace les tickets V1 de `specs/95_IMPLEMENTATION_PLAN.md` (T-005 à T-019) ; les tickets V2, V3 et plateforme de `95` restent valables sous réserve de l'ODD.
>
> Choix de l'auteur du 2026-11-16 : réécriture par lots, un commit par lot ; valeurs manquantes provisoires et marquées (J36) ; ODD d'abord, specs amendées par bandeau ; valeurs proposées de l'Annexe D appliquées à titre provisoire (J37).

## 1. Ce qui est conservé

L'infrastructure livrée de T-001 à T-014 qui ne décrit pas le modèle :

| Élément | Fichiers | Ce qui change |
|---|---|---|
| Chargeur de configuration, Pydantic gelé, empreinte, provenance par valeur | `config/loader.py`, `config/schemas.py` | Schémas réécrits pour les nouveaux YAML ; refus de `TODO_EHCVM` (§5.1) |
| Flux aléatoires nommés, dérivés du nom et indépendants de l'ordre des foyers | `core/rng.py` | Noms de l'ODD : `init`, `labour`, `health`, `cognition`, `scenario` (+ `invariant_sampling`, J28) |
| Moteur du `Ledger` (partie double, `Decimal`, refus avant journalisation, abonnés) | `economy/ledger.py` | Plan de comptes de SM13 |
| Mécanique des invariants (échec dur, échantillonnage, comptage, tests d'injection) | `nta/invariants.py`, déposé en L1 (§4) | Repris de l'historique en L2 pour I1–I7 de SM13 |
| Séparation des deux mesures NTA (C3, imputation injectée, J25) | `nta/accounts.py`, `nta/imputation.py` | Règles de SM14 et SM15 |
| Profils par âge et normalisation 30–49 (J26) | `nta/profiles.py` | Inchangé sur le principe |
| Écriture Parquet, `run.json`, catalogue DuckDB, échec propre (J31–J34) | `io/` ; `model/collectors.py`, déposé en L1 (§4) | Collecte reprise de l'historique en L5, colonnes selon §2.2 et §2.4 de l'ODD |

## 2. Écart sous-modèle par sous-modèle

| ODD | Code actuel | Écart | Lot |
|---|---|---|---|
| §2.2 état de `PersonAgent` | `Role`, profil discret, `EconomicState` (wallet, pooling) | Ajouter `sex`, `status` (8 valeurs), `sector`, `educ_years`, `enrolled`, `purse`, `personal_debt`, `x[k]`, `s[k]`, `wc`, `ration_ratio`, `severity` ; retirer les capacités | L1 |
| §2.3, SM1 maturation | Profils discrets + transitions à âge seuil (`profile_transitions`) | `ProfileSchedule` : ancres interpolées linéairement, arrondi stochastique de K, M, R (flux `cognition`), H réel (J40) ; plus aucun saut à âge fixe | L1 |
| §2.4 état de `HouseholdAgent` | pot, épargne, prêt, poids, ω | `cash`, `assets`, `debt`, `arrears`, `credit_limit`, `pooling[i]`, `last_template`, `alloc_log` ; ω disparaît (le chef possède le pot, SM14) | L1–L2 |
| §3.1 ordonnancement | Âge en fin de pas ; revenu versé et consommé au même pas | Étape 0 : âge et maturation, chocs, encaissement des revenus acquis en t−1 ; TEMPS 1 synchrone ; TEMPS 2 chef ; TEMPS 3 actions, clôture, invariants, NTA | L1–L2 |
| §3.3 revenus acquis en t, encaissés en t+1 | Versement immédiat | Comptes `receivable_i` | L2 |
| SM2 environnement | Salaires fixes par rôle, chocs log-normaux, pertes d'emploi | Équation de gains, `p_find` par la relation de flux stationnaire, emploi de subsistance dès 15 ans, retraite formelle et pension, transferts reçus d'autres ménages, prix constants, 6 scénarios | L3 |
| SM3 santé | Épisodes à durée, gravité, `labor_capacity` | Santé de référence `h*(a)`, guérison soignée ou spontanée, malnutrition, `wc = h × g(a)` | L3 |
| SM4 besoins | FOOD, HEALTH, EDUCATION, HOUSING, REST, SECURITY ; logement par demande | ALIM, SANTÉ, EDUC, AUTRES ; logement et énergie = charge fixe `F_house` ; échelle d'équivalence paramétrique ; `s_k = min(1, x_k / r_k)` | L3 |
| SM5 perception | `Percept` complet, enveloppe | Filtres par âge (rien < 12 ans, signal 12–17, exact ≥ 18), dette ≥ 18, chef omniscient sur les demandes | L3 |
| SM6 moteur | Satisficing sur paniers de demandes | Interface générique `decide(domaine, candidats, évaluer, critères, seuils, profil, rng)` ; domaines usage du temps, demande (niveaux sub/norm/asp), recours aux soins ; statu quo, impulsivité, repli lexicographique, journal | L4 |
| SM10 allocation | `allocate()` par paliers et poids | Le chef choisit un gabarit G1–G6 (× `education_priority`) avec SM6 ; critères C1–C5 ; décision d'inscription en octobre ; vital toujours exécutable (actifs puis emprunt) | L4 |
| SM11 actions | Consommation payée par le pot, complément du portefeuille, Cg | Virement `cash` → `member_i` au TEMPS 2, dépense de `member_i` et de `purse_i` au TEMPS 3, `educ_years`, épargne au-delà du coussin | L4 |
| SM12 finance | Crédit sur `income_total`, échéance minimale, arriérés en mois | `L = κ·Ȳ₁₂` sur le revenu mis en commun ; ordre trésorerie → actifs → emprunt ; dette d'études de l'aîné | L4 |
| SM13 Ledger, I1–I7 | Comptes pot/épargne/prêt/portefeuille ; INV-01 à INV-12 | Plan de comptes de SM13, I1–I7, ε relatif | L2 |
| SM14 NTA comportementale | Parts ω du pot (Fiche 5) ; impôt sur le revenu | Le chef possède le pot (convention NTA) ; τg⁻ = TVA sur Cf ; pension et transferts monétaires en τg⁺ ; F_house réparti par équivalence | L5 |
| SM15 imputation | Δwallet du non-chef | Règle déficit / surplus au prorata | L5 |
| §4.1 Observation, collecte | Tables de 04 | Colonnes alignées sur §2.2 et §2.4 ; journal de décision de chaque domaine, dont l'allocation du chef | L5 |
| SM2 scénarios | Non livrés | `baseline`, `chomage_pere`, `maladie`, `allocation_familiale`, `gratuite_soins`, `choc_prix` | L6 |

SM7 à SM9 (V2) et SM16 à SM20 (V3) suivront les tickets de `95` réécrits contre l'ODD, après la porte V1.

## 3. Lots

Chaque lot est un commit, testé (pytest, mypy strict, ruff, contrats d'import), avec les mises à jour de l'ODD et de la matrice qu'il appelle, et la boucle de revue habituelle.

| Lot | Contenu | Critères de sortie |
|---|---|---|
| **L0** ✅ | Documents : ODD installé, anciens ODD archivés, CLAUDE.md, `00_DECISIONS` aligné sur l'Annexe A, bandeaux d'amendement des specs, statut du journal, ce plan | Aucune contradiction non signalée entre l'ODD et les documents de référence |
| **L1** ✅ | Socle : nouveaux YAML (`profile_schedule`, `household` ; `economic_params` et `needs` reportés en L3) et refus de `TODO_EHCVM` ; flux de l'ODD ; état de `PersonAgent` et `HouseholdAgent` ; `ProfileSchedule` et SM1 ; ordonnancement de §3.1 | Maturation testée (pas de saut à âge fixe, espérance de K continue) ; un pas vide s'exécute dans l'ordre de §3.1 |
| **L2** ✅ | Ledger SM13 : plan de comptes, revenus acquis/encaissés, invariants I1, I2, I6, I7 exacts (J46 ; borne de dette de I7 en L4, I3–I5 en L5) ; écritures d'ouverture des actifs, de la dette et de la dette d'études (trésorerie initiale en L3) | Chaque invariant échoue sur une faute injectée ; identité de patrimoine I2 sur flux aléatoires |
| **L3** ✅ | SM2, SM3, SM4, SM5 ; trésorerie initiale `cash_months` × dépense de référence ; pension (bénéficiaire : J47) ; transferts reçus (flux `transfers`) ; h₀ = h*(âge) et wc (non définis en L1) ; garde-fou de la borne de morbidité EHCVM (ancien test J5, J38 point 5) ; séparation de la partie globale de l'étape 0 (prix, scénarios) et de la partie par foyer ; travail du TEMPS 3 avec les heures initiales, en attendant la décision d'usage du temps (L4). Détails : J50, J51. Reportés : emploi de subsistance (PL2, L4), allocation familiale et autres scénarios (L6) | Équation de gains, transitions et retraite testées ; dynamique de santé ; exigences par échelle d'équivalence ; filtres de perception par âge |
| **L4a** ✅ | SM6 générique (H réel, J40 ; K arrondi à chaque décision dans le flux `cognition` du décideur) et demande de consommation ; SM10 gabarits G1–G6, critères C1–C5, projection du chef ; SM11 consommation, bourse ; SM12 plafond de crédit, service de la dette après le vital, épargne au-delà du coussin ; I7 amendé (borne de l'emprunt). Détails : J53, J54, J55 | K = 1 et H = 0 ⇒ réactif ; repli lexicographique ; chaque gabarit exécutable et conservatif (propriété) ; dette exacte (I6) ; trace d'allocation journalisée |
| **L4b** | SM6 domaines usage du temps (heures, recherche, subsistance PL2) et recours aux soins (A_h, J53 (c)) ; décision d'inscription d'octobre (SM10, Q-H) ; `educ_years` (SM11) ; fiche de conception 1 à réviser | Chômeur sans recherche ; soins reportés ; inscription selon le palier éducation |
| **L5** | SM14 selon J49 (Cf hors taxe et TVA, intérêts de la dette d'études en Ya, épargne par comptes détenus, pension attribuée au retraité) ; SM15, profils ; collecte et schémas (avec `Cf_payé` pour P3) ; journal des décisions complet pour la table `decisions` de `04` §2.6 (seuils, profil, aspirations, ordre évalué, impulsivité ; décisions de demande et du chef, revue cognitive de L4a) | Identités I3, I4, I5 à chaque pas ; trace numérique d'un pas refaite à la main sur le nouveau modèle |
| **L6** | Scénarios, CLI et point d'entrée (ex-T-015, T-016), puis indicateurs, E1 et porte V1 (ex-T-017 à T-019) | Porte V1 verte |

## 4. Dépose de l'ancien modèle (lot L1)

Retirés au lot L1, à reprendre de l'historique git (commit `51d065f`) quand leur lot les réécrit :

| Retiré | Revient en |
|---|---|
| `cognitive_profiles.yaml`, `household_rules.yaml` | remplacés par `profile_schedule.yaml`, `household.yaml` (L1) |
| `economic_params.yaml`, `needs.yaml` ; `economy/labor.py`, `prices.py`, `credit.py`, `public.py` ; `health/` | L3 (`economy/environment.py`, `health.py`, `needs.py`) et L4 (`finance.py`) |
| `decision/alternatives.py`, `satisficing.py`, contenu de `engine.py` ; `agents/allocation.py` ; ancien `economy/actions.py` | L4 (`decision/engine.py`, `satisficing.py`, `domains.py`) ; `economy/actions.py` et `finance.py` recréés en L2 (encaissement, ouverture), complétés en L4 |
| `nta/invariants.py` | L2 (I1, I2, I6, I7 réécrits) ; L5 (I3–I5) |
| `nta/attribution.py`, calcul de `nta/accounts.py`, `nta/imputation.py` | L5 |
| `model/collectors.py` (et `run.json`) | L5 |

Conservés : chargeur de configuration, `core/` (types, erreurs, flux, ULID), moteur du Ledger (`economy/ledger.py`, `accounts.py`, réécrits en L2), `io/` (Parquet, catalogue), `nta/profiles.py`.

## 5. Points de l'ODD signalés à l'auteur (J38)

Tensions internes ou externes relevées à la lecture ; aucune n'est tranchée en silence.

1. **Ordre invariants / NTA.** §3.1 contrôle les invariants au 3.6, avant la couche NTA du 3.7, alors que I3, I4 et I5 sont des identités NTA. Lecture appliquée : I1, I2, I6, I7 au 3.6 ; I3, I4, I5 juste après le calcul NTA du 3.7, avant la collecte.
2. **Arriérés comptés deux fois ?** SM10 ajoute le service impayé « en `arrears`, ajoutés à la dette », alors que I2 soustrait `debt` et `arrears` et que I7 borne `debt ≤ L + arrears`. **Tranché par l'auteur (J44)** : les arriérés sont la part impayée de la dette, suivie dans l'état du foyer ; I2 amendé.
3. **EHCVM 2021-2022.** L'ODD cite les microdonnées 2021-2022. Le dépôt ne contient que le rapport de l'EHCVM 2018/2019 (`docs/sources/INVENTAIRE_EHCVM_SENEGAL_2018_2019.md`), sans microdonnées. Les valeurs DIRECT sont donc provisoires (J36).
4. **Tolérance des invariants.** SM13 fixe `ε = 1e−9 × total des flux du pas`, alors que l'ancienne règle était 0,01 FCFA absolu. Le Ledger reste en `Decimal` exact ; pour les identités qui comportent des parts non quantifiées (répartition de `F_house`, TVA), la tolérance relative de l'ODD s'applique.
5. **Morbidité.** SM2 tire `p_sick(a)` de la morbidité déclarée (DIRECT). J5 avait écarté cette lecture : un épisode coûteux serait alors 4 à 12 fois trop fréquent. À reconsidérer quand `c_care` et la gravité seront fixés.
6. **Patterns figés.** §1.3 dit l'affectation des patterns figée le 2026-09-30 (RV-16), mais `config/patterns.yaml` n'existe pas encore dans le dépôt. **Tranché par l'auteur (J52)** : la répartition n'est plus figée ; patterns P8 à P10 ajoutés ; calibration par ensemble acceptable (ODD §1.4).
7. **Adressage par position.** `parameters_registry.yaml` et `provenance_by_path` désignent les membres par leur position dans la liste (`stylized.members.1.pooling`) ; changer l'ordre des membres changerait en silence le membre visé. À adresser par clé avant la population V3.
