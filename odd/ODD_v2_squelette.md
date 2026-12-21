# ODD v2 — La cellule familiale comme système multi-agents génératif × NTA

**Modèle : version 2 — squelette (ticket T-102), non adopté**
Squelette du 18 décembre 2026 · Protocole ODD (Grimm et al. 2020) pour le monde, extension ODD+D (Müller et al. 2013) pour la décision, extension ODD+LLM (Downes, Milletich & Hirst 2026) pour l'inférence
Auteur du modèle : Cheikh Ahmadou Tidiani TOP — Master 2 MSDA, IIA, Université Iba Der Thiam de Thiès
Références de conception : rapport de pré-soutenance n° 2 (5 décembre 2026) ; feuille de route v3 (`roadmap-memoire-implementation-validation.md`) ; journal `docs/DECISIONS.md` J56 à J64

---

## 0. Mode d'emploi du document

### 0.1 Statut

Ce document est un **squelette** : il fixe le plan de l'ODD v2, reprend ce qui est déjà décidé et marque ce qui reste à rédiger. Tant qu'il n'est pas adopté par l'auteur, l'ordre de priorité est celui de `CLAUDE.md` : feuille de route v3 (architecture) > ODD v1.0 `odd/ODD_modele_famille_SMA.md` (monde) > `docs/DECISIONS.md` > `specs/`. Une fois adopté, il devient la seule référence du modèle, et l'ODD v1.0 passe dans `odd/archive/`.

**Critère de sortie** (repris du rapport n° 2) : un lecteur extérieur doit pouvoir réimplémenter le monde et l'échafaudage sans lire le code, et vérifier qu'un autre modèle de langage reproduit la fiche comportementale.

### 0.2 Conventions

Les conventions de l'ODD v1.0 (§0) sont reprises : **Choix** / *Alternatives écartées*, ⚑ **À TRANCHER**, **[À VÉRIFIER]**, traitements FIXÉ · DIRECT · CALIBRÉ · EXPLORÉ, amendements *(Amendement Jnn)*. S'y ajoutent les marques de statut des sections :

| Marque | Sens |
|---|---|
| **[Repris v1.0 §x]** | Le texte de l'ODD v1.0 s'applique tel quel ; il sera recopié à l'adoption |
| **[Proposé]** | Contenu tiré du rapport n° 2 ou de la feuille de route v3, à valider par l'auteur |
| **[À RÉDIGER — phase n]** | Section vide ; à écrire avant le code de la phase indiquée (règle dure 9) |

Un document unique, balisé par couche : **monde** (ODD), **esprits** (ODD+D), **inférence** (ODD+LLM), **population** et **témoin**. *(D-25 étendue, J63.)*

### 0.3 Correspondance des sous-modèles v1.0 → v2

| v2 | Sous-modèle v2 | Couche | Origine v1.0 | Statut |
|---|---|---|---|---|
| SM1 | Vieillissement et profils d'échafaudage | Monde | SM1 (maturation) | Vieillissement repris ; échafaudage [À RÉDIGER — phase 2] (Q12) |
| SM2 | Environnement : emploi, chocs, prix, transferts publics | Monde | SM2 | [Repris v1.0 SM2] |
| SM3 | Santé et capacité de travail | Monde | SM3 | [Repris v1.0 SM3] |
| SM4 | Besoins, exigences, satisfaction | Monde | SM4 | [Repris v1.0 SM4] |
| SM5 | Perception filtrée par l'âge et le statut | Monde | SM5 | [Repris v1.0 SM5] |
| SM6 | Exécution des actions et des plans, refus motivés, déclencheurs | Monde | SM11 ; exécution du gabarit de SM10 | Langage d'actions [Proposé ; (1), (2), (4) validés] (J67, J68) ; exécution et refus [Proposé] (J69) ; plans et déclencheurs [Proposé ; régime, échéance et part servie tranchés] (J71) |
| SM7 | Institutions du foyer (quatre règles) | Monde | SM10 (décision du chef), SM18 (sphères séparées) | [À RÉDIGER — phase 4] (Q4) |
| SM8 | Parenté, entraide, tontines | Monde | — (D-23, rouverte) | [À RÉDIGER — phase 7] (Q5) |
| SM9 | Épargne, actifs, dette | Monde | SM12 | [Repris v1.0 SM12] |
| SM10 | Ledger et invariants | Monde | SM13 | [Repris v1.0 SM13] ; invariants entre foyers [À RÉDIGER — phase 7] |
| SM11 | NTA, comptes observés (transferts comportementaux) | Monde | SM14 | [Repris v1.0 SM14] (J49) |
| SM12 | NTA, imputation (règle du manuel) | Monde | SM15 | [Repris v1.0 SM15] |
| SM13 | Esprit générique et cycle cognitif | Esprits | SM6–SM7 (remplacés) | Interface de la phase 1 [Proposé] (J70) ; cycle [À RÉDIGER — phase 2] |
| SM14 | Mémoire et réflexion | Esprits | SM8 (remplacé) | [À RÉDIGER — phase 5] |
| SM15 | Appraisal | Esprits | SM16 (remplacé), SM17 (abandonné pour `LLMMind`) | [À RÉDIGER — phase 5] |
| SM16 | Délibération et plans compilés | Esprits | SM9 (remplacé) | Format de la phase 1 [Proposé] (J71) ; délibération de `LLMMind` [À RÉDIGER — phase 2] |
| SM17 | Négociation du foyer | Esprits | SM10 [V2] (poids de négociation) | [À RÉDIGER — phase 4] |
| SM18 | Inférence : prompts, client, validation des sorties, reprise et repli, journal | Inférence | — | [À RÉDIGER — phase 2] |
| SM19 | Population de foyers EHCVM | Population | SM20 (population) | [Repris v1.0 SM20, §5.2] ; personas [À RÉDIGER — phase 7] |
| SM20 | Ajustement fin du modèle de langage (optionnel) | Population | — | [À RÉDIGER — phase 8] |
| SM21 | Esprit à règles témoin `RuleMind` | Témoin | SM6 (satisficing), SM10 (choix du gabarit) ; SM7–SM9, SM16–SM19 non implémentés | [Proposé] (J57, J67, J70) |

Le sous-modèle SM17 de la v1.0 (modulation du profil cognitif par l'affect) n'a pas d'équivalent pour `LLMMind` : l'appraisal est produit et stocké par l'esprit, et le monde ne le lit pas (règle dure 7, D-17 remplacée).

---

## 1. Purpose and patterns

### 1.1 Question à laquelle le modèle répond [Proposé]

> Comment une architecture multi-agents dont les décisions sont produites par des modèles de langage, dans un monde comptable déterministe, produit-elle des flux économiques dont la mesure NTA reproduit les signatures par âge observées ? Et comment la négociation familiale et l'entraide entre foyers façonnent-elles ces flux ?

**Type de modèle.** Modèle de compréhension et de mesure, pas de prévision : aucune trajectoire simulée n'est présentée comme une projection du Sénégal réel. Le modèle de langage est traité comme un **instrument**, caractérisé par une fiche comportementale (§1.4), et chaque résultat se lit contre le témoin satisficing, à conditions initiales et chocs identiques (J57).

### 1.2 Sous-questions du mémoire [Proposé]

| Sous-question | Élément du modèle qui y répond | Sous-modèles |
|---|---|---|
| **SQ1** (reformulée) — « Quelle architecture d'agent générique, dont la décision est produite par un modèle de langage, permet de représenter des membres aussi différents qu'un bébé et un adulte par le seul paramétrage de son échafaudage cognitif, et dans quelle mesure ce paramétrage produit-il la gradation cognitive attendue ? » | Un seul `PersonAgent`, un seul esprit générique, un profil d'échafaudage par âge ; la gradation réactif → délibératif est une **hypothèse testée** (phase 6), plus une propriété garantie par construction | SM1, SM5, SM13, SM16 |
| **SQ2** (précisée) — Articuler le « dur » et le « mou » | Le dur est calculé par le monde ; le mou est généré dans un schéma (BDI, satisficing, appraisal comme grammaire de sortie) ; ils se rencontrent à l'interface actions / observations | SM6, SM13–SM17 |
| **SQ3** — Réinterpréter les NTA à l'échelle du foyer | Ledger et couche NTA à deux modules, identités vérifiées à chaque pas ; transferts intra-foyer issus de la négociation | SM9–SM12, SM7, SM17 |
| **SQ4** (précisée) — Phénomènes au passage à la population | Émergence par interaction entre foyers reliés (parenté, entraide, tontines) — réponse à la question Q1 du rapport n° 1 | SM8, SM19 |

⚑ La formulation exacte de SQ2 et SQ4 est à reprendre du mémoire.

### 1.3 Patterns [Proposé — répartition à valider (Q10)]

| # | Pattern | Niveau | Rôle |
|---|---|---|---|
| P1 | Âges de bascule et forme du déficit du cycle de vie par âge | Population | Calibration |
| P2 | Profil du revenu du travail par âge | Population | Calibration |
| P3 | Profil de la consommation privée par âge | Population | Calibration |
| P4 | Transferts privés par âge ; ratio de revenu femmes/hommes | Population | Validation |
| P5 | Distribution du ratio dette/revenu entre foyers | Population | Validation |
| P6 | Reste-à-vivre et pauvreté | Foyer / population | Validation |
| P7 | Trajectoires intergénérationnelles | Foyer | Exploratoire, jamais une cible |
| P8 | Scolarisation des 6–15 ans selon le niveau de vie et les chocs | Foyer | Validation |
| P9 | Hiérarchie des réponses d'un foyer à un choc | Foyer | Validation |
| P10 | Scolarisation par âge et sexe, âge de sortie de l'école | Individu | Validation |
| P11 | Stratégies d'adaptation déclarées face à un choc, sur les ménages réservés de l'EHCVM | Ménage | Validation |

Les règles de comparaison de l'ODD v1.0 (§1.3 : grandeurs sans unité, P1 qualitatif sur un seul foyer, trois niveaux d'organisation) restent en vigueur. **Sens de « calibrer ».** Sans paramètres comportementaux au sens classique, calibrer désigne le choix des personas, des hypothèses actives et, le cas échéant, l'ajustement fin du modèle de langage (Q7). **Séparation.** Aucun pattern de validation n'entre dans une fonction de perte, ni dans le choix des personas, des hypothèses ou des prompts ; prompts et hypothèses actives sont gelés et datés avant tout run de validation (règle dure 11). Une hypothèse dont le comportement décrit porte sur un pattern de validation le déclare dans le registre (champ `patterns`, J64 (3), J65) et est rapportée avec et sans elle.

### 1.4 Usage des patterns et fiche comportementale [À RÉDIGER — phase 6]

Reprend les trois usages du POM de l'ODD v1.0 (§1.4 : filtre de conception, comparaison de structures, ensemble acceptable), avec le tableau sous-modèle → patterns réécrit pour SM1–SM21. Ajoute la **fiche comportementale** du modèle de langage : banc fixe de situations contrôlées (un facteur varié à la fois), répétitions et reformulations, surfaces de réponse, seuils de bascule, variabilité, sensibilité aux formulations ; même banc pour `RuleMind`.

**Bras de la comparaison M2 (`LLMMind` / `RuleMind`)** *(J82 (D1) ; T-125, J85)*. Trois bras du domaine `allocation`, réglés par deux clés de configuration que `LLMMind` lira en phase 2, sans effet sur le témoin :

| Bras | `household.allocation.choice_set` | `situation.outlooks` | Ce que `LLMMind` reçoit et peut choisir dans l'allocation | Usage |
|---|---|---|---|---|
| A | `reference` | `true` | les options de référence et leurs projections ; il en choisit une, et chaque membre reçoit le niveau qu'il a demandé, comme chez le témoin ⚑ | identification : mêmes options et mêmes projections que le témoin, sur le banc de situations |
| B | `free` | `true` | les projections des options de référence, pour information ; il compose une structure libre (SM6.1) | agent principal du mémoire (J67) |
| C | `free` | `false` | la liste des options de référence sans leurs projections ⚑ ; il compose une structure libre | ablation : ce que changent les projections |

La quatrième combinaison (`reference`, `false`) n'est pas un bras du protocole : choisir parmi des options imposées sans leurs conséquences ne répond à aucune des deux questions, l'identification (A) et l'ablation (C). Elle est refusée au chargement de la configuration. Le témoin choisit toujours parmi les options de référence, avec leurs projections : elles restent donc dans la situation dans les trois bras, et c'est le constructeur de prompts (SM18) qui les omet dans le bras C.

Conditions de lecture des bras (⚑ : détails proposés, à valider avant les gabarits de prompts, J85 (5)) :

- **A et le témoin.** Depuis T-124, les deux esprits reçoivent la liste que le monde tire parmi les quatorze options de référence, par la même règle et les mêmes tirages (K = 5 pour un adulte, statu quo en tête ; SM13, J88). A n'identifie pas pour autant le seul mécanisme de choix : le témoin exploite l'ordre de la liste (arrêt au premier candidat qui passe ses critères, statu quo aux ex aequo), ce que `LLMMind` ne fait que selon le gabarit et sa sensibilité à la position (⚑ J88 (a)) ; les préférences du témoin n'ont pas d'équivalent explicite chez `LLMMind` (SM13) ; en A, les niveaux accordés ne sont pas contrôlés contre la liste (⚑ J88 (c)).
- **A contre B.** Deux libertés changent à la fois, la structure et les niveaux accordés. En B, l'action composée n'a pas de projection propre, sauf si elle reprend une option de référence. L'écart entre A et B mêle donc ces effets.
- **B contre C.** Les grandeurs remises sont celles que lisent les critères C1 à C5 du témoin. En B, elles informent `LLMMind` et cadrent aussi son attention sur ces critères ; l'écart entre B et C mêle l'information et ce cadrage.
- **Inscription.** La part couverte dépend de l'allocation que chaque chef vient de choisir : dès que les allocations de deux esprits diffèrent, leurs menus d'inscription aussi. L'écart d'inscription mêle alors l'écart d'allocation et l'écart de règle ; le banc de situations, à menu égal, isole le second (J87 (b)).
- **Mesure de l'accord.** L'accord entre deux esprits se mesure sur le plan exécuté (montants, emprunt, service de la dette) ou par classe d'options équivalentes, non sur l'identifiant : des options différentes ont souvent les mêmes grandeurs (J85 (7)).
- **Liste présentée** *(J88 ; revue `methodologiste-validation`)*. Elle est la même à état égal, sur le banc de situations ; dans deux runs appariés, elle diverge dès que les statu quo ou les options ouvertes divergent, et seules la règle et les tirages restent communs. Elle reprend la théorie de l'attention du témoin (v1.0 SM6 : statu quo en tête, impulsivité, recherche bornée) : M2 compare les deux esprits dans ce cadre, non en dehors. ι et K agissent sur le témoin par la composition de la liste et par l'ordre d'examen ; sur `LLMMind`, à coup sûr par la seule composition, quand K est inférieur au catalogue (⚑ J88 (k)).
- **Demande.** `LLMMind` peut choisir deux niveaux différents parmi les niveaux présentés, le témoin un seul (J67 (2)) ; un statu quo de deux niveaux sort de l'espace d'action du témoin, y compris comme repli (⚑ J88 (f)).
- **Information non lue par le témoin.** Les déclencheurs, le plan en vigueur, les conditions financières, la part des frais couverte élève par élève (`schooling_by_member`) et l'état des membres (dans l'allocation, la maladie, la gravité, le statut et la part servie de chacun ; dans les soins, le statut et la part servie du malade ; SM5, J89) sont remis aux deux esprits, mais le témoin ne les lit pas : il ne réagit à la maladie d'un membre qu'à travers les projections (part vitale, C1), et à son statut qu'à travers le revenu mis en commun. Les scénarios de maladie et de chômage (M17) y sont exposés ; les patterns concernés restent à désigner avec `methodologiste-validation` (⚑ J89 (b)) ; la dernière touche P8 (⚑ J88 (k)).
- **Aléa.** Le témoin est déterministe une fois la liste donnée ; `LLMMind` ajoute l'échantillonnage du modèle. Les nombres aléatoires communs valent pour la liste, non pour les échéances en `on_trigger` (⚑ J80 (e)) ; la graine d'inférence serait à dériver par délibération, comme la liste (⚑ J88 (m)).

---

## 2. Entities, state variables, and scales

### 2.1 Entités [Proposé]

| Entité | Variables (résumé) | Couche |
|---|---|---|
| `PersonAgent` (personne) | Âge en mois, sexe, statut, éducation, santé, revenu du travail, consommation et satisfaction par besoin | Monde |
| Esprit (`Mind`) | Persona figée ; il reçoit l'horizon H dans chaque situation, le monde appliquant les autres bornes de l'échafaudage (§2.4 ; J88) ; croyances, désirs, intentions ; mémoire et leçons ; dernier appraisal ; plan courant. **Pas d'esprit pour le bébé** : ses besoins sont lus par un parent | Esprits |
| `HouseholdAgent` (foyer) | Trésorerie, actifs, dette, règle institutionnelle, poids de négociation | Monde |
| Réseau | Liens de parenté entre foyers, tontines, historique des demandes d'aide | Monde (phase 7) |
| Environnement (`FamilyModel`) | Salaires, emploi, chocs de santé, prix, transferts publics, scénarios | Monde |
| `Ledger` | Journal en partie double de tout mouvement de valeur | Monde |

Le rôle (père, mère…) reste une étiquette d'initialisation et d'observation, jamais une clé de comportement, ni dans le monde ni dans l'esprit (règle dure 1). Un esprit est rattaché à une personne ; il n'est pas un agent Mesa distinct ⚑ (à confirmer en phase 2).

### 2.2 Variables d'état de `PersonAgent` [Repris v1.0 §2.2, amendé]

Variables économiques, physiques et de satisfaction de l'ODD v1.0 §2.2. Les variables cognitives et affectives de la v1.0 (`last_choice`, `aspiration`, `beliefs`, `desires`, `intention`, `memory`, `emotions`, `mood`) quittent la personne : elles appartiennent à l'esprit (§2.3) ; celles que le témoin garde sont décrites en SM21. La personne porte son esprit (`mind`), dont l'orchestrateur n'appelle que `deliberate()` (SM13) ; le monde ne lit rien de son état (règle dure 7). *(Amendement J70.)*

Deux variables de scolarité s'ajoutent à celles de la v1.0 (`enrolled`, `educ_years`) *(Amendement J87, T-108)* : `attended_months`, nombre de mois d'inscription depuis la dernière rentrée (0 à 12), et `next_enrollment`, décision du chef pour la rentrée suivante, vide en dehors de l'intervalle entre la décision et la rentrée. À chaque pas, un membre est inscrit si et seulement si son statut est élève, étudiant ou étudiant-travailleur.

### 2.3 Variables d'état de l'esprit [À RÉDIGER — phase 2]

Persona (identité observée, normes et hypothèses actives, consigne cognitive), état BDI (croyances, désirs, intentions), mémoire épisodique et leçons de réflexion (phase 5), dernier appraisal (phase 5), plan courant (SM16). Le monde ne lit aucune de ces variables (règle dure 7). L'horizon H n'en fait pas partie : l'esprit le reçoit dans chaque situation, et le monde applique les autres bornes de l'échafaudage (§2.4 ; J88).

### 2.4 Profil d'échafaudage par âge [À RÉDIGER — phase 2 ; valeurs : Q12]

