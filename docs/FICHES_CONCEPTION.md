# Fiches de conception

> Gabarit de la feuille de route v2 (§19). Les fiches 1 à 3 reprennent cette feuille de route ; les fiches 4 à 10 documentent les choix tranchés dans le dossier de spécifications ; les fiches 11 à 14 documentent l'architecture à agents LLM (feuille de route v3, décisions C1–C6, J56–J61, J67–J72).
>
> **Révision du 2026-12-19 (T-104).** Depuis le 2026-12-05, les décisions sont produites par des esprits (`Mind.deliberate()`, deux implémentations : `LLMMind` et le témoin `RuleMind`) ; il n'y a plus de `DecisionEngine`. Chaque fiche antérieure porte sous son titre son **statut face à cette architecture** ; son texte d'origine est conservé pour l'historique et pour les alternatives écartées. Statut : 【DOC】 / 【LIT】 / 【RECO】 / 【HYP】 / 【SPEC】. Les références marquées « à vérifier » doivent être confirmées par l'auteur avant citation.

```
CHOIX : · QUESTION : · ALTERNATIVES : · LITTÉRATURE : · JUSTIFICATION : · HYPOTHÈSE IMPLICITE :
IMPLÉMENTATION : · TEST : · VALIDATION : · LIMITES : · CHAPITRE : · STATUT :
```

---

## Fiche 1 — Satisficing plutôt que MAUT
> **Statut (T-104) :** portée réduite au témoin `RuleMind` (C2, J57, J70 ; ODD v2 SM21). Le satisficing n'est plus le mécanisme de décision du modèle mais la référence de lecture de chaque résultat ; `DecisionEngine` est supprimé (J70 (2)). Implémentation actuelle : `baseline/satisficing.py` (fonction `satisfice`), `baseline/domains.py` ; options de l'allocation en configuration (`household.allocation.reference_options`, J85).

Reprise intégrale de la feuille de route §19, Fiche 1. **Implémentation (d'origine) :** `decision/satisficing.py` (règle lexicographique non compensatoire sur `attended_needs`, troncature à `max_alternatives`, projection sur `planning_horizon`). **Test :** `max_alternatives=1, planning_horizon=0` ⇒ règle `reactive` ; aspiration 0 ⇒ première alternative. **Chapitre :** 3 §3.4, 6 §6.2.

## Fiche 2 — Pas de HTN
> **Statut (T-104) :** le choix tient (aucune décomposition hiérarchique de tâches), mais la bibliothèque de plans de la v1.0 (`decision/plans.py`, `config/plans.yaml`), jamais écrite, est remplacée par les **plans compilés** de l'ODD v2 (SM16, J71 ; fiche 13) : une règle, l'action du domaine, appliquée chaque mois jusqu'à un déclencheur. La métrique `no_applicable_plan_rate` est sans objet.

Reprise intégrale de la feuille de route §19, Fiche 2. **Implémentation :** `decision/plans.py` + `config/plans.yaml`. **Validation :** métrique `no_applicable_plan_rate` ≤ 5 % (= `no_applicable_plan` / adoptions tentées ; porte G2.8). **Chapitre :** 3 §3.6, 9.

## Fiche 3 — Les NTA comme couche de mesure, pas de mécanisme
Reprise intégrale de la feuille de route §19, Fiche 3. **Implémentation :** `nta/accounts.py` (mesure comportementale, convention du chef propriétaire du pot commun, SM14 et J49 ; `nta/attribution.py` abandonné avec la fiche 5) et `nta/imputation.py` (règle du manuel, SM15), sans import croisé (contrat C3) ; ticket T-105 (J73). **Statut (T-104) :** inchangé ; `nta/` reste en lecture seule, et aucune sortie de LLM n'y entre (règle dure 6). **Chapitre :** 4 §4.3, 8, 9.

---

## Fiche 4 — Ledger en double entrée comme source unique de vérité
- **CHOIX :** tout mouvement de valeur est une écriture (src, dst, montant, catégorie, bénéficiaire) dans un journal à double entrée ; les états des agents n'en sont que des caches.
- **QUESTION :** comment garantir que les identités NTA bouclent exactement et localiser toute fuite ?
- **ALTERNATIVES :** calcul des NTA à partir des états à chaque pas ; comptabilité simple entrée par agent.
- **LITTÉRATURE :** comptabilité en partie double (standard) ; UN NTA Manual (2013) pour la nomenclature des flux — à vérifier pour la table de correspondance des catégories.
- **JUSTIFICATION :** les identités deviennent des agrégations sur le journal ; une fuite est localisable à l'écriture près (pas, compte, catégorie) ; les tests d'injection prouvent que les invariants détectent les fautes.
- **HYPOTHÈSE IMPLICITE :** toutes les grandeurs NTA utiles sont des flux monétaires observables dans le modèle (le temps domestique, NTTA, est traité à part).
- **IMPLÉMENTATION :** `world/ledger.py`, `Decimal` quantifié à 0,01 ; seul écrivain : `world/executor.py` (J69 ; fiche 12).
- **TEST :** somme globale des soldes = 0 ; cache = Ledger ; injection d'une écriture fautive ⇒ `InvariantViolation`.
- **VALIDATION :** V-1/V-2.
- **LIMITES :** coût mémoire du journal en population → collecte du Ledger désactivable au-delà de 100 foyers (invariants calculés en flux, sans stockage).
- **CHAPITRE :** 4, 5. **STATUT :** 【RECO】.

## Fiche 5 — Attribution du pot commun par parts de propriété ω
> **Remplacée par l'ODD consolidé (SM14, J35).** La mesure comportementale suit la convention NTA : le chef possède le pot commun. Les parts ω ne sont plus utilisées ; la fiche est conservée pour l'historique et pour l'alternative écartée.

- **CHOIX :** le pot, l'épargne et la dette du foyer sont la propriété conjointe des parents (ω = 0,5/0,5 par défaut) ; les transferts intra-ménage comportementaux sont dérivés des écritures selon ces parts (02 §9).
- **QUESTION :** comment mesurer des transferts individuels quand le foyer met ses revenus en commun ?
- **ALTERNATIVES :** (a) convention NTA du chef de ménage unique propriétaire ; (b) pot comme entité distincte (rompt Σ τ intra = 0) ; (c) comptes strictement individuels (contredit la mise en commun observée).
- **LITTÉRATURE :** UN NTA Manual (2013), transferts privés intra-ménage ; modèles collectifs (Chiappori) pour la notion de partage — à vérifier.
- **JUSTIFICATION :** conserve Σ τ intra = 0 par construction ; rend la convention comparable à la règle ONU (cas ω_head = 1) ; ω est un paramètre explicite discutable plutôt qu'une hypothèse cachée.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 la propriété des actifs du foyer est partagée selon des parts fixes ; dans le contexte sénégalais (polygamie, ménages élargis), c'est une simplification.
- **IMPLÉMENTATION :** `nta/attribution.py`. **TEST :** avec ω_head = 1, l'attribution comportementale et l'imputation ONU coïncident sur un foyer où seul le chef a un revenu (cas jouet).
- **VALIDATION :** V-2. **LIMITES :** ω n'est pas observé ; sensibilité de `behav_vs_imputed_gap` à ω à rapporter. **CHAPITRE :** 4 §4.3, 9. **STATUT :** 【SPEC】.

## Fiche 6 — Ordonnancement en trois temps
- **CHOIX :** Temps 1 perception & demandes ; Temps 2 arbitrage du foyer ; Temps 3 action & comptabilité.
- **QUESTION :** dans quel ordre individus et foyer agissent-ils pour éviter dépenses non financées et annulations ?
- **ALTERNATIVES :** pipeline initial (action puis coordination) ; activation asynchrone aléatoire.
- **LITTÉRATURE :** Grimm et al. (2020), « Process overview and scheduling ».
- **JUSTIFICATION :** audit, problème 4 de la feuille de route ; aucune dépense sans allocation préalable.
- **HYPOTHÈSE IMPLICITE :** les demandes sont simultanées au sein d'un mois (pas de négociation itérative).
- **IMPLÉMENTATION :** `model/family_model.py` (ordre du pas) et `model/scheduler.py`. **TEST :** invariance à l'ordre des personnes au Temps 1. **CHAPITRE :** 3 §3.3. **STATUT :** 【RECO】. **Statut (T-104) :** inchangé ; s'y ajoutent la délibération sur déclencheur (fiche 13) et, en phase 2, la résolution groupée des délibérations du mois (ODD v2 §3.2).

## Fiche 7 — Une seule fonction d'allocation paramétrée
> **Statut (T-104) :** remplacée. L'allocation est une action typée sans montant (`allocate` : niveau accordé par membre et structure d'allocation), émise par l'esprit du chef et calculée par le monde (`world/allocation.py`, J67, J69 ; fiche 12) ; les gabarits G1–G6 sont des options de référence en configuration (`household.allocation.reference_options`), projetées par le monde et remises aux deux esprits (`world/projection.py`, J85) ; le témoin choisit parmi elles. Les mécanismes comparés en E6 deviendront les règles institutionnelles du foyer (ODD v2 SM7, phase 4).

