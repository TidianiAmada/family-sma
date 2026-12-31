# ODD — La cellule familiale comme système multi-agents × NTA

**Modèle : version 1.0 — document ODD consolidé (couches V1 → V3)**
Brouillon de travail du 15 novembre 2026 · Protocole ODD (Grimm et al. 2020) + extension ODD+D pour la décision (Müller et al. 2013)
Auteur du modèle : Cheikh Ahmadou Tidiani TOP — Master Data Science & IA, Université Iba Der Thiam de Thiès

> **Statut depuis le 2026-12-05 (journal J56 à J63).** Architecture à agents LLM (feuille de route v3) : ce document reste la référence du **monde** (SM1–SM5, SM11–SM15, population de SM20) jusqu'à l'adoption de l'ODD v2 (`odd/ODD_v2_squelette.md`). SM6–SM10 et SM16–SM19 ne régissent plus que l'esprit témoin `RuleMind`. Correspondance des sous-modèles : ODD v2 §0.3. L'Annexe C (architecture logicielle) est remplacée par la section 3 de la feuille de route v3.

---

## 0. Mode d'emploi du document

**Un seul ODD, balisé par couche.** Ce document remplace les quatre gabarits `ODD_v0_conceptual.md`, `ODD_v1_economic.md`, `ODD_v2_cognitive.md` et `ODD_v3_affective.md`. Chaque élément porte une balise : **[V1]** couche économique et NTA, **[V2]** couche cognitive, **[V3]** couche affective et population. Une version du code implémente toutes les balises jusqu'à la sienne, et l'historique git garde la trace de la construction version par version (décision D9).

- *Alternative écartée :* quatre documents séparés. Les sections Purpose, Entities et Scheduling y seraient dupliquées, ce qui crée un risque d'incohérence entre versions. Grimm et al. (2020) demandent une description unique et complète du modèle.

**Conventions**

| Marque | Sens |
|---|---|
| **Choix** / *Alternatives écartées* | Chaque décision de conception note ce qui a été laissé de côté, et pourquoi |
| ⚑ **À TRANCHER** | Décision qui t'appartient ; une valeur provisoire est proposée pour que le document reste complet |
| **[À VÉRIFIER]** | Fait externe à confirmer à la source avant la rédaction finale |
| FIXÉ · DIRECT · CALIBRÉ · EXPLORÉ | Traitement d'un paramètre : fixé par la littérature · paramétrage direct depuis des données · calibré sur les patterns de calibration · variable de traitement d'une expérience (jamais calibrée) |

**Choix structurants arrêtés le 15 novembre 2026**
1. **Usage du document :** spécification d'implémentation. Le code sera écrit avec Claude Code à partir de cet ODD ; chaque sous-modèle est donc décrit jusqu'à la formule et à l'ordre d'exécution.
2. **Périmètre :** V1, V2 et V3 entièrement spécifiées, y compris l'appraisal et la population de foyers.
3. **Développement cognitif :** maturation continue des capacités, contenu cognitif persistant (SM1). *Alternatives écartées :* paliers par stade ; apprentissage par l'expérience.
4. **Allocation du foyer :** **décision du chef de ménage**, prise par son propre moteur de satisficing (SM10). *Alternatives écartées :* priorités par paliers puis poids fixes (conservée comme gabarit candidat et comme bras de comparaison de E6) ; poids fixes seuls.

**Amendements après adoption.** Le document a été adopté comme seule référence le 2026-11-16 (journal J35). Chaque amendement ultérieur est décidé par l'auteur, marqué *(Amendement Jnn)* dans le texte et motivé dans le journal `docs/DECISIONS.md` : J40 (horizon H réel), J41 (aspiration : fixe en V1, adaptation de Simon en V2), J42 (flux aléatoires techniques), J44 (arriérés), J45 (comptabilité du Ledger), J46 (tolérance des invariants), J49 (identité NTA comportementale).

**Critère de sortie.** Un lecteur extérieur — ou un agent de code — doit pouvoir réimplémenter chaque couche à partir de ce seul document, sans autre source.

---

## 1. Purpose and patterns

### 1.1 Question à laquelle le modèle répond

> Comment une architecture multi-agents à **hétérogénéité cognitive paramétrée** — un seul agent générique, des capacités qui varient avec l'âge — produit-elle, à l'échelle d'un foyer sénégalais stylisé puis d'une population de foyers, des flux économiques dont la mesure par les **National Transfer Accounts** reproduit les signatures par âge observées ? Et comment la contrainte économique interagit-elle avec la cognition (V2) et l'affect (V3) pour modifier ces trajectoires ?

**Type de modèle.** Modèle de **compréhension et d'exploration théorique**, doublé d'un **instrument de mesure**. Ce n'est pas un modèle de prévision : aucune trajectoire simulée n'est présentée comme une projection du Sénégal réel.

### 1.2 Correspondance avec les sous-questions du mémoire

| Sous-question | Élément du modèle qui y répond | Couche |
|---|---|---|
| SQ1 — Un agent générique pour un bébé et un adulte | `PersonAgent` unique + calendrier de maturation `ProfileSchedule` (SM1) | V1 |
| SQ2 — Articuler « dur » et « mou » | L'affect module les paramètres du processus de décision, jamais une utilité (SM16–SM17) | V3 |
| SQ3 — Réinterpréter les NTA à l'échelle du foyer | Couche NTA en mesure seule, deux modules : transferts comportementaux vs transferts imputés (SM14–SM15) | V1 |
| SQ4 — Phénomènes au passage à la population | Population de foyers + dégradation cognitive contrôlée (SM19, E7, E9) — voir ⚑ D-23 sur la nature de l'« émergence » | V3 |
| Objectif méthodologique (ex-Q5, formulation C) | Initialisation EHCVM + ensemble de paramétrages acceptables sur ~8 paramètres (§1.4.3), validation sur patterns réservés | V3 |

### 1.3 Patterns — répartition révisée le 2026-11-16 *(Amendement J52)*

