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