- **CHOIX :** `allocate()` pure ; les modes unitaire / poids fixes / poids variables / sphères séparées sont des paramètres ou des découpages de budget, pas des classes.
- **QUESTION :** comment comparer des mécanismes de décision du foyer (E6) sans multiplier les points de variation ?
- **ALTERNATIVES :** patron Strategy avec une classe par mécanisme ; résolution d'un problème de Nash.
- **LITTÉRATURE :** Beal Cohen et al. (2021) pour le design de comparaison ; Lundberg & Pollak (1993) pour les sphères séparées — à vérifier.
- **JUSTIFICATION :** principe « un seul point polymorphe » (S1) ; les mécanismes partagent la même logique de paliers et de rationnement, seuls les poids et le périmètre du budget changent — l'écart mesuré en E6 est donc attribuable aux poids, pas à des implémentations différentes.
- **HYPOTHÈSE IMPLICITE :** un foyer non unitaire peut être approximé par des poids de rationnement.
- **TEST :** propriétés 90 §2.5. **CHAPITRE :** 4 §4.5. **STATUT :** 【SPEC】.

## Fiche 8 — L'affect module le processus, il ne produit pas d'utilité
> **Statut (T-104) :** à revoir en phase 5. Dans l'architecture à agents LLM, l'appraisal est produit et gardé par l'esprit (ODD v2 SM15 ; règle dure 7) ; il n'y a plus de `ModulationEngine`. Le principe « l'affect ne produit pas d'utilité » ne concerne plus que le témoin.

- **CHOIX :** l'appraisal produit émotions et stress ; un `ModulationEngine` transforme le `CognitiveProfile` en `EffectiveCognitiveProfile` (horizon, alternatives, aspiration, β, engagement, λ) ; le moteur de décision ne lit jamais l'affect.
- **QUESTION :** sous-question 2 du mémoire — articuler dimensions « dures » et « molles ».
- **ALTERNATIVES :** émotions comme termes d'une utilité ; OCC complet (22 émotions) ; aucune émotion.
- **LITTÉRATURE :** Marsella & Gratch (2009, EMA) ; Mani et al. (2013) ; Lazarus (appraisal) — à vérifier.
- **JUSTIFICATION :** conserve D3 (non compensatoire) ; correspond à l'interprétation « bande passante cognitive » de la rareté ; rend la boucle B3 testable par simple bascule.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 la forme fonctionnelle de la modulation (linéaire par défaut). C'est l'hypothèse la plus fragile du modèle ; une variante sigmoïde est fournie pour un test de robustesse.
- **TEST :** stress = 0 ⇒ profil de base ; contrat d'import C4. **VALIDATION :** E4, sensibilité sur `affect.modulation.*`. **CHAPITRE :** 3, 6, 8, 9. **STATUT :** 【RECO】 fondé 【LIT】.

