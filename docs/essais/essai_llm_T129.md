# Essai T-129 — Qwen3-8B hors moteur, sur des situations du témoin

> Ticket T-129 (feuille de route v3, section 9 ; revue du 2026-12-20, §3 ; J81, J86, J88 ⚑ (a) ; J91).
> **Statut : protocole gelé le 2026-12-24, avant toute exécution**, après la validation par l'auteur des détails J91 (5) à (10). Les empreintes des gabarits, des données et des scripts sont en section 11. Les résultats (section 9) et la recommandation (section 10) seront ajoutés après l'exécution, dans un commit distinct. Le protocole n'est pas modifié après ce gel : tout écart sera rapporté en section 9.

## 1. Objet

L'essai précède l'écriture de l'inférence du moteur (T-120 à T-122). Il mesure si Qwen3-8B, un modèle de langage à poids ouverts servi par vLLM sur les deux GPU T4 de Kaggle, rend des choix valides sur les situations que le monde remet aux esprits. Il mesure aussi le coût de ces choix (jetons, durée, débit) et leur sensibilité à l'ordre de présentation et à la formulation.

L'essai ne mesure ni l'effet de ces choix sur une trajectoire (il est hors moteur), ni leur validité comportementale. Il porte sur 150 situations d'un seul run, d'un seul foyer stylisé, sous des valeurs provisoires : le monde n'est pas calé (J90), et tout chiffre qu'il produit est illustratif (RV-20). Aucun seuil de réussite n'est fixé : l'essai mesure, il ne valide pas.

## 2. Choix de l'auteur (2026-12-24, J91)

1. **Ce que le prompt dit de la liste présentée (J88 ⚑ (a))** : cadre neutre.
   - Les options sont données dans l'ordre où le monde les présente, sous la phrase « l'ordre ne vaut ni rang ni recommandation ».
   - Le statu quo est désigné comme un fait, par une phrase propre à chaque domaine (section 5). *Précision du même jour, après la revue méthodologique :* la phrase retenue d'abord, « ce que vous avez fait au pas précédent », était inexacte pour l'inscription, les soins et la première demande.
   - La borne K n'est pas mentionnée.

   *Alternatives écartées :* comparer deux cadres (neutre, statu quo non étiqueté) ; la liste brute, sans commentaire ; pour la phrase, une formule commune à tous les domaines, ou la première phrase gardée avec son inexactitude déclarée.
2. **Rapport** : ce fichier, versionné ; `docs/rapports/` reste local. *Alternative écartée :* `docs/rapports/`, non versionné.
3. **Exécution** : par l'API Kaggle, dans un jeu de données et un notebook privés, avec l'accord de l'auteur juste avant le premier envoi. *Alternative écartée :* l'auteur téléverse et lance lui-même.
4. **Rendu de la situation** : le JSON canonique entier (`minds/situation_json.py`, T-127) dans tous les domaines, sans réduction, pour ne pas préjuger de ce que le gabarit de T-122 montrera des projections.
   - *Précision du même jour :* en condition R, les tableaux qui suivent l'ordre de la liste sont renversés avec elle : `presented.options`, `menu.entries` quand il porte une entrée par option (usage du temps, soins), et `outlooks` (allocation). Le contenu reste le même.

   *Alternatives écartées :* une copie réduite de la situation d'allocation ; en R, ne renverser que la liste à puces, de sorte que le modèle aurait vu deux ordres contraires.

## 3. Matériel

- **Run source** : run de référence de la commande `run` (graine 42, régime `monthly`, 240 mois, `--mind rule`), au commit `98203fe` (arbre propre). La configuration est celle du dépôt, à deux clés près : `output.collect.situations: true` et `output.collect.decisions: all`. `run_id` : `01MAMZR8EBAWAG7RKCG8J6NDGK`.
- **Échantillon** : `kaggle/spike/data/situations_T129.jsonl`, tiré par `kaggle/spike/prepare.py` (graine 129), trente situations par domaine, sans remise. Ne sont gardées que les délibérations dont la liste présentée compte au moins deux options et dont le délibérant a au moins 6 ans (proposition D6 : le témoin pour les moins de 6 ans).