Remplace le calendrier de maturation de l'ODD v1.0 §2.3 (D-02 conservée : ancres interpolées, contenu cognitif persistant). Paramètres annoncés par la feuille de route v3 : perception, taille de la mémoire, actions possibles, profondeur de délibération (nombre d'options examinées, horizon en mois), fréquence de réflexion ; la température tirée de l'impulsivité est abandonnée : la température de `LLMMind` est fixée par run et ne représente pas l'impulsivité (décision D2 de l'auteur, J82 (2)). La période de reconsidération R (ancres de la v1.0 §2.3) est active dès la V1 : elle fixe l'échéance des plans en régime `on_trigger` (SM6.3) *(Amendement J71)*. **Maturation de l'échafaudage, pas de la persona** : la persona ne change pas avec l'âge ; ce sont les bornes de l'esprit qui changent. ⚑ Chaque valeur est à trancher avant la construction des esprits, avec une justification tirée de la littérature sur le développement (Q12) ; l'arrondi des paramètres entiers est à revoir (D-03, J63). **A₀ n'est pas un paramètre d'échafaudage** : il ne sert qu'à l'initialisation des aspirations du témoin et n'est jamais remis aux esprits ; la liste des paramètres d'échafaudage est explicite (`SCAFFOLD_PARAMETERS`, `config/schemas.py`) *(Amendement J72 (5), T-117)*. 

**Classement et application par le monde** *(décision D2 de l'auteur, J82 (2) ; T-124, J88 (11), (15))*. Le calendrier de la v1.0 (`config/profile_schedule.yaml`) porte trois sortes de paramètres, classés explicitement dans `config/schemas.py` : l'**échafaudage**, le même pour les deux esprits, K (`max_alternatives`), H (`planning_horizon`), ι (`impulsivity`), M (`memory_capacity`) et R (`reconsideration_period`) (`SCAFFOLD_PARAMETERS`) ; les **préférences du témoin**, que seul `RuleMind` lit, θ_ret (`restraint`), β, δ et ς (`WITNESS_PREFERENCES`) ; l'**initialisation**, A₀. K, H, ι, θ_ret et A₀ doivent être actifs dès la v1 (contrôle au chargement). Le monde applique l'échafaudage : K et ι bornent la liste d'options qu'il présente à chaque délibération (SM13), R fixe l'échéance des plans (SM6.3), H est l'horizon des projections de l'allocation ; M bornera la mémoire de l'esprit (phase 5), par une voie à définir : le monde ne lit pas la mémoire (règle dure 7), et M passera donc par la situation ou par la construction de l'esprit (⚑ J88 (j)). En phase 1, aucune situation ne porte le profil : elle ne porte que l'horizon H. *Alternative écartée :* remettre le profil entier, où K et ι compteraient deux fois. La retenue reste dans le calendrier, interpolée par âge comme les paramètres d'échafaudage, mais c'est une préférence : `LLMMind` n'en a pas d'équivalent explicite. Une partie du gradient d'âge du témoin vient donc d'une préférence, non de l'échafaudage : le test de gradation de M1 devra fixer θ_ret ou le rapporter (⚑ J88 (i)). **Critère des catégories** *(proposé, revue `methodologiste-validation` ; J88 (15))* : *échafaudage*, borne indexée par l'âge du délibérant, appliquée par le monde de la même façon aux deux esprits ; *présentation commune*, règle ou constante de mise en forme de la situation, non indexée par l'âge, appliquée par le monde aux deux esprits, sans rôle dans l'exécution ; *fait du monde*, grandeur d'un calcul de l'exécuteur, de l'allocation ou de la finance ; *préférence du témoin*, grandeur de ses seuls critères ; *initialisation*, A₀. ⚑ Les filtres de perception (`perception`) et l'adaptation des aspirations (`aspiration_adaptation`, V2) ne sont pas classés ; ι garde sa provenance (Steinberg), qui fonde sa forme par âge et non la probabilité que le monde présente tôt l'option la plus gratifiante (J88 (l)).

### 2.5 Variables d'état de `HouseholdAgent` [Repris v1.0 §2.4, amendé]

Variables de l'ODD v1.0 §2.4, plus la **règle institutionnelle** du foyer (SM7) et les poids de négociation (SM17). `last_template` et `alloc_log` quittent le foyer : la trace de chacune des décisions du chef part dans le collecteur de traces (SM13, SM21) *(Amendement J70 ; J76)* ; son statu quo, tenu par l'esprit témoin de T-113 à T-124, revient au foyer sous la forme de la dernière action exécutée (ci-dessous ; J88). Le foyer tient les **plans en vigueur** de ses membres, un par membre et par domaine : le plan émis, son pas d'adoption, son échéance, son contexte et les déclencheurs qui l'ont fait délibérer (SM6.3). C'est la copie, côté monde, de ce que l'esprit a émis, et non un état de l'esprit. *(Amendement J71.)* Le foyer tient enfin la **dernière action exécutée** de chaque domaine, par membre concerné (`last_actions`), mise à jour après chaque exécution, d'un plan délibéré comme d'un plan en vigueur : pour la demande, les soins et l'allocation, c'est le statu quo que le monde place en tête de la liste présentée ; pour l'usage du temps et l'inscription, le statu quo est l'état du membre (SM13). *(Amendement J88.)*

### 2.6 Réseau entre foyers [À RÉDIGER — phase 7] (Q5)

### 2.7 Variables globales de l'environnement [Repris v1.0 §2.5]

### 2.8 Échelles [Repris v1.0 §2.6]

Pas mensuel ; 240 pas (20 ans) ; FCFA constants de 2021 ; pas d'espace.

---

## 3. Process overview and scheduling

### 3.1 Déroulé d'un pas de temps t [Proposé — détail à rédiger en phase 1]

Repris du rapport n° 2 (§3) ; la position exacte de chaque étape face aux TEMPS 0 à 3 de l'ODD v1.0 reste à écrire (D-06 rouverte) :

```
MONDE        vieillissement, mise à jour des profils d'échafaudage (SM1), rentrée scolaire
             (une fois par an, SM1 ; J87), chocs (SM2–SM3), encaissement des revenus
             de t−1, perception (SM5)
DÉCLENCHEURS le monde repère les déclencheurs de délibération de chaque domaine, juste avant
             la décision (TEMPS 1.5 pour l'usage du temps, la demande et les soins, TEMPS 2 pour l'allocation et l'inscription) ; sans
             déclencheur, le plan en vigueur s'applique (SM6.3, SM16 ; J71)
ESPRITS      usage du temps, demande, puis soins (TEMPS 1.5), allocation (TEMPS 2) (J79, J80) ;
             le mois qui précède la rentrée, inscriptions (fin du TEMPS 2 ; J87) ;
             chaque sous-phase en trois temps, tous foyers confondus : détection, résolution,
             adoption après acceptation (SM6.3 ; T-128, J84) ;
             un lot par sous-phase, jusqu'à quatre par mois, cinq le mois qui précède la
             rentrée, envoyé à l'inférence (SM18) ;
             tours de négociation d'un même foyer séquentiels (SM17, SM7)
ACTIONS      exécution des actions et des plans, refus motivés (SM6), écritures du Ledger
CLÔTURE      invariants (SM10), couche NTA (SM11, SM12), mémoire (SM14)
```

**Règle fermée maintenue** : aucun agent ne consomme avant la décision d'allocation du foyer.

**Année scolaire** *(J87, T-108)*. Le pas 0 est un mois de janvier (`start_month`) : une année simulée est une année civile. La rentrée a lieu en octobre (`economic_params.schooling.opening_month` ; Q-H), donc aux pas 9, 21, 33, etc. Le chef décide des inscriptions à la fin du TEMPS 2 de septembre, une fois l'allocation exécutée ; la décision prend effet à l'étape 0.1 d'octobre, avant la perception (choix de l'auteur, J87 (2)). **Écart d'un mois avec la v1.0**, qui plaçait la décision à l'étape 2.4 du mois de rentrée, dans le gabarit : le mois de la rentrée, la perception, l'usage du temps, la demande et l'allocation se font ainsi tous sur le nouveau statut. Le pas 0 n'est jamais une rentrée : l'état initial vaut inscription pour l'année en cours, et un membre inscrit à t = 0 l'est depuis trois mois. Une configuration dont un élève ou un étudiant n'a pas, à t = 0, les années validées de son statut (seuil `higher_education_years`) est refusée au chargement.

### 3.2 Simultané, séquentiel, par lots [À RÉDIGER — phase 2]

Ordonnancement par lots : collecte des délibérations d'une sous-phase, résolution groupée, application ; soit jusqu'à quatre lots successifs par mois (cinq le mois qui précède la rentrée, J87), puisque chaque sous-phase dépend de la précédente. L'ordre de résolution d'un lot ne doit pas changer la trajectoire (graine par requête, rejeu). Depuis T-128, chaque sous-phase de décision forme un lot (SM6.3, cycle de délibération) : le résolveur de la phase 1 le résout requête par requête ; l'envoi groupé à l'inférence viendra avec T-123 ⚑ (J84 (5)).

### 3.3 Convention temporelle des revenus [Repris v1.0 §3.3]

### 3.4 Les quatre boucles de rétroaction [Proposé]

| Boucle | Chemin |
|---|---|
| **B1 économique** | action → revenus et dette → négociation |
| **B2 cognitive** | résultat → mémoire → réflexion → plan |
| **B3 affective** | contrainte → appraisal → délibération plus courte → contrainte |
| **B4 sociale** | refus d'aide → mémoire du foyer sollicité → réciprocité future |

---

## 4. Design concepts

### 4.1 Les onze concepts [Proposé]

| Concept | Dans ce modèle |
|---|---|
| Principes | Cycle de vie économique (NTA) · agents de langage (CoALA, Sumers et al. 2024) · BDI, satisficing et appraisal comme structure de sortie · ménage non unitaire |
| Émergence | LCD par membre, transferts intra et inter-foyers, dette, scolarisation, pouvoir de négociation |
| Adaptation | Actions, plans, négociation, demandes et réponses d'aide |
| Objectifs | Formulés par l'esprit, sous des seuils d'aspiration déclarés |
| Apprentissage | Leçons tirées par réflexion périodique ; poids du modèle inchangés pendant la simulation. ⚑ Au sens d'ODD, apprentissage individuel, ce que l'ODD v1.0 excluait (Q11) |
| Prédiction | Anticipations formulées par l'esprit sur un horizon borné par l'âge |
| Perception | Filtrée par l'âge et le statut (SM5) |
| Interaction | Messages typés dans le foyer ; demandes d'aide et tontines entre foyers |
| Stochasticité | Chocs par flux aléatoires séparés (ODD v1.0 §4.1, conservé) ; liste d'options présentée à chaque délibération, tirée par le monde dans le flux `attention` du délibérant, par un générateur propre à la délibération (SM13 ; J88) ; échantillonnage du modèle de langage avec une graine par requête, tirée du flux `inference`, et un journal rejouable (règle dure 8) |
| Collectifs | Foyer, tontines et réseau de parenté, imposés à l'initialisation |
| Observation | Variables d'état, Ledger, NTA ; pour chaque décision : trace de l'esprit, prompt, réponse, plan et messages (tables `mind_traces`, `llm_calls`, `plans`, `messages`, `memories` ; `mind_traces` et `plans` depuis T-115). Depuis T-118, chaque run écrit `run.json` (métadonnées de `specs/04` §2.1, `git_dirty`, esprit, régime de délibération, durée du run par pas complet, lignes écrites par table, compte des consultations par domaine : délibérations, plans appliqués sans délibération, déclencheurs détectés par type) et les tables `ledger`, `events` et `nta_*`. `output.collect.decisions` règle `mind_traces` et `plans` : tous les foyers (`all`), les N premiers de la cohorte (`sample`), aucun (`none`) ; le compte des consultations porte toujours sur tous. `output.collect.situations` ajoute à `mind_traces` la situation de chaque délibération (SM13, T-127, J86). Un run arrêté par une violation d'invariant est rapporté `failed` (J34) ; ses tables gardent ce qui a été collecté, pas fautif compris, et ses profils NTA portent sur les pas faits. Les variables d'état (`person_steps`, `household_steps`) ne sont pas encore écrites ⚑ (J83) |

### 4.2 ODD+D — les six questions sur la décision [À RÉDIGER — phase 2]

| Question | Réponse (ébauche, à rédiger) |
|---|---|
| Quelle théorie de la décision ? | Politique générée par un modèle de langage conditionné par une persona, une situation et des hypothèses déclarées, dans un schéma de sortie BDI ; comparée à un satisficing explicite (SM21). Cette réponse est la moins déterminée de l'ODD, et l'écrire ainsi |
| Quelle rationalité ? | ⚑ Rationalité limitée en partie imposée par le monde, la même pour les deux esprits : liste de K options, statu quo en tête, option la plus gratifiante avec la probabilité ι (SM13, J88) ; dans la liste, satisficing pour le témoin, politique du modèle de langage pour `LLMMind` |
| D'où viennent les préférences ? | ⚑ Persona (observée), hypothèses du registre (théoriques), modèle de langage (implicite) |
| Quelle information ? | Perception filtrée par l'âge et le statut (SM5) ⚑ |
| Comment l'hétérogénéité est-elle représentée ? | Profil d'échafaudage par âge, dotations, statut, persona ; un seul esprit générique ⚑ |
| Apprentissage ou adaptation ? | Réflexion périodique (Q11) ⚑ |

---

## 5. Initialization

### 5.1 Foyer stylisé [Repris v1.0 §5.1, amendé]

Cas de référence : père de 48 ans, mère de 42 ans, aîné de 21 ans, adolescent de 15 ans, enfant de 8 ans, bébé d'un an. Valeurs et règles de l'ODD v1.0 §5.1. ⚑ Initialisation des esprits (persona, échafaudage, état BDI initial, mémoire vide) [À RÉDIGER — phase 2].

### 5.2 Population et personas [À RÉDIGER — phase 7]

Population tirée de l'EHCVM avec les compositions réelles des ménages (ODD v1.0 §5.2). Les personas sont produites par du code à partir des variables de l'enquête, **jamais par le modèle de langage** ; personas synthétiques, simulations marquées « illustratives », tant que les microdonnées ne sont pas disponibles (Q8).

---

## 6. Input data [Repris v1.0 §6, amendé]

Sources de l'ODD v1.0 §6, plus :

| Source | Usage | Remarque |
|---|---|---|
| Registre `config/hypotheses.yaml` | Hypothèses comportementales injectées dans les prompts (C4, J59) : identifiant, texte exact, source, portée, statut, patterns concernés | Liste initiale à valider (Q6) ; aucune hypothèse sourcée sur les données d'un pattern de validation (J64 (3)) |
| Gabarits `config/prompts/*.j2` | Texte des prompts, versionné, empreinte dans `run.json` | Gelés et datés avant tout run de validation |
| Poids du modèle de langage | Modèle à poids ouverts, identifiant exact et version dans `config/inference.yaml` (C6, J61) | Modèle proposé : Qwen3-8B (Q9) |
| EHCVM, module chocs | Personas ; paires situation → stratégies pour l'ajustement fin ; un tiers des ménages réservé à la validation (P11) | Accès à obtenir (Q8) ; le dépôt ne contient que le rapport de l'édition 2018/2019 (J64 (4)) |

---

## 7. Submodels

### 7.1 Monde (ODD)

#### SM1 — Vieillissement et profils d'échafaudage
Vieillissement : [Repris v1.0 SM1]. Profil d'échafaudage : [À RÉDIGER — phase 2] (§2.4, Q12) ; classement des paramètres du calendrier et application par le monde : §2.4 (J88).

**Rentrée et âge de travailler (étape 0.1, après le vieillissement)** [Proposé] *(v1.0 SM1, SM11 ; J87, T-108 ; `world/schooling.py`, `agents/schooling.py`)*. À la rentrée, membre par membre :

1. **Année validée.** `educ_years += 1` si le membre a été inscrit au moins `validation_months` (10) mois depuis la rentrée précédente, dans la limite de `max_years` (20) années (§2.2 de la v1.0). La v1.0 SM11 le fait « à la fin de l'année » : ici, au moment où l'année suivante commence. Un mois compte si le membre est inscrit au TEMPS 3.1 : celui d'un abandon, décidé au TEMPS 1.5, ne compte pas. Ni échec ni redoublement ; le paiement des frais n'est pas une condition (v1.0 SM11).
2. **Inscription.** La décision du chef (SM6.1, `enrollment`) devient l'inscription de l'année ; un membre sans décision n'est pas inscrit. Le compte des mois repart de zéro.
3. **Occupation.** Inscrit : étudiant à partir de `higher_education_years` (13) années validées, élève avant, sans travail ; un étudiant-travailleur qui reste dans le supérieur garde son occupation. Études finies : un étudiant-travailleur garde l'emploi ordinaire qu'il tient, aux mêmes heures ; les autres sont chômeurs, en recherche, à partir de `min_work_age` (15 ans), trop jeunes avant. Un membre qui n'étudiait pas et n'est pas inscrit garde son occupation. La rentrée précède les chocs d'emploi (étape 0.2) : qui vient de quitter l'école peut être embauché le mois même, avant sa première décision d'usage du temps.

Chaque mois, un membre trop jeune qui atteint `min_work_age` hors de l'école devient chômeur : c'est l'entrée « possible » sur le marché du travail de la v1.0 SM1, et le statut que suppose `p_find` (SM2), dérivé du taux d'emploi de tout le groupe d'âge. À partir de là, il décide de son usage du temps, inactivité comprise (SM6.1). *Alternative écartée :* inactif (J87 (10)). Événements : `school_year` (année validée), `enrolled` (inscription de qui ne l'était pas), `left_school` (inscription non renouvelée). ⚑ L'âge est celui de la rentrée ; le décret n° 79-1165 (art. 2) retient six ans révolus au 31 décembre (`docs/sources/SOURCES_T108_ECOLE.md`).

#### SM2 — Environnement [Repris v1.0 SM2]

#### SM3 — Santé et capacité de travail [Repris v1.0 SM3]

#### SM4 — Besoins, exigences et satisfaction [Repris v1.0 SM4]

#### SM5 — Perception [Repris v1.0 SM5]
Le `Percept` devient l'observation transmise à l'esprit, dans une situation dont la forme écrite est unique (SM13, J86) ; sa place dans le prompt relève de SM18.