| # | Pattern | Niveau | Rôle | Testable à partir de | Condition de non-circularité |
|---|---|---|---|---|---|
| P1 | Âges de bascule du LCD (passage déficit → surplus → déficit) et forme du LCD par âge | Population | **Calibration** | V1 (signes, 1 foyer) ; V3 (forme, ≥ 1 000 foyers) | Aucun profil NTA n'est injecté dans les règles |
| P2 | Profil du revenu du travail par âge | Population | **Calibration** | V3 | Seuls les **taux de salaire** viennent de l'EHCVM ; la participation et le temps de travail sont endogènes et calibrés |
| P3 | Profil de **consommation privée** (Cf) par âge | Population | **Calibration** | V3 | Les besoins par âge suivent une échelle d'équivalence paramétrique calibrée, **jamais** le profil NTA de consommation lui-même ; Cg est exclu de la comparaison car il est imputé |
| P4 | Transferts privés (sens, volume par âge) et ratio de revenu du travail femmes/hommes | Population | **Validation** | V3 | Jamais utilisé pour ajuster un paramètre |
| P5 | Distribution du ratio dette/revenu entre foyers | Population | **Validation** | V3 | Idem |
| P6 | Reste-à-vivre par personne, pauvreté | Foyer / population | **Validation** | V2 (foyer), V3 (population) | Idem |
| P7 | Trajectoires intergénérationnelles (scolarisation atteinte, transferts ascendants vers les parents âgés) | Foyer | **Exploratoire** | V2 | Jamais une cible |
| P8 | Gradient de scolarisation des 6–15 ans selon le niveau de vie du foyer et l'exposition à un choc déclaré : croissant avec le quintile, plus bas après un choc | Foyer | **Validation** | V1 (signe, sous scénario de choc) ; V3 (forme, population) | La scolarisation est décidée par le chef (SM10) ; aucun taux observé n'est injecté |
| P9 | Hiérarchie des réponses d'un foyer à un choc (réduction de la consommation, désépargne, emprunt, aide d'autres ménages, retrait scolaire), par ordre de fréquence | Foyer | **Validation** | V2 (plans) ; V3 (population) | Aucune réponse n'est imposée : elles résultent des gabarits du chef (SM10) et des plans (SM9). Source : module chocs de l'EHCVM [À VÉRIFIER : présence des stratégies d'adaptation] |
| P10 | Profil de scolarisation par âge et sexe (6–25 ans), dont l'âge de sortie du système scolaire | Individu | **Validation** | V3 | Comme P8. Les taux d'emploi par groupe, eux, servent au paramétrage direct de `p_find` (SM2) : ils ne peuvent donc pas être un pattern |

**Règles de comparaison**
- Toutes les comparaisons se font sur des grandeurs **sans unité** : profils normalisés par le revenu du travail moyen des 30–49 ans (convention NTA), âges de bascule et ratios. **Jamais en niveaux FCFA**, puisque dix ans séparent les cibles (2011) des données d'initialisation (2021-2022).
- ⚑ **À TRANCHER** — tolérances d'acceptation. Proposition : âges de bascule à ± 2 ans de la cible ; distance quadratique moyenne entre profils normalisés ≤ 0,15 ; P5 et P6 jugés sur la forme (mode, asymétrie), pas sur un seuil.
- À l'échelle d'**un seul foyer**, P1 ne se teste que **qualitativement** (signe du LCD par membre, expérience E1). La forme d'un profil par âge n'existe qu'au niveau d'une population : c'est pourquoi la population est une **condition de la calibration**, et pas seulement de la validation (voir Annexe B, critique n° 4).
- **Statut de la répartition** *(Amendement J52, choix de l'auteur)*. La répartition n'est plus figée : l'auteur peut la réviser, et chaque révision est datée et motivée dans `docs/DECISIONS.md`. La règle de séparation demeure : un pattern de rôle validation n'entre jamais dans une fonction de perte (⚑ Q-J).
- **Trois niveaux d'organisation** (Grimm et al. 2005) : individu (P10), foyer (P6, P7, P8, P9), population (P1 à P5). Ce croisement des niveaux est ce qui contraint la structure du modèle, et pas seulement ses paramètres. P8 et P9 sont des patterns **qualitatifs** (signe, ordre) : la modélisation orientée patterns les admet quand les données ne permettent pas mieux.
- *Pattern envisagé et écarté :* l'ordre dans lequel les membres d'un foyer sont rationnés. Aucune donnée disponible ne l'observe.

### 1.4 Usage des patterns : modélisation orientée patterns (POM)

Les patterns servent à trois choses en plus de la comparaison aux cibles *(Amendement J52)*.

**1.4.1 Filtre de conception.** Un sous-modèle n'a sa place dans le modèle que s'il est nécessaire à un pattern ou à une expérience nommée. Un sous-modèle qui ne sert ni l'un ni l'autre sort du modèle.

| Sous-modèle | Patterns servis | Expériences |
|---|---|---|
| SM1 Maturation | P1, P7, P10 | E2 |
| SM2 Travail, retraite, chocs, transferts | P1, P2, P4, P9 | E1 |
| SM3 Santé | P6, P9 | scénario « maladie » |
| SM4 Besoins | P3, P6 | E1 |
| SM5 Perception | — | E2 (gradation réactif → délibératif) |
| SM6 Moteur de décision | P2, P3 | E1, E2, E3 |
| SM7–SM9 Croyances, mémoire, plans | P5, P9 | E2 |
| SM10 Allocation par le chef | P4, P6, P8, P9 | E6 |
| SM11 Actions | P2, P3 | E1 |
| SM12 Épargne et dette | P5, P9 | E1 |
| SM13 Ledger et invariants | — | V-1, V-2 (bouclage comptable) |
| SM14 NTA comptes | P1 à P4 (mesure) | E1, E7 |
| SM15 NTA imputation | — | écart transferts observés / imputés (Ch. 8) |
| SM16–SM17 Appraisal, modulation | — | E4 |
| SM18 Sphères séparées | P8 | E4 |
| SM19 Décision sous risque | P5 | E5 |
| SM20 Population | P1 à P6, P8 à P10 | E7, E9 |

**1.4.2 Comparaison de structures.** Pour chaque comparaison de variantes du modèle, le critère commun est le **nombre de patterns reproduits simultanément**, dans les tolérances (⚑ Q-F), avec un seul jeu de paramètres. Chaque variante reçoit la même procédure de calibration (§1.4.3), sur les mêmes patterns de calibration et avec le même budget de runs. Comparaisons concernées : allocation par le chef, règle fixe G1 ou foyer négocié (E6) ; niveau cognitif V1, V2 ou V3 (E2, E9) ; boucle affective active ou non (E4). Le résultat est rapporté sous forme de tableau variante × pattern, y compris lorsqu'aucune variante ne domine.

**1.4.3 Ensemble de paramétrages acceptables.** La calibration ne retient pas un point unique :
1. On explore l'espace des paramètres calibrables (grille ou hypercube latin, sur les ~8 paramètres retenus par le criblage de Morris).
2. On conserve **tous** les jeux de paramètres qui reproduisent P1, P2 et P3 dans les tolérances : c'est l'**ensemble acceptable**.
3. Les patterns de validation sont évalués sur tout cet ensemble. On rapporte, pour chacun, la part des jeux acceptables qui le reproduisent et la fourchette des résultats.
4. Un paramètre dont les valeurs acceptables couvrent une grande part de sa plage initiale est déclaré **mal déterminé par les données** ; c'est un résultat, pas un défaut à masquer.
5. Si l'ensemble acceptable est vide, c'est un échec structurel du modèle : il est rapporté tel quel, sans élargir les tolérances après coup.

---

## 2. Entities, state variables, and scales

### 2.1 Entités

| Entité | Nombre | Rôle | Couche |
|---|---|---|---|
| `PersonAgent` | 6 par foyer stylisé ; variable en population | Seul type d'agent individuel. Le **rôle** (père, mère…) est une étiquette d'initialisation, **jamais une clé de comportement** : le comportement dépend de l'âge, du statut et de l'état | V1 |
| `HouseholdAgent` | 1 par foyer ; N en population | Collectif imposé : budget commun, actifs, dette, règle d'allocation | V1 |
| Environnement (`FamilyModel`) | 1 | Prix, marché du travail, chocs, transferts publics et inter-ménages, scénarios | V1 |
| `Ledger` | 1 | Observateur passif : journal en partie double de tout mouvement de valeur, source unique des NTA | V1 |

*Alternative écartée :* une sous-classe par membre (`Baby`, `Parent`…). Elle trahit SQ1, et surtout elle rend la maturation impossible : un bébé ne peut pas devenir un adolescent s'il est une instance de `Baby`.

### 2.2 Variables d'état de `PersonAgent`

| Variable | Type / unité | Bornes | Dynamique | Couche |
|---|---|---|---|---|
| `id`, `household_id` | entiers | — | statique | V1 |
| `role_label` | {père, mère, aîné, ado, enfant, bébé, autre} | — | statique (étiquette) | V1 |
| `sex` | {F, M} | — | statique | V1 |
| `age_m` | mois | ≥ 0 | +1 par pas | V1 |
| `status` | {occupé, chômeur, inactif, scolarisé, étudiant, étudiant-travailleur, retraité, trop jeune} | — | SM2, SM6, SM11 | V1 |
| `sector` | {formel, informel, aucun} | — | SM2 | V1 |
| `educ_years` | années | 0–20 | SM11 | V1 |
| `enrolled` | booléen | — | décision annuelle (SM10) | V1 |
| `yl` | FCFA/mois (revenu du travail acquis au pas t) | ≥ 0 | SM11 | V1 |
| `purse` | FCFA (bourse personnelle) | ≥ 0 | SM11 | V1 |
| `personal_debt` | FCFA (dette d'études de l'aîné) | ≥ 0 | SM12 | V1 |
| `x[k]` | FCFA/mois, consommation réalisée par besoin k | ≥ 0 | SM11 | V1 |
| `s[k]` | satisfaction du besoin k | [0, 1] | SM4 | V1 |
| `h` | santé | [0, 1] | SM3 | V1 |
| `sick`, `severity` | booléen, [0, 1] | — | SM2–SM3 | V1 |
| `wc` | capacité de travail | [0, 1] | SM3 | V1 |
| `ration_ratio` | part de la demande accordée au pas précédent | [0, 1] | SM10 | V1 |
| `last_choice[domaine]` | option retenue au pas précédent dans chaque domaine (statu quo du moteur) | — | SM6 *(Amendement J53)* | V1 |
| `aspiration[k]` | seuil d'aspiration par besoin | [A_min, 1 + α] | fixe en V1 à A₀(âge initial) ; adaptatif à l'expérience en V2 (SM6) *(Amendement J41)* | V1/V2 |
| `beliefs` | dictionnaire de prédicats valués | — | SM7 | V2 |
| `desires` | liste de buts priorisés, filtrée par l'âge | — | SM7 | V2 |
| `intention` | (but, plan, étape, nb d'échecs) | — | SM7, SM9 | V2 |
| `memory` | tampon d'épisodes à activation | capacité M | SM8 | V2 |
| `emotions` | {stress, peur, colère, joie, fatigue} | [0, 1] chacune | SM16 | V3 |
| `mood` | humeur | [−1, 1] | SM16 | V3 |

### 2.3 Profil cognitif : un **calendrier de maturation**, pas un profil fixe

Le `CognitiveProfile` de la roadmap (D1) devient un **`ProfileSchedule`** : pour chaque paramètre, des valeurs d'ancrage à des âges donnés, interpolées linéairement (SM1). Le profil effectif à un pas donné est `ProfileSchedule(âge) × modulation affective [V3]`.

| Paramètre | Symbole | Rôle | Actif dès | Traitement |
|---|---|---|---|---|
| Nombre maximal d'alternatives évaluées | K | Borne la recherche du satisficing (réactif si K = 1) | V1 | EXPLORÉ |
| Horizon de planification (mois) | H | Nombre de mois projetés lors de l'évaluation | V1 | EXPLORÉ |
| Aspiration initiale | A₀ | Seuil de satisfaction visé | V1 | CALIBRÉ |
| Impulsivité | ι | Probabilité d'évaluer d'abord l'option la plus gratifiante | V1 | FIXÉ (Steinberg) puis EXPLORÉ |
| Retenue de la demande | θ_ret | Plafond de C_retenue (SM6), défini dès 12 ans *(Amendement J53)* | V1 | ⚑ provisoire (J36) |
| Âge de perception du budget du foyer | — | Filtre de perception (SM5) | V1 | FIXÉ |
| Pas d'ajustement de l'aspiration, à la baisse et à la hausse ; échecs consécutifs avant une baisse | pas_baisse, pas_hausse ; k_echecs | Boucle B2 (Simon 1955) *(Amendement J41)* | V2 | CALIBRÉ ; k_echecs = 3, choix de l'auteur |
| Capacité mémoire | M | Taille du tampon d'épisodes | V2 | FIXÉ puis EXPLORÉ |
| Période de reconsidération des intentions (mois) | R | Persistance des intentions | V2 | EXPLORÉ |
| Présent-biais | β | Actualisation quasi-hyperbolique | V2 (optionnel) | EXPLORÉ (E3) |
| Facteur d'actualisation mensuel | δ | — | V2 | FIXÉ |
| Sensibilité au stress | ς | Boucle B3 | V3 | CALIBRÉ |

**Points d'ancrage proposés** — ce sont des choix de conception, pas des données ; à soumettre au criblage de Morris.

| Âge (années) | 0 | 3 | 6 | 12 | 15 | 18 | 25 | 60 |
|---|---|---|---|---|---|---|---|---|
| K | 1 | 1 | 2 | 3 | 3 | 4 | 5 | 5 |
| H (mois) | 0 | 0 | 1 | 3 | 3 | 6 | 12 | 12 |
| A₀ | 1,0 | 1,0 | 0,95 | 0,9 | 0,9 | 0,85 | 0,8 | 0,8 |
| ι | 1,0 | 0,9 | 0,8 | 0,6 | 0,7 | 0,5 | 0,3 | 0,3 |
| θ_ret ⚑ | — | — | — | 1,2 | 1,35 | 1,5 | 1,5 | 1,5 |
| M (épisodes) | 0 | 2 | 5 | 10 | 10 | 15 | 20 | 20 |
| R (mois) | — | — | 1 | 1 | 1 | 2 | 3 | 3 |
| β | — | — | — | 0,7 | 0,6 | 0,75 | 0,9 | 0,9 |

L'impulsivité n'est pas monotone : elle remonte à l'adolescence, conformément au pic de sensibilité à la récompense décrit par Steinberg. C'est l'une des raisons d'une interpolation par ancres plutôt que d'une fonction monotone de l'âge.

### 2.4 Variables d'état de `HouseholdAgent`

| Variable | Type / unité | Couche |
|---|---|---|
| `members` | liste d'identifiants | V1 |
| `head_id` | identifiant du chef de ménage (convention NTA) | V1 |
| `cash` | FCFA, trésorerie commune | V1 |
| `assets` | FCFA, épargne et actifs financiers | V1 |
| `debt` | FCFA, dette collective | V1 |
| `arrears` | FCFA, part impayée du service dû, comprise dans `debt` : variable d'état, pas un compte du Ledger *(Amendement J44)* | V1 |
| `credit_limit` | FCFA, plafond d'emprunt (SM12), recalculé à chaque TEMPS 2 ; le revenu mis en commun et les intérêts dus sont relus dans le Ledger, sans état propre (règle 4, *Amendement J55*) | V1 |
| `pooling[i]` | part du revenu du membre i versée au pot commun | V1 |
| `last_template` | gabarit d'allocation retenu au pas précédent (statu quo du chef) | V1 |
| `alloc_log` | gabarits évalués, gabarit retenu, raison | V1 |
| `bargaining[i]` | poids de négociation (influence des membres sur les critères du chef) | V2 |
| `regime` | {commun, sphères séparées} | V3 |

L'allocation n'est **pas** un attribut du foyer : elle est **décidée par le chef** (`head_id`), qui applique son propre `DecisionEngine` au domaine « allocation » (SM10). Le foyer porte les stocks (trésorerie, actifs, dette) ; le chef porte la décision.

### 2.5 Variables globales de l'environnement

Indice des prix `P_t` (baseline : prix constants, simulation en termes réels FCFA 2021) · taux d'intérêt débiteur `r_d` et créditeur `r_a` mensuels · salaires par (âge, sexe, secteur, éducation) · probabilités mensuelles de transition d'emploi · probabilités de choc de santé par âge · transferts publics en nature, santé par personne et éducation par niveau d'études (*Amendement J87*) · transferts reçus d'autres ménages · calendrier des scénarios.

### 2.6 Échelles

| Dimension | Valeur | Justification |
|---|---|---|
| Pas de temps | **1 mois** | Les flux NTA et les budgets sont mensuels ou annuels ; un pas hebdomadaire multiplierait le coût par 4 sans gain comptable |
| Horizon | **240 pas (20 ans)** | Le bébé atteint 21 ans et traverse toutes les positions NTA ; **le père atteint 68 ans et la mère 62 ans : la retraite est dans l'horizon** (voir critique n° 2) |
| Espace | Aucun (modèle non spatial) | La spatialité et les effets de quartier sont des extensions futures |
| Monnaie | FCFA constants de 2021 | Les comparaisons aux cibles restent sans unité |
| Agrégation NTA | Profils annuels par âge révolu | Convention des NTA |

*Alternatives écartées :* pas hebdomadaire (coût) ; pas annuel (masque les chocs et l'arbitrage mensuel du budget) ; horizon « cycle de vie complet » (exigerait la mortalité et la formation des ménages, hors périmètre).

---

## 3. Process overview and scheduling

### 3.1 Déroulé d'un pas de temps t

```
ÉTAPE 0 — ENVIRONNEMENT ET HORLOGE                                    (modèle)
  0.1  vieillissement : age_m += 1 pour tous ; recalcul du profil par maturation (SM1)
  0.2  tirage des chocs : emploi (SM2), santé (SM2), scénarios programmés au pas t
  0.3  encaissement des salaires acquis au pas t−1 ; pensions et transferts entrants du pas t,
       versés à la trésorerie (Amendement J50)

TEMPS 1 — PERCEPTION ET DEMANDE                     (chaque PersonAgent, synchrone)
  1.1  perception bornée (SM5)
  1.2  mise à jour de l'état objectif : santé, capacité de travail (SM3)
  1.3  [V2] mise à jour des croyances, rappel mémoire, révision de l'intention (SM7, SM8)
  1.4  [V3] appraisal → émotions → profil effectif modulé (SM16, SM17)
  1.5  décision satisficing : usage du temps, demandes priorisées, puis recours aux soins
       (SM6, [V2] SM9 ; J79, J80)
  →    émission d'une liste de demandes D_i = [(besoin, montant, palier)]

TEMPS 2 — ARBITRAGE DU FOYER                      (chaque HouseholdAgent, indépendant)
  2.1  le foyer calcule les ressources R_t et les créances prioritaires (dette, logement)
  2.2  le foyer construit les gabarits d'allocation candidats (SM10)
  2.3  le CHEF DE MÉNAGE évalue au plus K_chef gabarits et en retient un (satisficing, SM6/SM10)
       [V2] poids de négociation ; [V3] profil effectif modulé du chef ; régime dégradé possible
  2.4  [annuel, mois de rentrée] décision de scolarisation, incluse dans le gabarit
       (Amendement J87 : une décision par membre, après 2.5, le mois qui précède la rentrée ;
       effet à l'étape 0.1 de la rentrée)
  2.5  exécution comptable de l'allocation, emprunt éventuel (SM12), notification aux membres

TEMPS 3 — ACTION ET COMPTABILITÉ                  (chaque PersonAgent, puis le foyer)
  3.1  actions dans la limite de l'allocation (SM11) : travailler, consommer, se soigner, étudier ;
       consommation publique en nature Cg écrite au Ledger (SM14, J78)
  3.2  revenus acquis au pas t enregistrés (encaissés au pas t+1)
  3.3  intérêts, épargne résiduelle, mise à jour de la dette (SM12)
  3.4  satisfaction des besoins réalisée (SM4)
  3.5  [V2] évaluation du résultat, mise à jour de l'aspiration, écriture en mémoire (SM6, SM8)
  3.6  clôture du Ledger → contrôle des invariants (SM13) → échec dur en cas de violation
  3.7  couche NTA : comptes et imputation (SM14, SM15) → DataCollector
```

**Règle fermée :** aucun agent ne consomme avant l'allocation du foyer (TEMPS 2).

### 3.2 Simultané ou séquentiel

| Bloc | Mode | Pourquoi l'ordre n'a pas d'effet |
|---|---|---|
| TEMPS 1 | **Synchrone** : chaque agent lit l'état du foyer figé à la fin de t−1 | Aucun agent ne lit une valeur écrite par un autre au même temps |
| TEMPS 2 | Séquentiel par foyer, foyers indépendants entre eux | Il n'y a pas d'interaction entre foyers ; la population est donc parallélisable |
| TEMPS 3 | Ordre aléatoire (`shuffle_do`), sans effet | Chaque membre ne dépense que sa propre allocation et sa propre bourse |

*Alternative écartée :* activation asynchrone aléatoire en TEMPS 1. Le résultat dépendrait de l'ordre de tirage, ce qui est un artefact connu des modèles à base d'agents (biais d'ordonnancement).

### 3.3 Convention temporelle des revenus

Le revenu du travail est **acquis** au pas t (comptabilité d'exercice, c'est lui qu'enregistrent les NTA) et **encaissé** au pas t+1 (le salaire du mois finance le mois suivant). La trésorerie absorbe ce décalage, et l'identité NTA tient à chaque pas parce que la variation de trésorerie entre dans l'épargne S.

*Alternative écartée :* revenu disponible dans le même pas. Il faudrait alors que le travail précède l'allocation, ce qui réintroduit l'inversion corrigée par la roadmap (problème 4).

### 3.4 Les trois boucles

| Boucle | Chemin | Couche | Expérience |
|---|---|---|---|
| **B1 économique** | action → revenus et dette → ressources du foyer → allocation → satisfaction → demande | V1 | E1 |
| **B2 cognitive** | résultat → mémoire → aspiration → décision | V2 | E2, E3 |
| **B3 affective** | contrainte → appraisal → stress → horizon et alternatives réduits → décisions plus myopes → contrainte | V3 | E4 |

---

## 4. Design concepts

### 4.1 Les onze concepts

**Basic principles.** Cycle de vie économique et réallocations par l'âge (Lee & Mason ; manuel NTA de l'ONU, 2013) · rationalité limitée et satisficing (Simon 1955) · raisonnement pratique et persistance des intentions, BDI dégradé (Bratman 1987 ; Rao & Georgeff 1991) [V2] · appraisal cognitif (Lazarus ; EMA, Marsella & Gratch 2009) et charge cognitive de la rareté (Mani et al. 2013) [V3] · ménage non unitaire, en cadre théorique et en repère (Chiappori ; Lundberg & Pollak 1993), pas en mécanisme d'optimisation (D7).

**Emergence.** *Émergent :* le signe et l'ampleur du LCD de chaque membre, les âges de bascule, la trajectoire de dette, la scolarisation atteinte et le sens des transferts intra-ménage. Tous résultent des décisions de travail et de demande et de la règle d'allocation. *Imposé :* les taux de salaire, les probabilités de choc et les besoins de référence par âge. À l'échelle de la population, les profils agrégés et le Gini sont des **résultats d'agrégation de foyers hétérogènes**, pas d'une émergence par interaction, puisque les foyers n'interagissent pas (voir ⚑ D-23).

**Adaptation.** Les agents choisissent leur usage du temps (travailler, étudier, chercher un emploi, se reposer), le niveau de leurs demandes par besoin et le recours aux soins. **Le chef de ménage** choisit l'allocation, l'emprunt et la scolarisation, avec le **même** mécanisme appliqué à un autre domaine. Mécanisme unique : satisficing non compensatoire (SM6) ; en V2, sélection de plans (SM9).

**Objectives.** Pas de fonction d'utilité. L'objectif d'un agent est de porter la satisfaction de chaque besoin actif au-dessus de son seuil d'aspiration, besoin par besoin (règle conjonctive). Pour l'allocation, les critères du chef sont des grandeurs du foyer (couverture vitale de chaque membre, scolarisation, dette, coussin de trésorerie, ses propres besoins), chacune avec son seuil (SM10).

**Conséquence assumée du choix d'allocation.** Dès la V1, l'allocation dépend de la cognition du chef (K, H, aspirations). La V1 n'est donc pas un modèle « sans cognition » : c'est un modèle **sans BDI ni mémoire**, où le profil du chef compte déjà. E1 fixe le profil du chef ; E6 compare la décision du chef au gabarit à paliers fixes et au foyer négocié.

**Learning.** **Aucun apprentissage**, au sens où aucune règle de décision n'est modifiée par l'expérience (choix assumé, justifié au Ch. 9 par l'interprétabilité). Deux mécanismes à ne pas confondre avec de l'apprentissage, et à nommer comme tels :
- la **maturation** (SM1) : les capacités changent avec l'**âge**, pas avec l'expérience ;
- l'**aspiration adaptative** [V2] : une **variable d'état** mise à jour par une règle fixe (Simon ; Selten 1998), classée sous *adaptation*.

Un jury pourrait qualifier l'aspiration adaptative d'apprentissage individuel au sens de Grimm et al. : la formulation ci-dessus anticipe l'objection.

**Prediction.** [V1] Anticipations naïves : les prix, les revenus et le taux de rationnement observé au pas précédent sont supposés constants sur l'horizon H. [V2] Les croyances lissées (SM7) remplacent les valeurs du dernier pas, et l'actualisation β-δ pondère l'horizon. Aucune anticipation rationnelle.

**Sensing.** Chaque agent connaît son propre état. La perception du budget du foyer dépend de l'âge : nulle avant 12 ans, sous forme d'un signal grossier (« serré / normal ») de 12 à 17 ans, exacte à partir de 18 ans. La dette du foyer n'est perçue qu'à partir de 18 ans. **Le chef perçoit exactement le budget, la dette et toutes les demandes** (sans quoi il ne peut pas allouer). [V2] Sa perception des **besoins réels** des autres membres passe par ses croyances : il voit les demandes, pas les satisfactions.

**Interaction.** Indirecte, par messages : demandes (TEMPS 1) → décision du chef (TEMPS 2) → allocations. Les transferts intra-ménage naissent de la mise en commun des revenus et de la décision du chef. [V2] Les poids de négociation font entrer les autres adultes dans les critères du chef. Aucune interaction entre foyers dans aucune version.

**Stochasticity.** Chocs d'emploi, chocs de santé et leur sévérité, arrondi stochastique de K, M et R (SM1), ordre d'évaluation des alternatives sous impulsivité (SM6), tirage de la population initiale [V3]. Une graine maître ; des flux aléatoires séparés par composant (initialisation, travail, santé, transferts reçus, cognition, scénarios) et par foyer, dérivés par `numpy.random.SeedSequence.spawn` *(Amendement J50 : flux `transfers` du foyer)*. *(Amendement J88, T-124 : le flux `cognition` devient `attention`, où le monde tire, par un générateur propre à chaque délibération, la liste d'options présentée au décideur ; ODD v2 SM13.)* Chaque composant tire à chaque pas un nombre fixe d'uniformes, qu'un événement survienne ou non : les scénarios comparés partagent ainsi les mêmes nombres aléatoires *(Amendement J50)*. Ajouter un composant ne modifie donc pas les tirages des autres, et une population donne les mêmes résultats quel que soit l'ordre des foyers. Deux flux techniques s'y ajoutent, sans effet sur les trajectoires : l'ordre du TEMPS 3 (`scheduling`) et l'échantillonnage des invariants (`invariant_sampling`) *(Amendement J42)*.

**Collectives.** Le `HouseholdAgent` est un **collectif imposé, non émergent** (fermé).

**Observation.** À chaque pas : toutes les variables d'état individuelles et du foyer ; pour chaque décision, **les alternatives évaluées, celle retenue et la raison** (seuil atteint ou repli lexicographique), ce qui sert l'explicabilité ; le Ledger complet ; les sorties NTA des deux modules. Stockage en Parquet. Les patterns sont calculés hors modèle (`analysis/patterns.py`).

### 4.2 ODD+D — les six questions sur le sous-modèle de décision

| Question | Réponse |
|---|---|
| **Quelle théorie de la décision ?** | Satisficing à seuil d'aspiration (Simon 1955), non compensatoire. [V2] Raisonnement pratique BDI dégradé : bibliothèque de plans, intentions persistantes. [V3] Modulation affective des paramètres du processus |
| **Quelle rationalité ?** | Limitée, et limitée **différemment selon l'âge** : recherche bornée (K), horizon borné (H), impulsivité (ι). L'agent s'arrête au premier candidat satisfaisant, il n'optimise pas |
| **D'où viennent les préférences ?** | D'une hiérarchie de besoins (vitaux, éducation, autres) dont les exigences dépendent de l'âge (échelle d'équivalence) et d'aspirations initiales fixées par profil. [V2] Elles s'adaptent avec l'expérience et l'ensemble des buts s'élargit avec l'âge |
| **Quelle information ?** | Partielle, filtrée par l'âge (Sensing) ; anticipations naïves ; pas d'information sur les autres foyers |
| **Comment l'hétérogénéité est-elle représentée ?** | Par les paramètres seuls : `ProfileSchedule(âge)` × dotations initiales × statut. **Une seule règle de décision pour tous** |
| **Apprentissage ou adaptation ?** | Adaptation de l'aspiration [V2] ; aucun apprentissage de règles ; maturation par l'âge |

---

## 5. Initialization

### 5.1 Foyer stylisé (expériences E1 à E6)

Le foyer est **stylisé, pas modal**, pour deux raisons distinctes :
- **démographique** : une descendance d'environ 4 enfants est cohérente avec un ISF de 4,0 en 2023. L'ISF est un indicateur de période et ne dit pas combien d'enfants vivent sous un toit ;
- **de modélisation** : l'étalement des âges maximise la variété cognitive à t = 0.

| Membre (étiquette) | Âge t=0 | Sexe | Statut t=0 | Secteur | Éducation | Particularité |
|---|---|---|---|---|---|---|
| Père — **chef de ménage** | 48 | M | occupé | ⚑ informel | ⚑ EHCVM | Détient les actifs et la dette (convention NTA) |
| Mère | 42 | F | ⚑ occupée (informel) | ⚑ informel | ⚑ EHCVM | — |
| Aîné | 21 | ⚑ M | étudiant | aucun | 13 ans | Dette d'études `personal_debt₀` ⚑ |
| Adolescent | 15 | ⚑ F | scolarisé | aucun | 8 ans | — |
| Enfant | 8 | ⚑ M | scolarisé | aucun | 2 ans | — |
| Bébé | 1 | ⚑ F | trop jeune | aucun | 0 | — |

**Règles d'initialisation**
- `age_m = 12 × âge` exactement (déterministe pour le foyer stylisé).
- **Revenus :** salaire mensuel équivalent temps plein prédit par l'équation de gains (SM2) aux caractéristiques du membre. Heures : père 1,0 ; mère selon statut.
- **Stocks du foyer :** `cash₀` = un mois de dépenses de référence, soit `F_house` plus les exigences `r_k` des membres aux prix de base (SM4) *(Amendement J50)* ; `assets₀` et `debt₀` = médianes EHCVM des ménages de composition comparable (couple et 3 à 5 enfants dont au moins un de moins de 5 ans).
- **Santé :** `h₀ = h*(âge)`, personne malade.
- **Revenu du mois −1 :** chaque actif détient une créance égale à son revenu du travail du mois −1 (`w·hours·wc`), encaissée au pas 0 selon §3.3 ; sans elle, le pas 0 n'a aucun revenu mis en commun et le chef anticiperait un revenu nul *(Amendement J53)*.
- **Statu quo initial :** niveau de demande « norm » pour chacun ; aucun gabarit pour le chef *(Amendement J53)*.
- **Cognition :** profil = `ProfileSchedule(âge)` ; `aspiration[k] = A₀(âge)` à t = 0, puis fixe en V1 *(Amendement J41)* ; [V2] croyances initialisées sur l'état observé à t = 0, mémoire vide, aucune intention ; [V3] émotions à 0, humeur à 0.
- **Mise en commun :** `pooling` père = 1,0 ; mère = π_m ; aîné = π_a (CALIBRÉ).
- **Graine :** une graine maître par run, enregistrée dans les métadonnées ; flux dérivés comme en §4.1 (Stochasticity).
- **Stochastique à l'initialisation :** rien pour le foyer stylisé. Tout l'aléa vient de la dynamique.

**Garde-fou d'implémentation.** Toute valeur marquée ⚑ ou issue de l'EHCVM vit dans `config/` sous une clé explicite. Le chargeur **refuse de démarrer** si une valeur reste au marqueur `TODO_EHCVM`, pour qu'aucun nombre provisoire ne se retrouve silencieusement dans un résultat.

### 5.2 Population de foyers [V3]

- N foyers (N ∈ {100 ; 1 000}) tirés avec remise dans l'EHCVM 2021-2022 selon les poids d'échantillonnage.
- Chaque foyer reprend sa **composition réelle** : taille, âges, sexes, lien au chef, statut, éducation, secteur. Il peut donc être étendu ou polygame. Les étiquettes de rôle valent `autre` hors du noyau, ce qui est sans conséquence puisque le rôle n'est pas une clé de comportement.
- Le chef est le chef déclaré dans l'enquête.
- Revenus : déclarés si disponibles, sinon prédits par l'équation de gains. Actifs, dette et transferts reçus : valeurs du ménage.
- Âges exacts : `age_m = 12 × âge + U{0..11}` (flux `init`).
- Graine fille par foyer, indépendante de l'ordre de tirage.

*Alternatives écartées :* population synthétique par IPF ou méthodes combinatoires (plus fidèle aux marges, mais coûteuse et inutile tant que les microdonnées sont accessibles) ; N copies du foyer stylisé (aucune hétérogénéité, donc aucun profil par âge exploitable).

---

## 6. Input data

Le modèle n'utilise **aucune série temporelle externe** pendant la simulation : l'environnement est stationnaire hors scénarios. Les données servent à l'initialisation, au paramétrage direct et aux cibles.

| Source | Usage | Rôle | Remarque |
|---|---|---|---|
| **EHCVM 2021-2022**, ANSD | Composition, âges, éducation, statut, secteur, revenus, actifs, dette, transferts reçus, coûts de scolarité par niveau, morbidité déclarée par âge | Initialisation + paramétrage direct (équation de gains, taux d'emploi, `p_sick(a)`, transferts inter-ménages, coûts EDUC) ; **cibles de validation** P5, P6, P8, P9, P10 | Le module santé (maladie déclarée sur la période de référence) [À VÉRIFIER] |
| **Profils NTA Sénégal**, CREFAT, `config/nta_targets/senegal_2011.yaml` | P1, P2, P3, P4 (part transferts) | **Cibles uniquement** | Estimés sur l'ESPS-2, **année de référence 2011**. Ne jamais écrire « profils 2016 » |
| Dépense publique d'éducation par élève (Banque mondiale, WDI, 2018) et de santé par habitant (OMS GHED, 2018) *(Amendement J78 : le document CREFAT ne contient pas de profil public)* | Cg (SM14) | Paramétrage direct | P3 porte sur **Cf seul** |
| Littérature | λ = 2,25, α = 0,88, γ = 0,61 (Tversky & Kahneman 1992) ; d = 0,5 (ACT-R) ; ancres d'impulsivité (Steinberg) | FIXÉ | — |
| Paramètres institutionnels | Âge légal de retraite (60 ans, régime général [À VÉRIFIER]), taux de pension, taux de TVA (18 %, Code général des impôts 2012, art. 369, sur les seules catégories taxées, J78) | DIRECT | — |
| Scénarios | Allocation familiale : barème du Programme national de bourses de sécurité familiale [montant À VÉRIFIER] ; perte d'emploi ; gratuité des soins ; choc de prix | Entrées de scénario | `config/scenarios/` |

**Conséquence** (rappel fermé) : dix ans séparent les cibles des données d'initialisation. On calibre sur des âges de bascule et des ratios sans unité, jamais sur des niveaux en FCFA.

---

## 7. Submodels

Chaque sous-modèle indique : **ce qu'il fait · forme · paramètres · théorie · alternative écartée · couche**. Les sous-modèles sont listés dans l'ordre d'exécution du §3.

### SM1 — Vieillissement et maturation cognitive [V1]

**Ce qu'il fait.** Fait avancer l'âge et recalcule les capacités cognitives. Il ne touche **jamais** au contenu cognitif (croyances, désirs, intentions, mémoire, aspirations courantes).

**Forme.**
- `age_m ← age_m + 1` ; `a = age_m / 12`.
- Pour chaque paramètre p de `ProfileSchedule`, avec des ancres (a_j, p_j) triées : `p(a) = p_j + (p_{j+1} − p_j)·(a − a_j)/(a_{j+1} − a_j)` pour a ∈ [a_j, a_{j+1}] ; constant au-delà de la dernière ancre.
- Paramètres entiers (K, M, R) : **arrondi stochastique** `p = ⌊p̃⌋ + Bernoulli(p̃ − ⌊p̃⌋)`, tiré à chaque usage (flux `cognition`). *(Amendement J88 : K est tiré par le monde à chaque délibération, dans le flux `attention` ; R l'est à l'adoption d'un plan, dans le flux `plans`, J71.)* H, qui compte des mois projetés, n'est pas arrondi : il reste réel, son dernier mois étant pondéré (SM6, *Amendement J40*). L'espérance varie ainsi continûment avec l'âge, sans saut à âge fixe.
- [V2] **Ouverture des désirs** : un désir d est actif si `a ≥ a_min(d)` (catalogue en SM7). Un désir qui s'ouvre entre dans la liste ; rien n'est effacé.
- [V2] Si M diminue (cas improbable), les épisodes de plus faible activation sont évincés.
- **Transitions de statut liées à l'âge** : à 6 ans, inscription à la rentrée suivante (décision du chef, SM10) ; à 15 ans, entrée possible sur le marché du travail si non scolarisé (SM2) ; retraite (SM2). *(Amendement J87, T-108 : l'âge est celui de la rentrée ; à 15 ans, un membre hors de l'école devient chômeur, en recherche ; statuts à la rentrée : ODD v2 SM1.)*

**Pourquoi c'est la réponse à « le bébé devient-il un autre agent ? ».** Non : c'est **le même agent**. Ses **capacités** (K, H, ι, M, R, β, perception) suivent l'âge ; son **contenu** (ce qu'il croit, veut, a vécu, vise) est son histoire et persiste. L'adolescent de la fin de simulation garde la mémoire et les aspirations façonnées par les rationnements subis enfant, ce qui est exactement le canal de P7.

**Théorie.** Gradation réactif → délibératif comme continuum de capacités ; développement de la sensibilité à la récompense (Steinberg).

*Alternatives écartées :*
- **Paliers par stade** (profils bébé, enfant, ado, adulte commutés à des âges seuils) : chaque bascule crée une discontinuité de comportement à âge fixe, qui se lit ensuite comme un âge de bascule du LCD. P1 étant une cible de calibration, on calibrerait un artefact.
- **Apprentissage par l'expérience** (profil construit par le vécu) : rouvre la décision fermée « aucun apprentissage », demande un mécanisme d'apprentissage à justifier et à valider, et brouille l'interprétation (les capacités dépendraient de la trajectoire).
- **Recréation d'un nouvel agent à chaque stade avec transfert d'état** : équivalent aux paliers, avec en plus un risque de perte d'état à la copie.

### SM2 — Environnement : marché du travail, chocs, transferts [V1]

**Équation de gains** (DIRECT, EHCVM), salaire mensuel équivalent temps plein :
`ln w = b₀ + b_e·educ + b_x·exp + b_x2·exp² + b_F·[sexe = F] + b_inf·[informel]`, avec `exp = max(0, a − educ − 6)`.
Revenu acquis au pas t : `yl = w × hours × wc` si occupé, sinon 0.

**Transitions d'emploi** (mensuelles, flux `labour`) :
- occupé → chômeur avec `p_loss(secteur)` (EXPLORÉ ; ⚑ valeurs de littérature) ;
- chômeur en recherche → occupé avec `p_find(groupe)`, dérivé de la relation de flux stationnaire `p_find = p_loss·e/(1 − e)`, où e est le taux d'emploi observé du groupe (âge × sexe × éducation, EHCVM). Le secteur à l'embauche est tiré selon la part informelle du groupe ;
- **emploi informel de subsistance** toujours accessible à partir de 15 ans si `wc > 0,3` : salaire `w_sub = ω_sub × w_inf` (plan PL2). *(Amendement J79 : c'est une option du mois de l'usage du temps, non un statut : le chômeur qui la prend reste chômeur et continue de chercher. Tout travail obtenu sans recherche est un travail de subsistance, payé `w_sub` : étudiant-travailleur, abandon des études, petit travail du retraité. `w_inf` est le salaire informel de l'équation de gains de la personne ; ω_sub est provisoire (PLACEHOLDER, exploré). Un emploi trouvé est pris à temps plein ; un emploi perdu laisse le membre chômeur, sans heures.)*

**Retraite.** Secteur formel : passage au statut « retraité » à l'âge légal a_ret, avec pension `= τ_pens × dernier salaire` (transfert public). Le dernier salaire est `w × hours` du dernier mois travaillé, sans la capacité de travail ; pour un actif présent à t = 0, c'est le salaire de l'équation de gains à l'âge initial. La pension est versée chaque mois à la trésorerie, à l'étape 0.3, et attribuée au retraité *(Amendement J50)*. Secteur informel : pas de retraite forcée ; l'offre de travail décroît via `wc` (SM3).

**Travail des enfants.** Exclu avant 15 ans. ⚑ *Alternative laissée ouverte :* travail informel des enfants non scolarisés, empiriquement présent au Sénégal.

**Chocs de santé** (flux `health`) : `sick ← Bernoulli(p_sick(a))` (DIRECT), `severity ~ U(ξ_min, ξ_max)`.

**Transferts entre ménages** (DIRECT, EHCVM, flux `transfers` du foyer) : entrée mensuelle versée au chef avec probabilité `p_rem`, montant tiré dans la distribution observée, payée à la trésorerie à l'étape 0.3 du pas où elle survient *(Amendement J50)*. Ils sont enregistrés comme transferts privés inter-ménages reçus.

**Prix.** Constants en baseline (FCFA 2021). Les scénarios peuvent appliquer un choc multiplicatif au pas t_s.

**Scénarios** (`config/scenarios/`) : `baseline` · `chomage_pere` (perte d'emploi forcée à t_s) · `maladie` (choc de santé forcé de sévérité 0,8) · `allocation_familiale` (transfert public monétaire au chef, selon le barème réel) · `gratuite_soins` (le coût des soins passe à 0 et Cg santé augmente d'autant) · `choc_prix`.

*Alternatives écartées :* marché du travail à salaires endogènes (hors sujet pour un foyer, et instable en population sans interaction) ; probabilités de transition estimées sur panel (aucun panel EHCVM disponible).

### SM3 — Santé et capacité de travail [V1]

- Santé de référence : `h*(a) = 1 − η_old·max(0, a − 50)`.
- Si non malade : `h ← h + ρ_h·(h*(a) − h)`.
- Si malade et soigné : guérison avec probabilité `p_rec_T`, et `h ← h + γ_care·(h* − h)`. Le malade est soigné si, au pas de la dépense, il n'a pas reporté ses soins (ODD v2 SM6.1, J80) et que sa dépense de santé couvre sa demande SANTÉ de ce pas : `x_SANTÉ ≥ r_SANTÉ`, l'exigence calculée à l'âge et aux prix du pas de la dépense (SM4). C'est la règle `x_SANTÉ − r_routine(a)·P ≥ c_care·severity·P` *(Amendement J51)*, prise à l'âge et aux prix du pas de la dépense, avec le seul arrondi de l'exigence. L'allocation n'accorde jamais plus que la demande et la bourse ne sert pas la santé : soigné équivaut à servi en entier *(Amendement J108 (2), T-133)*.
- Si malade et non soigné, dont tout malade qui a reporté ses soins au pas de la dépense, quelle que soit sa dépense *(Amendement J108 (2))* : `h ← h − κ_U·severity` ; guérison spontanée avec probabilité `p_rec_U < p_rec_T`.
- Malnutrition : si `s_ALIM < φ_sub`, `h ← h − κ_F·(φ_sub − s_ALIM)`.
- `h` est borné à [0, 1].
- La mise à jour du TEMPS 1.2 lit les dépenses du pas précédent, l'allocation du pas venant ensuite. Un épisode survenu à l'étape 0.2 du pas n'est ni soigné ni non soigné ce mois-ci : le foyer n'a pas encore pu payer de soins *(Amendement J50)*. Elle lit aussi la demande de chaque membre au pas précédent, après sa décision de soins, que le foyer garde jusqu'au TEMPS 1.5 du pas courant ; au premier pas, sans aucune demande, personne n'est soigné, et un malade évalué sans demande à un autre pas arrête le run (erreur dure) *(Amendement J108 (2))*.
- Capacité de travail : `wc = h × g(a)`, avec `g = 0` avant 15 ans, montée linéaire de 0,5 à 1 entre 15 et 18 ans, 1 de 18 à 55 ans, puis décroissance linéaire jusqu'à 0,3 à 75 ans.

**Paramètres :** η_old, ρ_h, γ_care, κ_U, κ_F, p_rec_T, p_rec_U (FIXÉ ou DIRECT) ; c_care (DIRECT, coût moyen d'un épisode de soins).

*Alternative écartée :* santé multidimensionnelle (physique et mentale séparées). La dimension mentale passe par l'affect en V3, sans variable de santé mentale distincte.

### SM4 — Besoins, exigences et satisfaction [V1]

**Catégories :** ALIM (vital jusqu'au seuil de subsistance), SANTÉ (vital en cas de maladie), EDUC (si inscrit), AUTRES (habillement, communication, loisirs). Le **logement et l'énergie** forment une charge fixe du foyer `F_house`, payée avant toute allocation et répartie entre membres par échelle d'équivalence pour les NTA (SM14).

**Exigence par âge :** `r_k(a) = r_k^ref × e_k(a)`, avec l'échelle d'équivalence paramétrique
`e_k(a) = e0_k + (1 − e0_k)·min(1, a/a_ad)` pour a < 60, puis `e_k(a) = 1 − e_old·(a − 60)` au-delà.
Les paramètres `e0_ALIM`, `e0_AUTRES`, `a_ad`, `e_old` sont **CALIBRÉS sur P3**. Les montants `r_k^ref` d'un adulte sont DIRECT (EHCVM, consommation par équivalent adulte).
- EDUC : `r_EDUC` = coût de scolarité du niveau (DIRECT), si inscrit.
- SANTÉ : `r_SANTÉ = r_routine(a) + [sick]·c_care·severity`, aux prix du pas, arrondie une seule fois au centime *(J108 (2))*.

**Satisfaction réalisée :** `s_k = min(1, x_k / r_k)` pour chaque besoin actif.
**Part vitale :** `φ_sub·r_ALIM` + soins si malade.

*Alternatives écartées :*
- **Importer le profil NTA de consommation par âge comme exigence** : P3 deviendrait trivialement reproduit, donc ni calibrable ni validable (critique n° 3).
- **Hiérarchie de Maslow à cinq niveaux** : non opérationnalisable en montants. On n'en garde que l'ordre de priorité (vital, puis éducation, puis autres).
- **Besoins en stock qui se dégradent** (faim accumulée) : plus réaliste, mais double la dynamique sans pattern qui l'exige. La santé est le seul stock.

### SM5 — Perception [V1]

Construit un objet `Percept` en lecture seule :
- état propre : exact ;
- prix et statut d'emploi : exacts ;
- `ration_ratio` du pas précédent : exact ;
- budget du foyer : rien avant 12 ans ; signal binaire « serré / normal » de 12 à 17 ans (« serré » si la couverture moyenne du pas précédent est < 0,9) ; valeur exacte à partir de 18 ans ;
- dette du foyer : à partir de 18 ans ;
- **chef de ménage** : budget, dette, créances et **toutes les demandes** du pas, exactement. *(Amendement J89, T-126 ; décision D3, J82 : dans l'allocation, le chef perçoit aussi l'état de maladie, la gravité, le statut d'activité et la part servie de chaque membre ; pour les soins d'un mineur, son statut et sa part servie ; ODD v2 SM5.)*

La perception (1.1) précède la mise à jour de la santé (1.2) : le `Percept` porte l'état de santé d'avant celle-ci *(Amendement J50)*.

[V2] Les croyances (SM7) lissent ces observations. [V3] Aucune distorsion perceptive par l'affect : l'affect agit sur la décision, pas sur la perception (correction n° 1 de la roadmap).

*Alternative écartée :* bruit de perception. Il ajoute un paramètre sans pattern qui l'exige.

### SM6 — Moteur de décision : satisficing paramétré [V1 ; V2 aspiration adaptative et β-δ ; V3 profil modulé]

**Interface unique** — le seul point polymorphe du code :
`decide(domaine, candidats, évaluer, critères, seuils, profil_effectif, rng) → (choix, journal)`.
Un même moteur sert **tous** les domaines : usage du temps, demande de consommation, recours aux soins, allocation du foyer (chef). Il sert aussi tous les âges : le bébé est le cas K = 1, H = 0.

**Algorithme**
1. **Ordre des candidats.**
   - [V2] option prescrite par l'intention en cours, s'il y en a une ;
   - sinon le **statu quo** (option retenue au pas précédent) ;
   - puis les autres options dans l'ordre du catalogue, mélangé (flux `cognition`) ;
   - avec probabilité ι_eff, l'option la plus **gratifiante immédiatement** (plus forte consommation ou moindre effort au pas t) est placée en tête **des autres options, juste derrière le statu quo** : l'impulsivité joue sur la recherche d'alternatives, et un agent à K = 1 reste à son statu quo. Quand plusieurs options sont également gratifiantes (les déclinaisons de G5), la première dans l'ordre mélangé est retenue *(Amendement J55)*.
2. **Budget de recherche.** `K = arrondi stochastique de K̃(âge)` (SM1), modulé en V3.
3. **Évaluation.** Pour chaque candidat j ≤ K, on projette chaque critère c sur les mois h = 0..H sous anticipations naïves (V1) ou croyances (V2). On agrège :
   `v_c = Σ_h ω_h·c_h / Σ_h ω_h`, avec `ω_0 = 1` et `ω_h = β·δ^h` pour h ≥ 1.
   En V1, β = δ = 1, soit une moyenne simple.
   **H réel** *(Amendement J40)* : la somme porte sur h = 0..⌊H̃⌋, plus le mois ⌊H̃⌋ + 1 avec un poids multiplié par `H̃ − ⌊H̃⌋` (au numérateur et au dénominateur). L'évaluation est ainsi continue avec l'âge, déterministe, sans tirage, et compatible avec la modulation réelle `H·(1 − μ_H·σ)` de SM17. *Alternatives écartées :* arrondi stochastique de H à chaque décision (bruit et tirage supplémentaires) ; arrondi déterministe (saut à âge fixe, contraire à D-03).
4. **Arrêt satisficing.** Le premier candidat tel que `v_c ≥ seuil_c` pour **tous** les critères actifs est retenu (raison : « seuil »). La règle est conjonctive, donc non compensatoire.
5. **Repli.** Si aucun candidat évalué ne passe, on retient celui qui maximise, dans l'ordre lexicographique : le nombre de critères satisfaits, puis les critères pris dans leur ordre de priorité (raison : « repli »).
6. **Journal.** Candidats évalués, valeurs des critères, choix, raison. Ce journal sert l'explicabilité et le calcul du taux de repli.

*Précisions (Amendement J53).* Chaque décision tire dans le flux `cognition` du décideur un mélange du catalogue, une uniforme pour l'impulsivité et une pour l'arrondi de K, quel que soit le résultat (nombres aléatoires communs). K est borné à [1, nombre d'options]. Un critère « ≤ seuil » (C3, C_retenue) compte par son opposé dans le repli ; entre ex aequo, le premier évalué l'emporte. Le moteur reçoit un `EffectiveCognitiveProfile` : en V1, le calendrier à l'âge du décideur, avec β = δ = 1.

*Amendement J88 (T-124 ; décision D2 de l'auteur, J82 (2)).* Les étapes 1 et 2 passent au monde : il construit l'ordre des candidats et le coupe à K, dans le flux `attention` du décideur, et remet la même liste aux deux esprits de l'ODD v2 (SM13). Le statu quo est un fait du monde : la dernière action exécutée pour la demande, les soins et l'allocation, tenue par le foyer ; l'état du membre pour l'usage du temps et l'inscription ; et non l'option retenue par l'esprit. Le moteur reçoit la liste et l'horizon H ; il ne tire rien. Les étapes 3 à 6 sont inchangées ; entre ex aequo, la première option de la liste l'emporte. `EffectiveCognitiveProfile` est retiré ; θ_ret, β, δ et ς deviennent des préférences du témoin.

**Domaines d'un `PersonAgent`**

| Domaine | Qui | Options | Critères (ordre de priorité) |
|---|---|---|---|
| Usage du temps | ≥ 15 ans non scolarisé ; étudiant ≥ 18 ans ; retraité | occupé : {plein 1,0 ; réduit 0,5 ; repos 0} · chômeur : {chercher ; inactif ; emploi de subsistance} · étudiant : {étudier ; étudier + travailler 0,5 ; travailler 1,0 (abandon)} · retraité : {repos ; petit travail 0,5 si wc > 0,3} | **C_ration** : couverture anticipée `ρ̂(o) = min(1, ρ_last + π_i·Δyl(o)/D̄_foyer)` ≥ A_ALIM · **C_santé** : h projeté ≥ A_h · **C_études** : poursuite des études (si étudiant). Ordre : étudiant (études, ration, santé) ; autres (ration, santé) |
| Demande de consommation | Tous | niveau ℓ ∈ {sub = φ_sub ; norm = 1 ; asp = 1 + α_asp} appliqué à ALIM et AUTRES ; demande `= ℓ·r_k(a)` | **C_besoin_k** : `min(1, ρ̂·ℓ)` ≥ A_k pour chaque k actif · **C_retenue** (si le budget est perçu, ≥ 12 ans) : demande totale ≤ `θ_ret(a) × part équitable du budget perçu` ; budget exact (≥ 18 ans ou chef) : part équitable = trésorerie / nombre de membres ; 12–17 ans : signal « serré » ⇒ demande ≤ `θ_ret × Σ r_k`, « normal » ⇒ satisfait *(Amendement J53)* |
| Recours aux soins | Malade ≥ 18 ans (les mineurs sont soignés par décision du chef) | {se soigner ; reporter} | **C_santé** · **C_retenue** |

*Usage du temps (Amendement J79, T-106).* Dans C_ration, `ρ_last` est la part servie du pas précédent, `π_i` la part mise en commun du revenu de l'agent, `Δyl(o)` l'écart entre le revenu du travail anticipé de l'option et celui de l'option courante, au salaire du pas, et `D̄_foyer` la somme des exigences des membres aux prix du pas ; la part anticipée est bornée à [0, 1] : `ρ̂(o) = min(1, max(0, ρ_last + π_i·Δyl(o)/D̄_foyer))`. La santé ne dépendant pas des heures (SM3), la projection naïve de C_santé est la même pour toutes les options : le critère, gardé, ne les départage pas. Il n'est pas neutre pour autant : sous `A_h`, aucune option ne passe, et le choix suit le repli lexicographique (5.) au lieu du premier candidat suffisant (ODD v2 SM21 ; ⚑ J79 (f)). Le statu quo est l'option courante, lue dans l'état de l'agent ; l'option la plus gratifiante est celle de moindre effort, sans travail ni recherche (repos, inactif, étudier). Options et effets : ODD v2 SM6.1.

*Recours aux soins (Amendement J80, T-107).* La décision se prend au TEMPS 1.5, après la demande, pour chaque membre perçu malade : par le malade lui-même à partir de 18 ans (`health.care_decision_age`), par le chef avant cet âge, à raison d'une délibération par mineur malade. Reporter réduit pour le mois la demande SANTÉ à la routine `r_routine(a)` et retire la santé de la part vitale ; se soigner garde la demande SANTÉ à hauteur de l'exigence. **C_santé** projette la santé du mois suivant par SM3, sans guérison aléatoire ni malnutrition : `h + γ_care·(h* − h)` pour se soigner, `h − κ_U·gravité` pour reporter, rapportée à `h*(a)` et comparée à `A_h`. **C_retenue** compare la demande totale du malade avec l'option (les niveaux ALIM et AUTRES qu'il vient de demander, plus SANTÉ) au plafond de la demande. Pour un mineur, le chef applique ses propres seuils à la santé et à la demande du mineur. Le statu quo est la décision précédente des soins de ce malade *(Amendement J88 : quel que soit le décideur, tenue par le foyer)* ; l'option la plus gratifiante est « se soigner ». Détails : ODD v2 SM6.1, SM6.2, SM13, SM21.

Le seuil `A_h` de **C_santé** est l'aspiration SANTÉ de l'agent, comparée à la santé relative `h / h*(a)`, pour ne pas faire échouer le critère du seul fait du vieillissement *(Amendement J53)*. SANTÉ et EDUC sont demandées à hauteur de l'exigence, sauf des soins reportés : SANTÉ à la routine *(Amendement J80)* ; la part vitale d'une demande est `min(demande ALIM, φ_sub·r_ALIM)`, plus la santé en cas de maladie, sauf soins reportés.

**Conséquences voulues.**
- Un agent qui anticipe un rationnement (ρ_last < 1) **sur-demande** pour l'atteindre, ce qui est réaliste et produit la tension sur le budget. Cela ne vaut que pour un rationnement modéré (`ρ̂ ≥ A/(1 + α_asp)`) ; sous un rationnement plus fort, aucun niveau ne passe les critères de besoin et le repli retient le niveau qui passe le plus de critères, souvent « sub » quand C_retenue est actif *(précision J55)*.
- Le bébé (K = 1, H = 0, statu quo = norm) émet une demande égale à son exigence, sans retenue. C'est le stimulus-réponse pur, **sans mandataire parental** : le foyer reçoit la demande du bébé comme celle des autres.

**Aspiration.**
- [V1] Fixe : `A_k = A₀(âge initial)`, posée à l'initialisation (§5.1). L'aspiration est un contenu cognitif : la maturation (SM1) ne la modifie pas *(Amendement J41)*.
- [V2] Adaptative à l'expérience (boucle B2), après réalisation au TEMPS 3, selon Simon (1955) *(Amendement J41)* : après `k_echecs` échecs consécutifs sur le besoin k (`s_k < A_k`), `A_k ← A_k − pas_baisse` ; après un résultat particulièrement satisfaisant, `A_k ← A_k + pas_hausse` ; bornée à [A_min, 1 + α_asp]. `k_echecs = 3` est un choix de modélisation, pour éviter une réaction trop rapide aux premiers échecs. ⚑ Le seuil de « résultat particulièrement satisfaisant » reste à définir avant la V2. *Alternatives écartées :* lissage exponentiel `A_k ← A_k + λ_A·(s_k − A_k)` (version initiale de ce document) ; vitesses symétriques.
- [V3] `A_eff = A × modulation` (SM17).

**Actualisation β-δ** [V2]. Implémentée en version **naïve** pour tous les agents. La **sophistication** des parents passe par l'accès aux plans d'engagement (PL8 épargne à durée fixe, non reconsidérée) : la demande d'engagement est la signature comportementale de la sophistication.
- *Alternative écartée :* équilibre entre « soi présents et futurs » (Laibson 1997 complet). Il est intractable dans un moteur de satisficing.

**Théorie.** Simon (1955) ; Selten (1998) pour l'aspiration adaptative ; Payne, Bettman & Johnson (1993) pour la non-compensation ; Laibson (1997).

*Alternatives écartées :* utilité multi-attributs (MAUT, fiche 1) ; heuristiques rapides et frugales distinctes par âge (plusieurs moteurs, ce qui trahit SQ1) ; apprentissage par renforcement.

### SM7 — État cognitif BDI dégradé [V2]

**Croyances** (`beliefs`), mises à jour par lissage exponentiel `b ← (1 − ω)·b + ω·obs` (ω FIXÉ) :
- `b_income` : revenu propre attendu ;
- `b_ration` : taux de couverture attendu ;
- `b_budget` : marge du foyer, si perçue (SM5) ;
- `b_job` : sécurité de l'emploi, égale à 1 moins la fréquence des pertes d'emploi rappelées (SM8) ;
- `b_health` : h exact.

Les croyances remplacent les anticipations naïves dans SM6 et SM10.

**Désirs** — catalogue fermé, filtré par l'âge (SM1) :

| Désir | Âge min. | Condition | Priorité de base |
|---|---|---|---|
| NOURRIR | 0 | — | 1,0 |
| SANTÉ | 0 | — | 1,0 |
| ÉTUDES | 6 | inscrit ou étudiant, ≤ 25 ans | 0,8 |
| EMPLOI | 15 | non scolarisé ou études terminées | 0,7 |
| REMBOURSER | 18 | dette personnelle > 0, ou chef avec dette > 0 | 0,6 |
| SCOLARISER_ENFANTS | 18 | chef ou conjoint(e) avec enfants de 6–18 ans | 0,8 |
| SOUTENIR_FOYER | 18 | apporteur de revenu non chef | 0,5 |
| ÉPARGNER | 18 | — | 0,4 |
| AUTRES | 3 | — | 0,3 |

Urgence : `u_d = priorité_d × (1 + déficit_d)`, avec `déficit_d = max(0, A − s)` sur le besoin lié au désir. Les désirs actifs sont triés par urgence décroissante.

**Intentions** — engagement **« single-minded »** (Rao & Georgeff 1991). L'agent s'engage dans un plan (SM9) pour le désir le plus urgent si :
- il n'a pas d'intention en cours ;
- ou la période de reconsidération R est échue ;
- ou l'intention en cours est atteinte, jugée impossible (contexte faux), ou a échoué `n_fail` fois.

L'intention agit **uniquement** en plaçant l'option prescrite en tête des candidats de SM6. L'évaluation, elle, est inchangée. La persistance naît donc de l'ordre de recherche, pas d'une contrainte dure.

*Alternatives écartées :* engagement aveugle (blind : l'agent garde son plan même impossible) ; engagement ouvert (open-minded : abandon dès qu'un désir change, donc pas de persistance mesurable en E2) ; BDI complet avec logique modale (coût sans gain pour les patterns visés).

### SM8 — Mémoire bornée à activation [V2]

- **Épisode** : `(t, domaine, option, écart = moyenne(v_c − seuil_c), succès)`.
- **Activation** (emprunt unique à ACT-R, D5) : `A_e = ln Σ_j (t − t_j + 1)^(−d)`, avec d = 0,5. Chaque réutilisation de la même (domaine, option) ajoute une présentation t_j.
- **Capacité M** (SM1). Si la mémoire est pleine, on évince l'épisode d'activation minimale.
- **Rappel** : sont récupérés les épisodes tels que `A_e > τ_ret`.

**Usages :**
- taux de succès rappelé d'une option, qui ordonne les candidats après l'intention et le statu quo ;
- taux de succès rappelé d'un plan (SM9) ;
- `b_job` (SM7).

Le bébé (M = 0) n'a pas de mémoire.

*Alternatives écartées :* mémoire épisodique illimitée (contredit la rationalité limitée et le coût en population) ; architecture ACT-R complète (décalage d'échelle temporelle, D5).

### SM9 — Bibliothèque de plans et replanification [V2]

**Schéma d'un plan :** `(but, contexte, corps, succès, échec, durée max.)`. Le corps est une prescription d'option par domaine, mois après mois.

| Plan | But | Contexte | Corps | Succès / échec |
|---|---|---|---|---|
| PL1 CHERCHER_EMPLOI | EMPLOI | chômeur ou inactif ≥ 15 ans | option « chercher » | occupé / 12 mois sans emploi |
| PL2 EMPLOI_SUBSISTANCE | EMPLOI | ≥ 15 ans, wc > 0,3 | emploi informel à w_sub | occupé / santé < 0,3 |
| PL3 POURSUIVRE_ÉTUDES | ÉTUDES | étudiant | « étudier » | diplôme / financement refusé 2 rentrées |
| PL4 ÉTUDIER_EN_TRAVAILLANT | ÉTUDES | étudiant, wc > 0,5 | « étudier + travailler 0,5 » | diplôme / santé < 0,5 |
| PL5 ABANDON_POUR_TRAVAILLER | EMPLOI | étudiant | « travailler 1,0 », puis recherche | occupé / 12 mois |
| PL6 REMBOURSER_DETTE_PERSO | REMBOURSER | dette personnelle > 0 | AUTRES au niveau « sub » ; part ϕ_rep de la bourse au remboursement | dette = 0 / revenu nul 6 mois |
| PL7 DÉSENDETTEMENT (chef) | REMBOURSER | dette foyer > 0 | gabarit G4 en tête | dette ≤ seuil / 2 impayés |
| PL8 ÉPARGNE_ENGAGÉE (chef, parents) | ÉPARGNER | coussin < b mois | gabarit G6, **non reconsidéré** pendant n_c mois | coussin ≥ b / urgence vitale |
| PL9 SOINS_À_CRÉDIT | SANTÉ | malade, budget insuffisant | demande de soins prioritaire ; chef : G5 | guéri / plafond de crédit atteint |
| PL10 SCOLARISER_TOUS (chef) | SCOLARISER_ENFANTS | enfants de 6–18 ans | G1, priorité éducation | tous inscrits / 2 rentrées non financées |
| PL11 SCOLARISER_SÉLECTIF (chef) | SCOLARISER_ENFANTS | échec de PL10 | G1 avec `education_priority` basculée (cadet ↔ aîné) | au moins un inscrit / aucun |
| PL12 SOUTENIR_FOYER | SOUTENIR_FOYER | apporteur non chef, ration foyer < A | `pooling` porté à π_high | ration ≥ A / 6 mois |
| PL13 TRAVAILLER_PLUS | NOURRIR | adulte occupé à temps réduit | « plein 1,0 » | ration ≥ A / santé < 0,4 |

**Replanification.** À l'échec, l'échec est écrit en mémoire, puis l'agent prend le prochain plan applicable au **même** but, ordonné par taux de succès rappelé. Si aucun plan n'est applicable, l'agent revient au satisficing par défaut de SM6, et le pas est journalisé « sans_plan ».

**Indicateur de conception (fiche 2) :** taux de pas « sans_plan ». S'il dépasse 5 %, la bibliothèque est à revoir.

PL10 et PL11 encodent l'arbitrage du sujet : « investir dans l'éducation du cadet ou soutenir l'aîné endetté ».

*Alternatives écartées :* HTN et GOAP (D4, fiche 2) ; synthèse de plans nouveaux (perspective, Ch. 9).

### SM10 — Allocation du foyer décidée par le chef de ménage [V1 ; V2 négociation ; V3 modulation et régime dégradé]

**Ce qu'il fait.** Au TEMPS 2, le chef de ménage choisit **un gabarit d'allocation** avec son moteur SM6, appliqué au domaine « allocation ». Le foyer exécute ensuite le gabarit retenu.

**Ressources et créances**
- `R_t = cash_t` (après encaissement des revenus de t−1 et des transferts).
- Créances prioritaires : `F_house` d'abord, financé au besoin comme le vital (actifs, puis emprunt) ; puis, **après le vital du gabarit**, le service de la dette `DS = min(trésorerie restante, intérêts + m·debt)` *(Amendement J54 : le vital passe avant la dette ; un foyer pauvre fait défaut plutôt que de se priver du vital)*. Le service impayé reste dans la dette (l'intérêt y a été ajouté à l'échéance) et est suivi dans `arrears`, impayé cumulé réduit par le remboursement supplémentaire de G4 et borné par la dette *(Amendements J44, J53)*.

**Gabarits candidats** (l'espace des options du chef)

| Gabarit | Règle |
|---|---|
| **G1 PALIERS** | Vital pour tous → éducation (ordre selon `education_priority`) → reste au prorata des demandes |
| **G2 VITAL_PRORATA** | Vital pour tous → reste au prorata, sans priorité à l'éducation |
| **G3 PRORATA** | Toutes les demandes réduites d'un même facteur `R′/ΣD` ; puis le manque de vital de chacun est complété par les actifs, puis l'emprunt (l'emprunt reste réservé au vital), et le service de la dette est payé sur ce qui reste *(Amendement J55)* |
| **G4 DÉSENDETTEMENT** | G1 précédé d'un remboursement supplémentaire `ρ_x·debt` |
| **G5 EMPRUNT** | G1 en empruntant pour couvrir entièrement les paliers vital et éducation, dans la limite du crédit |
| **G6 ÉPARGNE** | G1 en réservant `s_res·R` à l'épargne avant le palier « reste » |

- Chaque gabarit est décliné selon `education_priority` ∈ {cadet d'abord, aîné d'abord, proportionnel}. Avec un seul élève, la priorité est sans effet : il reçoit `min(disponible, frais)` quel que soit l'ordre, sans l'arrondi du prorata *(Amendement J108 (1), T-133)*.
- Au **mois de rentrée** (octobre ⚑), chaque gabarit porte aussi la décision d'inscription de chaque membre de 6 à 25 ans. Par défaut : inscription si le coût passe dans le palier éducation du gabarit. *(Amendement J87, T-108 : c'est une décision à part du chef, une par membre concerné, prise le mois qui précède la rentrée après l'allocation ; « le coût passe » se lit sur l'allocation du mois rejouée avec les frais de tous les membres concernés, part couverte ≥ A_EDUC. Un membre en emploi ordinaire n'est pas concerné. ODD v2 SM6.1, SM13, SM21.)*
- **Dans tous les gabarits**, si la trésorerie ne couvre pas le vital, le foyer puise dans ses actifs puis emprunte dans la limite du crédit (SM12). Au-delà, le vital est réduit au prorata. Cela garantit qu'un gabarit est toujours exécutable.
- **Prorata du palier « reste »** : poids `w_i = 1` en V1 ; poids de négociation en V2 (ci-dessous).

**Critères du chef** (projetés sur H_chef sous ses anticipations ; ordre de priorité ⚑) :

| Critère | Définition | Seuil |
|---|---|---|
| C1 couverture vitale | `min_i` (vital accordé / vital demandé) | A_ALIM du chef |
| C2 scolarisation | part des coûts EDUC demandés couverte | A_EDUC du chef |
| C3 dette | dette projetée / (12 × revenu mensuel moyen mis en commun) | ≤ `D_tol` (tolérance du chef, CALIBRÉ) |
| C4 propres besoins | satisfaction projetée du chef | ses A_k |
| C5 coussin | (trésorerie résiduelle + actifs) / dépense mensuelle de référence *(Amendement J54)* | ≥ b_buf |

**Ordre des candidats** : statu quo (`last_template`) ; puis, avec probabilité ι_chef, G5 en tête (option la plus gratifiante immédiatement) ; puis catalogue mélangé. *(Amendement J88 : ordre construit par le monde ; le statu quo est l'option de référence de même structure que la dernière allocation exécutée ; ODD v2 SM13.)* [V2] Le plan du chef (PL7, PL8, PL10, PL11) place son gabarit en tête.

**Projection** *(Amendement J53)*. Le chef rejoue le gabarit évalué sur chacun des mois 0 … ⌊H_chef⌋ (+ 1, pondéré, J40) sous anticipations naïves : revenu mis en commun du dernier mois, mêmes demandes, intérêts, revenu des actifs, balayage du coussin (SM11). Les critères se lisent chaque mois : C1 = `min_i Σ_k min(accordé, vital) / Σ vital` ; C2 = coûts EDUC accordés / demandés ; C3 = dette projetée / (12 × revenu anticipé) ; C4 = `min_k (min(1, accordé_k / r_k) − A_k)` ≥ 0. Le mois 0 de la projection est le plan exécuté. Un emprunt répété se voit ainsi dans C3 et C5, et l'horizon H agit sur l'allocation dès la V1.

**Exécution.** Paiement des créances, puis virement de l'allocation de chaque membre par catégorie, du compte `cash` du foyer vers le membre (écritures du Ledger), puis notification. Mise à jour de `ration_ratio_i = accordé_i / demandé_i`. Les parts au prorata sont arrondies au centime inférieur : la somme accordée ne dépasse jamais les ressources *(Amendement J53)*. Un palier des études à un seul élève n'est pas servi au prorata *(Amendement J108 (1))*.

**[V2] Négociation.** Les poids du palier « reste » deviennent `w_i = 1 + θ_b·(yl_i / Σ yl adultes)` pour les adultes apporteurs. Les poids des enfants sont multipliés par `(1 + θ_m·part_mère)`, où `part_mère` est la part de la mère dans le revenu mis en commun : le revenu de la mère oriente la dépense vers les enfants (Lundberg & Pollak). θ_b et θ_m sont EXPLORÉS (E6).

**[V3] Modulation.** Le chef décide avec son profil effectif modulé (SM17). Le régime « sphères séparées » est décrit en SM18.

**Théorie.** Ménage à décideur principal (modèle unitaire au sens du décideur, Becker) avec rationalité limitée ; la négociation est inspirée des modèles collectifs, sans hypothèse d'efficacité (D7).

*Alternatives écartées :*
- **Règle à paliers fixes puis poids** : conservée comme gabarit G1 et comme **bras de comparaison de E6** (« règle fixe » contre « décision du chef »), mais pas comme mécanisme par défaut.
- **Poids fixes seuls** : aucune hiérarchie des besoins, donc un rationnement du vital irréaliste.
- **Optimisation Pareto collective** (Chiappori) : incompatible avec la rationalité limitée (D7) ; elle sert de repère ex post en E8.
- **Mandataire unique « mère coordinatrice »** : ⚑ variante explorable en confiant la décision au conjoint dans le régime dégradé (SM18).

### SM11 — Actions (TEMPS 3) [V1]

Chaque action qui déplace de la valeur écrit **une écriture** au Ledger (SM13).

| Action | Effet | Écritures |
|---|---|---|
| Travailler | `yl = w·hours·wc`, acquis au pas t | EMPLOYEURS → `receivable_i` (acquis) ; à t+1 : `receivable_i` → `cash` foyer (part π_i) + `purse_i` (1 − π_i) |
| Consommer | `x_k` = allocation reçue + dépense de la bourse (AUTRES) | `member_i` → MARCHÉ, catégorie k |
| Se soigner | dépense SANTÉ ; effet en SM3 | `member_i` → MARCHÉ (santé) |
| Étudier | dépense EDUC ; si inscrit 10 mois de l'année scolaire, `educ_years += 1` à la fin de l'année *(Amendement J87 : à la rentrée suivante, dans la limite de 20 années)* | `member_i` → MARCHÉ (éducation) |
| Bourse personnelle | AUTRES personnels (complément de l'allocation jusqu'à la demande du membre, *Amendement J53*), puis remboursement de la dette personnelle (PL6 ou minimum m_s), le reste est conservé | `purse_i` → MARCHÉ / `personal_debt_i` *(Amendement J45 : le remboursement réduit la dette d'études, compte de passif ; I6)* |

La part du foyer non allouée reste en `cash`. En fin de pas, ce qui dépasse le coussin `c_buf` est versé en `assets` (épargne du foyer).

### SM12 — Épargne, actifs et dette [V1]

- **Revenu des actifs** : `Ya = r_a·assets`, versé au foyer.
- **Intérêts** : `r_d·debt`, dus au pas suivant ; service en SM10.
- **Plafond de crédit** : `L = κ·Ȳ₁₂`, où `Ȳ₁₂` est la moyenne mensuelle du revenu mis en commun sur 12 mois (κ DIRECT ou EXPLORÉ). Le revenu mis en commun d'un mois est l'ensemble des entrées de trésorerie de l'étape 0.3 (salaires mis en commun, pensions, transferts reçus), hors revenu des actifs ; en début de simulation, la moyenne porte sur les mois disponibles ; L est recalculé à chaque TEMPS 2 *(Amendement J53)*.
- **Ordre de financement d'un déficit** : trésorerie → actifs (désépargne) → emprunt dans la limite de `L − debt`. L'emprunt est réservé au vital, sauf avec le gabarit G5.
- **Dette d'études** de l'aîné : taux r_s, minimum de remboursement m_s, financée par la bourse personnelle.
- **Équation de la dette** (testée en I6) : `debt_{t+1} = debt_t + emprunt_t + intérêts_t − remboursements_t`.

*Alternative écartée :* tontines et crédit informel explicites. Réalistes, mais ce sont des interactions entre ménages, donc une extension (même famille que ⚑ D-23).

### SM13 — Ledger et invariants [V1]

**Plan de comptes** (partie double) : `cash`, `assets`, `debt` (passif, arriérés compris), `receivable_i`, `purse_i`, `member_i` (compte de passage de l'allocation), `personal_debt_i`. Comptes extérieurs : EMPLOYEURS, MARCHÉ, ÉTAT, PRÊTEURS, AUTRES_MÉNAGES, FINANCE.

**Écriture :** `(t, débit, crédit, montant, catégorie, agent)`, avec `montant ≥ 0`.

**Invariants** (vérifiés à chaque pas ; une violation lève une exception et **arrête le run** ; I1, I2, I6 et I7 sont **exacts**, le Ledger étant en montants décimaux au centime ; tolérance `ε = 1e−9 × total des flux du foyer au pas` réservée aux identités NTA I3–I5, qui comportent des parts non quantifiées *(Amendements J46, J78 : ε de chaque foyer, à partir de ses seules écritures, pour qu'il ne croisse pas avec le nombre de foyers)*) :

| # | Invariant |
|---|---|
| I1 | Partie double : la somme des soldes de tous les comptes, extérieurs compris, est nulle |
| I2 | Patrimoine : `Δ(cash + assets + Σ receivable + Σ purse + Σ member − debt − Σ personal_debt) = Yl + Ya + transferts publics monétaires + transferts inter-ménages nets − C − intérêts`, où C comprend `F_house` *(Amendements J44 : les arriérés étant dans `debt`, ils ne sont pas soustraits une seconde fois ; J45 : comptes de passage `member_i` et `F_house`)* |
| I3 | Identité NTA par personne, module comportemental (SM14) |
| I4 | Identité NTA par personne, module imputé (SM15) |
| I5 | Les transferts intra-ménage nets somment à zéro dans chaque foyer, pour chaque module |
| I6 | Équation de la dette (SM12) exacte |
| I7 | `cash`, `purse_i` ≥ 0 ; 0 ≤ `arrears` ≤ `debt` ; après chaque écriture d'emprunt, dans l'ordre du Ledger, la dette courante est ≤ `L`, qui doit exister : l'emprunt ne porte jamais la dette au-delà du plafond, mais un plafond qui baisse sous la dette (revenu en baisse) et les intérêts ne sont pas des fautes *(Amendements J44, J46, J53, J55)* |

*Alternatives écartées :* calcul des NTA à partir d'instantanés d'état (fuites comptables introuvables) ; invariants en simple avertissement (fuite silencieuse, risque R7).

### SM14 — Couche NTA, module `accounts` (transferts comportementaux) [V1]

Calculée **à partir des seules écritures du pas** de chaque foyer, en lecture seule, pour chaque personne i et chaque pas t ; hors du Ledger, la mesure ne lit que le chef et l'âge des membres *(Amendement J78)*. Chaque compte interne a un titulaire : la personne pour ses comptes, le chef pour ceux du foyer (convention NTA selon laquelle il possède le pot commun et les actifs). Chaque couple (catégorie, source, destination) admis par le Ledger a sa règle de classement. Une écriture est attribuée à son bénéficiaire si sa règle en prévoit un (consommation, transferts publics monétaires, transferts inter-ménages, `Cg`), sinon au titulaire du compte qu'elle touche. Une écriture que la mesure ne sait pas classer (couple sans règle, bénéficiaire que la règle ne prévoit pas) est une violation de I3 : tout nouveau flux est classé ici avant d'être écrit. Une écriture qui touche un compte ou un bénéficiaire hors du foyer est une erreur de la mesure *(Amendement J78)*.

- `Yl_i` = revenu du travail acquis (les pensions n'en font pas partie) ;
- `Cf_payé_i` = consommation propre (allocation et bourse) + part de `F_house`, au prix payé ; la part de `F_house` suit `e_i / Σ e`, où `e(a)` est l'échelle d'équivalence de la consommation privée « autre » du manuel ONU : 0,4 jusqu'à 4 ans, croissance linéaire jusqu'à 1 à 20 ans (United Nations 2013, §5.2, p. 100, éq. 5.8) ; le chef prend le reste, si bien que la somme des parts est exactement `F_house` *(Amendement J78)* ;
- `Cf_i = Σ_k Cf_payé_{i,k} / (1 + tva_k)`, **hors taxe** dans l'identité. La TVA n'est retirée que des catégories taxées (United Nations 2013, p. 93) : 18 % sur AUTRES (Code général des impôts, loi n° 2012-31, art. 369) ; 0 % pour ALIM (aliments de base non transformés), SANTÉ, EDUC et `F_house` (loyer nu, tranche sociale de l'eau et de l'électricité), exonérés par l'art. 361. Simplification déclarée : les aliments transformés et les achats sans TVA facturée (commerçants au régime de la contribution globale unique) sont ignorés. `Cf_payé_i` est enregistré à côté de `Cf_i` (colonne `cf_paid`) *(Amendements J49, J78)* ;
- `Cg_i` = consommation publique en nature, **écrite au Ledger par le monde** au TEMPS 3.1 (ÉTAT → MARCHÉ, au bénéfice de la personne, catégorie `PUBLIC_INKIND`) ; ces écritures ne touchent aucun compte du foyer, si bien qu'elles n'entrent ni dans I2 ni dans aucune décision. Les montants ci-dessous sont aux prix de base ; ils sont multipliés par l'indice des prix du pas `P_t` *(Amendement J78)* :
  - éducation : coût public par élève inscrit selon le niveau, déduit des années d'études validées (primaire avant 6 années, moyen et secondaire de 6 à 12, supérieur à partir de 13 ; *Amendement J87, au lieu de l'âge*), aux coûts unitaires de la Banque mondiale (WDI, dépense publique par élève en % du PIB par habitant, 2018, convertie en FCFA par le PIB par habitant de 2018) ; le manuel fait l'hypothèse d'un coût unitaire constant au sein d'un niveau (pp. 101–102) ;
  - santé : même montant pour chacun, la dépense publique intérieure de santé par habitant de 2018 (OMS GHED, 16,25 USD, au taux de change officiel de 2018), soit 752 FCFA par mois. Simplification déclarée : le manuel préfère un indicateur d'utilisation par âge (p. 103) ; aucun profil public de santé par âge du Sénégal n'est disponible pour 2011 ;
- **Transferts publics :** `τg⁺_i = Cg_i + transferts monétaires attribués` (pension au retraité, allocation familiale au chef) ; `τg⁻_i = Cf_payé_i − Cf_i`, la TVA contenue dans sa consommation *(Amendements J49, J78)*. Le manuel range les taxes sur les produits dans les flux sortants de transferts publics, répartis par âge comme la consommation taxée (United Nations 2013, pp. 76–78, 125) ;
- **Transferts privés inter-ménages :** attribués au bénéficiaire de l'écriture, le chef (United Nations 2013, §2.2.4) ;
- **Transferts intra-ménage comportementaux :** toute valeur qui change de titulaire au sein du foyer, entre deux comptes internes ou par attribution :
  - membre non chef : `τ⁻_i = revenu mis en commun + pension versée à la trésorerie`, `τ⁺_i = allocation nette reçue (allocation − retours à la trésorerie) + part de F_house` ; le retour d'une allocation non dépensée réduit l'allocation reçue au lieu de créer un transfert inverse *(Amendement J49)* ; un retour qui dépasse ce que le membre a reçu du chef au pas (compte de passage non vidé au pas précédent) est, pour l'excédent, un transfert du membre au chef, si bien qu'aucun transfert n'est négatif *(Amendement J78)* ;
  - chef : la contrepartie exacte (I5) ;
- **Réallocations par les actifs :** `Ya_i − S_i`. **Chacun épargne sur les comptes qu'il détient** *(Amendement J49)* : pour tout membre, `S_i = Δ purse_i + Δ receivable_i + Δ member_i − Δ personal_debt_i` et `Ya_i = − intérêts de personal_debt_i` ; le chef y ajoute les comptes du foyer : `S += Δ(cash + assets − debt)` et `Ya += r_a·assets − intérêts de debt`. La somme des S égale la variation du patrimoine du foyer (I2), sans double compte ;
- **Identité contrôlée (I3) :** `Cf_i + Cg_i − Yl_i = (τ⁺_i − τ⁻_i) + (Ya_i − S_i)`, où τ regroupe les transferts publics, inter-ménages et intra-ménage ;
- `LCD_i = Cf_i + Cg_i − Yl_i`.

Calculs en décimal sans quantification intermédiaire, à 28 chiffres significatifs quel que soit le contexte d'exécution ; seuls les résidus sont comparés à ε (SM13) *(Amendement J78)*. **Observation** (`nta_person_steps`) : une ligne par personne et par pas, avec `cf` et `cf_paid`, le résidu de I3 (`residual`) et celui de I4 (`residual_imputed`) *(Amendement J78)*.

**Agrégation.** Profils annuels par âge révolu, par tête, normalisés par le revenu du travail moyen des 30–49 ans, pris comme **moyenne simple des valeurs par tête de chaque âge d'un an**, pour que la normalisation ne dépende pas de la structure par âge (United Nations 2013, §5.8, p. 107) ; dans la population simulée, les âges de 30 à 49 ans sans personne sont omis *(Amendement J78)*.

### SM15 — Couche NTA, module `imputation` (règle du manuel) [V1]

Le module ne lit pas les transferts observés : il impute les transferts intra-ménage, à partir de la consommation mesurée de chaque membre (qui résulte de l'allocation réelle), selon le manuel (United Nations 2013, §7.4.1–7.4.3, pp. 146–149 ; formules de l'annexe E, pp. 193–195) *(Amendement J78 : alignement sur le manuel lu ; remplace la formulation initiale, marquée [À VÉRIFIER])* :

1. Ressource propre : `X_i = Yl_i + τg⁺_i(monétaire) − τg⁻_i + inter-ménages nets_i − Cf_i`. Le revenu disponible ne compte que les transferts publics **en espèces** et déduit tous les impôts payés, TVA comprise (p. 148) ; les transferts inter-ménages sont ceux que l'écriture attribue, au chef dans le monde actuel (SM14).
2. `surplus_i = max(0, X_i)`, `déficit_i = max(0, −X_i)` ; `S = Σ surplus`, `D = Σ déficit`.
3. Taux uniforme `θ = min(1, D/S)` sur les surplus (« flat-rate tax », pp. 148–149 ; nul si S = 0) et reliquat `R = max(0, D − S)`.
4. Consommation : chaque membre en déficit reçoit son déficit ; chaque non-chef verse `θ·surplus_i` ; le chef verse `θ·surplus_chef + R − déficit_chef` s'il est positif, et reçoit l'opposé sinon (son propre déficit est déduit de ce qu'il verse) ; le reliquat R est financé par le chef au moyen de réallocations par les actifs.
5. Épargne : le surplus restant de chaque non-chef, `(1 − θ)·surplus_i`, est versé au chef et épargné (p. 147). Le chef reçoit donc, en plus de son éventuel déficit net, l'épargne versée par les autres membres : c'est la contrepartie qu'exige I5, le manuel ne donnant que les flux sortants (§7.4.1) ⚑ à rapprocher de l'annexe E *(Amendement J78)*.
6. Le chef porte ainsi toutes les réallocations par les actifs du foyer : `R − (1 − θ)·S = D − S`.
7. Identité contrôlée (I4), avec ces transferts et ces réallocations, et nullité des transferts nets (I5).

Le logement occupé par son propriétaire, que le manuel exclut de l'imputation et attribue au chef (§7.4.1), est sans objet : `F_house` est un loyer et une charge d'énergie, consommation privée « autre ». Le manuel publie des flux par fonction (éducation, santé, autre) ; le modèle n'en publie qu'un.

**Résultat du mémoire :** l'écart `Δτ_i = τ_comportemental − τ_imputé`, agrégé par âge (Ch. 8). Par construction (I3 et I4, la règle recevant la consommation mesurée), pour un membre autre que le chef, `Δτ_i = S_i − Ya_i`, son épargne propre sur les comptes qu'il détient ; l'écart du chef est l'opposé de la somme de ceux des autres. ⚑ La portée de la comparaison est à trancher avant M9 : garder ce module et déclarer l'identité, ou donner à la règle une consommation conventionnelle, répartie selon l'échelle NTA *(J78 ⚑ (f))*. Formulation prudente exigée : « cette comparaison est étudiée ici », pas « personne ne l'a faite ».

*Alternative écartée :* utiliser cette règle comme mécanisme d'allocation (fiche 3).

### SM16 — Appraisal et état affectif [V3]

Exécuté au TEMPS 1.4, pour tout agent d'au moins 3 ans (avant, l'affect n'aurait aucun levier de modulation, puisque K = 1 et H = 0).

- **Pertinence et désirabilité :** écarts `g_k = max(0, A_k − s_k)` pondérés par l'urgence des désirs (V2) ou par la priorité de base. Menace : `Θ = Σ u_k g_k / Σ u_k`.
- **Menace anticipée :** `Θ̂`, la valeur de Θ projetée sur H pour le statu quo (réutilise l'évaluation de SM6).
- **Contrôlabilité** (≥ 18 ans) : `c = clip(w₁·coussin/b_ref + w₂·(L − debt)/L + w₃·b_ration, 0, 1)`. Mineurs : `c = b_ration`.
- **Émotions**, chacune selon `e ← (1 − λ_e)·e + λ_e·stimulus` :

| Émotion | Stimulus |
|---|---|
| stress σ | `ς·Θ·(1 − c)` |
| peur φ | `ς·Θ̂·(1 − c)` |
| colère α | `max(0, b_ration − ration_ratio)` (attente déçue par l'allocation ; jamais calculée pour le chef) |
| joie j | `max(0, moyenne_k(s_k − A_k))` |
| fatigue f | `hours·(1 − h)` |

- **Humeur :** `m ← (1 − λ_m)·m + λ_m·(j − (σ + φ + α)/3)`, bornée à [−1, 1].
- **Paramètres :** ς (CALIBRÉ), λ_e et λ_m (FIXÉ), w₁..w₃ (FIXÉ).

**Théorie.** Appraisal primaire et secondaire (Lazarus) ; EMA (Marsella & Gratch 2009) simplifié.

*Alternatives écartées :* OCC avec ses 22 types d'émotion (état de l'art) ; EMA complet (plans causaux explicites) ; affect produisant une utilité (D6).

### SM17 — Modulation : profil cognitif effectif [V3]

`EffectiveProfile = ProfileSchedule(âge) × modulation` :

| Paramètre | Modulation | Justification |
|---|---|---|
| H | `H·(1 − μ_H·σ)` | La rareté réduit la bande passante et produit un effet tunnel (Mani et al. 2013) |
| K | `max(1, K·(1 − μ_K·max(σ, f)))` | Charge cognitive |
| ι | `min(1, ι + μ_ι·α)` | La colère favorise l'impulsivité |
| A_k | `A_k·(1 − μ_A·max(0, −m))` | Humeur négative durable → résignation |
| β | `β·(1 − μ_β·σ)` | Le stress accroît le biais pour le présent |
| λ (CPT) | `λ·(1 + μ_λ·φ)` | La peur accroît l'aversion aux pertes |

Les μ sont EXPLORÉS en E4 ; μ_H et μ_K sont prioritaires. **L'affect ne produit aucune utilité** : il ne change que la manière de chercher, jamais ce qui est cherché.

**Boucle B3 testée (E4) :** contrainte → σ ↑ → H et K ↓ → décisions myopes (sous-épargne, abandon d'études, emprunt) → contrainte ↑.

*Alternative écartée :* modulation par commutation de mode (Consumat). Elle produit des seuils discrets, alors qu'on veut un continuum cohérent avec SM1.

### SM18 — Régime dégradé « sphères séparées » [V3]

- **Déclenchement :** stress moyen du chef et du conjoint > σ_crit pendant n_crit mois consécutifs.
- **Effet :** `pooling` du conjoint ramené à π_sep ; le conjoint alloue lui-même sa bourse aux demandes ALIM et EDUC des enfants, avec **son propre moteur SM6** (domaine « allocation », restreint aux enfants) ; le chef alloue le reste.
- **Sortie :** stress moyen < σ_exit pendant n_crit mois.
- **Indicateur :** fréquence et durée des épisodes ; effet sur la scolarisation (P7).

**Théorie.** Lundberg & Pollak (1993).

*Alternative écartée :* scission du ménage (démographie endogène, hors périmètre).

### SM19 — Décision sous risque (CPT) sur quatre décisions binaires [V3]

**Décisions concernées :** emprunter pour du non-vital (G5 pour le chef) · poursuivre ses études ou travailler (aîné) · se soigner à crédit · accepter l'emploi de subsistance ou continuer à chercher.

Pour ces décisions seulement, SM6 ajoute un critère **C_risque**. Chaque option est une loterie à deux issues, `(x₁, p ; x₂, 1 − p)`, en écart de revenu ou de satisfaction projetés par rapport au statu quo. Exemple : diplôme → emploi formel avec probabilité `p_formel(educ)`, DIRECT. Le critère exige `V_CPT(option) ≥ V_CPT(statu quo)`, avec :
- `v(x) = x^α` pour les gains, `−λ(−x)^α` pour les pertes ;
- `w(p) = p^γ / (p^γ + (1 − p)^γ)^(1/γ)` ;
- α = 0,88 ; λ = 2,25 ; γ = 0,61 (FIXÉ, Tversky & Kahneman 1992) ; λ modulé par la peur (SM17).

*Alternative écartée :* CPT comme mode de décision général (D2 de la roadmap : le risque est une sous-routine, pas un mode).

### SM20 — Population de foyers et niveaux cognitifs [V3]

- N foyers initialisés selon §5.2, **sans interaction entre eux** ; exécution parallèle par lots (un processus par lot, graines filles).
- Paramètre global `cognitive_level` ∈ {V1, V2, V3}, qui choisit l'implémentation du moteur appelée derrière l'interface unique de SM6. C'est **la seule raison d'être du polymorphisme**, et elle sert E9 (dégradation cognitive contrôlée).
- Sorties : profils NTA agrégés, Gini des revenus par tête, taux de pauvreté, distribution dette/revenu, scolarisation et réponses aux chocs (P1 à P6, P8 à P10).

---

## Annexe A — Registre des décisions et alternatives écartées

| # | Décision retenue | Alternatives écartées | Raison principale |
|---|---|---|---|
| D-01 | Un seul `PersonAgent` ; le rôle est une étiquette | Sous-classes par membre ; rôle comme clé de comportement | SQ1 ; la maturation l'exige |
| D-02 | **Maturation continue** par ancres interpolées, contenu cognitif persistant | Paliers par stade ; apprentissage par l'expérience ; recréation d'agent par stade | Pas d'artefact à âge fixe sur P1 ; « aucun apprentissage » préservé |
| D-03 | Arrondi stochastique des paramètres entiers | Arrondi déterministe | Supprime les sauts à âge fixe |
| D-04 | Satisficing conjonctif, moteur unique pour tous les domaines | MAUT ; heuristiques par âge ; apprentissage par renforcement | Fiche 1 ; non-compensation |
| D-05 | **Allocation décidée par le chef** via SM6 sur gabarits | Paliers puis poids fixes (gardé en G1 et en bras de E6) ; poids fixes ; optimisation Pareto ; mandataire « mère » | Choix de l'auteur du 15/11 ; réalisme du chef de ménage ; une seule règle de décision |
| D-06 | Ordonnancement en 3 temps, TEMPS 1 synchrone | Asynchrone aléatoire ; action avant allocation | Biais d'ordre ; dépenses non financées |
| D-07 | Revenu acquis à t, encaissé à t+1 | Revenu disponible dans le même pas | Évite l'inversion action/allocation |
| D-08 | Exigences par échelle d'équivalence calibrée sur P3 | Profil NTA de consommation injecté | Circularité |
| D-09 | P3 comparé sur Cf seul | Cf + Cg | Cg est imputé (paramétrage direct, sans décision du foyer) *(Amendement J78 : depuis des sources publiques de 2018, plus du profil CREFAT)* |
| D-10 | P2 : salaires DIRECT, participation endogène | Profil Yl injecté | Circularité |
| D-11 | BDI dégradé, engagement single-minded, intention = ordre des candidats | BDI complet ; blind ; open-minded | Persistance mesurable (E2), coût faible |
| D-12 | Mémoire à activation ACT-R, capacité M | Mémoire illimitée ; ACT-R complet | D5 |
| D-13 | Bibliothèque de 13 plans + replanification | HTN, GOAP ; synthèse de plans | Fiche 2 |
| D-14 | β-δ naïf + plans d'engagement pour la sophistication | Équilibre intrapersonnel complet | Intractable en satisficing |
| D-15 | NTA en mesure seule, deux modules | Règle NTA comme mécanisme | Fiche 3 |
| D-16 | Ledger en partie double, invariants bloquants | Instantanés d'état ; avertissements | Risque R7 |
| D-17 | Affect = modulation continue des paramètres | Utilité affective ; commutation de mode | D6 ; continuum cohérent avec D-02 |
| D-18 | Appraisal simplifié à 5 émotions + humeur | OCC 22 types ; EMA complet | Coût, état de l'art |
| D-19 | CPT sur 4 décisions binaires | CPT général | Le risque est une sous-routine |
| D-20 | Retraite formelle à l'âge légal + pension ; informel par déclin de wc | Ignorer la retraite | Le père atteint 68 ans dans l'horizon |
| D-21 | Transferts entre ménages exogènes (DIRECT) | Les ignorer | Poids des transferts privés reçus au Sénégal ; P4 |
| D-22 | Population tirée de l'EHCVM, compositions réelles | IPF ; copies du foyer stylisé | Microdonnées disponibles ; hétérogénéité |
| D-23 | ⚑ Aucune interaction entre foyers (provisoire) | Réseau de parenté ou tontines minimales | Voir Annexe D |
| D-24 | Cohorte fixe : pas de naissance, de décès ni de départ de l'aîné | Démographie endogène ; départ en V3 | Hors périmètre ; limite discutée au Ch. 9 |
| D-25 | Un seul document ODD balisé par couche | Quatre ODD séparés | Cohérence (Grimm et al. 2020) |
| D-26 | **POM à trois usages** : filtre de conception, comparaison de structures, ensemble de paramétrages acceptables ; patterns à trois niveaux (P8 à P10 ajoutés) ; répartition non figée *(Amendement J52)* | Comparaison aux cibles seule ; calibration sur un point unique ; patterns de population seuls ; répartition figée avec empreinte | Contraindre la structure et pas seulement les paramètres ; rendre visible l'incertitude des paramètres ; choix de l'auteur |

---

## Annexe B — Synthèse critique des documents de travail

Documents confrontés : proposition de sujet · roadmap v2 du 17 septembre · ODD-V0 (entrées tranchées) · gabarits V1 à V3 · le PDF « Description du modèle selon le protocole ODD », qui est vide. Chaque point est soit **intégré** dans ce document, soit marqué ⚑ en Annexe D.

| # | Constat | Où | Traitement |
|---|---|---|---|
| 1 | Le PDF ODD est une page blanche (export Google Docs sans contenu) ; il n'a pas pu être comparé | PDF | Envoyer le bon export si une version existe ailleurs |
| 2 | « 20 ans, insuffisant pour la retraite » est faux : le père atteint 68 ans et la mère 62 ans à t = 240. La seconde bascule du LCD et les transferts ascendants (enfants → parents) sont dans l'horizon | Roadmap D12 | Intégré : SM2 (retraite), P1, P7 |
| 3 | Circularité : la roadmap paramètre directement les profils NTA de consommation (§13.6) **et** calibre sur P3 ; même risque pour P2 | Roadmap §13.6 vs §13.1 | Intégré : D-08, D-09, D-10 |
| 4 | P1 à P3 sont des profils par âge : ils n'existent qu'en population. La population est donc une condition de la **calibration**, pas seulement de la validation | Roadmap §14 | Intégré : §1.3 ; population spécifiée dès ce document (SM20) |
| 5 | La SQ4 promet une émergence « à la Schelling », mais aucune version n'a d'interaction entre foyers : les profils agrégés sont une **agrégation**, pas une émergence | Sujet §7.3 vs roadmap §8 | ⚑ D-23 |
| 6 | « Learning : aucun » tout en adoptant une aspiration adaptative, que Grimm et al. peuvent lire comme un apprentissage | ODD-V0 §4 vs roadmap V2 | Intégré : formulation en §4.1 |
| 7 | Le tableau du sujet décrit l'enfant avec « apprentissage » | Sujet §3 | Remplacé par la maturation (SM1) ; corriger le sujet |
| 8 | Les rôles du sujet (« pourvoyeur », « décideur ») risquent de devenir des clés de comportement, ce qui empêcherait la maturation | Sujet §3 | Intégré : D-01 |
| 9 | « Maman : salaire ou travail non rémunéré » : les NTA standard excluent le travail domestique, ce qui affecte P4 (ratio F/H) | Sujet §3 | ⚑ Annexe D (NTTA) |
| 10 | La santé est une couche du sujet et du V1 de la roadmap, mais absente des entrées tranchées de l'ODD-V0 | ODD-V0 | Intégré : SM3 |
| 11 | Les transferts reçus d'autres ménages sont absents de tous les documents, alors qu'ils comptent beaucoup dans les budgets sénégalais | Tous | Intégré : D-21 |
| 12 | Cohorte fixe sur 20 ans : l'aîné aura 41 ans et l'adolescent 35 ans dans le foyer. C'est plausible en ménage étendu, mais à assumer | ODD-V0 §5 | Limite au Ch. 9 ; D-24 |
| 13 | Le bébé ne peut pas formuler de « demandes priorisées » au sens délibératif | Roadmap TEMPS 1 | Intégré : demande réactive = exigence, sans mandataire |
| 14 | La règle d'imputation NTA suppose un chef unique, discutable pour les ménages polygames ou étendus, que la population EHCVM contiendra | Fiche 3 | Le générique le supporte ; limite au Ch. 9 |
| 15 | Le sujet recommande Agents.jl pour l'échelle ; la roadmap l'écarte (D8) | Sujet §7.1 | Cohérent avec E9 : la question d'échelle devient scientifique |
| 16 | La numérotation du plan du sujet commence à 5 | Sujet §8 | Corriger |
| 17 | Avec l'allocation décidée par le chef, la V1 dépend déjà de la cognition du chef | Choix du 15/11 | Intégré : §4.1, E1 fixe le profil du chef, E6 le compare à G1 |

---

## Annexe C — Architecture logicielle retenue

Architecture de la roadmap (§9), avec six amendements :
1. `ProfileSchedule` remplace `CognitiveProfile`.
2. L'allocation passe par le moteur du chef.
3. La population existe dès la V1 (N ≥ 1).
4. Les flux aléatoires sont séparés.
5. Le polymorphisme porte sur le **niveau cognitif**, pas sur le type de membre.
6. Le Ledger est en partie double.

```
family_abm/
├── config/
│   ├── profile_schedule.yaml        ancres d'âge × paramètres (§2.3)
│   ├── economic_params.yaml         gains, transitions, chocs, crédit, F_house, r_k^ref (TODO_EHCVM interdit au chargement)
│   ├── needs.yaml                   catégories, échelles d'équivalence, φ_sub
│   ├── household.yaml               gabarits G1–G6, critères du chef, pooling, négociation
│   ├── plans.yaml                   catalogue PL1–PL13 (données, pas du code)
│   ├── affect.yaml                  λ, ς, μ, σ_crit [V3]
│   ├── nta_targets/senegal_2011.yaml
│   └── scenarios/*.yaml
├── src/family_abm/
│   ├── rng.py                       SeedSequence → flux nommés (init, labour, health, transfers, cognition, scenario ; techniques : scheduling, invariant_sampling — J42, J50 ; *Amendement J88 : `cognition` → `attention`*)
│   ├── curves.py                    interpolation entre ancres et valeurs par paliers (SM1, SM3, SM4) — J50
│   ├── config.py                    chargement + validation (pydantic, objets immuables)
│   ├── agents/
│   │   ├── person.py                PersonAgent : orchestre son pas, aucune logique métier
│   │   ├── household.py             HouseholdAgent : stocks, étape 0, TEMPS 1 de ses membres
│   │   ├── budget.py                TEMPS 2 et 3 du foyer : décision du chef, exécution, consommation, finance — J55
│   │   └── states.py                Economic · Physical · Needs · Cognitive [V2] · Affective [V3]
│   ├── decision/
│   │   ├── perception.py            SM5 : Percept en lecture seule — J50
│   │   ├── engine.py                interface decide(...) — SEUL point polymorphe (niveau V1/V2/V3)
│   │   ├── satisficing.py           SM6
│   │   ├── domains.py               générateurs de candidats et critères : temps, demande, soins, allocation
│   │   ├── plans.py                 SM9 [V2]
│   │   └── risk.py                  SM19 [V3]
│   ├── cognition/
│   │   ├── maturation.py            SM1
│   │   ├── beliefs.py               SM7 [V2]
│   │   ├── memory.py                SM8 [V2] — service transversal
│   │   ├── appraisal.py             SM16 [V3]
│   │   └── modulation.py            SM17 [V3]
│   ├── economy/
│   │   ├── environment.py           SM2
│   │   ├── health.py                SM3
│   │   ├── needs.py                 SM4
│   │   ├── allocation.py            SM10 : gabarits G1–G6, créances, projection du chef (calcul pur) — J53
│   │   ├── actions.py               SM11
│   │   ├── finance.py               SM12
│   │   └── ledger.py                SM13 — source unique de vérité
│   ├── nta/
│   │   ├── accounts.py              SM14
│   │   ├── imputation.py            SM15 — jamais fusionné avec accounts
│   │   └── invariants.py            I1–I7, exception bloquante
│   ├── model/
│   │   ├── family_model.py          FamilyModel (Mesa 3) : ordonnancement 0 → T1 → T2 → T3
│   │   ├── population.py            SM20 : générateur + exécution par lots
│   │   └── collectors.py            sorties Parquet
│   └── analysis/                    patterns.py · sensitivity.py (SALib) · figures.py
├── odd/ODD_modele_famille_SMA.md    ce document, versionné avec le code
├── tests/                           invariants · identités NTA · reproductibilité · maturation (pas de saut à âge fixe) · moteur (K = 1 ⇒ réactif)
└── experiments/                     E1 … E9, scénarios
```

**Pas de temps Mesa 3** (sans scheduler, qui n'existe plus en Mesa 3) :

```python
def step(self):
    self.environment.advance()                      # étape 0 : âge, maturation, chocs, encaissements
    self.persons.do("perceive_and_demand")          # TEMPS 1, synchrone sur l'état figé de t-1
    self.households.do("arbitrate")                 # TEMPS 2 : le chef décide, le foyer exécute
    self.persons.shuffle_do("act")                  # TEMPS 3
    self.households.do("close_step")                # finance, Ledger, invariants
    self.nta.record(self.ledger, self.steps)        # SM14 + SM15
    self.datacollector.collect(self)
```

**Règles de survie** (inchangées) : le moteur s'exécute sans API, sans interface et sans base de données ; pas de FastAPI ni de React avant que le modèle soit validé ; tout paramètre vit dans `config/`, aucun nombre en dur.

**Consigne pour Claude Code.** Implémenter couche par couche, dans l'ordre des balises ; aucun sous-modèle sans sa section ici ; à chaque divergence entre code et ODD, corriger l'ODD **dans le même commit**.

---

## Annexe D — ⚑ Décisions encore ouvertes

| # | Question | Proposition par défaut | Ce que ça change |
|---|---|---|---|
| Q-A | **Émergence (D-23)** : ajouter une interaction minimale entre foyers (réseau de parenté transférant en cas de choc, ou tontine) ? | Sans interaction, et reformuler la SQ4 en « quels phénomènes **apparaissent à l'agrégation** » | Avec interaction, la SQ4 devient défendable telle qu'écrite, mais il faut un sous-modèle de plus |
| Q-B | Travail domestique de la mère (NTTA) | Hors NTA standard ; NTTA en analyse complémentaire | Définition de P4 (ratio F/H) |
| Q-C | Sexes de l'aîné, de l'adolescent, de l'enfant et du bébé | M, F, M, F | P4 et équation de gains |
| Q-D | Secteur et statut à t = 0 du père et de la mère | Informel, occupés | Retraite et pension, sécurité d'emploi |
| Q-E | Ordre de priorité des critères du chef (C1 à C5) | Vital > scolarisation > dette > propres besoins > coussin | Résultat de E6 |
| Q-F | Tolérances d'acceptation des patterns | ± 2 ans sur les bascules ; distance quadratique ≤ 0,15 ; P8 à P10 sur le signe et l'ordre | Verdicts de calibration et de validation |
| Q-G | Travail des enfants de moins de 15 ans non scolarisés | Exclu | Scolarisation, P7 |
| Q-H | ~~Mois de rentrée scolaire~~ — **tranché** (J87) | Octobre ; décision du chef en septembre | Calendrier des décisions d'inscription |
| Q-I | ~~Vitesses d'aspiration asymétriques~~ — **tranché** (J41) : pas asymétriques `pas_baisse`, `pas_hausse`, après `k_echecs = 3` échecs (Simon 1955) | — | B2 |
| Q-J | Répartition des patterns non figée (J52) : la refiger avant la première campagne de calibration ? | Recommandé : la figer et la dater au lancement de la calibration, pour qu'aucun pattern ne change de rôle après avoir vu des résultats | Crédibilité de la séparation calibration / validation devant le jury |
| Q-K | Fréquence des chocs de santé (J5, J38 (5)) : la morbidité déclarée par l'EHCVM (23,5 % sur 30 jours), prise comme `p_sick(a)`, rendrait un épisode coûteux 4 à 12 fois trop fréquent | Morbidité déclarée comme borne supérieure ; probabilité d'épisode fondée sur le recours aux soins payants déclaré | SM2, SM3 ; P6, P9 |
| Q-L | ~~Convention de la TVA dans les NTA~~ — **tranché** (J78) : consommation hors taxes sur les produits, TVA en transfert public sortant, conforme au manuel ONU 2013 (pp. 76–78, 91, 93). ⚑ Reste ouvert : la base de prix des profils CREFAT 2011, qui décide si P3 se compare à `Cf` ou à `Cf_payé` | À demander au CREFAT (rapport méthodologique) avant la calibration | SM14 ; P3 |
| Q-N | Cohérence des valeurs provisoires (J54 (3)) : revenu mis en commun du foyer stylisé 108 618 FCFA/mois, dépense de référence 350 110 FCFA/mois dont `F_house` 69 725 ; déficit structurel dès t = 0 | Reprendre ensemble l'équation de gains, `r_k^ref` et `F_house` avec les données EHCVM ou la calibration, sans ajustement à la main | SM2, SM4, SM10 ; P3, P6 |
| Q-M | Paramètres cognitifs de la V2 (J41, J43) : β avant 12 ans ; R avant 6 ans ; arrondi de M qui peut évincer des épisodes ; seuil d'un résultat « particulièrement satisfaisant » | À trancher avant la V2, chacun justifié par la littérature sur le développement | SM1, SM6, SM7, SM8 ; E2, E3 |

*Fin du document — ODD du modèle, version 1.0, 15 novembre 2026.*