## Fiche 9 — Mémoire à activation décroissante (emprunt unique à ACT-R)
> **Statut (T-104) :** à revoir en phase 5. La mémoire de `LLMMind` est épisodique, récupérée selon la récence, l'importance et la pertinence, avec réflexion périodique (ODD v2 SM14) ; la forme ACT-R n'est plus retenue par défaut.

- **CHOIX :** mémoire épisodique bornée ; activation de niveau de base `A = ln Σ (t − tⱼ)^(−d)` ; éviction par activation minimale.
- **QUESTION :** de quoi se souvient un agent, et comment ce souvenir pèse-t-il sur ses attentes, son point de référence et son aspiration ?
- **ALTERNATIVES :** fenêtre glissante ; moyenne mobile exponentielle ; ACT-R complet.
- **LITTÉRATURE :** Anderson & Lebiere (ACT-R) pour l'équation d'activation — à vérifier ; D5.
- **JUSTIFICATION :** donne à la capacité mémoire un sens paramétrique (bébé 0, parent 60) ; la répétition renforce ; coût négligeable.
- **HYPOTHÈSE IMPLICITE :** l'unité de temps de l'équation (mois) est transposée de l'échelle des millisecondes/secondes d'ACT-R ; c'est un emprunt de forme, pas une revendication psychologique.
- **TEST :** propriétés 90 §2.5. **CHAPITRE :** 3 §3.5. **STATUT :** 【RECO】.

## Fiche 10 — Pas mensuel, cohorte fixe, horizon 20 ans
- **CHOIX :** D11, D12, Q5.
- **QUESTION :** quelle résolution temporelle et quelle démographie pour reproduire la signature du LCD ?
- **ALTERNATIVES :** pas hebdomadaire ; microsimulation démographique (naissances, décès, formation des ménages).
- **JUSTIFICATION :** les flux NTA sont mensuels/annuels ; 20 ans suffisent à voir les enfants changer de position NTA ; la démographie endogène est un autre métier (Chap. 9).
- **LIMITES :** ~~la retraite n'est pas couverte~~ (inexact : le père atteint 68 ans et la mère 62 ans à t = 240, si bien que la retraite et la seconde bascule du LCD sont dans l'horizon ; ODD v1.0, Annexe B, critique n° 2 ; J73 (2)) ; en population, la couverture des âges vient de la diversité des gabarits et du jitter d'âge, pas du vieillissement. **CHAPITRE :** 3 §3.2, 9. **STATUT :** 【RECO】.

---