*Phases 1 à 3* (J72 (3) ; décision D3, J82 (3) ; J89) : le chef perçoit les demandes des autres membres en niveaux et en montants, sans les exigences qui les ont traduites, comme le chef de la v1.0 (J70 (5)) ; dans l'allocation, il perçoit aussi l'état de maladie, la gravité, le statut d'activité et la part servie de la demande de chaque membre au pas précédent, tels que le membre les perçoit au TEMPS 1.1 (`MemberView`, T-126) ; pour les soins d'un malade, sa santé, sa gravité, son statut et sa part servie (menu de soins, SM13). Le statut est celui d'avant l'usage du temps du TEMPS 1.5 : un changement décidé au pas se voit au pas suivant, comme son déclencheur (J79 ⚑ (a)). *Avant T-126, la maladie et le statut des autres membres étaient hors de sa vue, sauf la maladie du mineur dont il décide les soins (J80 (2)).* ⚑ La vue est construite à partir de la perception de chaque membre, exacte et sans bruit en phase 1 ; si la perception devient subjective (croyances, table de la phase 4), elle devra l'être à partir de l'état du monde (J89 (f)). *Phase 4* : une table « qui perçoit quoi » (statut de l'observateur × âge × information × règle institutionnelle de SM7), en configuration, jamais indexée par rôle (règle dure 1) **[À RÉDIGER — phase 4]**.

#### SM6 — Exécution des actions et des plans [Langage d'actions : Proposé (J67, T-111 ; J68) ; exécution : Proposé (J69, T-112) ; plans et déclencheurs : Proposé (J71, T-114)]

##### SM6.1 Langage d'actions [Proposé ; combinaisons, demande à deux niveaux et domaines validés par l'auteur] *(J67, J68)*

**Principe.** Un esprit ne renvoie au monde que des **actions typées**. Chaque champ prend sa valeur dans une énumération fermée, un identifiant de membre ou un booléen : **aucun champ ne porte un montant, un taux ou une part** (règle dure 4). Les nombres qui font d'une action des montants (facteurs de niveau φ_sub et α_asp, exigences r_k, ρ_x, s_res, plafond de crédit L) sont lus par l'exécuteur dans la configuration et l'état du foyer, au moment de l'exécution. Les deux esprits émettent les mêmes actions (règle dure 2).

**Schéma.** Les actions sont des modèles immuables et stricts : clé inconnue, valeur hors énumération ou conversion de type (un booléen écrit en texte, par exemple) sont refusées. Leur schéma JSON (`docs/schemas/actions.schema.json`, produit par le code) n'utilise qu'un sous-ensemble standard de JSON Schema : `type`, `enum`, `const`, `properties`, `required`, `additionalProperties`, `items`, `minItems`, `pattern`, `oneOf`, `$ref`, `$defs`. Il ne contient **ni titre ni description** : il est produit depuis `src/` (règle dure 3), et le sens des champs, pour le modèle de langage, est donné par les gabarits de prompts (SM18). ⚑ Son acceptation par le décodage contraint du serveur est à vérifier en phase 3.

**Domaines de décision.** Les noms de domaine bornent aussi la portée des hypothèses comportementales (Annexe C).

| Domaine | Émetteur | Action | Phase |
|---|---|---|---|
| `demand` | chaque membre doté d'un esprit | `demand` | 1 |
| `allocation` | le chef de ménage (convention NTA), sous la règle « chef arbitre » (SM7, Q4) | `allocate` | 1 |
| `time_use` | chaque membre d'au moins 15 ans non scolarisé, étudiant d'au moins 18 ans, retraité (v1.0 SM6) | `time_use` | 1 (lot L4b, J79) |
| `care` | le membre malade d'au moins 18 ans, pour lui-même ; le chef de ménage, pour chaque mineur malade (v1.0 SM6) | `care` | 1 (lot L4b, J80) |
| `enrollment` | le chef de ménage, pour chaque membre de 6 à 25 ans, le mois qui précède la rentrée (v1.0 SM10) | `enrollment` | 1 (lot L4b, J87) |
| `negotiation` | adultes du foyer (SM17) | messages, pas des actions | 4 |
| `kinship` | foyers reliés (SM8) | `SOLLICITER` / `RÉPONDRE` | 7 |

**Action `demand`** (TEMPS 1.5). Champs : `food`, `other` ∈ {`sub`, `norm`, `asp`}. Exécution, reprise de l'ODD v1.0 SM6 : demande_k = ℓ_k · r_k pour ALIM et AUTRES, avec `sub` = φ_sub, `norm` = 1, `asp` = 1 + α_asp ; SANTÉ et ÉDUC sont demandées à hauteur de l'exigence ; part vitale = min(demande ALIM, φ_sub · r_ALIM), plus la santé en cas de maladie, sauf soins reportés (action `care`, J80). *(Amendement J67 : un niveau par besoin ; la v1.0 applique un seul ℓ aux deux. Le témoin choisit un seul ℓ et l'émet pour les deux besoins.)*

**Action `allocate`** (TEMPS 2). Champs :

- `granted` : une entrée par membre, `{member, food, other}`, où `member` est l'identifiant du membre et `food`, `other` ∈ {`sub`, `norm`, `asp`} le **niveau accordé**. Il fixe la cible de l'allocation du membre : cible_k = ℓ^acc_k · r_k pour ALIM et AUTRES ; SANTÉ et ÉDUC suivent la demande du membre. La part vitale ne dépend pas du niveau accordé : tous les niveaux valent au moins φ_sub, donc min(cible ALIM, φ_sub · r_ALIM) = φ_sub · r_ALIM, et le chef ne peut pas descendre sous le vital.
- `structure`, l'une des deux formes :
  - `{tiering: prorata}` : toutes les cibles réduites d'un même facteur sur la trésorerie, puis le manque de vital de chacun complété par les actifs puis l'emprunt ; service de la dette sur ce qui reste (v1.0 SM10, G3, J55) ;
  - `{tiering: tiers, education, extra_repayment, savings_reserve}` : vital → service de la dette (J54) → si `extra_repayment`, remboursement supplémentaire ρ_x · (dette − service) → éducation → si `savings_reserve`, réserve s_res · trésorerie versée aux actifs, la trésorerie étant prise après `F_house` et avant le vital → reste au prorata des cibles (w_i = 1). `education` vaut `{placement: own_tier, priority, borrow}` (palier propre, servi dans l'ordre `priority` ∈ {`younger_first`, `eldest_first`, `proportional`}, et, si `borrow`, couvert au besoin par les actifs puis l'emprunt dans la limite de L − dette) ou `{placement: in_remainder}` (éducation servie dans le reste, sans priorité).
- Ne dépendent pas de l'action, parce que ce sont des règles du monde (v1.0 SM10, SM12) : `F_house`, payé d'abord ; le financement du vital (trésorerie → actifs → emprunt dans la limite de L − dette, puis réduction au prorata) ; l'arrondi des parts au centime inférieur.

**Action `time_use`** (TEMPS 1.5, avant la demande) *(J79, T-106)*. Champ : `option` ∈ {`full`, `reduced`, `rest`, `search`, `inactive`, `subsistence`, `study`, `study_work`, `drop_out`, `light_work`}. Les options ouvertes à un membre dépendent de son statut d'activité, de son âge et de sa capacité de travail wc du pas, après la mise à jour de la santé (TEMPS 1.2), celle qui produira le revenu du TEMPS 3.1 (v1.0 SM6 ; précision J79) ; un membre sans option ouverte (élève, trop jeune, étudiant de moins de 18 ans) ne délibère pas dans ce domaine :

| Statut | Options | Effet de l'option, jusqu'à la décision suivante |
|---|---|---|
| occupé | `full`, `reduced`, `rest` | l'emploi est gardé, à `hours.full` (1,0), `hours.reduced` (0,5) ou 0 heure |
| chômeur ou inactif, ≥ `min_work_age` | `search`, `inactive`, `subsistence`* | `search` : chômeur, en recherche ; `inactive` : inactif, sans recherche ; `subsistence` : chômeur, toujours en recherche, et travail de subsistance à `hours.subsistence` (1,0) |
| étudiant ou étudiant-travailleur, ≥ `student_decision_age` (18 ans) | `study`, `study_work`*, `drop_out`* | `study` : étudiant, sans travail ; `study_work` : étudiant-travailleur à `hours.study_work` (0,5) ; `drop_out` : fin de l'inscription, chômeur en recherche, travail à `hours.drop_out` (1,0) |
| retraité | `rest`, `light_work`* | `light_work` : travail de subsistance à `hours.light_work` (0,5), la pension continue |

\* Option qui fait travailler sans passer par la recherche : ouverte si wc > `subsistence_min_capacity` (0,3, v1.0 SM2). C'est un **travail de subsistance**, payé `w_sub = ω_sub × w_inf`, le salaire informel de l'équation de gains de la personne multiplié par `subsistence_wage_ratio` (SM2 amendé) ; un emploi au salaire de l'équation de gains ne s'obtient que par la recherche (`p_find`). Seul un étudiant-travailleur qui tient déjà un emploi ordinaire le garde (`study_work` à 0,5 heure, `drop_out` à plein temps). Le travail de subsistance ne fait pas d'un chômeur un occupé : il continue de chercher, et ne compte pas « en emploi » pour le critère de sortie de la phase 1. Les heures et ω_sub sont des faits du monde (`economic_params.time_use`).

**Action `care`** (TEMPS 1.5, après la demande) *(J80, T-107)*. Champs : `member`, l'identifiant du malade, et `option` ∈ {`seek`, `postpone`} (se soigner, reporter). La décision ne s'ouvre que pour un membre perçu malade au TEMPS 1.1 (SM5). Elle revient au malade lui-même à partir de `health.care_decision_age` (18 ans, v1.0 SM6), au chef de ménage avant cet âge : le chef délibère alors une fois par mineur malade (choix de l'auteur, J80 (2)). Effet, pour le mois seulement :

- `seek` : la demande du malade reste celle du TEMPS 1.5 : SANTÉ à hauteur de l'exigence, routine et soins `c_care·gravité` aux prix du pas compris, et la santé dans la part vitale ;
- `postpone` : la demande SANTÉ se réduit à la routine `r_routine(a)` aux prix du pas, ce que demande un membre en bonne santé, et la part vitale ne contient plus la santé (choix de l'auteur, J80 (1)). L'exigence `r_SANTÉ` ne change pas : la satisfaction SANTÉ du mois mesure le besoin non couvert (SM4). Au mois suivant, le malade est non soigné (SM3 : perte `κ_U·gravité`, guérison spontanée avec `p_rec_U`).

Les niveaux ALIM et AUTRES de la demande ne changent pas. Un malade qui se soigne n'est soigné au sens de SM3 que si sa dépense de santé du mois couvre effectivement les soins, ce qui dépend de l'allocation du chef (SM6.2).

**Action `enrollment`** (fin du TEMPS 2, le mois qui précède la rentrée) *(J87, T-108)*. Champs : `member`, l'identifiant du membre, et `option` ∈ {`enroll`, `not_enroll`} (inscrire pour l'année qui vient, ou non). Le chef décide une fois par membre concerné (choix de l'auteur, J87 (1)), en voyant les autres membres concernés (SM13). Est concerné tout membre de `first_age` (6) à `last_age` (25) ans révolus à la rentrée, inscrit ou non, donc aussi après une interruption des études, sauf s'il est occupé dans un emploi ordinaire (choix de l'auteur, J87 (3)) ; un étudiant-travailleur l'est. Effet à la rentrée seulement (SM1) : l'inscription ouvre l'exigence `r_EDUC` de son niveau (SM4), que le membre demande ensuite chaque mois, et le `Cg` d'éducation (SM11). L'action n'engage aucune dépense. En cours d'année, seul un étudiant d'au moins 18 ans peut quitter l'école, par l'option `drop_out` de son usage du temps ; un élève la quitte à la rentrée.

**Options de référence de l'allocation** *(J67 ; en configuration depuis T-125, J85)*. Les gabarits G1–G6 de la v1.0 SM10, déclinés selon la priorité scolaire, sont une liste de structures de la configuration (`household.allocation.reference_options`), chacune avec un identifiant stable (`G1/younger_first`, …) repris dans les traces. Le monde les projette pour les deux esprits (SM13) sans connaître les gabarits : il ne lit que des structures. Le témoin en choisit une (SM21) et accorde à chaque membre le niveau que ce membre a demandé ; les options ouvertes à `LLMMind` dépendent du bras (§1.4). La priorité scolaire est sans objet pour G2 et G3, qui figurent une seule fois (identifiants `G2`, `G3`) : quatorze options en tout ; la configuration refuse deux options de même structure *(choix de l'auteur, J88 (6), (16))*.

| Gabarit | `tiering` | `education` | `borrow` | `extra_repayment` | `savings_reserve` |
|---|---|---|---|---|---|
| G1 Paliers | `tiers` | `own_tier` | non | non | non |
| G2 Vital-prorata | `tiers` | `in_remainder` | — | non | non |
| G3 Prorata | `prorata` | — | — | — | — |
| G4 Désendettement | `tiers` | `own_tier` | non | oui (ρ_x) | non |
| G5 Emprunt | `tiers` | `own_tier` | oui | non | non |
| G6 Épargne | `tiers` | `own_tier` | non | non | oui (s_res) |

**Combinaisons.** Le schéma admet des combinaisons absentes de G1–G6 (remboursement supplémentaire et réserve d'épargne, emprunt pour l'éducation et réserve, etc.), exécutées dans l'ordre des paliers ci-dessus. Il interdit par sa forme celles qui n'ont pas de sens : la structure `prorata` ne porte aucune autre option ; l'emprunt pour l'éducation n'existe que si l'éducation a son palier propre. Validé par l'auteur (J68).

**Contrôles.** *Par le schéma et la validation de la sortie* (SM18) : champs et valeurs fermés, aucune clé inconnue, discriminants `kind`, `tiering` et `placement`, identifiant de membre bien formé, un membre au plus une fois dans `granted`. *Par l'exécuteur* (SM6.2, refus motivés) : chaque membre du foyer présent exactement une fois dans `granted` ; niveau accordé au plus égal au niveau demandé ; domaine ouvert à l'émetteur ; pour `care`, malade du foyer, perçu malade, et décideur autorisé (J80) ; pour `enrollment`, membre du foyer, concerné par la rentrée, et chef de ménage (J87). *Par le cycle de délibération, avant l'exécuteur* (SM13) : l'action d'un plan délibéré est choisie dans la liste présentée (J88 (7), (13)).

**Non représenté.** L'obligation scolaire de 6 à 16 ans et la gratuité de l'école publique (loi n° 2004-37, art. 1er) : l'inscription reste une décision du chef, à un coût qui est la dépense moyenne par élève et non un droit d'inscription ; ⚑ J87 (d).

##### SM6.2 Exécution et refus motivés [Proposé] *(J69)*

**Un seul écrivain.** `world/executor.py` est le seul module qui écrit au Ledger (règle dure 4 ; vérifié par un test d'architecture, statique et dynamique). Un montant nul n'écrit rien ; un montant négatif est une erreur. Il écrit les actions des esprits et les écritures des processus du monde, dont les montants viennent de leurs sous-modèles : stocks d'ouverture (§5.1), revenu du travail acquis au pas t puis encaissé au pas t+1 (§3.3), pensions et transferts reçus (SM2), revenu des actifs, intérêts et versement au-delà du coussin (SM9). Il relit dans le Ledger la trésorerie, les actifs, les dettes et les intérêts dus ; les arriérés et le plafond de crédit sont l'état financier du foyer (SM9). Il ne lit aucun état d'esprit (règle dure 7) : le chef reçoit dans sa situation (SM13) l'état financier que l'exécuteur a relu.

**Traduction de la demande (TEMPS 1.5).** L'exécuteur traduit l'action `demand` de chaque membre en montants et en part vitale (SM6.1), à partir de sa base de demande : âge, exigences et état de santé perçus au TEMPS 1.1. Il n'écrit rien, la demande étant consommée au TEMPS 3.1, et ne définit aucun refus, puisque chaque membre ne demande que pour lui-même. Il rend, pour chaque membre, un enregistrement : l'action, la base et les montants. *(J70.)*

**Usage du temps (TEMPS 1.5)** *(J79, T-106)*. Le monde calcule, pour le membre, ses options ouvertes (SM6.1) et son **option courante**, lue dans son état : occupé à `hours.full`, à `hours.reduced` ou à 0 heure (`full`, `reduced`, `rest`) ; chômeur avec ou sans travail de subsistance (`subsistence`, `search`) ; inactif (`inactive`) ; étudiant (`study`) ; étudiant-travailleur (`study_work`) ; retraité avec ou sans travail (`light_work`, `rest`) ; aucune si son état ne correspond à aucune option. L'exécuteur contrôle l'action : une option fermée au membre est refusée (code `option_unavailable`) ; en phase 1, comme pour `allocate`, un refus est une erreur dure. Sinon il rend l'issue de l'option (statut, secteur, heures, travail de subsistance, inscription ; SM6.1), que le foyer applique aussitôt à l'état de la personne, sans écriture. Le revenu suit au TEMPS 3.1 : `yl = w × heures × wc`, avec `w` le salaire de l'équation de gains du secteur pour un emploi ordinaire, `w_sub` pour un travail de subsistance, rien sinon ; le dernier salaire, base de la pension, n'est mis à jour que par un mois travaillé dans un emploi ordinaire. La recherche d'emploi de l'étape 0.2 du pas suivant concerne les chômeurs, avec ou sans travail de subsistance, et non les inactifs ; un emploi trouvé est pris à `hours.full`, sans travail de subsistance ; un emploi perdu laisse le membre chômeur (étudiant, pour un étudiant-travailleur), sans heures, et le départ à la retraite le laisse sans heures (SM2). Un travail de subsistance ne se perd pas : `p_loss` ne vaut que pour un emploi ordinaire. L'abandon met fin à l'inscription au TEMPS 1.5 : la demande d'éducation du pas, perçue au TEMPS 1.1, est encore servie ce mois-là, et le `Cg` d'éducation cesse dès ce pas (J79).

**Recours aux soins (TEMPS 1.5, après la demande)** *(J80, T-107)*. Pour chaque membre perçu malade, dans l'ordre du foyer, le décideur (SM6.1) émet l'action `care` de son plan de soins en vigueur pour ce malade, ou délibère (SM6.3). L'exécuteur contrôle l'action sur les demandes du pas : il refuse un membre absent des demandes du foyer (`member_unknown`), un membre qui n'est pas perçu malade (`not_sick`), et un émetteur qui n'est ni le malade d'au moins `care_decision_age` ans, ni le chef de ménage d'un malade plus jeune (`not_authorized`), au premier motif qui s'applique ; chaque refus nomme le malade, alors que `not_authorized` nomme l'émetteur dans les autres domaines. Le décideur est une seule règle du monde (`executor.care_decider`), que le foyer suit pour consulter et que l'exécuteur contrôle ; ⚑ en phase 4, elle relèvera des institutions du foyer (SM7, `world/institutions.py`) (J80 (h)). L'exécuteur lit les demandes du pas telles qu'avant toute décision de soins. Acceptée, l'action `seek` laisse la demande du malade telle quelle ; `postpone` la fait traduire de nouveau, aux mêmes niveaux, sur une base qui note le report : SANTÉ à la routine aux prix du pas, part vitale sans la santé (SM6.1). Rien n'est écrit : la demande est consommée au TEMPS 3.1, et les cibles de l'allocation du TEMPS 2 sont calculées sur la même base. Le foyer vérifie que l'action porte sur le malade pour qui le décideur a été consulté ; sinon c'est une erreur dure, comme un plan d'un autre domaine (SM13). En phase 1, un refus est une erreur dure.

**Inscription (fin du TEMPS 2, le mois qui précède la rentrée)** *(J87, T-108)*. Pour chaque membre concerné, dans l'ordre du foyer, le chef émet l'action `enrollment`. L'exécuteur la contrôle sur la situation de chaque membre à la rentrée (âge, années validées, statut) et refuse un membre hors du foyer (`member_unknown`), un membre non concerné (`not_eligible`), un émetteur autre que le chef (`not_authorized`), au premier motif qui s'applique ; chaque refus nomme le membre à inscrire. Acceptée, la décision est gardée jusqu'à la rentrée (`next_enrollment`, SM1). Rien n'est écrit : les frais seront demandés, alloués et consommés comme tout besoin. Le foyer vérifie que l'action porte sur le membre pour qui le chef a été consulté ; sinon c'est une erreur dure, comme pour les soins. En phase 1, un refus est une erreur dure.

**Contrôle de l'action `allocate` (refus motivés).** L'action passe par une seule entrée de l'exécuteur, qui reçoit aussi la composition du foyer (dans l'ordre des virements) et les enregistrements de demande du pas. Il la contrôle, puis calcule et écrit le mois seulement si elle est acceptée ; sinon il rend la liste des refus et n'écrit rien. Un refus porte le domaine, un code fermé et les membres en cause, sans texte (le retour au LLM est rédigé par les gabarits de prompts, SM18 ; règle dure 3) :

| Code | Motif |
|---|---|
| `not_authorized` | l'émetteur n'est pas le chef de ménage (règle « chef arbitre », SM7, Q4) ; aucun autre contrôle n'est fait |
| `member_unknown` | un membre de `granted` n'appartient pas au foyer |
| `member_missing` | un membre du foyer est absent de `granted` |
| `above_demand` | un niveau accordé dépasse, pour ALIM ou AUTRES, le niveau demandé par le membre (ordre `sub` < `norm` < `asp`) |

*Phase 1.* Le témoin accorde à chaque membre le niveau demandé : son action est toujours recevable, et un refus est une erreur dure, non un repli. Un membre du foyer sans demande au pas est un cas non défini, qui lève une erreur (⚑ J69 (3), à trancher avant `LLMMind`). La journalisation des refus et leur retour à l'esprit, avec la reprise de SM18, sont à écrire avec la collecte et `LLMMind` (phase 2) ⚑.

**Exécution de l'allocation (TEMPS 2).** Calculée par des fonctions pures (`world/allocation.py`), sans tirage ni écriture, que la projection des options de référence rejoue sur l'horizon du chef (SM13) :

1. *Cibles* : pour chaque membre, les montants des niveaux accordés (SM6.1, action `demand`) et sa part vitale, calculés sur ses exigences, son âge et son état de santé tels que perçus au TEMPS 1.1 (SM5, perception exacte).
2. *`F_house`*, payé d'abord sur la trésorerie, puis sur les actifs, puis par l'emprunt dans la limite de L − dette ; un loyer impayé est perdu (v1.0 SM10).
3. *Plan de la structure* (SM6.1) : vital → service de la dette → options de la structure dans l'ordre des paliers → reste. Les paramètres ρ_x, s_res et m sont lus dans `economic_params.finance` ; L dans l'état financier du foyer (SM9).
4. *Arriérés* : impayé du service dû, cumulé, réduit par le remboursement supplémentaire, borné par la dette (J53 (7)).

Écritures, dans cet ordre : retrait d'actifs, emprunt, charge de logement (`F_house`) ; puis retrait d'actifs, emprunt et remboursement (service et remboursement supplémentaire) du plan ; virement de l'allocation de chaque membre vers son compte de passage ; réserve d'épargne vers les actifs.

**Consommation (TEMPS 3.1).** Chaque membre dépense son allocation par besoin, complète ses AUTRES sur sa bourse jusqu'à sa demande, rembourse le minimum m_s de sa dette d'études, puis rend à la trésorerie l'allocation non dépensée (v1.0 SM11, J53 (11)).

**Clôture financière (TEMPS 3.3).** Revenu des actifs, intérêts dus au pas suivant, intérêts des dettes d'études, puis trésorerie au-delà du coussin c_buf versée aux actifs (v1.0 SM12, J53 (12)).

##### SM6.3 Plans compilés et déclencheurs [Proposé ; régime, échéance et part servie tranchés par l'auteur] *(J71)*

**Principe.** Une délibération produit un plan compilé (SM16), que le monde applique chaque mois, sans rappeler l'esprit, jusqu'au prochain déclencheur. Les déclencheurs sont calculés par le monde, par la même règle pour les deux esprits (règle dure 2), à partir de grandeurs du monde : ils ne dépendent d'aucun état d'esprit (règle dure 7). Le plan en vigueur est une variable du foyer (§2.5), copie de ce que l'esprit a émis.

**Régime de délibération** (`simulation.yaml`, `deliberation.regime`). Le même pour tous les esprits d'un run, pour que la comparaison `LLMMind` / `RuleMind` se fasse à régime égal. Il fixe l'échéance d'un plan adopté au pas t :

| Régime | Échéance | Usage |
|---|---|---|
| `monthly` | t + 1 : le plan ne vaut que pour le mois ; chaque esprit délibère chaque mois, comme dans la v1.0 | Run de référence de la phase 1 (empreintes inchangées, SM21) |
| `on_trigger` | t + R, où R est la période de reconsidération du profil d'échafaudage à l'âge du décideur (§2.4, `reconsideration_period`, EXPLORÉ), arrondie stochastiquement à l'adoption (D-03) | Runs à délibérations espacées ; référence possible plus tard, sur décision de l'auteur |

Les ancres de R donnent 1 mois jusqu'à 15 ans, de 1 à 2 mois entre 15 et 18 ans, de 2 à 3 mois entre 18 et 25 ans, puis 3 mois. En régime `on_trigger`, R est tiré à l'adoption par l'orchestrateur du foyer, côté monde, dans le flux `plans` de la personne, et non dans son flux `attention`, où le monde tire la liste présentée (SM13 ; jusqu'à T-124, le flux `cognition` du témoin) (règle dure 8) *(Amendement J71 de D-03 ; J88)*. En régime `monthly`, rien n'est tiré. La configuration refuse le régime `on_trigger` si R est inactif dans la version simulée.

⚑ Avant 6 ans, R n'est pas défini (« — » de la v1.0 §2.3 : pas d'intention à reconsidérer). Le plan expire alors au pas suivant, sans tirage : l'enfant de moins de 6 ans reconsidère chaque mois, comme l'agent réactif de la v1.0 (K = 1, H = 0 à la naissance). La règle tranche à titre provisoire l'un des points de la question Q-M (« R avant 6 ans », Annexe D de la v1.0) ; elle est sans effet sur le run de référence (`monthly`). *Alternatives écartées :* plan sans échéance avant 6 ans (l'agent le plus myope recevrait l'engagement le plus long, et un plan adopté avant 6 ans durerait au-delà) ; une ancre de R à la naissance (une valeur de plus à justifier, Q12).

**Contexte d'un plan.** À l'adoption, le monde retient, pour chaque membre concerné, ce qui fera délibérer de nouveau s'il change :
- l'état de maladie et sa gravité, qui ne change qu'au début et à la fin d'un épisode (une rechute rapide, guérison en 1.2 puis nouvel épisode au pas suivant, laisse le membre perçu malade aux deux pas, mais sa gravité change) ;
- le statut d'activité ;
- la couverture serrée, c'est-à-dire la part servie du pas précédent (`ration_ratio`, part de la demande accordée) sous le seuil `tight_coverage_threshold` de SM5 ;
- pour l'allocation, les niveaux demandés au pas, soit l'action `demand` de chaque membre ; pour les soins, ceux du malade, sur la demande totale duquel porte la retenue du témoin (SM21) *(J80)* ;
- pour l'usage du temps, les options ouvertes au membre au pas (SM6.1) *(J79)*.

La couverture serrée est binaire, alors que le critère de besoin du témoin compare la part servie continue à l'aspiration (v1.0 SM6 : min(1, ρ̂·ℓ) ≥ A_k) ; et le seuil, que SM5 applique à la couverture moyenne du foyer, s'applique ici à la part servie de chaque membre (choix (C) de l'auteur, J71). Une chute à l'intérieur de la zone serrée (de 0,85 à 0,4, par exemple) ne déclenche donc rien : l'échéance R est alors la seule reconsidération.

Le membre concerné est le membre lui-même pour son usage du temps et sa demande, le malade pour les soins, le membre à inscrire pour l'inscription, et tous les membres du foyer pour l'allocation du chef. Ces grandeurs sont celles de la perception du TEMPS 1.1 (SM5) : une guérison constatée à la mise à jour 1.2 se voit au pas suivant. Seules les options ouvertes font exception : elles sont calculées sur la capacité de travail d'après la mise à jour 1.2, comme le menu et le contrôle de l'exécuteur (J79 (7)).

**Déclencheurs.** Au moment de la décision, l'esprit délibère si au moins un déclencheur est présent ; sinon le monde reprend l'action du plan en vigueur.

| Déclencheur | Condition | Membre en cause |
|---|---|---|
| `no_plan` | aucun plan en vigueur dans le domaine (première décision) | — |
| `expired` | le pas atteint l'échéance du plan | — |
| `health` | état de maladie ou gravité différents de ceux de l'adoption : début ou fin d'un épisode, rechute (SM3) | le membre |
| `status` | statut d'activité différent : perte ou reprise d'emploi, retraite (SM2), rentrée, entrée sur le marché du travail à 15 ans (SM1) | le membre |
| `coverage` | couverture serrée différente : la part servie a franchi le seuil, dans un sens ou dans l'autre | le membre |
| `demand` | (allocation et soins) niveaux demandés par un membre différents de ceux de l'adoption | le membre |
| `options` | (usage du temps seulement) options ouvertes au membre différentes de celles de l'adoption *(J79, T-106)* | le membre |

Ordre : `no_plan`, `expired`, puis, membre par membre dans l'ordre du foyer, `health`, `status`, `coverage`, `demand`, `options`. Une option peut se fermer sans changement de statut ni de maladie, quand la capacité de travail passe sous le seuil du travail de subsistance : sans `options`, le monde reprendrait en régime `on_trigger` un plan que l'exécuteur refuserait *(J79 (10), à valider)*. ⚑ Le contexte d'un plan est pris avant l'exécution de son action : une option qui change le statut (`search` ou `subsistence` pour un inactif, `inactive` pour un chômeur, `study_work` pour un étudiant, `study` pour un étudiant-travailleur, `drop_out`) fait délibérer le mois suivant par `status`. C'est nécessaire quand le statut change de catalogue (après `drop_out`, l'option du plan n'est plus ouverte), redondant sinon. Alternative à trancher par l'auteur : un contexte où le statut est pris après l'exécution (issue de l'option) et les options avant ; un changement de statut causé par le plan ne ferait plus délibérer, `drop_out` resterait rattrapé par `options`, et un choc de l'étape 0.2 déclencherait toujours `status` (J79 ⚑ (a)). Le déclencheur compare deux états et non des événements : une part servie restée basse ne fait pas délibérer chaque mois, puisque le plan a été adopté en la connaissant. Ce qui est connu à l'adoption au pas t est la part servie de t − 1, sous le plan précédent : si le nouveau plan fait franchir le seuil, l'esprit délibère de nouveau en t + 1. Les déclencheurs et le plan en vigueur sont remis à l'esprit dans sa situation (SM13).

**Plans de soins** *(J80, T-107)*. Le foyer tient un plan en vigueur par décideur, par domaine et par membre concerné : le chef tient un plan de soins pour chaque mineur malade, en plus des siens. Un plan de soins vaut pour l'épisode perçu, suite de pas où le membre est perçu malade : quand le membre n'est plus perçu malade, ses plans de soins sont retirés, et un nouvel épisode fait délibérer par `no_plan`. Un épisode qui commence au pas qui suit une guérison (guérison au TEMPS 1.2 du pas t, nouveau choc à l'étape 0.2 du pas t + 1) prolonge l'épisode perçu : le plan n'est pas retiré, et la délibération vient du déclencheur `health` (gravité changée), avec l'ancien plan pour plan en vigueur (J80 (11)). Un malade a au plus un plan de soins, celui de son décideur du pas : un mineur qui atteint `care_decision_age` en cours d'épisode délibère lui-même par `no_plan`, et le plan du chef pour lui est retiré. L'échéance d'un plan de soins est tirée au profil du décideur. Un report ou une reprise des soins ne fait pas délibérer le chef pour l'allocation : son plan porte des niveaux et une structure, et les cibles sont recalculées chaque mois sur la base du pas (SM6.2). ⚑ Aucun déclencheur ne porte sur le niveau de santé : en régime `on_trigger`, un plan `postpone` peut tenir jusqu'à son échéance R pendant que h baisse de κ_U·gravité par mois, pour les deux esprits ; à examiner en phase 3 (J80 (k)).

**Plans d'inscription** *(J87, T-108)*. Un plan d'inscription ne vaut que pour une rentrée : il est retiré quand elle a lieu, si bien que chaque décision vient de `no_plan`, dans les deux régimes, sans plan en vigueur remis au chef. Le chef en tient un par membre concerné. L'échéance est tirée comme pour tout plan, sans effet ⚑ (J87 (g)). **Fin d'un plan d'usage du temps** : le plan d'un membre qui revient à l'école est retiré à la rentrée ; il délibère ensuite par `no_plan`, dès qu'une option lui est ouverte. Sans ce retrait, en régime `on_trigger`, un étudiant qui abandonne le mois de la décision et que le chef réinscrit retrouverait à la rentrée le statut et les options de l'adoption de son plan : aucun déclencheur ne serait détecté, et le plan `drop_out` annulerait la réinscription.

**Compte des consultations** *(J83, T-118)*. Chaque consultation d'un décideur, dans un domaine et pour un membre concerné, est notée à la détection du cycle de délibération (T-128, J84), à partir des déclencheurs que détecte le monde : une délibération si des déclencheurs sont détectés, sinon l'application du plan en vigueur sans appel à l'esprit, avec les déclencheurs détectés, que le délibérant reçoit tels quels (J89). Le compte par domaine du run (consultations, délibérations, plans appliqués, déclencheurs par type) va dans `run.json` ; il ne lit aucun état d'esprit (règle dure 7). C'est la mesure sur laquelle se choisit le régime des expériences M2 (J81, décision D4).

**Déclencheurs remis au délibérant** *(décision D3, J82 (3) ; J89 ; T-126)*. Le délibérant reçoit les déclencheurs tels que le monde les a détectés, et sa situation porte l'état de chaque membre qu'ils nomment (choix de l'auteur du 2026-12-21, J89 (2), (3)) : pour son usage du temps et sa demande, sa propre perception ; pour les soins, le menu, qui porte la santé, la gravité, le statut et la part servie du malade, et sa demande en montants (les niveaux demandés n'y sont pas nommés, ⚑ J89 (a)) ; pour l'allocation, la vue du chef, qui porte la demande et l'état (maladie, gravité, statut, part servie) de chaque membre (SM5, SM13). Le plan adopté garde les déclencheurs de sa délibération. Sans effet sur le témoin, qui ne lit pas les déclencheurs (SM21). *Avant T-126* (J72 (3), option (a) de J71 (6)), la vue du chef excluait la maladie et le statut des autres membres (J70 (5)) : leur santé et leur statut lui parvenaient sous un motif générique, `member`, qui nommait le membre sans la cause. T-126 retire ce motif et adopte l'option (b) de J71 (6) ; la maladie d'un mineur n'est plus visible dans ses soins et masquée dans l'allocation (J80 ⚑ (a)). Ce que le chef voit d'un membre dépend encore du domaine (niveau de santé et santé projetée dans les soins seulement ; ni maladie ni statut dans la situation d'inscription) : la table « qui perçoit quoi » de la phase 4 (SM5) reste prévue (⚑ J89 (d)). *Alternatives écartées par l'auteur (2026-12-21) :* la maladie seule dans la vue, le déclencheur `status` d'un autre membre parvenant au chef sans son nouveau statut ; garder `status` sous le motif `member` ; restreindre la règle à la santé et au statut dans l'allocation, la part servie des membres et l'état du malade dans ses soins restant hors de la vue.

**Application d'un plan.** Sans déclencheur, l'action du plan passe par l'exécuteur comme une action délibérée (SM6.2) : mêmes contrôles, et montants recalculés chaque mois sur la base du pas (exigences, santé, prix). Un plan porte des niveaux et une structure, jamais des montants. En phase 1, un plan d'allocation appliqué sans délibération est toujours recevable : les niveaux demandés n'ont pas changé depuis son adoption, sinon le déclencheur `demand` aurait fait délibérer le chef, et la cohorte est fixe (D-24). Un refus reste une erreur dure (SM6.2).

**Cycle de délibération** *(J84, T-128)*. Chaque sous-phase de décision (usage du temps, demande, puis soins au TEMPS 1.5 ; allocation, puis, une fois par an, inscription au TEMPS 2) se déroule en trois temps, tous foyers confondus (`model/deliberation.py`) :
1. **Détection.** Foyer par foyer, puis consultation par consultation dans l'ordre du foyer (ordre des membres ; pour les soins, ordre des malades), le monde détecte les déclencheurs (`detect`) et la consultation est notée. Sans déclencheur, l'action du plan en vigueur est retenue ; sinon, une requête de délibération est formée : foyer, clé du plan (décideur, domaine, membre concerné), `deliberate` du décideur, situation construite sur les déclencheurs remis et le plan en vigueur.
2. **Résolution.** Un résolveur rend un plan par requête, en un seul appel pour toutes les requêtes de la sous-phase, tous foyers confondus ; il n'est pas appelé s'il n'y a rien à délibérer. Celui de la phase 1 fait délibérer chaque décideur, requête par requête, dans l'ordre des requêtes. Un nombre de plans différent du nombre de requêtes, ou une requête restée sans plan, est une erreur dure : le plan en vigueur ne remplace jamais une délibération attendue.
3. **Adoption.** Dans l'ordre de la détection, l'orchestrateur vérifie que le plan est du domaine attendu, remet son action à l'exécuteur et applique l'issue ; un plan délibéré n'est adopté (échéance tirée, contexte et déclencheurs détectés retenus) qu'**après** l'acceptation de son action, pour qu'un plan refusé ne reste pas en vigueur. Un refus reste une erreur dure en phase 1.

Les barrières entre sous-phases sont conservées : la demande suit l'usage du temps, les soins suivent la demande, l'allocation suit les soins, l'inscription suit l'allocation, qu'elle rejoue (SM13). Dans une sous-phase, aucune situation ne dépend de l'action exécutée d'un autre membre ni d'un autre foyer : l'usage du temps ne lit que l'occupation du membre et des perceptions figées, la demande sa perception, les soins les demandes du pas d'avant tout soin, l'allocation les comptes du foyer, l'inscription l'allocation exécutée et la situation des membres à la rentrée, jamais les inscriptions déjà décidées pour la fratrie. Chaque personne tire dans ses propres flux : `attention`, par un générateur propre à chaque délibération, que le monde utilise en construisant la situation, avant la résolution (SM13 ; J88) ; `plans`, à la suite, pour l'échéance. Le découpage ne change pas la trajectoire (empreintes inchangées en `monthly` et en `on_trigger` à T-128 ; jusqu'à T-124, le témoin tirait dans le flux `cognition` de sa personne, et les délibérations d'un même esprit gardaient leur ordre). Le résolveur ne voit que des requêtes, et n'appelle d'un esprit que `deliberate` : le monde ne lit aucun état d'esprit (règle dure 7), et `model/deliberation.py` est le seul module, hors des esprits, qui appelle `deliberate` (règle dure 2).

**Non représentés en phase 1.**
- Refus motivé : une action refusée est une erreur dure jusqu'à la reprise de SM18.
- Message reçu (SM17, phase 4) et réflexion due (SM14, phase 5).
- Transferts reçus d'autres ménages : versés trois mois sur dix en moyenne, ils ne déclenchent rien ; un plan exprimé en niveaux absorbe les variations de revenu.

Ne déclenchent rien non plus, leur dérive n'étant reconsidérée qu'à l'échéance R :
- les finances du foyer (trésorerie, actifs, dette, arriérés, plafond L) ;
- les prix (scénarios, ticket à placer, J83 ⚑) ;
- la maturation du profil d'échafaudage et de la perception, dont les bascules de 12 et 18 ans (SM5) ;
- le signal « budget serré » des 12-17 ans, qui nourrit le critère de retenue du témoin (v1.0 SM6), avec un retard d'au plus R, soit 1 à 2 mois à ces âges.

*Choix de l'auteur (J71) :* régime en configuration, `monthly` par défaut ; échéance R du profil d'échafaudage ; part servie comme déclencheur au seuil de SM5. *Alternatives écartées :*
- témoin toujours mensuel : la comparaison mêlerait l'esprit et la fréquence de délibération ;
- déclencheurs pour les deux esprits dès la référence : la trajectoire de référence changerait ;
- plan sans échéance : une dérive lente ne ferait jamais délibérer ;
- un R unique à tout âge ;
- part servie sans déclencheur, ou avec un seuil propre.

#### SM7 — Institutions du foyer [À RÉDIGER — phase 4] (Q4)
Quatre règles : chef arbitre, sphères séparées, négociation collective, foyer étendu. Proposition : « chef arbitre » comme règle de référence, les trois autres en scénarios. La règle devient un facteur expérimental.

#### SM8 — Parenté, entraide, tontines [À RÉDIGER — phase 7] (Q5)
Liens de parenté, `SOLLICITER` / `RÉPONDRE`, puis tontines.

#### SM9 — Épargne, actifs et dette [Repris v1.0 SM12]
Amendement J69 : ρ_x et s_res, lus par le monde quand il exécute la structure de l'action `allocate`, sont des paramètres de la finance (`economic_params.finance`) et non plus des réglages du chef ; les écritures de SM12 v1.0 passent par l'exécuteur (SM6.2).

#### SM10 — Ledger et invariants [Repris v1.0 SM13]
Invariants des transferts entre foyers : [À RÉDIGER — phase 7].

#### SM11 — Couche NTA, module `accounts` [Repris v1.0 SM14] (J49)
Amendement J78 (T-105) : mesure calculée à partir des seules écritures du pas, chaque compte interne ayant un titulaire (la personne, ou le chef pour les comptes du foyer) ; chaque couple (catégorie, source, destination) admis par le Ledger a sa règle de classement (`RULES`), et une écriture non classée viole I3. `Cg` est écrit au Ledger par le monde au TEMPS 3.1 (ÉTAT → MARCHÉ, au bénéfice de la personne ; `public_inkind` de `world/environment.py`, paramètres `economic_params.public_inkind`) ; le `Cg` d'éducation d'un inscrit suit son niveau, lu sur ses années validées (primaire avant 6 années, moyen et secondaire de 6 à 12, supérieur à partir de 13), et non plus sur son âge *(Amendement J87, choix de l'auteur)* : un élève en retard ou revenu à l'école reçoit le coût public de sa classe. TVA retirée des seules catégories taxées (18 % sur AUTRES) ; part de `F_house` selon l'échelle NTA de la consommation « autre » ; colonnes `cf_paid` et `residual_imputed`. Conventions de mesure dans `config/nta.yaml`, lues par `nta/` seulement. La mesure est remise à l'observateur `on_measure` (`model/nta_tables.py`).

#### SM12 — Couche NTA, module `imputation` [Repris v1.0 SM15]
Amendement J78 (T-105) : règle alignée sur les formules du manuel ONU (annexe E) — taux uniforme min(1, D/S), surplus restant des non-chefs versé au chef et épargné, déficit propre du chef déduit de son flux sortant, revenu disponible net de la TVA et limité aux transferts publics en espèces.

### 7.2 Esprits (ODD+D)

#### SM13 — Esprit générique et cycle cognitif [Interface de la phase 1 : Proposé (J70, J71, J72, J88) ; cycle : À RÉDIGER — phase 2]
Un seul esprit générique ; point polymorphe unique `Mind.deliberate()` (règle dure 2), deux implémentations : `LLMMind` et `RuleMind` (SM21). Entrée : observation (SM5), persona, liste d'options présentée et horizon H (§2.4), plan courant, déclencheur ; sortie : actions typées et plan compilé (SM16), jamais un montant (règle dure 4).

**Interface de la phase 1** *(J70, J71)*. Un esprit est rattaché à une personne ; `deliberate(situation)` rend un plan compilé (SM16), dont l'action est du domaine de la situation (SM6.1). Ce que l'esprit retient (persona, aspirations, croyances, mémoire) reste dans l'esprit ; le monde ne le lit pas (règle dure 7). Le statu quo, dernière action exécutée, est un fait du monde tenu par le foyer (§2.5 ; J88). Le cycle de délibération du modèle repère les déclencheurs du domaine (SM6.3), sur les points de décision que prépare le foyer. S'il n'y en a aucun, il reprend l'action du plan en vigueur, sans appeler l'esprit. Sinon, il construit la situation, fait délibérer l'esprit, vérifie que le plan est du domaine attendu et que son action est choisie dans la liste présentée (ci-dessous ; sinon erreur dure, en attendant la validation et la reprise de SM18), remet son action à l'exécuteur (SM6.2), puis l'adopte (T-128, J84). Dans les deux cas, le foyer retient l'action exécutée ; pour la demande, les soins et l'allocation, elle sera le statu quo de la délibération suivante (§2.5 ; J88). La situation est en lecture seule : les montants qu'elle porte sont figés, car les mêmes vont ensuite à l'exécuteur. Le témoin ne tire rien ; `LLMMind` recevra pour chaque requête une graine tirée du flux `inference` (règle dure 8 ; J88). Cinq situations en phase 1 (l'usage du temps depuis T-106, J79 ; les soins depuis T-107, J80 ; l'inscription depuis T-108, J87) :

| Situation | Moment | Délibérant | Contenu |
|---|---|---|---|
| demande | TEMPS 1.5 | chaque membre | sa perception du TEMPS 1.1 (SM5), son horizon H (§2.4), la liste présentée (ci-dessous), la taille du foyer, le **menu chiffré** des niveaux (pour chaque niveau présenté, parmi `sub`, `norm` et `asp` : la part de l'exigence ℓ et le montant par besoin, calculés par le monde comme l'exécuteur traduit la demande, SM6.1 ; J72 (4), T-116), les déclencheurs de la délibération et son plan en vigueur (aucun à la première) |
| usage du temps | TEMPS 1.5, avant la demande | chaque membre qui a une option ouverte (SM6.1) | sa perception, son horizon H, la liste présentée (ci-dessous), et le **menu chiffré** de ses options : pour chaque option présentée, le revenu du travail anticipé au salaire du pas (`w × heures × wc`, ou `w_sub`) et si elle poursuit les études ; son option courante et le revenu anticipé de celle-ci ; la capacité de travail wc qui a servi à le chiffrer, celle d'après la mise à jour de la santé (1.2), alors que la perception porte celle du TEMPS 1.1 ; la part de son revenu mise en commun (`pooling`, état du foyer) ; la somme des exigences des membres du foyer aux prix du pas (dénominateur de C_ration, SM21) ; sa santé de référence h*(a) à son âge (dénominateur de C_santé, SM3) ; ses déclencheurs et son plan en vigueur (J79) |
| soins | TEMPS 1.5, après la demande | le malade d'au moins 18 ans ; le chef, pour chaque mineur malade (SM6.1) | sa perception, son horizon H, la liste présentée (ci-dessous), la taille du foyer, et le **menu chiffré des soins** du malade : son identifiant, sa santé, la gravité de son épisode, son statut d'activité et la part servie de sa demande au pas précédent, perçus au TEMPS 1.1 (J89), sa santé de référence h*(a) ; pour chaque option présentée, la demande du malade au pas (montants par besoin et part vitale, traduits par le monde comme l'exécuteur le fait, SM6.2) et sa santé projetée au mois suivant par la formule de SM3, sans guérison aléatoire ni malnutrition, bornée à [0, 1] : `h + γ_care·(h* − h)` s'il se soigne, `h − κ_U·gravité` s'il reporte (choix de l'auteur, J80 (3)), à partir de la santé perçue au TEMPS 1.1 : dès le deuxième mois d'un épisode, c'est un pas de SM3 depuis la santé d'avant la mise à jour du pas, et non la santé du mois sur lequel la décision agit (J80 (10)) ; les déclencheurs (ceux d'un mineur, tels quels) et le plan de soins en vigueur pour ce malade |
| allocation | TEMPS 2 | le chef de ménage | sa perception, son horizon H, la liste présentée (ci-dessous), et sa vue de l'allocation : état financier du foyer (trésorerie, actifs, dette et intérêts dus relus dans le Ledger par l'exécuteur ; arriérés et plafond L, état financier du foyer, SM9), revenu mis en commun du pas, coût du logement, dépense de référence, et la demande de chaque membre, en niveaux et en montants, avec sa part vitale et l'âge du membre, sans les exigences qui les ont traduites (SM6.2) ; l'état de maladie, la gravité, le statut d'activité et la part servie au pas précédent de chaque membre, chef compris, dans l'ordre du foyer (SM5 ; décision D3, J82 (3) ; J89) ; les **conditions financières** du monde (taux mensuels de la dette r_d et des actifs r_a, coussin de trésorerie c_buf de la clôture du mois, remboursement minimal m, remboursement supplémentaire ρ_x et réserve d'épargne s_res de l'exécution d'une structure ; le plafond L est dans l'état financier du foyer ; J72 (4), T-116) ; la **projection de chaque option de référence présentée**, dans l'ordre de la liste, sur son horizon (ci-dessous ; T-125, J85 ; J88) ; les déclencheurs détectés, l'état de chaque membre qu'ils nomment étant dans la vue (SM6.3, J89) ; son plan d'allocation en vigueur |
| inscription | fin du TEMPS 2, le mois qui précède la rentrée | le chef de ménage, une fois par membre concerné (SM6.1) | sa perception, son horizon H, la liste présentée (ci-dessous), et le **menu chiffré de l'inscription** : le membre dont il décide, et pour chaque membre concerné, lui compris, dans l'ordre du foyer, son identifiant, son âge et ses années validées à la rentrée, son inscription actuelle, ses frais mensuels à la rentrée aux prix du pas (`r_EDUC` de son niveau, SM4), et la **part de ces frais que l'allocation du mois couvrirait** (ci-dessous) ; les déclencheurs (`no_plan`), sans plan en vigueur (SM6.3). ⚑ La perception est celle du TEMPS 1.1 : la trésorerie et la dette qu'elle porte sont celles d'avant l'allocation du mois, déjà exécutée quand le chef décide (J87 (k)) (J87) |

La persona s'ajoute aux situations avec `LLMMind` (phase 2). En phase 1, le profil d'échafaudage est le calendrier de maturation de la v1.0 (§2.3, SM1 ; `config/profile_schedule.yaml`), que §2.4 remplacera ; A₀ (`aspiration_init`), qui ne sert qu'à l'initialisation (J41), n'est plus remis aux esprits : le modèle le lit à l'initialisation et le passe au constructeur du témoin ; le profil remis dans une situation ne contient que les paramètres d'échafaudage, par une liste explicite (`SCAFFOLD_PARAMETERS`, `config/schemas.py` ; un test exige que chaque paramètre du calendrier soit classé) (J72 (5), T-117). Depuis T-124, aucune situation ne porte plus le profil : le monde en applique les bornes, et la situation ne porte que l'horizon H du délibérant (§2.4 ; J88 (11)).

**Liste présentée** *(décision D2 de l'auteur, J82 (2) ; choix de l'auteur, J88 (6), (7) ; T-124, `world/presentation.py`)*. À chaque délibération, le monde présente au délibérant une liste ordonnée d'options, construite par la même règle et les mêmes tirages quel que soit l'esprit (même liste à état égal ; dans deux runs appariés, elle diverge avec les statu quo et les options ouvertes) : il applique ainsi les bornes de l'échafaudage que la v1.0 SM6 confiait au moteur du témoin (J55). Le **catalogue** du domaine est l'ensemble des options que le monde autorise : les trois niveaux de demande ; les options d'usage du temps ouvertes (SM6.1) ; `seek` et `postpone` ; les quatorze options de référence de l'allocation (SM6.1) ; `enroll` et `not_enroll`. La liste se construit ainsi :

1. le **statu quo** (tableau ci-dessous), restreint au catalogue, vient en tête ; il compte pour une seule option, même quand il en réunit deux (les niveaux ALIM et AUTRES d'une demande qui différaient) : la liste porte alors jusqu'à K + 1 niveaux, et un esprit peut choisir toute paire de niveaux présentés (⚑ J88 (f)) ;
2. avec la probabilité ι du délibérant, l'**option la plus gratifiante immédiatement** vient ensuite (v1.0 SM6, 1.), la première dans l'ordre mélangé s'il y en a plusieurs : `asp` ; l'option de moindre effort, sans travail ni recherche (`rest`, `inactive`, `study`) ; `seek` ; `enroll` ; toute option de référence dont la structure emprunte pour l'éducation (G5). Si la première de l'ordre mélangé est le statu quo, aucune autre n'avance (J55 ; ⚑ J88 (g)) ;
3. le reste du catalogue suit, dans un ordre mélangé ;

puis la liste est coupée à K options, K étant arrondi stochastiquement (D-03) : à K = 1, la liste se réduit au statu quo (ses deux niveaux, pour une demande qui en portait deux). Trois tirages, quel que soit le résultat (nombres aléatoires communs) : un mélange du catalogue, une uniforme pour ι, une pour l'arrondi de K. Ils viennent d'un générateur neuf, dérivé du flux `attention` de la personne, du pas, du domaine et du membre concerné (`RngStreams.for_use`) : les tirages d'une délibération ne dépendent pas des délibérations qui l'ont précédée (J88 (9)). Un catalogue vide est une erreur dure. ι agit donc par deux voies : la composition de la liste coupée à K, commune aux deux esprits, et le rang, que seul le témoin exploite à coup sûr (§1.4 ; ⚑ J88 (k)).

| Domaine | Statu quo, fait du monde (J88 (8)) |
|---|---|
| demande | niveaux de la dernière demande exécutée du membre ; `norm` avant la première |
| usage du temps | option courante (J79) ; aucun si l'occupation n'en réalise aucune |
| soins | dernière décision de soins exécutée pour ce malade, quels que soient l'épisode et le décideur ; aucune avant la première |
| allocation | option de référence de même structure que la dernière allocation exécutée ; aucune avant la première, ni après une structure libre |
| inscription | inscription actuelle du membre (J87) |

Les menus chiffrés et les projections ne portent que les options présentées, dans l'ordre de la liste ; la situation porte la liste (`presented` : options et statu quo) et l'horizon H du délibérant (`horizon`).

**Choix obligatoire** *(choix de l'auteur, J88 (7), (13))*. Le cycle de délibération refuse, avant l'exécuteur, un plan délibéré dont l'action n'est pas dans la liste (`is_presented`) : demande dont l'un des deux niveaux n'est pas présenté ; usage du temps, soins ou inscription hors de la liste ; allocation dont la structure n'est celle d'aucune option présentée. En phase 1, c'est une erreur dure, comme un plan d'un autre domaine ; SM18 dira la reprise. Seule la structure de l'allocation est libre, dans les bras B et C de M2 (`household.allocation.choice_set: free`, §1.4) ; les niveaux accordés ne sont pas contrôlés contre la liste (⚑ J88 (c)). Une option fermée n'étant jamais présentée, le refus `option_unavailable` de l'exécuteur (SM6.2) ne sert plus qu'à un plan en vigueur. ⚑ Ce que le gabarit de `LLMMind` dira de la liste (son ordre, son statu quo, sa borne K) est à trancher avant T-129, qui utilise des prompts provisoires et mesure l'accord avec le témoin : l'ordre est une information que le témoin exploite, et qu'un modèle de langage peut lire comme une recommandation ; le choix se fait sur un critère déclaré d'avance, jamais sur l'accord avec le témoin ni sur un pattern (J88 (a)). ⚑ Un esprit à K = 1 ne voit que son statu quo : le bébé garde `norm`, quel que soit l'esprit (J88 (e)).

**Faits du monde et préférences** *(J72 (4))*. Les deux esprits reçoivent le même ensemble d'informations, pour que l'écart `LLMMind` / `RuleMind` (M2) ne tienne pas à un accès différent aux faits du monde. Cet écart reste conditionné par les préférences propres du témoin (ordre des critères, seuils, retenue θ_ret, A₀), qui n'ont pas d'équivalent explicite chez `LLMMind` *(revue `methodologiste-validation`, J75)* ; sa mémoire du statu quo d'un malade d'un épisode à l'autre (⚑ J80 (g)) est devenue un fait du monde, remis aux deux esprits (J88 (8)). Un paramètre qui intervient dans un calcul du monde (exécuteur, allocation, finance) est un fait du monde : il passe par la situation. Un paramètre qui n'intervient que dans les critères du témoin est une préférence : il reste dans la configuration du témoin (SM21). ⚑ Une troisième catégorie est proposée : la **présentation commune aux deux esprits**, un choix d'expérience qui n'est ni un fait du monde ni une préférence d'un esprit (options de référence, unité de la dette projetée ; J85 (4) ; ordre de la liste présentée et option la plus gratifiante de chaque domaine, ⚑ J88 (d)).

**Projections de l'allocation** *(décision D1 de l'auteur, J82 ; T-125, J85)*. Quand le chef délibère, le monde rejoue chaque option de référence présentée (SM6.1, ci-dessus) par le calcul même de l'exécution (SM6.2), puis par les règles de la clôture du mois (SM9 : revenu des actifs, intérêts, coussin, dans l'ordre où l'exécuteur les écrit), sur les mois 0 … ⌊H⌋ de son horizon, et sur le mois suivant si H n'est pas entier (J40) ; H est lu dans son profil d'échafaudage par l'orchestrateur, le monde n'importe pas le calendrier (contrat C6). Anticipations naïves de la v1.0 SM10 : revenu mis en commun, logement, demandes, plafond L et dépense de référence constants, taux et coussin des conditions financières ; chaque membre reçoit les niveaux qu'il a demandés. Le mois 0 est donc ce que l'exécuteur écrit si le chef choisit cette option et accorde les niveaux demandés ; les mois suivants reposent sur ces anticipations et ne sont pas des faits. Pour chaque mois, la situation porte les grandeurs que lisent les critères C1 à C5, sans aucun seuil :

| Critère | Grandeur remise |
|---|---|
| C1 | part de sa demande vitale accordée à chaque membre qui en a une |
| C2 | part des coûts d'éducation demandés couverte, 1 si aucun n'est demandé |
| C3 | dette de fin de mois, intérêts compris, sur le revenu mis en commun de `debt_income_months` (12) mois, au niveau du pas ; infinie si la dette n'a aucun revenu en face |
| C4 | part couverte de chaque exigence non nulle du chef, bornée à 1 |
| C5 | trésorerie restante et actifs, en mois de dépense de référence (J54) |

Deux options de référence n'ont jamais la même structure (J88 (16)). Chaque mois porte aussi, pour chaque membre dont un coût d'éducation est demandé, la part de ce coût couverte (`schooling_by_member`), qu'aucun critère du témoin ne lit : C2 étant une part totale, elle seule distingue deux options qui ne diffèrent que par la priorité scolaire (choix de l'auteur, J88 (6) ; ⚑ J85 (7)). Par ailleurs, quand le vital absorbe toutes les ressources du foyer, toutes les options donnent le même plan ; c'est le cas le plus fréquent sous les valeurs provisoires (J54 (3), J85 (7)).

**Couverture des frais d'inscription** *(choix de l'auteur, J87 (4))*. La v1.0 SM10 inscrit « si le coût passe dans le palier éducation du gabarit ». Le monde rejoue donc l'allocation que le chef vient de choisir, par le calcul même de l'exécution (SM6.2) : même structure, mêmes niveaux accordés, mêmes finances d'avant l'exécution, avec pour seule demande d'éducation les frais, à la rentrée, de tous les membres concernés. La part couverte d'un membre est ce que ce plan lui accorde pour l'éducation, rapporté à ses frais ; 1 si ses frais sont nuls. La priorité scolaire et l'emprunt de la structure jouent, et la fratrie se dispute les mêmes ressources. C'est l'image d'un seul mois, septembre, et non une projection sur l'horizon. ⚑ Chaque part suppose toute la fratrie inscrite : sous la priorité proportionnelle, ou quand l'éducation est dans le reste (G2, G3), un budget qui paierait les frais d'un seul enfant donne à chacun une part partielle (J87 (b)). La bourse d'un membre ne paie jamais ses frais (SM6.2) : un étudiant-travailleur n'est inscrit que si le foyer les couvre.

