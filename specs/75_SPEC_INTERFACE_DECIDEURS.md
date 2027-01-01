# 75 — Interface pour les décideurs publics : données, calage, scénarios, résultats et interprète

> **Statut : proposition du 2026-12-28, à valider par l'auteur ; numéros de tickets réservés à la feuille de route (J109, J110).** Ce document complète `70_SPEC_UX_UI.md`, qui décrit une plateforme scientifique pour le chercheur, et `60_SPEC_API.md`. Il en reprend les règles qui restent valables (S7 : l'interface ne calcule aucun indicateur ; incertitude toujours affichée ; mention « illustratif » permanente) et ajoute un **mode décideur**, destiné à des utilisateurs sans profil technique. La feuille de route place l'API et l'interface après la phase 9 ; le calendrier proposé est au §8.

---

## 1. Deux modes, une seule plateforme

| | Mode décideur (nouveau) | Mode chercheur (`70`, maquette du 21 décembre) |
|---|---|---|
| Public | Ministères, collectivités, partenaires techniques et financiers, ONG | L'auteur, le jury, des modélisateurs |
| Question type | « Que se passerait-il pour les foyers si… ? » | « Le modèle est-il juste, calé, stable ? » |
| Vocabulaire | Mesures, foyers, âges, coût public | Graines, régimes, patterns, invariants |
| Résultat | Quelques chiffres clés avec leur incertitude, une explication en langage clair, les limites | Toutes les tables, traces de décision, diagnostics |
| Peut modifier | Les mesures d'un scénario, dans les bornes autorisées | Tout ce que la configuration permet |

Un même résultat se lit dans les deux modes. Le mode décideur ne montre jamais un chiffre que le mode chercheur ne pourrait pas retrouver (même `run_id`, même table).

---

## 2. Parcours du décideur, en quatre écrans

### Écran 1 — « Quelle question vous posez-vous ? »

- Des cartes rédigées en langage courant, une par politique du catalogue (`55`, §2.2) : « Rendre les soins gratuits pour les jeunes enfants », « Supprimer les frais de scolarité », « Verser une bourse familiale », « Le prix des denrées augmente »…
- Chaque carte indique en une ligne ce que le modèle sait faire et ce qu'il ne sait pas faire (par exemple : « pas d'effet sur l'offre de soins »).
- Le décideur peut cocher **plusieurs mesures** pour étudier leur combinaison (`55`, §3 bis). L'interface explique alors : « nous calculerons l'effet de chaque mesure seule, puis des mesures ensemble ».
- Il peut aussi décrire sa question librement. L'interprète (§5) la reformule alors en mesures du catalogue et lui demande de confirmer. Rien n'est lancé sans cette confirmation.

### Écran 2 — « Réglez la mesure »

- Des curseurs et des listes, jamais un fichier YAML : taux de subvention, tranche d'âge concernée, montant et rythme d'une bourse, ampleur et durée d'une hausse de prix, date de début.
- Chaque réglage est borné par le registre des paramètres. En dehors des bornes, le réglage est refusé avec une explication.
- Un encadré traduit le réglage en phrase : « À partir d'octobre, les familles ne paient plus l'école de la 1re année à la terminale. L'État prend en charge ce coût. »
- Une estimation du **coût public mécanique** (prix × bénéficiaires du foyer type), avant toute simulation, marquée comme estimation.
- Le choix du foyer étudié : le foyer type du modèle aujourd'hui ; plus tard, des profils de foyers issus de l'EHCVM (urbain ou rural, taille, revenu), avec leur poids dans la population.

### Écran 3 — « Lancer »

Deux niveaux de réponse, présentés honnêtement :

| Réponse | Moteur | Délai | Usage |
|---|---|---|---|
| **Rapide** | Témoin (règle de décision fixe), 100 graines | quelques minutes | Effet mécanique de la mesure ; exploration |
| **Complète** | LLM (Qwen3-8B), graines prévues par le plan, rejouables | plusieurs heures (file de calcul GPU) | Réponse comportementale des foyers ; étude publiée |

- Une réponse déjà calculée (même scénario, mêmes réglages, même version du modèle) est réutilisée immédiatement depuis le catalogue des runs.
- L'interface montre la file d'attente et prévient par notification quand la réponse complète est prête.

### Écran 4 — « Ce que montre la simulation »

De haut en bas, du plus simple au plus détaillé :