## Fiche 11 — Des esprits pilotés par un LLM, le satisficing gardé comme témoin
- **CHOIX :** les décisions des membres dotés d'un esprit sont produites par un modèle de langage (`LLMMind`) dans un monde déterministe et comptable ; le satisficing de la v1.0 devient l'esprit témoin `RuleMind`. Un seul point polymorphe, `Mind.deliberate(situation) → Plan`, et un seul esprit générique : l'hétérogénéité vient du profil d'échafaudage par âge, des dotations et du statut, jamais d'une classe par rôle.
- **QUESTION :** comment représenter des décisions familiales riches (normes, négociation, arbitrages) sans programmer une psychologie par rôle, tout en gardant chaque résultat lisible ?
- **ALTERNATIVES :** (a) mécanismes cognitifs programmés seuls (rapport n° 1, lots L0–L4a), conservés comme témoin ; (b) agent entièrement généré, où le LLM produirait aussi l'état et les montants ; (c) LLM limité à l'allocation du chef, comparé au satisficing ; abandon du moteur explicite (aucune référence de comparaison).
- **LITTÉRATURE :** rapport de pré-soutenance n° 2 (5 décembre 2026) et références qu'il cite — à reprendre et vérifier par `bibliothecaire` avant citation.
- **JUSTIFICATION :** le témoin, entièrement décrit dans l'ODD, donne la référence de lecture de chaque résultat ; toute expérience se lance avec l'un ou l'autre esprit, à conditions initiales, graines et chocs identiques (J57) ; les deux reçoivent les mêmes informations par la situation (J72 (4)), si bien que leur écart porte sur le mécanisme de décision.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 les décisions d'un LLM sous un prompt de persona sont un modèle exploitable de décisions familiales ; c'est l'objet de la fiche comportementale (phase 6), non un postulat. La gradation réactif → délibératif devient une hypothèse testée (J56).
- **IMPLÉMENTATION :** `minds/mind.py` (interface et situations, module feuille, contrat C11), `baseline/` (témoin), `minds/llm_mind.py` (phase 2, repli injecté), `inference/` (SM18). **TEST :** `tests/architecture/test_minds.py` (seule classe abstraite, appel par `deliberate` seulement) ; esprits scriptés ; LLM simulé (règle 16).
- **VALIDATION :** comparaison `LLMMind` / `RuleMind` (M2), robustesse aux graines et aux formulations (phase 6). **LIMITES :** le témoin ne rejoue plus le calcul d'allocation du monde : les deux esprits reçoivent les mêmes projections (J85, qui lève l'asymétrie de J69 (8)) ; restent les préférences propres du témoin et sa mémoire du statu quo des soins (ODD v2 SM13, SM21). **CHAPITRE :** 3, 6, 8. **STATUT :** 【RECO】 (choix de l'auteur, C1–C2).

## Fiche 12 — Un langage d'actions sans montant, un seul écrivain du Ledger
- **CHOIX :** les esprits émettent des actions typées (Pydantic, schéma JSON exporté) qui ne portent jamais un montant : niveau de demande, niveau accordé à chaque membre et structure d'allocation. Seul l'exécuteur du monde (`world/executor.py`) les contrôle, les traduit en montants et les écrit au Ledger, ou les refuse avec un motif typé (`Refusal`).
- **QUESTION :** comment laisser un LLM décider sans qu'une sortie erronée crée ou détruise de la valeur ?
- **ALTERNATIVES :** (a) le choix d'un gabarit d'allocation comme action, les gabarits passant dans le monde ; montants dans les actions, bornés par l'exécuteur ; plusieurs écrivains du Ledger (les processus du monde écrivant eux-mêmes).
- **LITTÉRATURE :** —. **JUSTIFICATION :** les invariants et les identités NTA restent vérifiables à chaque pas, quelle que soit la sortie du LLM (C5, J60) ; un seul écrivain rend la règle dure 4 vérifiable par un test ; les gabarits G1–G6 restent une heuristique du témoin, compilée dans la même action (option (b), J67).
- **HYPOTHÈSE IMPLICITE :** les décisions du foyer se laissent décrire par un vocabulaire fermé de niveaux et de structures ; une combinaison absente de G1–G6 reste exécutable (J68).
- **IMPLÉMENTATION :** `protocol/actions.py`, `world/executor.py`, `world/allocation.py`. **TEST :** `tests/architecture/test_single_writer.py` (statique et dynamique) ; refus `not_authorized`, `member_unknown`, `member_missing`, `above_demand`, `option_unavailable` (J79), `not_sick` (J80) ; `tests/unit/test_care.py`. **CHAPITRE :** 3, 4. **STATUT :** 【RECO】 (J67, J69).

## Fiche 13 — Plans compilés et déclencheurs : délibérer rarement, agir chaque mois
- **CHOIX :** une délibération rend un plan compilé (une règle : l'action du domaine), que le monde applique chaque mois jusqu'à un déclencheur : absence de plan, échéance R du profil d'échafaudage, changement de santé, de statut, de couverture serrée ou de demande. Le régime de délibération (`monthly` ou `on_trigger`) est en configuration, le même pour les deux esprits d'un run.
- **QUESTION :** comment limiter le nombre d'appels au LLM sans figer les décisions sur un état périmé ?
- **ALTERNATIVES :** délibération mensuelle seule ; déclencheurs par événements ; plans à règles conditionnelles dès la phase 1 ; plan sans échéance ; témoin toujours mensuel (la comparaison mêlerait l'esprit et la fréquence de délibération).
- **LITTÉRATURE :** reconsidération des intentions (Bratman, Israel & Pollack 1988 ; Kinny & Georgeff 1991) — à vérifier par `bibliothecaire`.
- **JUSTIFICATION :** rapport n° 2, principe 6 ; les déclencheurs comparent des états et non des événements, si bien qu'un état durablement bas ne fait pas délibérer chaque mois ; l'échéance R reconsidère les dérives lentes.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 les états retenus suffisent à signaler qu'un plan est périmé (H-02 recoupe ce choix, J71 (8)). **IMPLÉMENTATION :** `protocol/plans.py`, `world/triggers.py`, `agents/household.py`. **TEST :** `tests/unit/test_triggers.py`, `tests/integration/test_plans_and_triggers.py`. **CHAPITRE :** 3. **STATUT :** 【RECO】 (J71).

## Fiche 14 — Les traces des esprits passent par un collecteur injecté
- **CHOIX :** chaque esprit reçoit à sa construction un collecteur de traces (`TraceSink`) où il inscrit une trace par délibération ; le modèle le vide à chaque pas vers les tables `mind_traces` et `plans`. `deliberate` ne rend que le plan.
- **QUESTION :** comment exporter l'explication d'une décision sans que le monde lise l'état mental d'un esprit (règle dure 7) ?
- **ALTERNATIVES :** (a) `deliberate` rend le plan et sa trace ; journal gardé dans l'esprit et lu par `io/` (contraire à la règle 7, et sans borne en population).
- **JUSTIFICATION :** un seul résultat pour le point polymorphe ; même patron que le journal de l'inférence (SM18) ; rien ne s'accumule dans les esprits. **IMPLÉMENTATION :** `minds/traces.py`, `model/traces.py` (T-115). **TEST :** l'empreinte des décisions des témoins, recalculée sur les traces, reste identique. **CHAPITRE :** 3, 5. **STATUT :** 【RECO】 (J72 (2)).

## Fiche 15 — Couches cognitive et affective : le LLM évalue et raisonne, le monde garde les bornes, la dynamique et la modulation ; l'appraisal à règles devient le témoin affectif
> **Statut (2026-12-29) :** proposition rédigée à la demande de l'auteur ; seul le point « l'appraisal à règles est le témoin affectif » est un choix de l'auteur (J97). Rien n'est implémenté : ODD v2 SM14 et SM15 restent à rédiger (phase 5). **Contradiction signalée :** l'option recommandée ci-dessous (B) contredit l'ODD v2 tel qu'il est écrit (§ « SM17 de la v1.0 n'a pas d'équivalent pour `LLMMind` : l'appraisal est produit et stocké par l'esprit, et le monde ne le lit pas ») ; l'auteur tranche (J97, question A1) avant toute rédaction de SM15.

- **CHOIX :** dans l'architecture à agents LLM, la substitution porte sur le *contenu* des processus, pas sur leur *architecture*.
  - **Cognitif.** Le LLM produit les plans, la réflexion sur l'expérience et la mise à jour des croyances ; il ne reçoit plus de paramètre de préférence temporelle (β-δ) : sa patience se *mesure* (fiche comportementale, phase 6). Le monde garde les bornes de l'échafaudage par âge (K, H, ι, R, M), où se joue la gradation cognitive (SQ1).
  - **Affectif.** Le LLM produit un **appraisal structuré** (sortie JSON contrainte par un schéma, comme une action) : pertinence pour les buts, conformité aux buts, responsabilité, capacité à faire face, dimensions à fixer (D-18). Le **monde** tient la **dynamique** des émotions (une variable d'état par émotion, qui monte avec l'appraisal et décroît avec le temps) et la **modulation** (le stress raccourcit H et réduit K), appliquées de la même façon quel que soit l'esprit.
  - **Témoin affectif.** L'appraisal à règles de la v1.0 (SM16, conservé dans `cognition/`) produit le même schéma. Comme pour la décision, LLM et témoin reçoivent les mêmes situations ; seule change la source de l'appraisal (choix de l'auteur, J97).
- **QUESTION :** que remplace le LLM dans les couches cognitive et affective de la première architecture (V2, V3), et sur quelle base ? Sous-question 2 du mémoire : relier le « dur » (comptes, revenus) et le « mou » (pensées, émotions).
- **ALTERNATIVES :**
  - (A) **ODD v2 actuel** : appraisal produit et gardé dans l'esprit, jamais lu par le monde ; pas de modulation ; chaque esprit a sa propre affectivité, et la comparaison LLM / témoin mêle source de l'appraisal et effet de l'affect sur la décision.
  - (B) **Recommandée** : appraisal émis comme une sortie, dynamique et modulation dans le monde, identiques pour les deux esprits.
  - (C) **Émotion dite au LLM** dans sa situation (« vous êtes inquiet »), sans modulation par le monde : plus riche, mais l'effet passe par le texte et le LLM peut dramatiser ; gardée comme hypothèse testable à part, désactivée par défaut.
  - (D) **Tout au LLM** : appraisal, intensité, durée et effet sur la décision laissés au modèle ; écartée, car l'intensité est le point faible mesuré (Tak & Gratch 2023) et la dynamique ne serait ni lisible ni testable.
  - (E) **Ne rien modéliser de l'affect** (la v2 sans phase 5) : la sous-question 2 et la boucle B3 sortiraient du mémoire.
- **LITTÉRATURE :**
  - Architecture : Sumers, Yao, Narasimhan & Griffiths (2024), *Cognitive Architectures for Language Agents*, TMLR (le LLM au cœur d'une architecture à mémoires et actions internes) — vérifié ; Park et al. (2023), agents génératifs (mémoire, réflexion, plans) — à vérifier.
  - Cognition : Binz & Schulz (2023), *Using cognitive psychology to understand GPT-3*, PNAS 120(6), e2218523120 — vérifié ; Binz et al. (2025), *A foundation model to predict and capture human cognition* (Centaur), Nature 644, 1002–1009 — vérifié (modèle ajusté sur Psych-101, 160 expériences de laboratoire).
  - Appraisal par LLM : Tak & Gratch (2023), *Is GPT a computational model of emotion?*, ACII 2023 (concordance avec les appraisals humains ; faiblesse sur l'intensité et le coping) — vérifié ; Tak, Gratch & Scherer (2025), *Aware Yet Biased*, IEEE Trans. Affective Computing 16(4), 2871–2880 — vérifié ; Huang et al. (2024), EmotionBench, NeurIPS 2024 — vérifié ; Croissant, Frister, Schofield & McCall (2024), *An appraisal-based chain-of-emotion architecture for affective language model game agents*, PLOS ONE, doi:10.1371/journal.pone.0301033 — vérifié.
  - Dynamique et modulation : Marsella & Gratch (2009), *EMA: A process model of appraisal dynamics*, Cognitive Systems Research 10(1), 70–90 — vérifié ; Mani et al. (2013), rareté et fonction cognitive, Science — à vérifier ; Smith & Lazarus (1990) — à vérifier.
  - Limites : Wang, Morgenstern & Dickerson, *Large language models that replace human participants can harmfully misportray and flatten identity groups* (arXiv 2402.01908 ; version publiée à vérifier).
- **JUSTIFICATION :**
  1. C'est le partage déjà retenu pour la décision (fiche 11) : le monde calcule et borne, l'esprit évalue et choisit. Il garde les comptes vérifiables et rend chaque mécanisme désactivable.
  2. Les preuves disponibles portent sur ce que le LLM sait faire (prédire l'appraisal qu'un humain ferait d'une situation) et sur ce qu'il fait mal (l'intensité, le coping) : on lui confie le premier, on garde le second explicite.
  3. La gradation par l'âge reste dans des bornes explicites, mesurables et tenues par le monde, au lieu d'être confiée à une consigne de prompt.
  4. **Décisif :** avec (B), le témoin affectif et le LLM passent par la même dynamique et la même modulation ; l'écart entre leurs trajectoires ne vient que de la source de l'appraisal. C'est la comparaison qui permet de tester la substitution au lieu de la postuler.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 l'appraisal qu'un LLM produit pour un membre d'un foyer sénégalais, à partir d'une situation écrite, est assez proche de celui qu'un humain ferait pour orienter la dynamique affective. Contredite si l'appraisal du LLM est instable entre graines ou formulations, insensible aux contrastes de situation (choc contre absence de choc), ou s'il diverge systématiquement du témoin dans le sens d'un biais documenté (Tak, Gratch & Scherer 2025). Sous (B), s'ajoute la forme fonctionnelle de la dynamique et de la modulation (fiche 8, déjà déclarée la plus fragile du modèle).
- **IMPLÉMENTATION (prévue, rien n'est codé) :** schéma `protocol/appraisal.py` (sortie, comme `actions.py`) ; `minds/appraisal.py` (appraisal du LLM, gabarit dans `config/prompts/`) ; témoin : l'appraisal v1.0 de `cognition/` déplacé dans `baseline/` et adapté au schéma ; sous (B), `world/affect.py` (dynamique, modulation de H et K) et paramètres dans `config/affect.yaml` ; mémoire et réflexion : `minds/memory.py` (taille bornée par M). Phase 5 (feuille de route), après la phase 4 ; ODD v2 SM14, SM15 et, sous (B), un sous-modèle de dynamique et de modulation, rédigés avant le code (règle dure 9).
- **TEST :** affect désactivé ⇒ trajectoires identiques au bit près à un run sans affect ; les deux esprits émettent un appraisal valide au schéma ; repli sur le témoin si l'appraisal du LLM est invalide ; décroissance de l'émotion sans nouvel appraisal ; modulation bornée (K ≥ 1, H ≥ 0) ; aucun montant dans l'appraisal.
- **VALIDATION :** phase 6, fiche comportementale : stabilité de l'appraisal du LLM entre graines et formulations, sensibilité aux contrastes de situation, accord avec le témoin rapporté de façon descriptive. Phase 9 : expérience de la boucle affective B3 (successeur de E4) avec appraisal du LLM ou du témoin, affect activé ou non, mêmes graines ; aucun résultat prédit (règle dure 12). Piste à examiner : le module chocs et stratégies d'adaptation de l'EHCVM comme repère du coping, sous réserve des variables disponibles.
- **LIMITES :** pas de donnée d'appraisal humain sénégalais pour valider directement l'appraisal du LLM ; le LLM ne ressent rien, il prédit un appraisal plausible ; risque d'aplatir l'hétérogénéité des foyers (Wang et al.) ; sous (B), la dynamique et la modulation restent des formes choisies, non estimées ; sous (A), l'effet de l'affect sur la décision ne serait pas identifiable.
- **CHAPITRE :** 3 (architecture), 6 (méthode et validation), 8 et 9 (expériences).
- **STATUT :** 【RECO】 (B) pour la place de la dynamique et de la modulation, à trancher (J97, A1) ; 【LIT】 pour les capacités et limites de l'appraisal par LLM ; choix de l'auteur pour le témoin affectif (J97). Ligne de matrice : SQ2 (M10 et la ligne de la boucle B3, à compléter par `architecte-gardien`).

## Fiche 16 — Le travail domestique non rémunéré : une option d'usage du temps et un besoin de temps du foyer, mesurés dans un compte de temps à part
> **Statut (2027-01-01) :** reportée par l'auteur à la phase 8, avec les microdonnées de l'EHCVM (J111 (5)) ; rien n'est codé ni décrit dans l'ODD. **Statut (2026-12-29) :** proposition, à valider par l'auteur ; rien n'est codé, rien n'est décrit dans l'ODD. Origine : évaluation de l'implémentation face au sujet (§3, ligne « Maman : salaire ou travail non rémunéré »), qui relève ce point comme absent et non prévu. Ajouter ce composant suppose une ligne de `docs/MATRICE_QUESTION_MODELE.md` reliée à une expérience (règle « tout composant sans expérience associée sort »).

- **CHOIX :** deux éléments, symétriques des besoins monétaires.
  - **Côté foyer, un besoin de temps domestique** (heures par mois) calculé par le monde selon la composition : une base par foyer, plus des heures par jeune enfant (soins du bébé, garde) et par malade non soigné. Paramètres dans `config/needs.yaml` (`domestic_hours`).
  - **Côté membres, une option d'usage du temps** `domestic` (et une variante `work_and_domestic` à temps partagé), ouverte selon l'**âge et le statut**, jamais selon le rôle (règle dure 1) : à partir d'un âge minimal, pour les occupés, chômeurs, inactifs et élèves (hors heures de classe). Le temps domestique ne rapporte aucun revenu.
  - **Couverture.** Les heures non couvertes par les membres se traduisent soit par un achat de service (aide ménagère, au salaire informel de subsistance, écrit au journal comme une dépense), soit, si le foyer ne peut pas payer, par une **pénalité de santé** sur les membres dépendants (bébé, malade), calculée par le monde. Le choix de l'une ou l'autre, dans cet ordre, est une hypothèse du registre.
  - **Mesure.** Le journal comptable reste monétaire (règle dure 4) : les heures domestiques vont dans une table à part, `time_accounts` (heures produites et reçues par âge et par sexe), valorisées au coût de remplacement pour l'analyse seulement. Les identités NTA monétaires sont inchangées.
- **QUESTION :** comment représenter la mère « pourvoyeuse ou travailleuse non rémunérée » du sujet, et le temps que les membres donnent aux autres, sans fausser les comptes monétaires ni coder un rôle ?
- **ALTERNATIVES :**
  - (A) **Ne rien modéliser** : situation actuelle ; le temps domestique est invisible, et choisir « repos » ou « temps réduit » n'a aucune contrepartie, ce qui rend ces options peu crédibles pour un parent de jeunes enfants.
  - (B) **Option sans besoin** : une option « travail domestique » sans effet ; personne n'a de raison de la choisir, sauf par le texte du prompt, ce qui ferait passer l'effet par le LLM seul et non par le monde.
  - (C) **Production domestique monétisée dans le journal** (le temps comme revenu en nature) : contraire aux conventions NTA monétaires, et une source de confusion dans les identités I3–I5.
  - (D) **Recommandée** : besoin de temps du foyer, option ouverte par l'âge et le statut, couverture par achat ou pénalité, compte de temps à part.
  - (E) **Rôle domestique attribué à la mère** : contraire à la règle dure 1 et au propos du mémoire ; la répartition par sexe doit être un résultat, pas une règle.
- **LITTÉRATURE :** comptes de transferts de temps adossés aux NTA (*National Time Transfer Accounts*) ; Donehower (2014, 2019), *Measuring the gendered economy* — à vérifier par `bibliothecaire` ; module emploi du temps de l'EHCVM, s'il existe dans les microdonnées — à vérifier.
- **JUSTIFICATION :**
  1. Le sujet le demande explicitement (§3), et le travail domestique est une part majeure des transferts entre générations dans la famille.
  2. Un besoin calculé par le monde donne une raison de choisir l'option, la même pour le LLM et le témoin ; l'arbitrage salaire contre temps devient visible.
  3. Le compte de temps à part garde le journal et les identités NTA intacts.
  4. **Décisif :** l'option ouverte par l'âge et le statut laisse la répartition des tâches entre hommes et femmes **émerger** des décisions, ce qui en fait un résultat mesurable et non une hypothèse codée.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 la forme du besoin domestique (base plus heures par enfant et par malade) et l'ordre de couverture (achat, puis pénalité). Contredite si le profil de temps domestique simulé par âge et par sexe s'écarte nettement d'un emploi du temps observé, quand une telle donnée existe.
- **IMPLÉMENTATION (prévue) :** `protocol/actions.py` (options `domestic`, `work_and_domestic`) ; `world/environment.py` (options ouvertes, issue) ; `world/needs.py` (besoin de temps) ; `world/executor.py` (achat de service) ; `world/health.py` (pénalité) ; `model/time_tables.py` et table `time_accounts` (`04_DATA_MODEL`, amendement) ; paramètres dans `config/needs.yaml` et `config/economic_params.yaml`. ODD : SM4 (besoins) et SM6.1 (usage du temps) amendés avant le code.
- **TEST :** besoin nul ⇒ trajectoires identiques au bit près à aujourd'hui ; aucune option ouverte selon le rôle (test d'architecture de la règle 1) ; heures non couvertes ⇒ achat ou pénalité, jamais les deux ; aucune écriture monétaire pour une heure domestique ; somme des heures produites = somme des heures reçues.
- **VALIDATION :** descriptive d'abord (profil de temps par âge et par sexe) ; validation si un emploi du temps observé est disponible ; P4 (ratio de revenu du travail femmes / hommes) devient interprétable à la lumière du temps domestique, sans jamais servir de cible.
- **LIMITES :** pas de qualité du travail domestique ; pas de productivité différenciée ; valorisation au coût de remplacement discutable ; la donnée d'emploi du temps peut manquer.
- **CHAPITRE :** 3 (agents), 4 (comptes NTA et compte de temps), 8 (résultats, inégalités de genre).
- **STATUT :** 【RECO】 proposition (D), à valider ; phase proposée : 4 (avec les esprits des autres membres), ou 8 si l'auteur préfère attendre les données.

## Fiche 17 — L'argent de poche : un transfert du foyer au mineur, que le mineur dépense lui-même
> **Statut (2027-01-01) :** options C et D retenues par l'auteur (J111 (6)) ; mise en œuvre changée (J111 (12), (13)) : le niveau est une décision à part (domaine `pocket_money`), après l'allocation, versée sur la trésorerie restante, et la dépense une décision du bénéficiaire (domaine `spending`), qui remplace pour lui le complément automatique de la bourse ; l'ODD v2 (SM6, SM7, SM13, SM17, SM21) fait foi, et ce qui suit ne vaut plus que pour la motivation ; rien n'est codé (T-149). **Statut (2026-12-29) :** proposition, à valider par l'auteur ; rien n'est codé. Origine : évaluation face au sujet (§3, ligne « Adolescent : argent de poche »). Composant à relier à une ligne de la matrice (SQ1 et SQ3).

- **CHOIX :**
  - **Qui décide du montant : le chef**, dans l'action d'allocation, par un **niveau** et non un montant (règle des actions sans montant, fiche 12) : `none`, `small`, `usual`, pour chaque mineur à partir d'un âge minimal (`pocket_money.min_age`, en configuration). Les montants par niveau sont des faits du monde (`config/economic_params.yaml`).
  - **Qui le dépense : le mineur**, dans son domaine de demande, pour le poste « autres besoins » : il choisit de dépenser tout, une partie, ou de garder pour le mois suivant (niveaux de demande existants). L'impulsivité ι de l'échafaudage entre ici en jeu : c'est l'un des rares domaines où un adolescent fait un arbitrage présent / futur réel.
  - **Écritures.** Caisse du foyer → caisse du mineur (transfert privé, τ⁺ du mineur, τ⁻ du foyer, attribué au chef par la règle d'attribution), puis caisse du mineur → marché (consommation Cf « autres » du mineur). Le solde non dépensé reste à son compte.
- **QUESTION :** comment représenter l'« argent de poche » de l'adolescent du sujet, et donner à un mineur une décision économique propre qui fasse jouer sa cognition (impulsivité, horizon court) ?
- **ALTERNATIVES :**
  - (A) **Ne rien modéliser** (aujourd'hui) : la consommation « autres » du mineur est décidée par sa demande et payée par la caisse du foyer ; aucun transfert ne le distingue, et la gradation cognitive de l'adolescent ne s'exprime presque nulle part.
  - (B) **Montant fixe versé par le monde** : simple, mais ce n'est plus une décision du foyer ; l'arbitrage du chef disparaît.
  - (C) **Recommandée** : niveau décidé par le chef, dépense décidée par le mineur, deux écritures.
  - (D) **Demande d'argent de poche par l'adolescent**, négociée avec le chef : plus riche, mais demande le protocole de messages (phase 4) ; c'est une extension naturelle de (C).
- **LITTÉRATURE :** —, à compléter par `bibliothecaire` (argent de poche et socialisation économique des adolescents ; données sénégalaises à chercher). Impulsivité à l'adolescence : Steinberg, déjà source des ancres de ι.
- **JUSTIFICATION :**
  1. Le sujet le cite (§3).
  2. Le transfert rend visible un flux intra-familial que la SQ3 doit mesurer, et qu'aujourd'hui la mesure ne distingue pas d'une consommation payée par le foyer.
  3. Le montant reste un fait du monde, la décision reste typée : les comptes restent vérifiables.
  4. **Décisif :** c'est une décision où la gradation cognitive (SQ1) devient observable chez l'adolescent : dépenser tout de suite ou garder, à comparer entre le LLM et le témoin et entre les âges.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 les niveaux et l'âge minimal ; l'argent de poche est un transfert du foyer, non un revenu du travail (Yl reste nul pour un élève). Contredite si les données d'enquête montrent des montants ou des âges très différents.
- **IMPLÉMENTATION (prévue) :** `protocol/actions.py` (champ `pocket_money` de l'action `allocate`, niveaux par mineur) ; `world/allocation.py` et `world/executor.py` (palier de l'argent de poche, après le vital et avant le reste, ordre à fixer) ; `world/accounts.py` (compte de caisse du mineur, s'il n'existe pas) ; `baseline/` (règle du témoin pour le niveau et la dépense) ; projections de `world/projection.py` mises à jour. ODD : SM6.2 (allocation) et SM6.1 (demande) amendés avant le code.
- **TEST :** niveau `none` partout ⇒ trajectoires identiques au bit près ; I1 et I2 verts (le transfert est interne au foyer) ; I3–I5 verts ; la matrice NTA montre un transfert chef → mineur égal aux versements ; aucun montant dans l'action.
- **VALIDATION :** descriptive (part de l'argent de poche gardée selon l'âge, LLM contre témoin) ; P4 (transferts privés par âge) en validation, jamais en cible.
- **LIMITES :** pas de revenu propre du mineur (petits travaux) ; pas d'usage différencié de l'argent (scolaire, loisirs) ; montants sans source tant que les données manquent.
- **CHAPITRE :** 3 (agents, gradation), 4 (transferts intra-familiaux).
- **STATUT :** 【RECO】 proposition (C), à valider ; phase proposée : 4 (avec l'esprit de l'adolescente), extension (D) avec la négociation.

## Fiche 18 — Traits, tolérance au risque et valeurs dans la persona : des hypothèses du registre, tirées des données quand elles existent
> **Statut (2026-12-29) :** proposition, à valider par l'auteur ; rien n'est codé. Origine : évaluation face au sujet (§4.1, couche « Profil / Persona : traits de personnalité, tolérance au risque, valeurs »). Aujourd'hui, `LLMMind` n'a qu'un rôle générique (J95 (3)) ; les personas observées sont prévues en phases 7 et 8.

- **CHOIX :** la persona d'un membre, remise au LLM dans un bloc à part du message système (ODD+LLM, bloc B), comprend trois parties.
  - **Identité observée**, tirée des variables EHCVM du ménage (âge, sexe, études, statut, milieu, religion si disponible) : des faits, jamais des traits inférés.
  - **Traits et préférences**, chacun **une hypothèse du registre** (`config/hypotheses.yaml`), avec sa source, son texte exact injecté et son interrupteur : tolérance au risque (trois niveaux), orientation vers l'avenir, normes de solidarité familiale. Par défaut, aucun n'est actif.
  - **Consigne cognitive** liée à l'âge, déjà prévue par la gradation (phase 6).
  - Pour le **témoin**, les traits se traduisent en paramètres de ses règles quand une correspondance existe (tolérance au risque → seuil de dette `debt_tolerance` ; orientation vers l'avenir → β), sinon ils sont sans effet ; la correspondance est déclarée.
- **QUESTION :** comment donner aux esprits les traits et valeurs que demande le sujet sans injecter de stéréotypes ni rendre les résultats dépendants de choix de texte invérifiables ?
- **ALTERNATIVES :**
  - (A) **Rôle générique seul** (aujourd'hui) : neutre et reproductible, mais aucune hétérogénéité de préférences entre membres ou entre foyers.
  - (B) **Personas rédigées librement** (« Moussa est prudent et pieux ») : riches, mais invérifiables et sujettes aux stéréotypes ; le risque d'aplatissement par le LLM (Wang et al.) devient maximal.
  - (C) **Recommandée** : identité observée + traits comme hypothèses du registre, activables une à une.
  - (D) **Traits tirés de mesures psychométriques** : aucune n'est disponible pour les ménages de l'EHCVM, à notre connaissance.
- **LITTÉRATURE :** Argyle et al. (2023), « Out of one, many » (échantillons de silicium conditionnés par des variables démographiques) — à vérifier ; Wang, Morgenstern & Dickerson (limite d'aplatissement) — vérifié (arXiv 2402.01908) ; Downes et al. (2026), ODD+LLM (bloc persona) — déjà cité.
- **JUSTIFICATION :**
  1. Le sujet demande traits, tolérance au risque et valeurs (§4.1).
  2. En séparant faits observés et hypothèses, chaque trait devient un facteur que l'on active, que l'on teste et dont on rapporte l'effet.
  3. Le registre garde le texte exact injecté, condition de l'annexe ODD+LLM et de la reproductibilité.
  4. **Décisif :** une hétérogénéité de préférences entre foyers est nécessaire pour la SQ4 (émergence, inégalités) ; elle doit être déclarée et testable, pas glissée dans un prompt.
- **HYPOTHÈSE IMPLICITE :** 【HYP】 chaque trait actif ; et le fait qu'un LLM réagisse à un trait écrit de façon cohérente avec ce trait. Contredite si l'activation d'un trait ne change pas les décisions dans le sens attendu par sa définition (test de manipulation), ou si l'effet varie fortement selon la formulation.
- **IMPLÉMENTATION (prévue) :** `minds/persona.py` (construction depuis les variables EHCVM et le registre) ; `config/hypotheses.yaml` (traits) ; `config/prompts/gabarits.yaml` (bloc persona) ; correspondances du témoin documentées dans `baseline/`. Phases 7 et 8.
- **TEST :** aucun trait actif ⇒ prompts identiques à aujourd'hui (empreintes des gabarits) ; la persona ne contient que des variables observées et des textes du registre ; aucune variable de traitement d'une expérience n'est un trait.
- **VALIDATION :** test de manipulation de chaque trait (phase 6) ; robustesse aux formulations ; sensibilité des patterns de validation à l'activation des traits, rapportée sans ajuster.
- **LIMITES :** les traits restent des hypothèses ; pas de mesure de personnalité des ménages réels ; risque résiduel de stéréotype par le LLM même avec des faits observés.
- **CHAPITRE :** 3 (agents), 6 (méthode : personas et hypothèses), 9 (population).
- **STATUT :** 【RECO】 proposition (C), à valider ; phases 6 (tests de manipulation) puis 7 et 8.