**Modules** *(J72 (1))*. `minds/mind.py` reste une feuille : l'interface `Mind` et les situations. `LLMMind` est dans `minds/llm_mind.py` et reçoit son repli à la construction, comme un `Mind` quelconque, sans importer le témoin (contrat C10) ; le cycle cognitif de la phase 2 est dans `minds/deliberation.py`. `minds.mind` n'importe ni l'inférence, ni le témoin, ni un autre module de `minds` (contrat C11).

Le chef voit les demandes des membres telles que l'exécuteur les a traduites, en niveaux et en montants, comme le chef de la v1.0 (SM10) ; confirmé pour les phases 1 à 3, la perception des autres membres en phase 4 relevant de la table de SM5 *(J72 (3))*. Depuis T-126, il voit aussi, dans l'allocation, la maladie, la gravité, le statut d'activité et la part servie de chaque membre (décision D3, J82 (3) ; J89) ; dans la situation de soins d'un mineur, il voit la santé du mineur, sa gravité, son statut, sa part servie et sa santé projetée (J80 (2) ; J89). Le chef figure deux fois dans la situation d'allocation, par sa perception et dans la vue : le constructeur de prompts n'en présentera qu'une forme (⚑ J89 (e), SM18). La part vitale de la demande, qui contient la santé d'un malade, ne révèle donc rien que le chef ne voie : le ⚑ (a) de J75 est sans objet.