1. **Bandeau de confiance**, toujours visible : un badge parmi `Illustratif (monde non calé)`, `Calé sur l'EHCVM <année>`, `Validé sur les profils NTA <année>`. Il est calculé à partir des métadonnées du run, jamais saisi à la main.
2. **Trois à cinq chiffres clés**, en écart à la situation sans la mesure, chacun avec son intervalle et une phrase : « Part des années d'enfance passées à l'école : +x points (entre a et b) ».
3. **Qui gagne, qui perd, à quel âge** : le profil NTA par âge (consommation, revenu du travail, déficit du cycle de vie), avec et sans la mesure, sur la même échelle ; zones colorées selon l'écart ; survol = valeur et intervalle.
4. **Mesures combinées** : barres décomposées en effet de chaque mesure et interaction, avec la mention « non distinguable d'une somme » quand l'interaction n'est pas significative.
5. **L'histoire d'un foyer** : une trajectoire type, mois après mois, avec les décisions marquantes (« octobre an 2 : le chef inscrit l'adolescente ») et leurs raisons, telles que l'esprit les a écrites.
6. **Coût public** cumulé, placé à côté des effets.
7. **Limites** de la réponse, issues de `55` §2.3 et des métadonnées (scénario `ILLUSTRATIVE`, données d'une seule année, etc.).
8. **Exporter une note** : PDF de deux pages (question, réglages, chiffres clés, graphique par âge, limites, références du run).

Règles d'affichage pour un public non technique :

- Un nombre a toujours une unité et une période : « FCFA par mois », « points de pourcentage ».
- Pas de jargon sans explication au survol : « déficit du cycle de vie », « intervalle »… Un glossaire court reprend celui du guide de compréhension.
- Pas de valeur sans intervalle quand elle vient de plusieurs graines. Un écart dont l'intervalle contient zéro est écrit « pas d'effet distinguable ».
- Le rouge est réservé à une dégradation (déficit, pauvreté), comme dans `70`.
- Accessibilité : contraste AA, navigation au clavier, textes alternatifs des graphiques générés à partir des données ; interface en français, avec le wolof envisageable pour les libellés.

---

## 3. Données : téléverser les EHCVM de différentes années

### 3.1 Parcours (mode chercheur, ou administrateur de la plateforme)

1. **Téléverser** les fichiers d'une vague EHCVM (Stata `.dta` ou CSV) et, séparément, les profils NTA (CREFAT).
2. **Reconnaître la vague** : l'année et la version sont détectées d'après le dictionnaire des variables, puis confirmées par l'utilisateur.
3. **Relier les variables** : un dictionnaire d'harmonisation par vague (`data/dictionaries/ehcvm_<vague>.yaml`) fait correspondre les variables de l'enquête aux variables du modèle (âge, sexe, années d'études, statut d'emploi, secteur, revenu, dépenses par poste, santé, chocs, poids). Les écarts entre 2018-2019 et 2021-2022 sont traités dans ce dictionnaire, jamais dans le code.
4. **Contrôler** : valeurs manquantes, bornes, cohérences ; rapport affiché avant toute utilisation.
5. **Réserver la validation** : un tiers des ménages, tiré avec une graine enregistrée, est mis de côté et **verrouillé**. Ils ne servent jamais au calage, et l'interface ne permet pas de les y remettre.
6. **Préparer** : `python -m family_abm.population.prepare ehcvm --vague <…>` écrit les tables de `data/processed/` (`40`, §4.3) avec leur empreinte dans `MANIFEST.json`. Tous les calculs utilisent les poids de sondage.

### 3.2 Confidentialité

- Les microdonnées restent sur la machine de l'utilisateur ou sur le serveur de la plateforme. Elles ne sont jamais versionnées (`data/raw/` est ignoré par git).
- Elles ne sont **jamais envoyées à un LLM**, ni à l'esprit des agents, ni à l'interprète. Seuls des agrégats non identifiants servent aux personas et aux cibles.
- La plateforme respecte les conditions d'accès de l'ANSD : usage de recherche, aucune rediffusion.

### 3.3 Plusieurs années

- Chaque vague donne son **propre jeu calé** (`calibration_set_id`), exprimé en FCFA de l'année de la vague. Un déflateur permet de comparer les vagues entre elles.
- Un run indique toujours la vague et le jeu calé qu'il utilise. Le bandeau de confiance (§2, écran 4) les affiche.
- Avec deux vagues, on peut caler sur une vague et valider sur l'autre (validation hors période). Ce choix est une décision de l'auteur (§9).

---

## 4. Calage

### 4.1 Ce qui est calé, et comment

| Paramètre | Méthode | Statut |
|---|---|---|
| Équation de gains | **Estimée directement** sur l'EHCVM (régression pondérée), hors de toute fonction de perte (ODD D-10, T-131) | à faire, phase 8 |
| Morbidité par âge, coûts des soins et de l'école, logement | **Lus directement** dans l'EHCVM (DIRECT) | à faire, phase 8 |
| Répartition de la consommation entre membres (échelle d'équivalence) | **Calée** sur les patterns P1 à P3 (profils NTA) seulement | à faire, phase 8 |
| Paramètres du comportement des esprits | **Jamais** calés sur une variable de traitement d'une expérience (règle dure 11) | — |

### 4.2 Écran de calage

- La liste des paramètres calés, avec leurs bornes et leur provenance (`DIRECT`, `FIX_LIT`, `PLACEHOLDER`).
- Les patterns de calage (P1 à P3) d'un côté ; ceux de validation (P4 à P11) de l'autre, **grisés et verrouillés**, avec la mention « réservé à la validation ».
- Le lancement de l'expérience jumelle (`40`, §7) avant toute calibration réelle, pour vérifier que l'outil retrouve des paramètres connus.
- Le résultat : un **ensemble de paramétrages acceptables** (ODD §1.4.3), et non un point unique. Il est enregistré sous un `calibration_set_id` daté, avec la vague utilisée.

---

## 5. L'interprète des résultats (LLM)

### 5.1 Rôle

Un assistant conversationnel qui aide le décideur à **comprendre** un résultat déjà calculé : expliquer un graphique, répondre à « pourquoi la consommation des 15–19 ans baisse-t-elle ? », rédiger le brouillon de la note de politique, reformuler une question libre en scénario du catalogue (écran 1).

Il est **séparé des esprits de la simulation** : il ne prend aucune décision dans un run et n'en modifie aucun. Il ne lit que les sorties.

### 5.2 Garde-fous

| Risque | Garde-fou |
|---|---|
| Inventer un chiffre | L'interprète n'accède aux résultats que par des **outils de lecture** (`get_indicator`, `get_age_profile`, `get_decomposition`, `get_limits`, `get_trace_examples`) qui renvoient des valeurs avec leur identifiant de table. Un contrôleur automatique vérifie que **chaque nombre du texte** figure dans ces réponses, à l'arrondi près. Sinon, le texte est rejeté et régénéré une fois, puis remplacé par un message d'échec. |
| Affirmer plus que le modèle ne permet | Le gabarit oblige à joindre le bandeau de confiance et les limites à toute réponse. Les formulations causales sur le monde réel (« la mesure réduira la pauvreté au Sénégal ») sont interdites tant que le badge n'est pas `Validé` ; la formulation est alors « dans le modèle, … ». |
| Cacher un résultat défavorable | Les outils renvoient tous les indicateurs demandés, y compris les écarts défavorables ou non significatifs ; le gabarit demande de les citer. |
| Recommander une politique | Hors périmètre : l'interprète compare, il ne recommande pas. |
| Fuite de données | L'interprète ne voit aucune microdonnée (§3.2), seulement des agrégats de sortie. |
| Reproductibilité | Modèle et version figés, journal des échanges (question, appels d'outils, réponse) attaché au run, comme pour les esprits. |

### 5.3 Choix du modèle (à décider)

- **Option A** : le même Qwen3-8B, servi localement par vLLM. Avantages : même pile, données sur place. Inconvénient : qualité de rédaction limitée.
- **Option B** : un modèle plus grand par API. Avantage : meilleure rédaction. Inconvénients : coût, données agrégées envoyées à un fournisseur.
- Dans les deux cas, le contrôleur de nombres et les outils de lecture sont identiques. Le modèle est un paramètre de `config/interpreter.yaml`.

### 5.4 Évaluation

Avant toute mise à disposition :

- un jeu de questions types, avec les réponses attendues issues des tables ;
- un taux de nombres non sourcés, qui doit être nul après contrôle ;
- un taux de refus justifiés sur des questions hors périmètre ;
- la relecture d'un échantillon par l'auteur.

L'interprète n'entre pas dans les résultats du mémoire. C'est un outil de restitution.

---

## 6. Architecture technique (complète `60`)

```
web/ (React)                        family_abm_api/ (FastAPI)                    moteur (inchangé)
 ├─ mode décideur  ─────────────▶   /scenarios, /studies (plans factoriels)  ─▶  python -m family_abm run|experiment
 ├─ mode chercheur                  /data/uploads, /data/prepare             ─▶  population.prepare
 └─ interprète (chat) ──────────▶   /interpret (outils de lecture seulement) ─▶  analysis/ (tables Parquet, DuckDB)
                                    file de jobs : local (témoin) | GPU (LLM, Kaggle ou loué)
```

- Nouvelles routes : `POST /studies` (une question = un plan de scénarios), `GET /studies/{id}/summary` (chiffres clés, décomposition, limites, badge), `POST /data/uploads`, `POST /data/prepare`, `POST /calibrations`, `POST /interpret`.
- Les runs LLM passent par le circuit enregistrer et rejouer déjà prévu : la plateforme envoie le plan sur GPU, récupère le journal, puis rejoue localement.
- Le moteur reste exécutable seul (règle dure 13).

---

## 7. Ce qui existe aujourd'hui

| Élément | État au 28 décembre 2026 |
|---|---|
| Maquette « Interface de pilotage » (Données, Profils, Calage, Simulations, Résultats) | conçue (mode chercheur) |
| Écrans du mode décideur, interprète | spécifiés ici ; maquette à produire |
| Mesure NTA (observée, imputée, profils par âge, matrice des transferts) | implémentée |
| Mécanisme de scénarios | non implémenté (`--scenario` n'accepte que `baseline`) ; spécifié dans `55` |
| Préparation des données EHCVM, calage | spécifiés (`40`) ; non implémentés ; microdonnées non obtenues |
| API, interface web, interprète | non implémentés |

---

## 8. Calendrier proposé

| Étape | Phase de la feuille de route | Contenu |
|---|---|---|
| Spécifications (ce document et `55`) | maintenant | adoption par l'auteur |
| Maquette du mode décideur | maintenant (design seulement, pas de code) | quatre écrans et interprète, ajoutés au canevas de l'interface |
| Mécanisme de scénarios et analyse appariée (T-140 à T-145b) | 3–4, avec le témoin | voir `55` §6 |
| Préparation EHCVM, dictionnaires par vague, calage (T-131 et suivants) | 8 | dès l'obtention des microdonnées |
| API, interface web (modes décideur et chercheur) | après la phase 9 (feuille de route) ; ou démonstrateur limité au témoin après les phases 3–4, si l'auteur le décide | T-150 à T-158 ci-dessous |
| Interprète | après l'API | T-159, T-160 |

Tickets proposés (piste plateforme) :

| Ticket | Contenu |
|---|---|
| T-150 | Routes `/studies` et `/studies/{id}/summary` ; table `study_summary` (chiffres clés, intervalles, badge, limites) produite par `analysis/` |
| T-151 | Routes de téléversement et de préparation des données ; dictionnaires d'harmonisation par vague ; verrou de la réserve de validation |
| T-152 | Route de calage ; enregistrement des `calibration_set_id` ; affichage de la provenance |
| T-153 | File de jobs à deux niveaux (témoin en local, LLM sur GPU), réutilisation des runs déjà calculés |
| T-154 | Écran 1 (catalogue de questions, sélection multiple) |
| T-155 | Écran 2 (réglages bornés, phrase de traduction, coût mécanique estimé) |
| T-156 | Écran 3 (réponse rapide ou complète, file, notification) |
| T-157 | Écran 4 (badge, chiffres clés, profil par âge, décomposition, histoire d'un foyer, limites) |
| T-158 | Export de la note de politique (PDF) |
| T-159 | Interprète : outils de lecture, gabarit, contrôleur de nombres, journal |
| T-160 | Évaluation de l'interprète (jeu de questions, taux de nombres non sourcés, refus) |

## 9. Décisions à prendre par l'auteur

- **I1.** Adopter un mode décideur distinct du mode chercheur.
- **I2.** Calendrier de l'interface : après la phase 9 (feuille de route actuelle), ou démonstrateur limité au témoin après les phases 3–4.
- **I3.** Modèle de l'interprète : Qwen3-8B local (option A) ou modèle par API (option B).
- **I4.** Plusieurs vagues EHCVM : un jeu calé par vague (proposé), ou calage commun ; validation hors période (caler sur 2018-2019, valider sur 2021-2022), ou réserve d'un tiers des ménages dans chaque vague.
- **I5.** Langues de l'interface : français seul, ou français et wolof pour les libellés du mode décideur.