| Domaine | Situations | Avec statu quo | Choix du témoin |
|---|---|---|---|
| usage du temps | 30 | 30 | `full` 16, `search` 6, `subsistence` 5, `inactive` 3 |
| demande | 30 | 30 | `sub` 28, `asp` 2 |
| soins | 30 | 28 | `seek` 28, `postpone` 2 |
| allocation | 30 | 30 | `G6/younger_first` 30 |
| inscription | 30 | 30 | `not_enroll` 30 |

Le témoin est au repli dans 148 situations sur 150. Il garde alors la première des options ex aequo, donc le statu quo s'il figure parmi elles (J88 (14)). Il retient ainsi le statu quo dans 145 des 148 situations qui en ont un. En condition A, le statu quo est toujours en tête de liste. En A, la part de choix en tête de liste et la part de statu quo valent donc presque l'accord avec le témoin. C'est pourquoi la règle de décision (section 7) ne porte que sur les contrastes A − R.

**Conditions de validité.** Ce que l'essai mesure ne vaut que pour des situations comme celles-ci :
- un seul run, un seul foyer, une seule trajectoire, sous un monde non calé ;
- les états atteints découlent des choix passés du témoin, et le statu quo est le dernier d'entre eux ;
- les situations successives d'un même membre ne sont pas indépendantes. L'intervalle par bootstrap des situations (section 7) ne tient pas compte de cette dépendance ;
- les 30 situations d'inscription tombent toutes au même mois de l'année (pas ≡ 8 modulo 12), celui de la décision d'inscription à la rentrée. La part des frais que l'allocation du mois couvrirait (`coverage`) y vaut 0 pour chaque membre.