**Traces des esprits** *(J72 (2), option (b) de J70 (3) ; T-115)*. L'orchestrateur n'appelle sur un esprit que `deliberate`, qui rend un plan et rien d'autre. Chaque esprit reçoit à sa construction un collecteur de traces (`TraceSink`, `minds/traces.py` : la méthode `record` du collecteur, type d'appelable plutôt que classe abstraite, pour que `Mind` reste la seule ; J76), dans lequel il inscrit une trace par délibération (`MindTrace` : pas, personne, domaine, membre concerné `member`, type d'esprit `mind_kind`, étiquette retenue, raison, détail propre à l'esprit). Le membre concerné est le délibérant lui-même, sauf pour les soins d'un mineur *(J80)* et pour l'inscription *(J87)*, décidés par le chef. Pour le témoin, le détail porte la liste présentée et son statu quo, l'horizon H, ses critères dans l'ordre de priorité avec leurs seuils (J88 (14)), et chaque candidat évalué avec ses valeurs et les critères passés (v1.0 SM6, 6.). Le modèle construit le collecteur (`model/traces.py`) et le vide à la collecte de chaque pas ; il y joint les plans adoptés au pas (`standing_plans`, `adopted_at`), avec les déclencheurs détectés qui les ont fait adopter, et remet le tout à un observateur (`on_traces`) ; sans observateur, rien n'est gardé. L'observateur des sorties (`tables_observer`) écrit les tables Parquet `mind_traces` (une ligne par délibération ; `detail` en JSON strict, flottants non finis en texte) et `plans` (une ligne par plan adopté : pas d'adoption, échéance, plan et déclencheurs en JSON) *(T-115, J76)*. Les deux tables ont une colonne `member` : une ligne de `plans` se joint à sa trace par le pas, la personne, le domaine et le membre concerné *(J80)*. Seuls `model/` et `io/` lisent le collecteur ; le monde ne l'importe pas (règle dure 7). L'esprit ne garde rien d'autre que ce qui lui sert à décider : rien ne s'accumule en population. Le journal de l'inférence (SM18) suivra le même patron d'injection, et la trace de `LLMMind` portera l'empreinte de l'appel. *Alternative écartée :* (a) `deliberate` rend le plan et sa trace.

**Forme écrite d'une situation** *(T-127, J86)*. Une situation n'a qu'une forme écrite, un JSON canonique (`minds/situation_json.py`, `to_canonical_json`) : le domaine et tous ses champs, sans ajout ni omission ; clés triées ; montants en texte, au centime ; énumérations par leur valeur ; n-uplets en tableaux, dans l'ordre ; flottants entiers sans décimale, flottants non finis en texte (une dette sans revenu en face s'écrit `"inf"`). Deux situations égales donnent les mêmes octets. Si `output.collect.situations` est vrai, chaque ligne de `mind_traces` porte la situation remise à l'esprit, écrite avant qu'il délibère (colonne `situation`, vide sinon) ; elle vient du monde, non de l'esprit. Le constructeur de prompts (SM18) rendra la situation par cette seule fonction. S'il en montre moins (bras C de M2, §1.4), il réduit une copie de la situation avant de l'écrire ; la situation remise à l'esprit reste entière. ⚑ Ce que le prompt montre des projections de l'allocation est à décider avant T-122, au vu de leur taille (J86 (5)).

#### SM14 — Mémoire et réflexion [À RÉDIGER — phase 5]
Mémoire épisodique (récence, importance, pertinence), réflexion tous les 6 ou 12 mois selon l'âge ⚑ (Q12), leçons réinjectées dans les prompts suivants.

#### SM15 — Appraisal [À RÉDIGER — phase 5]
Schéma d'appraisal produit par l'esprit et stocké dans son état ; le monde ne le lit jamais (règle dure 7). Dimensions : ⚑ (D-18 rouverte).

#### SM16 — Délibération et plans compilés [Format de la phase 1 : Proposé (J71, T-114) ; délibération de `LLMMind` : À RÉDIGER — phase 2]
Après une délibération, l'esprit écrit un plan sous forme de règles, que le monde applique jusqu'au prochain déclencheur (SM6.3).

**Format de la phase 1** *(J71)*. Le plan compilé (`protocol/plans.py`) est ce que rend `deliberate` (SM13). En phase 1, il porte **une seule règle, inconditionnelle** : l'action du domaine (SM6.1), que le monde applique chaque mois tant que le plan est en vigueur. Le plan ne porte ni montant (règle dure 4), ni date, ni durée : l'échéance et les déclencheurs sont des règles du monde, les mêmes pour les deux esprits (SM6.3).

**Schéma.** Modèle immuable et strict, comme les actions : clé inconnue, valeur hors énumération ou conversion de type sont refusées. Son schéma JSON structurel est produit par le code et exporté dans `docs/schemas/plans.schema.json`. Il suit les règles du schéma des actions (SM6.1) : sous-ensemble standard de JSON Schema, ni titre ni description.

**Validation.** Le schéma contrôle la forme (SM18). L'orchestrateur vérifie que le domaine du plan est celui de la situation, sinon c'est une erreur dure (SM13). L'exécuteur contrôle l'action à chaque application (SM6.2).

**Reconsidération.** Le contrôle de la reconsidération est extérieur à l'esprit et identique pour les deux esprits (SM6.3) : il tient le rôle du filtre de reconsidération des architectures BDI (« filter override » d'IRMA, Bratman, Israel et Pollack 1988 ; taux de reconsidération, Kinny et Georgeff 1991) **[À VÉRIFIER]**. Le régime `on_trigger` combine une reconsidération périodique (R) et une reconsidération sur événement (déclencheurs d'état). Le témoin ajoute une persistance souple qui lui est propre : son statu quo est évalué en premier (SM21). L'hypothèse H-02 (persistance des intentions) donnerait à `LLMMind` une persistance de même nature par le prompt ; elle recoupe donc à la fois le régime `on_trigger` et le statu quo du témoin (J65 (5)).

⚑ Extensions possibles en phase 2, aucune n'étant codée : règles conditionnelles (une action par condition perçue, dans un vocabulaire fermé), durée demandée par l'esprit dans la limite de R. Elles seront à décider sur la mesure du nombre de délibérations (phase 3) et sur la fiche comportementale. L'évaluation de règles conditionnelles relèverait du monde (`world/`), comme les déclencheurs.

#### SM17 — Négociation du foyer [À RÉDIGER — phase 4]
Messages typés `DEMANDER`, `PROPOSER`, `ACCEPTER`, `REFUSER`, `CÉDER`, `CONDITIONNER` ; tours séquentiels dans un foyer ; règle de clôture selon l'institution (SM7).

### 7.3 Inférence (ODD+LLM)

#### SM18 — Prompts, client, validation des sorties, reprise et repli, journal [À RÉDIGER — phase 2]
Plan imposé par ODD+LLM :

| Bloc | Contenu à rédiger |
|---|---|
| A. Architecture cognitive | Place du modèle de langage dans le cycle de SM13 ; ce qui est généré, ce qui est calculé |
| B. Identité | Persona : blocs, origine déclarée de chaque ligne (observée, théorique, calculée), figée à l'initialisation ; aucun attribut sans rôle dans les sous-modèles |
| C. Configuration d'inférence | Fournisseur, modèle et version, date, température, top-p, nombre maximal de jetons, graine par requête (flux `inference`), mode réflexion désactivé (`config/inference.yaml`) |
| D. Sous-modèle comportemental | Gabarits de prompts in extenso (Annexe E), ordre des blocs, schéma JSON de sortie, sortie contrainte, reprise unique, repli journalisé sur `RuleMind` |
| E. Validation | Taux de sorties valides au premier essai, taux de repli (alerte au-delà de 1 % des décisions), robustesse aux prompts, au modèle et aux personas, cohérence temporelle, fuite de connaissances |

Journal : modes `live`, `record`, `replay` ; empreinte de chaque appel (prompt, paramètres, graine, réponse) ; en mode `replay`, même graine → trajectoire identique au bit près, sans réseau ni GPU (règles dures 8, 13, 15, 16).

### 7.4 Population

#### SM19 — Population de foyers EHCVM [Repris v1.0 SM20 (population) et §5.2] ; personas [À RÉDIGER — phase 7]

#### SM20 — Ajustement fin (optionnel) [À RÉDIGER — phase 8]
Ajustement fin LoRA sur les paires situation → stratégies du module chocs de l'EHCVM, un tiers des ménages réservé à la validation (P11).

### 7.5 Témoin

#### SM21 — Esprit à règles `RuleMind` [Proposé] *(J57, J67, J70, J71, J79, J80, J85, J87, J88)*
Satisficing de l'ODD v1.0 SM6 et choix du gabarit par le chef (SM10), adaptés au langage d'actions (SM6) : même interface `Mind.deliberate()`, mêmes observations, mêmes actions que `LLMMind`. Le niveau de demande ℓ choisi est émis pour ALIM et AUTRES ; l'option de référence retenue (SM6.1) donne la structure de l'action `allocate`, avec pour chaque membre le niveau qu'il a demandé ; le monde ne connaît pas les gabarits *(J67, J85)*. Le témoin rend son action dans un plan compilé à une seule règle (SM16) et délibère quand le monde le lui demande (SM6.3). Il ne lit ni les déclencheurs, ni le plan en vigueur, ni l'état des membres que portent la vue du chef et le menu de soins (J89), et ne tient plus de statu quo depuis T-124 : il parcourt la liste que le monde lui présente (SM13), statu quo en tête (J88 (14)). Jusque-là, son statu quo était sa décision précédente dans le domaine, gardée pour les soins d'un épisode à l'autre : une mémoire propre au témoin, que `LLMMind` n'avait pas (⚑ J80 (g)). C'est désormais la dernière action exécutée, remise par le monde aux deux esprits (J88 (8)). En régime `monthly`, il délibère chaque mois, comme dans la v1.0 ; en régime `on_trigger`, son satisficing n'est appelé qu'aux déclencheurs *(J71)*. Les couches V2 et V3 de la v1.0 (SM7–SM9, SM16–SM19), jamais implémentées, ne sont pas reprises sauf décision contraire de l'auteur (D-11 à D-14, D-19 ; J63). Pour évaluer une option, le chef lit sa projection dans sa situation (SM13) : depuis T-125, le témoin ne rejoue plus le calcul du monde, et n'importe ni l'allocation ni sa projection (contrat C19, J85). Aucun paramètre du monde n'entre dans sa construction *(T-116, T-125)* : φ_sub et α_asp lui parviennent par le menu chiffré des niveaux ; les taux, le coussin c_buf, ρ_x, s_res et m, par leurs effets dans les projections. Les conditions financières et les finances du foyer restent dans la situation d'allocation (SM13), où `LLMMind` les lira ; le témoin n'y lit que les projections et le niveau demandé par chaque membre. L'allocation est ainsi le seul domaine où le monde remet les grandeurs mêmes des critères ; pour la demande et l'usage du temps, il n'en remet que les composantes. Sa configuration (`RuleMindSettings`) ne garde que ses préférences : les réglages du chef (`household.allocation`), ordre des critères (Q-E), tolérance de dette, seuil du coussin du critère C5 ; et sa retenue θ_ret, par âge (`profile_schedule.restraint` ; J88 (15)). Ses aspirations A_k lui sont données à sa construction, initialisées à A₀ (§2.4, J74). Le classement de chaque paramètre qu'il lit est relu par `methodologiste-validation` *(J72 (4), T-116, J75)* :

| Paramètre | Rôle dans le monde | Classement | Voie vers le témoin |
|---|---|---|---|
| φ_sub, α_asp (`needs`) | traduction des niveaux en montants par l'exécuteur (SM6.1) | fait du monde | situation de demande, menu chiffré |
| exigences r_k aux prix du pas | besoins (SM4), traduction par l'exécuteur | fait du monde (état) | perception (SM5) et menu chiffré |
| r_d, r_a (`finance`) | intérêts et revenu des actifs à la clôture du mois (SM9) | fait du monde | conditions financières ; pour le témoin, par les projections |
| c_buf (`finance.cash_buffer_months`) | au-delà, la trésorerie va aux actifs à la clôture du mois (SM9) | fait du monde | conditions financières ; pour le témoin, par les projections |
| m, ρ_x, s_res (`finance`) | service de la dette, remboursement supplémentaire, réserve d'épargne à l'exécution d'une structure (SM6.2) | fait du monde | conditions financières ; pour le témoin, par les projections |
| plafond L | état financier du foyer (SM9) | fait du monde (état) | vue de l'allocation ; pour le témoin, par les projections |
| trésorerie, actifs, dette, arriérés, intérêts dus ; revenu mis en commun du pas ; F_house ; dépense de référence (dénominateur de C5) | état du pas | fait du monde (état) | vue de l'allocation ; pour le témoin, par les projections |
| pour chaque demande : niveaux, montants, part vitale (φ_sub·r_ALIM, et la santé si le membre est malade et ne reporte pas ses soins), âge | traduction par l'exécuteur (SM6.1) | fait du monde (état) | vue de l'allocation ; le témoin n'y lit que les niveaux, le reste lui parvient par les projections |
| ordre des critères C1–C5 (Q-E) | aucun | préférence | `RuleMindSettings` |
| options de référence (G1, G4, G5, G6 × priorité scolaire ; G2, G3 ; quatorze, J88 (6)) | catalogue de la liste présentée au chef, projetées par le monde sur son horizon (SM13) | ⚑ présentation commune aux deux esprits (proposé, J85 (4) ; les priorités scolaires étaient classées préférence, J75) | liste présentée et projections de la situation d'allocation |
| `debt_income_months` (12), dénominateur de C3 | unité de la dette projetée remise aux deux esprits (SM13) | ⚑ présentation commune aux deux esprits (proposé, J85 (4) ; était classé préférence, J75) | projections de la situation d'allocation |
| tolérance de dette D_tol, critère C3 | aucun | préférence | `RuleMindSettings` |
| seuil du coussin b_buf, critère C5 | aucun | préférence | `RuleMindSettings` |
| aspirations A_k (initialisées à A₀) | aucun | préférence (état du témoin) | constructeur (J74) |
| K, ι | longueur et ordre de la liste présentée (SM13) | échafaudage, appliqué par le monde aux deux esprits (décision D2, J82 (2) ; J88) | liste présentée |
| H | horizon des projections de l'allocation (SM13) | échafaudage | situation (`horizon`) |
| θ_ret | aucun (critère de retenue du témoin) | préférence du témoin (décision D2, J82 (2) ; J88 (15)) | `RuleMindSettings`, ancres par âge du calendrier |
| β, δ, ς | aucun ; valeurs déclarées, actives à partir de la v2 ou de la v3, non lues en V1 | préférence du témoin (décision D2, J82 (2) ; J88 (15)) | calendrier, inactifs en V1 |
| heures des options, ω_sub, seuil wc de la subsistance (`economic_params.time_use`) | issue et revenu d'une option d'usage du temps (SM6.1, SM6.2) | fait du monde | menu chiffré de l'usage du temps (J79) |
| part mise en commun `pooling` ; somme des exigences des membres ; santé de référence h*(a) | encaissement (§3.3) ; besoins (SM4) ; santé (SM3) | fait du monde (état) | situation d'usage du temps (J79) |
| γ_care, κ_U (`health`), routine `r_routine(a)` ; santé et gravité perçues du malade, h*(a) | santé du mois suivant (SM3) ; demande d'un malade qui reporte (SM6.1) | fait du monde | menu chiffré des soins (J80) |
| âges, seuil de validation et seuil du supérieur (`economic_params.schooling`) ; frais `r_EDUC` par niveau ; inscription actuelle, années validées | qui est concerné, année validée, statut (SM1, SM6.1) ; besoin d'éducation (SM4) | fait du monde | menu chiffré de l'inscription ; le témoin n'y lit que l'inscription actuelle et la part couverte (J87) |
| seuil du critère C4 (0), seuil de la retenue (1), seuil de C_études (1), critère C_études de l'inscription (seuil 1) | aucun | mécanisme du témoin (v1.0 SM6, SM10 ; J55, J79, J80, J87), sans paramètre | code du témoin |
| statu quo initial `norm` de la demande ; option la plus gratifiante de chaque domaine (`asp`, option sans travail ni recherche, `seek`, `enroll`, structure qui emprunte pour l'éducation) | ordre de la liste présentée (SM13) | ⚑ présentation commune aux deux esprits (J88 (d)) ; mécanisme du témoin jusqu'à T-124 (J55, J79, J80, J87) | liste présentée |

Le seuil b_buf du critère C5 (réserves projetées, trésorerie résiduelle et actifs, en mois de dépense de référence ; J54) et le coussin c_buf du monde sont deux paramètres distincts ; seul c_buf est lu par le monde. Dans C3, seul le produit D_tol × 12 compte (dette / revenu ≤ 12·D_tol) : c'est un seul paramètre effectif pour l'analyse de sensibilité. ⚑ Le dénominateur est le revenu mis en commun du pas, alors que la v1.0 SM10 et l'ancien commentaire de `household.yaml` disent « moyen » (J75). Les autres paramètres de `finance` (κ, fenêtre du revenu moyen, taux et remboursement de la dette d'études) ne sont pas lus par le témoin. **Asymétrie de connaissance levée** *(⚑ J75 ; décision D1, J82 ; T-125, J85)* : jusqu'à T-125, le témoin rejouait lui-même l'allocation et la clôture du mois, que `LLMMind` n'aurait connues que par les gabarits de prompts. Le monde calcule désormais ces projections et les remet aux deux esprits (SM13) ; le bras C de M2 les retire à `LLMMind` pour en mesurer l'effet (§1.4). *Alternative écartée :* déclarer cette connaissance constitutive du témoin. Dans les autres domaines, aucun calcul du témoin ne rejoue le monde (vérifié en T-125) : la part servie anticipée de C_ration et des critères de besoin, et les plafonds de la retenue, sont des anticipations de la v1.0 SM6 propres au témoin, faites sur des grandeurs que la situation remet aux deux esprits ; la santé projetée des soins est calculée par le monde (J80 (3)).

**Mécanisme** [Repris v1.0 SM6, SM10 ; amendé J88]. Les critères et leurs seuils sont ceux de la v1.0, sans changement. L'ordre des candidats (statu quo, puis, avec probabilité ι, l'option la plus gratifiante, puis le catalogue mélangé ; J55) et le budget de recherche K, arrondi stochastiquement à chaque décision (SM1), sont désormais ceux de la liste que le monde présente aux deux esprits (SM13 ; décision D2 de l'auteur, J82 (2)). Le témoin évalue les options présentées dans l'ordre reçu, pondérées sur l'horizon H de la situation, y compris sa partie fractionnaire (J40) ; il retient la première qui passe tous les critères ; sinon, repli lexicographique, la première des ex aequo l'emportant, donc le statu quo s'il est parmi elles. Il lit sa retenue θ_ret à l'âge de sa perception, pour la demande et les soins ; β = δ = 1. Il ne tire rien : `baseline/` n'importe ni `numpy`, ni `random`, ni les flux, ni la présentation, ni `cognition` (test d'architecture ; J88 (14)).

**État du témoin.** Il appartient à l'esprit, non à la personne ni au foyer (§2.2, §2.5) :

| Variable | Contenu | Initialisation | Mise à jour |
|---|---|---|---|
| `aspiration[k]` | seuils A_k par besoin | A₀(âge initial), même valeur pour chaque besoin (§2.3 de la v1.0) | aucune en V1 *(J41)* |
| *(statu quo)* | retiré depuis T-124 : le statu quo est un fait du monde, en tête de la liste présentée (SM13 ; J88 (8)) | — | — |
| *(trace)* | une trace par décision dans le collecteur injecté (SM13 ; J72 (2)), non gardée par l'esprit ; son détail reprend le journal de la v1.0 SM6, 6. : liste présentée et statu quo, horizon H, critères et leurs seuils dans l'ordre de priorité, option retenue, raison (seuil ou repli), candidats évalués dans l'ordre avec la valeur de chaque critère et son résultat (J88 (14)) | — | après chaque décision |

**Domaine `demand`** (TEMPS 1.5). Le membre choisit un niveau ℓ ∈ {`sub`, `norm`, `asp`} parmi les niveaux présentés (SM13), sur les critères de besoin et de retenue de la v1.0 SM6, à partir de sa perception, de ses aspirations, de sa retenue et de la taille du foyer ; il émet ℓ pour ALIM et AUTRES (J67 (2)).

**Domaine `time_use`** (TEMPS 1.5, avant la demande) *(v1.0 SM6 ; J79, T-106)*. Le membre choisit une option parmi les options ouvertes que le monde lui présente (SM6.1, SM13), sur les critères de la v1.0 SM6, dans l'ordre de priorité : pour un étudiant (statut étudiant ou étudiant-travailleur), C_études, C_ration, C_santé ; pour les autres, C_ration, C_santé.

- **C_ration** : `ρ̂(o) = min(1, max(0, ρ_last + π_i·Δyl(o)/D̄_foyer)) ≥ A_ALIM`, part servie anticipée bornée à [0, 1] (précision J79), où `ρ_last` est la part servie du pas précédent (perception), `π_i` la part de son revenu mise en commun, `Δyl(o)` l'écart entre le revenu anticipé de l'option et celui de l'option courante (menu chiffré, à la capacité de travail d'après la mise à jour 1.2), et `D̄_foyer` la somme des exigences des membres aux prix du pas ;
- **C_santé** : santé relative `h / h*(a) ≥ A_h`, avec la santé `h` de la perception du TEMPS 1.1 et la santé de référence `h*(a)` de la situation. La santé ne dépendant pas des heures (SM3), sa projection naïve est la même pour toutes les options : le critère ne les classe pas. Gardé tel que la v1.0 l'écrit, sur choix de l'auteur (J79 (4)) ; un lien entre effort et santé serait une extension. ⚑ Il n'est pourtant pas neutre : dès que `h / h*(a) < A_h`, aucune option ne passe, et le témoin passe au repli lexicographique. Il ne garde plus alors le premier candidat qui passe C_ration (son statu quo, s'il passe) ; il prend, parmi les candidats évalués, celui dont ρ̂ est le plus grand (après C_études), le statu quo gagnant les égalités. Le taux de repli de ce domaine mesure donc aussi la santé (J79 ⚑ (f), à confirmer par l'auteur) ;
- **C_études** (étudiant) : l'option poursuit les études (`study`, `study_work`), seuil 1.

Sous anticipation naïve, chaque critère est constant sur l'horizon. Le statu quo est l'option courante, fait du monde placé en tête de la liste présentée (SM13) ; aucun si l'occupation n'en réalise aucune. Un changement d'emploi survenu à l'étape 0.2 (perte, embauche, retraite) change en effet les options ouvertes. Le monde tient pour la plus gratifiante immédiatement l'option de moindre effort, sans travail ni recherche : `rest`, `inactive` ou `study` selon le statut (v1.0 SM6, 1. ; SM13).

**Domaine `care`** (TEMPS 1.5, après la demande) *(v1.0 SM6 ; J80, T-107)*. Le décideur choisit, pour un malade, `seek` ou `postpone` parmi les options présentées (SM6.1, SM13), sur les critères de la v1.0 SM6, dans l'ordre :

- **C_santé** : `h'(o) / h*(a) ≥ A_h`, où `h'(o)` est la santé du malade projetée au mois suivant avec l'option (menu chiffré des soins, SM13), `h*(a)` sa santé de référence, et `A_h` l'aspiration SANTÉ du décideur (J53 (c) ; choix de l'auteur, J80 (3)) ;
- **C_retenue** (si θ_ret est défini à l'âge du décideur) : demande totale du malade avec l'option ≤ plafond de la retenue, celui du domaine `demand` (`θ_ret × trésorerie / nombre de membres` si le décideur perçoit le budget, `θ_ret × Σ r_k` sous le signal « serré », satisfait sous le signal « normal » ; J53 (b)). La demande totale comprend les niveaux ALIM et AUTRES que le malade vient de demander (choix de l'auteur, J80 (4)).

Pour un mineur, le chef applique son aspiration, sa retenue et sa perception du budget à la santé et à la demande du mineur (J80 (6), à valider). Sous anticipation naïve, chaque critère est constant sur l'horizon. Le statu quo est la dernière décision de soins exécutée pour ce malade, quels que soient l'épisode et le décideur, fait du monde (J88 (8), qui remplace J80 (7)) ; aucune avant la première. Le monde tient `seek` pour la plus gratifiante immédiatement, la plus forte consommation au pas (v1.0 SM6, 1. ; comme `asp` et G5 ; J80 (8), à valider ; SM13). Le bébé n'a pas de C_retenue sur sa demande, mais ses soins en ont un, celui du chef. Avec deux options, l'option la plus gratifiante ne joue qu'en l'absence de statu quo, à la première décision pour un malade : ensuite, le statu quo vient en tête et l'autre option le suit, si K ≥ 2. ⚑ Le critère C_santé suppose que se soigner soigne : il ne lit pas si l'allocation du chef couvrira les soins (SM6.2).

Le repli compte d'abord les critères passés, puis départage par C_santé (v1.0 SM6, 5.). Sous un plafond compris entre les deux demandes totales, le témoin reporte au seuil si la maladie est légère (les deux options passent C_santé), se soigne au repli si seul `seek` passe C_santé, et reporte au repli si aucune ne le passe ; sous un plafond inférieur aux deux totaux, trésorerie nulle comprise, il se soigne (`tests/unit/test_care.py`). Le choix n'est donc pas monotone en gravité : c'est fidèle à la v1.0, ⚑ à accepter par l'auteur (J80 (f)), comme ⚑ J79 (f).

**Domaine `allocation`** (TEMPS 2, le chef). Le chef évalue les options de référence présentées (SM6.1, SM13) sur les critères du chef de la v1.0 SM10, en lisant dans sa situation la projection de chacune (SM13) : C1, le membre le moins couvert ≥ A_ALIM ; C2, la part d'éducation couverte ≥ A_ÉDUC ; C3, la dette sur le revenu ≤ D_tol ; C4, la plus faible marge `part couverte − A_k` sur ses propres exigences ≥ 0 ; C5, les réserves ≥ b_buf. Il pondère les mois sur son horizon (J40) ; une option projetée sur un autre nombre de mois que le sien est une erreur dure. Le monde tient pour la plus gratifiante toute option de référence dont la structure emprunte pour l'éducation (G5 dans la configuration, J55 ; SM13). Son action `allocate` porte la structure de l'option retenue, et pour chaque membre, dans l'ordre des demandes, le niveau demandé. Elle est donc toujours recevable (SM6.2). ⚑ Aucun critère du chef ne sépare les priorités scolaires (C2 est une part totale) : entre deux déclinaisons d'un même gabarit, le choix vient de l'ordre de la liste, du statu quo aux ex aequo, et parfois d'un écart d'arrondi entre leurs projections, que le repli lexicographique compare exactement : au pas 1 du run de référence, un écart au 7ᵉ chiffre de C2 (revue `modelisateur-cognitif` ; J88 (h)).

**Domaine `enrollment`** (fin du TEMPS 2 du mois qui précède la rentrée, le chef) *(v1.0 SM10 ; J87, T-108)*. Pour chaque membre concerné, le chef choisit `enroll` ou `not_enroll` (SM6.1), sur deux critères, dans l'ordre :

- **C_coût** : part des frais du membre que l'allocation du mois couvrirait (menu chiffré, SM13) ≥ A_ÉDUC, le seuil du critère C2 ; 1 pour `not_enroll`, qui n'a pas de frais ;
- **C_études** : le membre étudie l'année qui vient (1) ou non (0), seuil 1.

Si la part couverte atteint A_ÉDUC (à l'égalité exacte, la moyenne sur l'horizon peut arrondir au-dessous), `enroll` est la seule option qui passe les deux critères, et elle est retenue au seuil. Sinon chaque option en passe un, et le repli départage par C_coût : `not_enroll`. C'est la règle de la v1.0 SM10, « inscription si le coût passe dans le palier éducation du gabarit ». L'issue ne dépend ni du statu quo ni des tirages, dès que le monde présente les deux options au chef (K ≥ 2, acquis au-delà de 6 ans dans le calendrier). Le statu quo, l'inscription actuelle du membre, est un fait du monde ; le monde tient `enroll` pour la plus gratifiante, la plus forte consommation (SM13). ⚑ L'âge, le niveau et le sexe du membre ne pèsent pas dans cette règle ; le menu remet l'âge et le niveau aux deux esprits, pas le sexe (J87 (c)).

**Aléa** *(amendé J88)*. Le témoin ne tire rien. La liste qu'il parcourt est tirée par le monde dans le flux `attention` du délibérant, par un générateur propre à chaque délibération, dérivé du pas, du domaine et du membre concerné (SM13 ; J88 (9)) : un mélange du catalogue, une uniforme pour l'impulsivité, une uniforme pour l'arrondi de K, quel que soit le résultat (nombres aléatoires communs). Les tirages d'une délibération ne dépendent donc plus du nombre de délibérations qui l'ont précédée ; jusqu'à T-124, chaque témoin tirait à la suite dans le flux `cognition` de sa personne, et une délibération de soins décalait les décisions suivantes du décideur. ⚑ J80 (e) demeure pour les échéances : en régime `on_trigger`, l'échéance de chaque plan adopté est tirée à la suite dans le flux `plans` du décideur, si bien qu'un plan de soins décale les échéances de ses autres plans.

**Statu quo** *(décision D2 de l'auteur, J82 (2) ; J88 (8))*. Le statu quo est un fait du monde, placé en tête de la liste présentée (SM13) : la dernière action exécutée pour la demande, les soins (par malade, quel que soit le décideur) et l'allocation ; l'état du membre pour l'usage du temps et l'inscription. Il est le même pour `LLMMind`, pour le témoin et pour un témoin de repli (SM18), quel que soit l'esprit qui a décidé. Pour l'allocation, c'est l'option de référence de même structure que la dernière allocation exécutée, rangée sous le chef : ⚑ un nouveau chef (SM7) partirait sans statu quo ; sans objet sous D-24 (J88 (b)). ⚑ Après une structure libre de `LLMMind` (bras B et C de M2), qui n'est celle d'aucune option de référence, le chef n'a pas de statu quo (J88 (b)).

**Non-régression.** Le passage du satisficing derrière `Mind.deliberate()` (T-113) ne change pas la trajectoire : le run de référence (seed 42, 240 mois) produit au Ledger les mêmes 1 869 écritures, d'empreinte SHA-256 `8214d6a4…6141e` (J66, J69), et ses 1 680 décisions (240 allocations, 1 440 demandes) sont, une à une, celles du code d'avant T-113. Les deux empreintes, Ledger et décisions des témoins, sont fixées par un test de non-régression (J70). Le passage aux plans compilés (T-114) ne les change pas : le run de référence est en régime `monthly` (J71). Depuis T-105 (J78), `Cg` est écrit au Ledger : l'empreinte du Ledger devient `c1970d7d…` (4 029 écritures) ; hors des écritures de `Cg`, le Ledger est identique au bit près et l'empreinte des décisions est inchangée (`504aa06a…`), ce que fixe un test d'intégration. L'usage du temps (T-106, J79) change délibérément la trajectoire : trois membres du foyer stylisé (le père, la mère, l'aîné) en décident chaque mois en régime `monthly`, et le travail de subsistance change les revenus. Nouvelles empreintes (`GOLDEN:`) : Ledger `85a92a8b…` (5 249 écritures), décisions `31d64c1d…` (2 400 : 720 usages du temps, 1 440 demandes, 240 allocations). Le recours aux soins (T-107, J80) la change aussi : chaque membre perçu malade fait l'objet d'une décision de soins, et un report change la demande SANTÉ du malade. Nouvelles empreintes (`GOLDEN:`) : Ledger `e64c49a8…` (5 262 écritures), décisions `8f493358…` (2 551, dont 151 décisions de soins ; l'empreinte des décisions compte désormais le membre concerné). L'inscription (T-108, J87) la change à partir de la première rentrée. Nouvelles empreintes (`GOLDEN:`) : Ledger `3cebcf23…` (5 686 écritures), décisions `8bc0c796…` (3 049 : 1 181 usages du temps, 1 440 demandes, 151 soins, 240 allocations, 37 inscriptions). Sans rentrée ni entrée sur le marché du travail à 15 ans, les décisions et le Ledger hors `Cg` sont ceux d'avant T-108 au bit près, dans les deux régimes. **Constat sur ce run** (une graine, valeurs provisoires) : les 37 décisions sont `not_enroll`, et les trois inscrits quittent l'école à la première rentrée. Du pas 2 au pas 8, l'allocation n'accorde rien à l'éducation. Deux causes au pas 8 (trajectoire de T-108) : le vital et le logement dépassent la trésorerie, et l'option retenue par le chef (G6, cadet d'abord) n'emprunte pas pour l'éducation, alors qu'il reste du crédit ; rejoué avec G5, le même mois couvrirait tous les frais. Aux pas 20 et 32, aucune option de référence n'atteint A_ÉDUC. Le constat dépend donc des valeurs provisoires de l'économie du foyer (J54 (3), J85 (7)) et des choix d'allocation du témoin. Rien n'est réglé sur la scolarisation : P8 et P10 sont des patterns de validation (règle dure 11). La liste présentée par le monde (T-124, J88) change de nouveau la trajectoire : les tirages viennent d'un autre générateur, le catalogue de l'allocation a quatorze options, et le statu quo est la dernière action exécutée. Nouvelles empreintes (`GOLDEN:`) : Ledger `497ef6d2…` (5 730 écritures), décisions `f77bfae7…` (3 049) ; l'empreinte des décisions compte la liste présentée et le statu quo à la place de K. **Constat sur ce run** (une graine, valeurs provisoires ; run illustratif) : les 37 décisions d'inscription sont `not_enroll`, par repli, comme avant T-124 ; le chef retient G6 par repli aux 240 pas, cadet d'abord à 239 ; quand les options présentées ont les mêmes grandeurs (J85 (7), compté avant T-124, non recompté), l'identifiant retenu vient du départage, statu quo en tête. Au pas 8, la liste comprend G5 (aîné d'abord) et le repli retient G6 ; le rejeu avec G5 et les pas 20 et 32 cités plus haut portent sur la trajectoire de T-108 et n'ont pas été refaits. Ces constats ne guident ni le calage (D_tol, A₀), ni l'ordre des critères (Q-E), ni la présentation (ι, option la plus gratifiante) : P8 et P10 sont des patterns de validation (règle dure 11).

---

## Annexe A — Registre des décisions

Registre D-01 à D-25 (`docs/DECISIONS.md` §0) et son statut face à l'architecture à agents LLM (§7, J63) ; décisions de cadrage C1–C6 (J56 à J61) ; branche de sauvegarde (J62).

## Annexe B — Architecture logicielle

Architecture cible : feuille de route v3, section 3. Couches : `core/`, `config/`, `world/`, `protocol/`, `minds/`, `baseline/`, `inference/`, `nta/` (lecture seule), `population/`, `model/`, `io/`. Contrats d'import tenus par `lint-imports` (`pyproject.toml`). Depuis T-110, les modules du monde sont dans `world/` ; `world/accounts.py` (plan de comptes) ne figure pas dans l'arborescence cible ⚑ (J66). Depuis T-112, `world/executor.py` est le seul module qui écrit au Ledger (SM6.2 ; `tests/architecture/test_single_writer.py`) ; il a absorbé `world/actions.py`. Le calcul de l'allocation, en fonctions pures, est dans `world/allocation.py`, que la projection réutilise ; ce module ne figure pas non plus dans l'arborescence cible ⚑ (J69). Depuis T-111, `protocol/actions.py` porte le langage d'actions (SM6.1) ; il ne dépend que du noyau (contrat C9), et son schéma JSON est exporté dans `docs/schemas/actions.schema.json` (J67). Depuis T-113, `minds/mind.py` porte l'interface `Mind` et les situations de la phase 1 (SM13) ; le témoin est dans `baseline/` : `rule_mind.py` (l'esprit et son état), `satisficing.py` (le moteur), `domains.py` (domaines `demand` et `allocation`) et, jusqu'à T-125, `templates.py` (gabarits G1–G6, leur compilation et la projection du chef). Les anciens paquets `decision/` et `economy/` sont supprimés ; `cognition/` garde la maturation (future `minds/scaffold.py`) et l'appraisal de la v1.0. Seul le modèle construit un témoin : le monde, les agents et `minds/mind.py` n'importent pas `baseline/` (contrat C10) ; les esprits et le témoin n'importent ni les agents, ni le modèle, ni les sorties (contrat C7) ; hors des esprits, un esprit n'est appelé que par `deliberate()` (`tests/architecture/test_minds.py`) (J70). Depuis T-114, `protocol/plans.py` porte le format des plans compilés (`Plan`, SM16) et le vocabulaire des déclencheurs (`Trigger`, SM6.3). Le schéma JSON des plans est exporté dans `docs/schemas/plans.schema.json`. `world/triggers.py` porte le contexte d'un plan et la détection des déclencheurs, en fonctions pures, sans tirage. Le foyer (`agents/household.py`) tient les plans en vigueur et fixe l'échéance d'un plan à son adoption, en tirant R dans le flux `plans` de la personne : le monde n'importe pas le calendrier d'échafaudage (contrat C6). L'allocation calculée du mois, distincte des plans compilés, est `household.allocation`. `deliberate` rend un plan (SM13). Le régime de délibération est la clé `deliberation.regime` de `simulation.yaml` (J71). `minds/mind.py` ne porte que l'interface et les situations ; `LLMMind` sera dans `minds/llm_mind.py`, son repli injecté par le modèle, et le cycle cognitif dans `minds/deliberation.py` (contrat C11) ; les traces passent par `minds/traces.py` et le collecteur de `model/traces.py` (J72 (1), (2)). `world/allocation.py` et `world/accounts.py` figurent désormais dans l'arborescence cible de la feuille de route. Depuis T-116, `world/needs.py` porte le menu chiffré des niveaux (`LevelMenu`, `level_menu`) et `world/allocation.py` les conditions financières (`FinancialConditions`), que l'orchestrateur calcule et place dans les situations ; `minds/mind.py` les importe du monde, comme la perception. `world/triggers.py` portait la remise des déclencheurs au délibérant selon sa vue (`delivered`, J72 (3), (4) ; J75), retirée par T-126 (J89). Depuis T-126, `world/perception.py` porte aussi `MemberView`, que `agents/budget.py` construit à partir des perceptions du TEMPS 1.1, et le menu de soins (`world/health.py`) l'état du malade (J89). Depuis T-115, `minds/traces.py` (feuille, contrat C12) porte la trace d'une délibération (`MindTrace`) et le type du collecteur (`TraceSink`) ; `model/traces.py` porte le collecteur du run, injecté par le modèle dans chaque esprit et vidé à chaque pas, et l'écriture des tables `mind_traces` et `plans` (`io/parquet.py`). Le témoin n'a plus de journal. `minds/mind.py` n'importe ni l'inférence, ni le témoin, ni un autre module de `minds/` (contrat C11) ; hors de `model/`, d'`io/` et des esprits, aucun paquet n'importe les traces (contrat C13). Le modèle écrit par `io/`, qui ne dépend que du noyau (contrat C14) : charger le modèle charge donc pyarrow (J72 (1), (2) ; J76). Depuis T-105, `Cg` est calculé par `public_inkind` de `world/environment.py` et écrit par l'exécuteur ; `nta/measure.py` réunit les comptes comportementaux et l'imputation, que le contrat C3 garde indépendants ; `model/nta_tables.py` porte l'observateur `on_measure` et l'écriture des tables `nta_*` ; `config/nta.yaml` porte les conventions de mesure. La mesure ne lit, hors du Ledger, que le chef et les âges (contrat C15), et l'imputation ne dépend que du noyau (contrat C16) (J78). Depuis T-106, `world/environment.py` porte aussi les règles du monde de l'usage du temps (options ouvertes, option courante, issue d'une option, `w_sub`, revenu d'une occupation et menu chiffré `TimeUseMenu`) ; il importe `TimeUseOption` du protocole, comme `world/needs.py` importe `DemandLevel`, et `minds/mind.py` importe `TimeUseMenu` du monde, comme `LevelMenu`. `executor.execute_time_use` contrôle l'action et rend son issue sans écrire ; `baseline/domains.py` porte aussi le domaine `time_use` du témoin ; `world/triggers.py` compare les options ouvertes (déclencheur `options`) (J79). Depuis T-107, `world/health.py` porte la santé projetée d'un mois (`projected_health`) et le menu chiffré des soins (`CareMenu`, `care_menu`) ; `world/allocation.py` traduit la demande selon la décision de soins (`with_care` ; base de demande `care_postponed`) ; `executor.execute_care` contrôle l'action et rend la demande du malade, sans écrire ; `baseline/domains.py` porte le domaine `care` du témoin. Le foyer tient les plans en vigueur par décideur, domaine et membre concerné (`PlanKey`) ; les traces et les tables `mind_traces` et `plans` portent le membre concerné. `world/health.py` importe `world/allocation.py` (`with_care`) et `CareOption` du protocole ; `minds/mind.py` et `baseline/domains.py` importent `CareMenu` du monde, comme `LevelMenu` et `TimeUseMenu`. Le contrat C17 interdit à `world/needs.py`, `world/allocation.py` et `world/executor.py` d'importer `world/health.py` : il fixe ce sens et empêche le cycle inverse. La règle du décideur des soins est `executor.care_decider`, lue par le foyer et par l'exécuteur (J80). Depuis T-118, `__main__.py` porte la commande `run` (une graine ou une plage) et `model/runner.py` le pilote d'un run : les pas un à un, les écritures du Ledger et les événements de chaque pas, un groupe de lignes Parquet par année simulée, `run.json` et le compte des consultations (`world.triggers.Consultation`), remises à la collecte de chaque pas avec les traces (`StepTraces`) ; `core/types.household_of` rend le foyer d'une personne (J83). Depuis T-128, `model/deliberation.py` fait tourner le cycle de délibération de chaque sous-phase (`run_subphase`, résolveur `resolve_inline`) sur les points de décision que préparent `agents/household.py` et `agents/budget.py` (`DecisionPoint`) ; il note les consultations à leur détection, et le foyer n'appelle plus aucun esprit (J84). Depuis T-125, `world/projection.py` projette les options de référence de l'allocation, que `agents/budget.py` place dans la situation du chef quand il délibère ; `world/perception.py` porte leur type (`OptionOutlook`, `MonthOutlook`). `baseline/templates.py` est supprimé : les gabarits G1–G6 sont dans `household.yaml`, et le contrat C19 interdit au témoin d'atteindre l'allocation et sa projection autrement que par les types de sa situation. `config/schemas.py` importe la structure de l'action du protocole, pour valider les options de référence ; les conventions de la mesure NTA ont donc leur propre module (`config/nta.py`, briques communes dans `config/base.py`), et la mesure n'atteint toujours pas le protocole (contrat C15) ; la configuration n'importe que le noyau et le protocole (contrat C20) (J85). Depuis T-127, `minds/situation_json.py` donne la forme écrite d'une situation ; le modèle l'appelle à la remise des situations au résolveur, si `output.collect.situations` le demande, et `model/traces.py` joint le texte à la ligne de `mind_traces`. Ce module n'importe des esprits que l'interface (contrat C21) (J86). Depuis T-108, `world/schooling.py` porte les règles de la scolarité (calendrier, membres concernés, année validée, statut à la rentrée) et le menu chiffré de l'inscription (`EnrollmentMenu`) ; il n'importe pas l'allocation, pour que le témoin lise le menu sans l'atteindre (contrat C19). La couverture des frais est dans `world/projection.py` (`education_coverage`), sur les entrées de l'allocation du mois que le foyer garde (`AllocatedMonth`). `agents/schooling.py` applique la rentrée et l'assiduité et prépare les points de décision ; `executor.execute_enrollment` contrôle l'action sans écrire ; `baseline/domains.py` porte le domaine `enrollment` du témoin (J87). Depuis T-124, `world/presentation.py` porte la présentation des options (`present`, `Attention`, `Presentation`) et ce que le monde tient, domaine par domaine, pour l'option la plus gratifiante ; `core/rng.py` porte l'arrondi stochastique (`stochastic_round`, venu de `cognition/maturation.py`) et les générateurs propres à une délibération (`RngStreams.for_use`) ; `PersonAgent.present` applique K et ι de la personne ; le foyer tient la dernière action exécutée (`last_actions`) ; `model/deliberation.py` contrôle que le choix est dans la liste (`is_presented`). La mesure n'importe pas la présentation (contrat C15) ; le témoin n'importe ni la présentation, ni les flux, ni `cognition`, ni `numpy`, ni `random` (test d'architecture) (J88).

## Annexe C — Hypothèses comportementales

Registre `config/hypotheses.yaml` (T-103, J65). Chaque hypothèse : identifiant `H-nn`, intitulé, texte exact injecté dans le prompt, citation (référence, passage localisé, statut de vérification), nature (théorique ou observée), portée (domaines de décision de SM6.1, bornes d'âge ; jamais un rôle), patterns concernés, statut (proposée, active, inactive, retirée), date et entrée du journal. Une hypothèse active exige une source vérifiée et localisée. La liste des hypothèses actives et leur empreinte (`active_hypotheses_hash`) sont enregistrées dans chaque run. Liste initiale : H-01 à H-04, toutes proposées (Q6).

## Annexe D — ⚑ Questions ouvertes

| # | Question | Proposition (rapport n° 2) | Phase concernée |
|---|---|---|---|
| Q2 | Objet du mémoire : la famille mesurée par les NTA, ou la méthode de simulation générative | La famille, avec un chapitre méthodologique sur la validation des agents LLM | Rédaction |
| Q3 | Périmètre | Foyer stylisé, puis 20 à 100 foyers EHCVM reliés ; 1 000 foyers en perspective | 7 |
| Q4 | Règle institutionnelle de référence | « Chef arbitre » ; les trois autres en scénarios | 4 |
| Q5 | Réseau entre foyers dès la première version | Réseau minimal (parenté, demandes d'aide), tontines ensuite | 7 |
| Q6 | Liste initiale des hypothèses et sources | Registre `config/hypotheses.yaml`, statut « proposée » (T-103) | 2 |
| Q7 | Statut de la calibration | Choix des personas, des hypothèses actives et de l'ajustement fin, sans pattern de validation | 9 |
| Q8 | Accès au module chocs de l'EHCVM | Demande à l'ANSD ; personas synthétiques en attendant | 8 |
| Q9 | Modèle de langage | Qwen3-8B, sans mode réflexion ; un second modèle ouvert pour la robustesse | 3 |
| Q10 | Répartition des patterns, gel des prompts et des hypothèses, tolérances | Gel daté avant tout run de validation ; tolérances à fixer | 9 |
| Q11 | Réflexion périodique = apprentissage individuel au sens d'ODD | À valider | 5 |
| Q12 | Paramètres d'échafaudage par âge | Trancher chaque valeur avant la construction des esprits, avec une justification tirée de la littérature | 2 |
| Q13 | Cohorte fixe sur vingt ans | Cohorte fixe pour le foyer stylisé ; départ de l'aîné dans la version en réseau | 7 |
| J89 | (a) Dans les soins, le déclencheur `demand` renvoie aux niveaux demandés par le malade, que le menu ne nomme pas (il en donne les montants). (b) Asymétrie : `LLMMind` lit l'état des membres en clair, le témoin seulement à travers les projections et le revenu ; scénarios M17 exposés. (c) Retard du statut, lu avant l'usage du temps du pas (J79 ⚑ (a)). (d) Ce que le chef voit d'un membre dépend encore du domaine. (e) Le chef figure deux fois dans la situation d'allocation. (f) Vue construite à partir de la perception des membres, exacte en phase 1. | (a), (e) avec les gabarits de prompts (T-122) ; (b) patterns concernés à désigner avec `methodologiste-validation`, avant M2 ; (c) avec J79 ⚑ (a) ; (d), (f) table « qui perçoit quoi » de la phase 4 (SM5) | 2–4 |
| J88 | (a) Ce que le prompt dira de la liste présentée : son ordre, son statu quo, sa borne K ; un modèle de langage peut lire l'ordre comme une recommandation, et l'étiquette du statu quo comme un défaut. (b) Statu quo de l'allocation : aucun après une structure libre (bras B et C) ; rangé sous le chef, il ne passerait pas à un nouveau chef. (c) Bras A : les niveaux accordés ne sont pas contrôlés contre la liste. (d) Classement de l'option la plus gratifiante de chaque domaine, passée du témoin au monde ; plusieurs de ces choix touchent P8 et P10 (G5, `study`, statu quo de l'usage du temps, ι). (e) Un esprit à K = 1 ne voit que son statu quo : le bébé garde `norm`. (f) Unité d'option de la demande : niveau ou paire de niveaux ; un statu quo de deux niveaux donne une liste de K + 1 niveaux et sort de l'espace d'action du témoin. (g) L'impulsivité peut retenir le statu quo lui-même, et alors aucune autre option gratifiante n'avance (règle de J55). (h) Les priorités scolaires du chef témoin se départagent par l'ordre, le statu quo et des écarts d'arrondi. (i) θ_ret, préférence qui varie avec l'âge, se mêle au gradient d'échafaudage dans le test M1. (j) Voie par laquelle M bornera la mémoire. (k) Asymétries entre esprits dans M2 : usage de l'ordre et des deux voies de ι, cadre d'attention du témoin imposé, même liste seulement à état égal, information remise non lue par le témoin. (l) `perception` et `aspiration_adaptation` non classés ; provenance de ι. (m) Graine d'inférence par délibération ; position de l'option choisie dans les traces. | (a) avant T-129, sur un critère déclaré d'avance (validité, jetons), jamais l'accord avec le témoin ; mesurer l'effet de position contre deux bases (« toujours le statu quo », tirage uniforme dans la liste) ; (b), (c), (f) avec SM18 ; (d) présentation commune (J85 (4)), avec un champ `patterns`, une condition ι = 0 et le gel des prompts ; (e) avec D6 ; (g), (h) à trancher par l'auteur, une option changerait les empreintes ; (i) fixer ou rapporter θ_ret dans M1 ; (j) phase 5 ; (k) conditions de lecture de M2 (§1.4) ; (l) `bibliothecaire` ; (m) avant le premier run de `LLMMind` | 1–2 |
| J87 | (a) Dans le run de référence, l'allocation n'accorde plus rien à l'éducation, et le témoin n'inscrit personne : effet des valeurs provisoires et de l'option d'allocation retenue, qui n'emprunte pas pour l'éducation. (b) Chaque part couverte suppose toute la fratrie inscrite. (c) Le sexe du membre n'est pas remis au chef. (d) Ni l'obligation scolaire ni la gratuité ne sont représentées ; un seul montant moyen de frais par niveau. (e) L'année est validée même si les frais n'ont pas été payés. (f) Un élève d'au moins 18 ans, avant 13 années validées, n'a pas d'option d'usage du temps | (a) à relire après le calage de l'économie du foyer, fait sans regarder P8 ni P10 ; (b) et (e) à accepter ou à revoir par l'auteur (séance D7) ; (c) à trancher avant T-122, avec le registre d'hypothèses ; (d) scénario possible ; (f) garder la v1.0, ou ouvrir l'usage du temps à tout inscrit d'au moins 18 ans | 1–2 |
| J86 | (5) La situation d'allocation, projections comprises, est probablement trop longue pour être mise telle quelle dans un prompt (jetons non mesurés) ; (4) clé `output.collect.situations` au lieu de `traces.situations` | (5) Décider avant T-122 ce que le prompt montre des projections (mois, arrondi, regroupement des membres égaux), le même choix pour les bras A et B ; mesurer les jetons dans l'essai T-129 ; (4) à valider | 1–2 |
| J85 | (4) La liste des options et le 12 de C3 ne sont ni des faits du monde ni des préférences. (5) Contenu des bras A et C de M2. (6) G2 et G3 figurent trois fois parmi les options de référence, avec la même structure : les doublons consomment le budget de recherche K du témoin. (7) Rien, dans les grandeurs remises, ne dit quel élève est servi ; et sous les valeurs provisoires, le déficit du foyer rend toutes les options identiques dans la plupart des mois | (4) Une troisième catégorie, « présentation commune aux deux esprits » ; (5) en A, niveaux accordés = niveaux demandés ; en C, la liste des options sans leurs grandeurs ; (6) retirer les doublons en T-124, dont les empreintes changent de toute façon — fait (J88 (6)) ; (7) à trancher par l'auteur avant les gabarits de prompts (T-122) : ajouter la part d'éducation couverte de chaque élève, ou retirer la priorité scolaire des options de référence — part de chaque élève ajoutée (J88 (6)) ; l'identité due au déficit relève de la calibration | 1–2 |
| J84 | Règle dure 2 et envoi groupé à l'inférence (T-123) : la revue du 2026-12-20 prévoit un résolveur par lots pour `LLMMind`, mais un résolveur propre à un type d'esprit pourrait rendre des plans sans passer par `Mind.deliberate`, donc former un second point polymorphe | Un seul résolveur par run, commun à tous les esprits, qui ne règle que l'ordre et la concurrence des appels ; tout plan vient de `Mind.deliberate` du décideur, et revient avec la clé de sa requête, que le cycle contrôle | 2–3 |
| J83 | Tables d'état (`person_steps`, `household_steps`, colonnes de l'ancien état, J35), scénarios de SM2 (ODD v1.0) et table `decisions` de `specs/04` §2.6 (J76 (6)) : aucun ticket de la feuille de route v3 ne les produit ; l'esprit des membres n'est pas encore une clé de configuration | Placer un ticket pour les tables d'état et les scénarios ; retirer ou garder `decisions` ; faire de l'esprit une clé de configuration en phase 2 | 1–2 |
| J64 | Points signalés par le journal : lots L5, L6 (le lot L4b est terminé : J79, J80, J87) ; hypothèses et patterns de validation ; édition de l'EHCVM. Le point (1), gabarits et langage d'actions, est tranché par J67 (option (b)) ; ses détails (combinaisons, demande à deux niveaux) restent à valider | — | 0–2 |

Restent ouvertes, reprises de l'ODD v1.0 (Annexe D) : Q-B (travail domestique), Q-C (sexes), Q-D (secteur et statut à t = 0), Q-E (critères du chef, pour le témoin), Q-F (tolérances), Q-G (travail des moins de 15 ans), Q-J (gel de la répartition des patterns), Q-K (fréquence des chocs de santé), Q-L (TVA dans les NTA, tranchée par J78 ; reste la base de prix des profils CREFAT pour P3), Q-M (paramètres de la V2 du témoin ; « R avant 6 ans » tranché à titre provisoire, SM6.3, J71 ⚑), Q-N (cohérence des valeurs provisoires). Q-H (mois de rentrée) est tranchée : octobre, décision le mois précédent (J87 (2)).

## Annexe E — Prompts in extenso [À RÉDIGER — phase 2]

Un gabarit par domaine de la phase 1 : `time_use`, `demand`, `care`, `allocation`, `enrollment` (SM13, SM18).

---

*Fin du squelette — ODD v2, 18 décembre 2026.*