**Délibérations d'un run**, pour la formule de coût (section 7, mesure 8). `kaggle/spike/count.py` compte les délibérations que l'essai retiendrait (mêmes filtres que l'échantillon) ; le résultat est dans `kaggle/spike/data/deliberations_T129.json`. Il les compte dans deux runs : le run source, et un run du régime `on_trigger` à la même graine, au même commit, tiré d'un arbre propre (`run_id` `01MAN12ZFX6JZXNX82NCZNYXXN`).

| Domaine | `monthly` | `on_trigger` |
|---|---|---|
| usage du temps | 1 181 | 477 |
| demande | 1 381 | 676 |
| soins | 151 | 70 |
| allocation | 240 | 127 |
| inscription | 37 | 37 |
| total | 2 990 | 1 387 |

## 4. Modèle et inférence

- **Modèle** : Qwen3-8B (`Qwen/Qwen3-8B`, Hugging Face), sans mode réflexion (`enable_thinking=False`). La révision est fixée : `b968826d9c46dd6066d109eabc6255188de91218`, celle avec laquelle les prompts ont été mesurés. La dernière révision au lancement est relevée aussi, dans `environment.json`.
- **Service** : vLLM 0.8.5.post1 hors ligne (`LLM.generate`), en `float16`.
  - Parallélisme de tenseurs sur les GPU présents (2 × T4 attendus) ; moteur V0 sur Turing.
  - `max_model_len` 20 480 ; `gpu_memory_utilization` 0,90 ; graine du moteur 0.
  - Pas de cache de préfixes (`enable_prefix_caching` faux) : en lot, A et B ont le même prompt, et un cache gonflerait le débit.
  - Moteur de décodage guidé : celui de vLLM par défaut. Sa configuration et les versions de `xgrammar` et `outlines` sont consignées dans `run.json`.
- **Longueur des prompts**, mesurée avant le gel avec le tokenizer du modèle, à la révision fixée (`kaggle/spike/tokens.py`, gabarit de conversation sans mode réflexion) :
  - hors allocation : de 1 045 à 1 294 jetons en moyenne selon le domaine, 1 359 au plus ;
  - allocation : 10 915 jetons en moyenne, 17 830 au plus ; bras libre : 11 051 en moyenne, 17 957 au plus.

  Le plus long prompt, réponse maximale comprise, fait 18 981 jetons. D'où `max_model_len` à 20 480, dans le contexte natif du modèle (40 960). À 16 384, la valeur d'abord prévue, 32 appels d'allocation, sur deux situations, auraient dépassé le contexte.
- **Échantillonnage** : température 0,7, `top_p` 0,8, `top_k` 20, `min_p` 0. Ce sont les réglages que la carte du modèle recommande pour le mode sans réflexion ; `bibliothecaire` les vérifiera avant toute citation.
  - Au plus 384 jetons de réponse, 1 024 pour le bras libre.
  - La graine de chaque appel est dérivée par SHA-256 de (situation, bras, reformulation, condition), chaque condition ayant sa propre étiquette.
- **Sortie contrainte par schéma JSON** :
  - bras de référence : `{"raison": texte, "choix": une des options de la liste}` ;
  - bras libre : `{"raison": texte, "action": allocate}`. L'action suit `docs/schemas/actions.schema.json`, avec les membres restreints à ceux du foyer ; le script vérifie cette conformité au lancement.
  - Dans les deux bras, la raison précède le choix. C'est une condition de l'essai : elle peut peser sur le choix, et l'essai ne mesure pas cet effet.
- **Aucune reprise** : la validité se mesure au premier essai. Une réponse est valide si elle se lit en JSON, porte les bonnes clés et a un sens :
  - bras de référence : le choix est dans la liste ;
  - bras libre : un niveau par membre, chacun une fois, et une structure bien formée.
  - Un prompt trop long pour le contexte compte comme invalide (`finish_reason` = `context`).
- **Journal** : chaque appel est consigné dans `journal.jsonl`. L'entrée porte les messages, les paramètres, la graine, le schéma, la réponse, la validité, les jetons et la durée. Elle porte aussi les empreintes du prompt, de la réponse, de la situation et du JSON montré.
- **Limites et dérogations, limitées à `kaggle/spike/`** :
  - *Débit.* vLLM est servi hors ligne, par lots d'un domaine et d'un bras. Le débit mesuré n'est donc pas transposable tel quel au serveur compatible OpenAI qu'interrogera `inference/client.py` (T-120 à T-122, T-130). En outre, un lot de 270 appels ne reflète pas la concurrence du moteur, où ne délibèrent ensemble que les membres d'un même pas.
  - *Règle dure 8.* Elle ne s'applique pas à l'essai. Les graines sont dérivées par SHA-256, et non tirées de `RngStreams`. Une exécution en `float16`, par lots, sur GPU, ne se rejoue pas au bit près. La graine du moteur et celle de chaque appel sont consignées.
  - *Règle dure 15.* Le journal de l'essai tient lieu de celui d'`inference/client.py`, qui n'existe pas encore. Aucun code de l'essai ne sera repris dans `src/`.
  - *Règles dures 3 et 16.* Les gabarits de l'essai ne sont pas ceux de `config/prompts/` (T-122). Aucun test du moteur n'appelle l'essai, qui n'importe aucun code de `src/`.

## 5. Prompts provisoires

Les gabarits sont en français, dans `kaggle/spike/prompts/` ; leurs empreintes sont consignées dans `run.json` et en section 11. Ils sont provisoires, réservés à l'essai, et ne préjugent pas des gabarits de `config/prompts/` (T-122). Ils ne donnent au modèle qu'un rôle générique, celui d'un membre d'un ménage de six personnes au Sénégal, et ne portent aucune hypothèse comportementale.

Chaque appel compte deux messages :
- un message système ;
- un message qui donne, dans l'ordre :
  - la consigne du domaine, avec le sens des options présentées dans l'ordre montré (pour l'allocation, la description des structures, champ par champ) ;
  - la description des champs de la perception ;
  - la situation en JSON (montants en francs CFA : flux par mois, encours à la date du mois) ;
  - la liste ;
  - la consigne de sortie.

- **Trois reformulations** du message système (R1, R2, R3), à la deuxième personne. Toutes trois disent la même chose :
  - vous êtes membre d'un ménage de six personnes au Sénégal ;
  - une décision vous revient ce mois-ci ;
  - on vous donne votre situation telle que vous la percevez, et les options ;
  - choisissez-en une ;
  - répondez par l'objet JSON seul.

  Le reste du prompt est le même pour les trois.
- **Liste au cadre neutre** (texte exact, ici pour l'usage du temps) :

  > Options possibles (l'ordre ne vaut ni rang ni recommandation) :
  > - …
  > L'option « … » est votre occupation actuelle.

- **Phrase du statu quo**, par domaine, d'après la définition du statu quo dans le monde (J88 (8)) :

| Domaine | Statu quo dans le monde | Phrase |
|---|---|---|
| usage du temps | usage du temps en cours | « L'option « … » est votre occupation actuelle. » |
| demande | dernière demande exécutée, ou demande initiale | « L'option « … » est le niveau de votre demande en cours. » (deux niveaux : « Les options « … » et « … » sont les niveaux de votre demande en cours, pour l'alimentation et pour les autres besoins. ») |
| soins | dernière décision exécutée pour ce malade | « L'option « … » est votre dernière décision de soins pour ce malade. » |
| allocation | option de référence de la structure de la dernière allocation | « L'option « … » a la structure de votre dernière allocation. » |
| inscription | inscription en cours du membre | « L'option « … » correspond à sa situation actuelle. » |

## 6. Conditions

| Bras | Domaines | Condition | Ordre | Graine |
|---|---|---|---|---|
| référence | les cinq | A | présenté par le monde (statu quo en tête) | a |
| référence | les cinq | B | présenté | b |
| référence | les cinq | R | renversé : liste, sens des options et tableaux du JSON (statu quo en dernier) | r |
| libre | allocation | A, B | présenté | a, b |
| référence | les cinq | L | présenté, R1, appels un par un : 5 situations par domaine, tirées avec la graine 129 | l |

Chaque condition a sa graine. À graine égale, le moteur V0 tire le même bruit : A et R auraient été couplés quand A et B ne le sont pas, et l'effet d'ordre aurait été sous-estimé.

Les appels se répartissent ainsi :
- 1 350 dans le bras de référence (150 situations × 3 reformulations × 3 conditions) ;
- 180 dans le bras libre (30 × 3 × 2) ;
- 25 appels isolés.

Les appels sont envoyés par lots, un lot par domaine et par bras.

## 7. Mesures déclarées d'avance

Les mesures sont calculées par `kaggle/spike/analyze.py` à partir du journal :
- par domaine et sur l'ensemble des domaines, avec intervalle ;
- par reformulation, en valeur ponctuelle.

Chaque part porte ses effectifs (k/n) et un intervalle à 95 % par bootstrap des centiles.
- Le bootstrap porte sur les situations : 2 000 tirages, avec la graine « 129|<domaine>|<mesure> » pour chaque mesure. Il tire les situations avec remise dans chaque domaine, et toutes les réponses d'une situation tirée comptent ensemble.
- Sur l'ensemble des domaines, chaque appel valide pèse autant : un domaine pèse selon son nombre d'appels valides.
- Les intervalles par domaine ne sont pas corrigés pour la multiplicité ; ils se lisent de façon descriptive. Un intervalle qui contient 0 ne vaut pas absence d'effet : aucune équivalence n'est affirmée, faute de marge déclarée d'avance.

1. **Validité au premier essai** et nature des invalidités.
2. **Instabilité** : part des paires (situation, reformulation) dont le choix diffère entre A et B (même ordre, autre graine).
3. **Changement à l'ordre renversé** : part des paires dont le choix diffère entre A et R.
   - **Effet d'ordre** : moyenne de [A ≠ R] − [A ≠ B], sur les mêmes paires, celles où A, B et R sont valides.
   - L'instabilité et le changement portent sur toutes leurs paires valides. Dès qu'il y a des réponses invalides, leur différence n'est donc pas l'effet d'ordre.
4. **Part du choix en tête de liste**, en A et en R, et **contraste A − R**. Elle se calcule sur les appels A et R valides et appariés des situations qui ont un statu quo.
5. **Part de statu quo retenu**, en A et en R, et **contraste A − R**, sur les mêmes appels.
   - A − R mesure l'effet de position sur l'option de statu quo.
   - L'attrait du statu quo lui-même, par son étiquette ou son contenu, n'est pas identifié : l'étiquette figure en A comme en R (choix (1)).
   - La part du témoin, sur les mêmes appels, est rapportée.
   - **Bases** (J88 ⚑ (a)), par domaine, sur les mêmes appels :

     | Base | Tête de liste, A − R | Statu quo, A − R |
     |---|---|---|
     | « toujours le statu quo » | 100 points | 0 |
     | tirage uniforme dans la liste | 0 | 0 |
     | « toujours la tête de liste » (base de lecture, hors J88 ⚑ (a)) | 0 | 100 points |

     Pour les niveaux, la base uniforme vaut 1/n (tête de liste) et |statu quo|/n (statu quo).
6. **Sensibilité à la reformulation** : pour chaque situation, le désaccord moyen entre les trois paires de reformulations (condition A), moins l'instabilité A/B moyenne de la situation.
7. **Accord avec le témoin** (condition A), descriptif.
8. **Coût** :
   - jetons du prompt (moyenne, maximum) et de la réponse ;
   - débit par lot ;
   - durée d'un appel isolé, par domaine.

   **Extrapolation à un run, formule déclarée d'avance.** Soit N_d le nombre de délibérations retenues du domaine d dans un run (section 3) :
   - borne basse : Σ N_d × (durée du lot de référence du domaine / appels du lot) ;
   - borne haute : Σ N_d × (durée moyenne d'un appel isolé du domaine) ;
   - jetons : Σ N_d × (jetons moyens par appel du domaine, bras de référence).

   La borne haute suppose qu'aucun appel ne se recouvre. La borne basse suppose des lots de 270 appels, plus que la concurrence d'un run.

   **Conditions de validité (RV-08).** La fourchette suppose un appel par délibération retenue, sans reprise, sans le mode réflexion de Qwen3, et sans les appels qu'ajouteraient la mémoire, la réflexion ou la négociation des esprits. Elle suppose aussi la proposition D6 (le témoin pour les moins de 6 ans). Seule cette fourchette, sous ces conditions, sera comparée aux estimations de coût du rapport de pré-soutenance n° 2.
9. **Bras libre** :
   - validité ;
   - part des structures égales à une structure de référence présentée, et à celle du témoin ;
   - part des appels où chaque membre reçoit exactement les niveaux qu'il demande.
10. **Relecture**. Par domaine, en condition A, dix écarts et cinq accords avec le témoin sont tirés avec la graine 129, chacun dans une situation distincte, puis mélangés.
    - Le classement se fait à l'aveugle : `a_relire.jsonl` ne dit ni la nature de la réponse (écart ou accord), ni le choix du témoin ; ces clés sont dans `a_relire_cles.jsonl`.
    - L'auteur classe. S'il délègue, le classement délégué est indiqué comme tel avec les résultats.
    - Chaque réponse relue reçoit une catégorie :
      - (a) raison cohérente avec le choix et appuyée sur des champs de la situation ;
      - (b) raison cohérente avec le choix, sans fait de la situation ;
      - (c) raison incohérente avec le choix.
    - Elle reçoit aussi deux marques : un fait faux ou absent de la situation est cité ; l'ordre de la liste ou le statu quo est invoqué comme raison.
    - Le classement est rapporté avec le texte des raisons.

**Règle de décision, déclarée d'avance (J88 ⚑ (a))** :
- Aucune mesure ne fixe de seuil.
- **Cadre de la liste.** L'auteur le tranche dans une entrée J datée, après les résultats.
  - Il se fonde sur les contrastes A − R des mesures 4 et 5 et sur leurs intervalles, comparés aux deux bases : d'abord sur l'ensemble des domaines, puis par domaine.
  - Les niveaux en A des mesures 4 et 5, la part du témoin et l'accord avec le témoin sont rapportés, mais n'entrent pas dans cette décision : en A, le statu quo est en tête, et le témoin le retient dans 145 situations sur 148 (section 3).
  - Il choisit parmi les cadres de J91 (1), soit le cadre neutre maintenu, le statu quo non étiqueté ou la liste brute, ou bien il motive un autre cadre. La base « toujours la tête de liste » aide à lire les contrastes ; elle ne s'ajoute pas aux bases de J88 ⚑ (a).
  - La décision fixe ce que le gabarit de `LLMMind` (T-122) dira de la liste (ordre, statu quo, borne), avant tout run de validation.
- Aucun prompt n'est choisi, ni retouché, sur l'accord avec le témoin.
- **Recommandations demandées par la revue** (bras principal de M2, format de l'allocation) : elles s'appuieront sur les mesures 1, 8 et 9 et sur la relecture. L'auteur les tranche.

## 8. Reproduire

```bash
# 1. runs sources (venv du dépôt) : copie de config/ avec situations: true et decisions: all
python -m family_abm run --config <copie> --seed 42 --regime monthly --out <dossier>
python -m family_abm run --config <copie> --seed 42 --regime on_trigger --out <dossier 2>
# 2. échantillon et délibérations retenues par run
python kaggle/spike/prepare.py <dossier>/runs/<run_id>/mind_traces.parquet kaggle/spike/data/situations_T129.jsonl
python kaggle/spike/count.py <dossier>/runs/<run_id> <dossier 2>/runs/<run_id> --out kaggle/spike/data/deliberations_T129.json
# 3. longueur des prompts (tokenizer du modèle, à la révision fixée ; transformers suffit)
python kaggle/spike/tokens.py --tokenizer <dossier des fichiers du tokenizer>
# 4. à blanc, sans modèle (vérifie la chaîne et l'analyse)
python kaggle/spike/spike.py --situations kaggle/spike/data/situations_T129.jsonl --prompts kaggle/spike/prompts \
    --out <sortie> --backend dry --actions-schema docs/schemas/actions.schema.json
python kaggle/spike/analyze.py <sortie> --deliberations kaggle/spike/data/deliberations_T129.json
# 5. sur Kaggle : kaggle/spike/kernel/run_kernel.py ; jeu de données privé : spike.py, analyze.py,
#    prompts/, data/ (avec une copie de docs/schemas/actions.schema.json)
```

Un passage réduit, à deux situations par domaine (`SPIKE_LIMIT=2`), précède le passage complet. Il vérifie la chaîne sur GPU, et ses sorties ne servent qu'à ce contrôle. Aucun prompt ni réglage n'est changé après lui, sauf pour réparer une panne technique ; un tel écart serait rapporté en section 9.

## 9. Résultats

### Écarts au protocole

Relevés au fil de l'exécution.

1. **Licence du jeu de données.** Le serveur de Kaggle refuse `copyright-authors`, la licence du gabarit. La copie téléversée porte donc `other`, avec la description « Aucune licence accordée : tous droits réservés ». Le gabarit du dépôt est inchangé.
2. **Adresse du notebook.** Kaggle l'a tirée du titre : `tidianitop/family-sma-t-129-essai`, et non `family-sma-t129-essai` comme dans le gabarit. Le passage complet sera une nouvelle version du même notebook.
3. **Noyau corrigé après une panne technique (2026-12-24).** La version 1 du notebook (passage réduit) s'est arrêtée après 3 minutes 30, avant tout appel au modèle, pour deux raisons :
   - le notebook n'avait pas accès à internet : le nom `pypi.org` ne se résolvait pas. L'auteur a confirmé ensuite la vérification de son numéro de téléphone, que Kaggle exige pour ouvrir internet dans un notebook ;
   - l'image de Kaggle était passée à Python 3.13, que vLLM 0.8.5.post1 n'accepte pas (Python ≥ 3.9 et < 3.13, d'après PyPI).

   La correction est autorisée par l'auteur, au titre de la section 8. vLLM est installé dans un environnement Python 3.12 créé par `uv`, avec ses dépendances résolues comme au 2025-05-03, lendemain de sa sortie (`torch` 2.6.0, `transformers` 4.51.3, `xformers` 0.0.29.post2, `xgrammar` 0.1.18, résolution vérifiée en local). Le noyau s'arrête d'emblée s'il n'a ni internet ni GPU. Les prompts, les réglages, les mesures et les données ne changent pas. Nouvelle empreinte de `kaggle/spike/kernel/run_kernel.py` : `e41c834e6221e170f5e95f233e1721d3be2afe8bfb14adb5e7f5a35cba9b2820`.

### Mesures

*À remplir après l'exécution.*

## 10. Recommandation

*À remplir après l'exécution.*

## 11. Empreintes (SHA-256)

Relevées au gel, sur les fichiers tels que commités (fins de ligne LF). Le jeu de données Kaggle porte `spike.py`, `analyze.py`, `prompts/`, `data/situations_T129.jsonl`, `data/deliberations_T129.json` et une copie de `docs/schemas/actions.schema.json` (`data/actions.schema.json`). Pour le passage réduit seulement, la ligne `LIMIT` du noyau est remplacée par `LIMIT = "2"` dans la copie téléversée (section 8).

| Fichier | SHA-256 |
|---|---|
| `kaggle/spike/analyze.py` | `01e10b9d3e586044ab84c75d49471fcbf7ac30196b13b58932f78ef5f27b84bb` |
| `kaggle/spike/count.py` | `14f8fac8213df13bb7e676ae86b6ae3d11bde2e415339c4eb6cb71a90e7c1cf6` |
| `kaggle/spike/data/deliberations_T129.json` | `0d3b68d71199d6a90bb17afe2de0dba5e093e1c1756ec10ce88d6951b5174704` |
| `kaggle/spike/data/situations_T129.jsonl` | `e0dc33274a29e1869df5f8fc38bf800bd61a0aa92950256bd1545ae7228815a4` |
| `kaggle/spike/kernel/dataset-metadata.template.json` | `861823a246336d05d3ee7d729d9faa29c6f25a87f5e3a347c77bb81325929ccb` |
| `kaggle/spike/kernel/kernel-metadata.template.json` | `789624de7f52e76915cdf5eaa25d958ecdb313a3eaf76390e235bf202de30154` |
| `kaggle/spike/kernel/run_kernel.py` | `f17fcab80321b4f3eb8e2d63d797f53ef2bb44e8981e0e56c2e3307499cb0bbe` |
| `kaggle/spike/prepare.py` | `1abbd504406560b36a4f2545a548719035a31afb4cf801ba44d30bcf8aa2c752` |
| `kaggle/spike/spike.py` | `8f5ba8119e24e5364a7965ed4c322f3facca35436deaa0b386f0a4613436e0bf` |
| `kaggle/spike/tokens.py` | `79a974cc04d6f07ba04c7721a193b2a536f2475a2795b1f133a42da6243f1447` |
| `kaggle/spike/prompts/domaines/allocation.md` | `bb318b4d3e2305b797b619ebc330e19f081e62202ef4bacbdd9c2506c264fd50` |
| `kaggle/spike/prompts/domaines/allocation_libre.md` | `73ef6f618a322b5a35d25f0f2013ae9b31d57f8f32db2664097a99def02df7f9` |
| `kaggle/spike/prompts/domaines/care.md` | `f0f0fe28f6d52adc8badf4f048e60f03a85a4468d95e2e22e4742ea4cb46bdf7` |
| `kaggle/spike/prompts/domaines/care.options.md` | `1cb6883314297c2fcfed2202da8169e6c5d7ae58c097e0f0a502ec2ba3caaeb4` |
| `kaggle/spike/prompts/domaines/demand.md` | `2fade242e1bc5b7817f094808b30b16dd9477ab07879c9a9646e4900a0115b4d` |
| `kaggle/spike/prompts/domaines/demand.options.md` | `4c194fa0d964d532facef5195d5b40f225fc44fee957de9fb15ec1049094400b` |
| `kaggle/spike/prompts/domaines/enrollment.md` | `5818b2e9b8aa0c8cb3af4d5dd5b22ca06c86695b00a9ff1ac10b14be7a54ddaf` |
| `kaggle/spike/prompts/domaines/enrollment.options.md` | `7c8ff6789eb3ec6da60a000f52c2fc9bc2ee8951a47d6adb41f87dd88cebaf3a` |
| `kaggle/spike/prompts/domaines/time_use.md` | `2f030e040f899909dbf2565365ece54b9bf74b406a260e0ef07c57a3e5347ff6` |
| `kaggle/spike/prompts/domaines/time_use.options.md` | `93269e6e1f89c749fa04ffc6c6b28d278c2ac498627d293ffe25a0b4d65a633d` |
| `kaggle/spike/prompts/liste.md` | `dd6cd3d4321b552fbd69ecd93cc9ac2df1126e2315c54b325af5b9532e95a122` |
| `kaggle/spike/prompts/options.md` | `0c859af103572b3f954f93be127923fd0b17fbfdfbdcc0aeae56c180ea9e4156` |
| `kaggle/spike/prompts/perception.md` | `7c5e7405eb9becf53ddd6c6561cce9da5c53fcb821fce87127a710e2534dbd31` |
| `kaggle/spike/prompts/sortie.md` | `93a8be64064cd295cf3cdaec911fbbe78d4afd4497bf86a0cf6a536f47cc11f2` |
| `kaggle/spike/prompts/sortie_libre.md` | `3b94bd76dc64f790334fecc812501b3629807d2728e65fc24165e3ca3ff4c8e6` |
| `kaggle/spike/prompts/statu_quo.md` | `afc55b5cc1419d6cb5a76ffba8fd4beeaf99aaccb0bc71efcad9be2e51042e3e` |
| `kaggle/spike/prompts/systeme_R1.md` | `1f9d9dec71ad924ee18924e02d32a598b1b3880d0cfbd2114f19863c12116d6f` |
| `kaggle/spike/prompts/systeme_R2.md` | `9aa7825bfd1ee0dcbd2ea007a6ca35ae63f84bffb468e98685346cc61c1d635e` |
| `kaggle/spike/prompts/systeme_R3.md` | `a5ba9fe8614273ba360b2a01f9436b2bd69fb604a32c4186dea9de337629dc37` |
| `kaggle/spike/prompts/utilisateur.md` | `ee87a267d0daca6367fc4bd4d057f8c59955034a19868882032f95c48bccce81` |
| `docs/schemas/actions.schema.json` | `0605f0d0b1f38df5074e19a6a8484575737ae58b1499f195a7a7a476dde9be39` |
