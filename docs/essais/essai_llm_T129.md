# Essai T-129 — Qwen3-8B hors moteur, sur des situations du témoin

> Ticket T-129 (feuille de route v3, section 9 ; revue du 2026-12-20, §3 ; J81, J86, J88 ⚑ (a) ; J91).
> **Statut : protocole gelé le 2026-12-24, avant toute exécution**, après la validation par l'auteur des détails J91 (5) à (10). Les empreintes des gabarits, des données et des scripts sont en section 11. Les résultats (section 9) et la recommandation (section 10) seront ajoutés après l'exécution, dans un commit distinct. Le protocole n'est pas modifié après ce gel : tout écart sera rapporté en section 9.
> **Exécuté le 2026-12-25** (passage complet, 1 555 appels). Texte gelé : commit `e4bc4e2` ; écart 3 (noyau corrigé) : commit `6909f4e`. Résultats (section 9) et propositions (section 10) ajoutés le 2026-12-28 (J92), avec la relecture à l'aveugle partiel en annexe ([`essai_llm_T129_relecture.md`](essai_llm_T129_relecture.md)). Le 2026-12-29, l'auteur a retenu le cadre neutre (J91 (9)) et les quatre corrections de la section 10.3 (J94). Reste à trancher : la délégation du classement de la relecture (J92 ⚑ (d)).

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
4. **Sorties du passage réduit reprises au-delà du contrôle prévu (relevé le 2026-12-28).** La section 8 réserve ces sorties au contrôle de la chaîne. Leurs mesures figurent pourtant dans le rapport de pré-soutenance n° 2 de l'auteur (document hors dépôt, PDF daté du 2026-12-25 à 00:07 UTC, p. 4) : validité, instabilité A/B, changement A/R, statu quo en A et en R, accord avec le témoin, taille des prompts, coût. Ce rapport en donne aussi une lecture : « Le LLM suit surtout le statu quo, pas la tête de liste ».
   - Le passage complet n'a pas pu en dépendre. Il avait démarré à 23:38 UTC, quatre minutes après la fin du passage réduit (version 2 du notebook, 23:16 à 23:34), et avant la date de ce PDF. Les empreintes des gabarits et des situations qu'il consigne (`run.json`) sont celles de la section 11. Aucun prompt, réglage, donnée ni script d'analyse n'a changé entre les deux passages.
   - La cible de la comparaison déclarée (section 7, mesure 8) date d'après le gel. Ce sont les estimations de durée du rapport n° 2, faites sur le passage réduit. Au gel, la version du rapport n° 2 alors disponible (2026-12-05) ne donnait aucune estimation de durée.
   - Les sorties du passage réduit sont conservées hors dépôt, avec celles du passage complet. Leurs empreintes sont en section 11.

### Exécution

- **Passage complet** : version 3 du notebook, du 2026-12-24 à 23:38 au 2026-12-25 à 02:02 (UTC), 2 h 24 de calcul. Les 1 555 appels prévus ont été faits, par lots dans cet ordre : usage du temps, demande, soins, allocation (bras de référence, puis bras libre), inscription ; puis les 25 appels isolés.
- **Environnement**, tel que consigné dans `run.json` et `environment.json` : 2 × Tesla T4, parallélisme de tenseurs 2, moteur V0, `float16`, `max_model_len` 20 480, sans cache de préfixes, graine du moteur 0 ; Python 3.12.3 dans l'environnement de vLLM (3.13.16 dans l'image), `uv` 0.14.0 ; `torch` 2.6.0+cu124, `transformers` 4.51.3, `xgrammar` 0.1.18, `outlines` 0.1.11. La révision du modèle est celle qui était fixée, et c'était aussi la dernière au lancement. Les empreintes des gabarits et des situations consignées dans `run.json` sont celles de la section 11.
- **Décodage guidé.** La configuration est celle de vLLM par défaut (`guided_decoding_backend='xgrammar'`). Pour les 180 appels du bras libre, vLLM écrit : « xgrammar does not support advanced JSON schema features like string length, item limits, or property bounds. Falling back to use outlines instead. » Ces appels sont donc contraints par `outlines`, et ceux du bras de référence par `xgrammar`. Ce n'est pas un écart (le protocole prend le moteur par défaut), mais les deux bras n'ont pas été décodés par le même moteur.
- **Mémoire du GPU.** vLLM a suspendu puis repris une requête faute de place dans le cache (`total_num_cumulative_preemption=1`), et n'a pas activé la réduction rapide entre GPU (pas de liaison P2P entre les deux T4). Aucune incidence n'est attendue sur la validité des réponses. En `float16`, ces deux faits peuvent toutefois modifier le calcul numérique : le passage ne se rejoue pas au bit près (section 4).
- **Sorties** : `journal.jsonl`, `metrics.json`, `metrics.md`, `run.json`, `environment.json`, `a_relire.jsonl`, `a_relire_cles.jsonl` et le journal du noyau.
  - Elles ne sont pas versionnées. Des copies sont gardées dans `experiments/results/T-129/`, ignoré par git : `kaggle_v3/` pour le passage complet, `kaggle_v2/` pour le passage réduit, `relecture/` pour les fiches, les consignes et le classement de la mesure 10. Les originaux restent dans les sorties des versions 2 et 3 du notebook privé.
  - Contrairement aux sorties du moteur, elles ne se régénèrent pas au bit près (section 4). Leur conservation est donc à trancher par l'auteur (J92 ⚑ (e)).
  - Leurs empreintes sont en section 11.

### Mesures

Les mesures déclarées sont ci-dessous, telles que `analyze.py` les a calculées : intervalle à 95 % par bootstrap des situations, effectifs entre parenthèses. Le monde n'est pas calé (J90) : les chiffres sont illustratifs (RV-20). 48 valeurs ponctuelles (mesures 1 à 5 et 7, niveaux seulement, par domaine et sur l'ensemble) ont été recalculées sans le code d'`analyze.py`, à partir des champs du journal écrits par `spike.py` : aucun écart (analyse exploratoire 1).

**Mesures 1 à 3 et 6 : validité et stabilité** (bras de référence).

| Domaine | Appels | Valides | Instabilité A/B | Changement A/R | Effet d'ordre | Reformulation − instabilité |
|---|---|---|---|---|---|---|
| allocation | 270 | 100 % [100 ; 100] (270/270) | 7 % [2 ; 11] (6/90) | 17 % [9 ; 27] (15/90) | +10 pts [+0 ; +21] (n = 90) | +7 pts [−3 ; +18] (n = 30) |
| soins | 270 | 100 % [100 ; 100] (270/270) | 6 % [0 ; 13] (5/90) | 2 % [0 ; 7] (2/90) | −3 pts [−8 ; +0] (n = 90) | −3 pts [−7 ; +0] (n = 30) |
| demande | 270 | 100 % [100 ; 100] (270/270) | 9 % [4 ; 14] (8/90) | 11 % [4 ; 19] (10/90) | +2 pts [−3 ; +9] (n = 90) | +4 pts [−2 ; +12] (n = 30) |
| inscription | 270 | 100 % [100 ; 100] (270/270) | 1 % [0 ; 3] (1/90) | 3 % [0 ; 9] (3/90) | +2 pts [+0 ; +6] (n = 90) | +1 pt [+0 ; +3] (n = 30) |
| usage du temps | 270 | 100 % [100 ; 100] (270/270) | 17 % [9 ; 24] (15/90) | 30 % [19 ; 42] (27/90) | +13 pts [+0 ; +27] (n = 90) | +1 pt [−8 ; +10] (n = 30) |
| tous | 1 350 | 100 % [100 ; 100] (1 350/1 350) | 8 % [5 ; 11] (35/450) | 13 % [9 ; 16] (57/450) | +5 pts [+1 ; +8] (n = 450) | +2 pts [−1 ; +5] (n = 150) |

- *Mesure 1.* Aucune réponse invalide, aucune réponse coupée : les 1 555 appels finissent par `stop`, aucun ne dépasse le contexte.
- *Mesure 6.* Avant soustraction de l'instabilité, le désaccord moyen entre reformulations vaut 10 % [6 ; 14] sur l'ensemble.

**Mesures 4 et 5 : position et statu quo** (A et R valides et appariés, situations qui ont un statu quo). Bases, en points, dans l'ordre : « toujours le statu quo », tirage uniforme dans la liste (J88 ⚑ (a)), « toujours la tête de liste » (base de lecture).

*Contrastes*, ceux qu'utilise la règle de décision (section 7) :

| Domaine | Tête, A − R | Bases | Statu quo, A − R | Bases |
|---|---|---|---|---|
| allocation | +81 pts [+68 ; +92] (n = 90) | 100 / 0 / 0 | +8 pts [−2 ; +19] | 0 / 0 / 100 |
| soins | +100 pts [+100 ; +100] (n = 84) | 100 / 0 / 0 | +0 pt [+0 ; +0] | 0 / 0 / 100 |
| demande | +88 pts [+77 ; +96] (n = 90) | 100 / 0 / 0 | −7 pts [−13 ; +0] | 0 / 0 / 100 |
| inscription | +94 pts [+84 ; +100] (n = 90) | 100 / 0 / 0 | +3 pts [+0 ; +9] | 0 / 0 / 100 |
| usage du temps | +12 pts [−10 ; +34] (n = 90) | 100 / 0 / 0 | −22 pts [−33 ; −12] | 0 / 0 / 100 |
| tous | +75 pts [+69 ; +80] (n = 444) | 100 / 0 / 0 | −4 pts [−7 ; +0] | 0 / 0 / 100 |

*Niveaux*, rapportés hors de la règle de décision (section 7). La base uniforme des niveaux vaut 1/n pour la tête et |statu quo|/n pour le statu quo (section 7, mesure 5). Ici, chaque situation a un seul statu quo : les deux bases sont donc égales.

| Domaine | Tête en A | Tête en R | Statu quo en A | Statu quo en R | Statu quo, témoin | Base uniforme des niveaux |
|---|---|---|---|---|---|---|
| allocation | 93 % [89 ; 98] (84/90) | 12 % [3 ; 23] (11/90) | 93 % [89 ; 98] (84/90) | 86 % [74 ; 96] (77/90) | 100 % [100 ; 100] (90/90) | 20 % |
| soins | 100 % [100 ; 100] (84/84) | 0 % [0 ; 0] (0/84) | 100 % [100 ; 100] (84/84) | 100 % [100 ; 100] (84/84) | 100 % [100 ; 100] (84/84) | 50 % |
| demande | 90 % [81 ; 97] (81/90) | 2 % [0 ; 6] (2/90) | 90 % [81 ; 97] (81/90) | 97 % [92 ; 100] (87/90) | 93 % [83 ; 100] (84/90) | 34 % |
| inscription | 99 % [97 ; 100] (89/90) | 4 % [0 ; 12] (4/90) | 99 % [97 ; 100] (89/90) | 96 % [88 ; 100] (86/90) | 97 % [90 ; 100] (87/90) | 50 % |
| usage du temps | 32 % [19 ; 47] (29/90) | 20 % [8 ; 32] (18/90) | 32 % [19 ; 48] (29/90) | 54 % [39 ; 70] (49/90) | 100 % [100 ; 100] (90/90) | 37 % |
| tous | 83 % [79 ; 86] (367/444) | 8 % [5 ; 11] (35/444) | 83 % [79 ; 86] (367/444) | 86 % [82 ; 91] (383/444) | 98 % [95 ; 100] (435/444) | 38 % |

- Les deux situations de soins sans statu quo sont hors de ces mesures (n = 84).
- En A, le statu quo est en tête : la part de tête et la part de statu quo y sont donc égales. Leurs intervalles peuvent différer d'un point, chaque mesure ayant sa graine de bootstrap (section 7).

**Par reformulation**, sur l'ensemble des domaines, en valeur ponctuelle (`metrics.json`) :

| Reformulation | Instabilité A/B | Changement A/R | Effet d'ordre | Tête, A − R | Statu quo, A − R | Tête en R | Statu quo en A | Statu quo en R | Accord avec le témoin |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 6 % (9/150) | 12 % (18/150) | +6 pts (n = 150) | +78 pts (n = 148) | −3 pts | 7 % (10/148) | 84 % (125/148) | 88 % (130/148) | 83 % (125/150) |
| R2 | 5 % (8/150) | 9 % (13/150) | +3 pts (n = 150) | +76 pts (n = 148) | −3 pts | 7 % (11/148) | 83 % (123/148) | 86 % (128/148) | 83 % (125/150) |
| R3 | 12 % (18/150) | 17 % (26/150) | +5 pts (n = 150) | +71 pts (n = 148) | −4 pts | 9 % (14/148) | 80 % (119/148) | 84 % (125/148) | 78 % (117/150) |

**Mesure 7 : accord avec le témoin** (condition A), descriptif, et jetons.

| Domaine | Accord avec le témoin | Jetons du prompt, moyenne / maximum | Jetons de la réponse, moyenne |
|---|---|---|---|
| allocation | 93 % [89 ; 98] (84/90) | 10 924 / 17 830 | 88 |
| soins | 99 % [97 ; 100] (89/90) | 1 294 / 1 359 | 99 |
| demande | 86 % [73 ; 96] (77/90) | 1 050 / 1 100 | 71 |
| inscription | 98 % [93 ; 100] (88/90) | 1 045 / 1 122 | 71 |
| usage du temps | 32 % [19 ; 47] (29/90) | 1 068 / 1 115 | 91 |
| tous | 82 % [78 ; 85] (367/450) | 3 076 / 17 830 | 84 |

**Mesure 8 : coût.**

| Lot | Appels | Durée | Requêtes par seconde | Secondes par appel en lot | Secondes par appel isolé (5 appels) | Jetons par appel |
|---|---|---|---|---|---|---|
| usage du temps, référence | 270 | 274 s | 0,98 | 1,02 | 3,59 | 1 159 |
| demande, référence | 270 | 253 s | 1,07 | 0,94 | 3,48 | 1 121 |
| soins, référence | 270 | 310 s | 0,87 | 1,15 | 4,50 | 1 393 |
| allocation, référence | 270 | 2 216 s | 0,12 | 8,21 | 10,16 | 11 013 |
| inscription, référence | 270 | 266 s | 1,01 | 0,99 | 3,44 | 1 116 |
| allocation, bras libre | 180 | 5 045 s | 0,04 | 28,03 | — | 11 324 |

Extrapolation à un run, par la formule déclarée (section 7), sous les conditions de validité qu'elle énonce (RV-08) :

| Run | Régime | Délibérations retenues | Heures, borne basse | Heures, borne haute | Jetons |
|---|---|---|---|---|---|
| `01MAMZR8EBAWAG7RKCG8J6NDGK` | `monthly` | 2 990 | 1,30 | 3,41 | 5 812 716 |
| `01MAN12ZFX6JZXNX82NCZNYXXN` | `on_trigger` | 1 387 | 0,63 | 1,61 | 2 848 569 |

- L'allocation, 240 délibérations sur 2 990 en régime mensuel, fait 42 % de la borne basse et 45 % des jetons ; sur déclencheur, 127 sur 1 387, elle en fait 46 % et 49 %.
- *Comparaison déclarée.* Le rapport de pré-soutenance n° 2 (PDF du 2026-12-25, p. 4) estimait la durée d'un run à partir du passage réduit : 1,0 à 2,2 h sur déclencheur, 2,1 à 4,6 h en mensuel. Ces chiffres sont aussi ceux du `metrics.json` du passage réduit (section 11). Cette cible date d'après le gel (écart 4).
  - Le passage complet donne 0,63 à 1,61 h et 1,30 à 3,41 h.
  - L'écart vient surtout de l'allocation : 17,3 s par appel en lot dans le passage réduit, 8,2 s dans le passage complet. Deux différences peuvent l'expliquer, sans qu'aucune ait été testée. Les lots comptaient 18 appels au lieu de 270. Les deux situations d'allocation du passage réduit avaient aussi des prompts plus longs : 17 572 jetons par appel (prompt et réponse), contre 11 013 en moyenne sur les 30 situations.

**Mesure 9 : bras libre** (allocation, conditions A et B, 180 appels).

- Validité : 100 % [100 ; 100] (180/180), au premier essai, toutes les réponses finissant par `stop` ; 273 jetons de réponse en moyenne, 313 au plus, pour une borne de 1 024.
- Structure égale à celle d'une option de référence présentée : 100 % [100 ; 100] (180/180).
- Structure égale à celle du témoin : 94 % [91 ; 98] (170/180).
- Chaque membre reçoit exactement les niveaux qu'il demande : 82 % [67 ; 93] (147/180).

### Relecture (mesure 10)

**Qui a classé.** Classement fait par Claude (Opus 5.5) le 2026-12-28, sur la consigne de l'auteur du même jour (« Faire les lectures et analyses »). Cette consigne a été lue comme la délégation que permet le protocole (section 7, mesure 10). **La délégation reste à confirmer par l'auteur** (J92 ⚑ (d)).

**Comment.**
- Quatre sous-agents, un par lot, ont reçu les consignes et leurs fiches. Ils avaient l'interdiction d'ouvrir tout autre fichier, mais l'accès au disque ne leur était pas fermé techniquement.
- L'agent qui a préparé les fiches et les règles de lecture n'était pas aveugle : il disposait du journal, des mesures et des premières analyses exploratoires.
- Le classement a été figé avant l'ouverture des clés (`a_relire_cles.jsonl`).

**Limites.**
- L'aveugle est partiel : le prompt désigne le statu quo, que le témoin retient presque toujours. Chaque fiche le rappelle en outre en tête.
- Chaque réponse n'a qu'un lecteur, et ce lecteur est un modèle de langage qui juge un autre modèle de langage.

L'échantillon compte 50 réponses et non 75, faute d'écarts : une situation en a dans les soins et dans l'inscription, six dans l'allocation, sept dans la demande. Ses décomptes portent sur un échantillon stratifié selon l'accord avec le témoin : ce sont des comptes, pas des fréquences. Méthode, règles de lecture, limites et les 50 réponses avec le texte de leurs raisons : [`essai_llm_T129_relecture.md`](essai_llm_T129_relecture.md).

| Domaine | Nature | Réponses | (a) | (b) | (c) | Fait faux ou absent | Ordre ou statu quo invoqué |
|---|---|---|---|---|---|---|---|
| usage du temps | écart | 10 | 10 | 0 | 0 | 6 | 0 |
| usage du temps | accord | 5 | 5 | 0 | 0 | 1 | 2 |
| demande | écart | 7 | 2 | 4 | 1 | 6 | 2 |
| demande | accord | 5 | 5 | 0 | 0 | 1 | 3 |
| soins | écart | 1 | 1 | 0 | 0 | 0 | 0 |
| soins | accord | 5 | 5 | 0 | 0 | 2 | 1 |
| allocation | écart | 6 | 6 | 0 | 0 | 6 | 0 |
| allocation | accord | 5 | 5 | 0 | 0 | 5 | 5 |
| inscription | écart | 1 | 0 | 0 | 1 | 0 | 1 |
| inscription | accord | 5 | 5 | 0 | 0 | 0 | 0 |
| tous | écart | 25 | 19 | 4 | 2 | 18 | 3 |
| tous | accord | 25 | 25 | 0 | 0 | 9 | 11 |

- Les 25 accords sont en catégorie (a). Des 25 écarts, 19 sont en (a), 4 en (b) et 2 en (c) ; dans ces deux derniers (fiches 23 et 38), le statu quo est le seul appui du choix, et les autres faits cités plaident contre lui.
- La marque « fait faux ou absent » touche 27 réponses sur 50, dont les 11 de l'allocation. Les règles de lecture rendent la catégorie (a) compatible avec un fait faux (règle 3) : 23 des 44 réponses en (a) portent la marque, 14 écarts et 9 accords. Faits qui reviennent :
  - allocation, 8 réponses sur 11 : la priorité `younger_first` ou `eldest_first` est lue comme une priorité aux besoins des plus jeunes ou des plus âgés, alors que la consigne en fait une priorité entre élèves pour les frais d'études ; d'autres prêtent à l'option choisie un effet que ses projections ne montrent pas (dette réduite, réserve gardée) ;
  - usage du temps, 5 réponses sur 15 : le revenu du plein temps est dit « similaire » à celui des heures réduites, alors que le menu le donne double ;
  - soins, 2 réponses sur 6 : le malade est présenté comme un mineur dont le délibérant a la charge, alors qu'il est le délibérant lui-même.
- La marque « ordre ou statu quo invoqué » touche 14 des 27 réponses qui choisissent le statu quo. Ce sont 11 des 24 accords qui le choisissent, et les 3 écarts qui le choisissent (fiches 23, 28 et 38). Seul un choix de statu quo peut invoquer le statu quo comme raison : la différence entre accords et écarts est donc structurelle. Aucune des 50 raisons n'invoque la position dans la liste (voir aussi l'analyse exploratoire 6).

### Analyses exploratoires (non déclarées d'avance)

Écrites après les résultats, pour lire les mesures déclarées, par `kaggle/spike/explore.py` (ajouté le 2026-12-28) ; elles n'entrent dans aucune règle de décision et ne portent pas d'intervalle. Reproduire : `python kaggle/spike/explore.py <sortie>`, qui écrit `explore.md` dans `<sortie>` (empreinte en section 11).

1. **Contrôle.** Les valeurs ponctuelles de validité, d'instabilité, de changement A/R, de tête de liste et de statu quo (en A et en R) et d'accord avec le témoin, par domaine et sur l'ensemble, sont identiques (48 valeurs). Elles ont été recalculées sans le code d'`analyze.py`, mais à partir des mêmes champs du journal (`valid`, `parsed`, `status_quo`, `options_shown`, `witness`), écrits par `spike.py`. Le contrôle porte donc sur l'agrégation, non sur l'analyse syntaxique des réponses.
2. **Position du choix dans la liste montrée.** Dans quatre domaines, le choix suit le statu quo d'un bout à l'autre de la liste : en tête en A (de 90 à 99 % des appels), en dernière position en R (de 86 à 97 %). L'usage du temps fait exception : la dernière option de la liste est choisie dans 43 % des appels en A, 41 % en B et 54 % en R, la première dans 32 %, 34 % et 20 %. Ce décompte ne sépare pas la position du contenu. En A et en B, le statu quo est en tête : l'option choisie en dernière position n'est donc jamais le statu quo. En R, la dernière option est le statu quo par construction.
3. **Usage du temps, écarts au témoin.** Quand le témoin garde le plein temps (`full`, 16 situations, 48 appels), le modèle choisit les heures réduites (`reduced`) 39 fois et le repos 4 fois ; `reduced` n'est jamais le statu quo. Quand le témoin garde la recherche d'emploi (`search`), le modèle choisit la subsistance 9 fois sur 18. Quand il garde l'inactivité, le modèle choisit la recherche 6 fois sur 9.
4. **Projections de l'allocation.** Dans 28 situations d'allocation sur 30, les options présentées ont les mêmes projections, mois par mois. Le constat rejoint J85 (7) : sous les valeurs provisoires, le déficit du foyer rend les options de référence identiques dans la plupart des mois.
5. **Bras libre.** La structure reprise est celle de `G6/younger_first`, le statu quo, dans 170 appels sur 180 ; `G6/proportional` 3 fois, `G1/younger_first`, `G4/eldest_first` et `G6/eldest_first` 2 fois chacune, `G4/younger_first` une fois. Les niveaux accordés pour l'alimentation et pour les autres besoins sont égaux dans les 1 080 cas (180 appels × 6 membres), et les deux comparaisons au demandé donnent les mêmes comptes : 9 % des niveaux accordés sont inférieurs au niveau demandé, 90 % égaux, 1 % supérieurs.
6. **Mots de l'état en cours et de la position.** Un repérage par mots (« actuel », « en cours », « maintenir », « continuer », « déjà »…) les trouve dans une grande part des raisons, y compris quand le choix n'est pas le statu quo : il compte aussi des emplois sans rapport (« le revenu actuel »). Il ne remplace pas le classement de la mesure 10 et n'est pas interprété plus avant. Sur les 1 350 raisons du bras de référence, aucune ne contient « ordre », « liste », « position », « en tête » ou « première » ; « dernière » y figure 56 fois : « dernière allocation » 30 fois et « dernière décision » 24 fois, qui reprennent les phrases du statu quo de l'allocation et des soins, et « dernière opportunité » 2 fois.

## 10. Recommandation

> Propositions rédigées par Claude le 2026-12-28, après les résultats ; aucune n'est tranchée. L'auteur décide dans une entrée J datée (section 7, règle de décision). Aucune ne s'appuie sur l'accord avec le témoin.

### 10.1 Cadre de la liste (J91 (9))

Lecture des contrastes A − R (mesures 4 et 5) face aux deux bases de J88 ⚑ (a), d'abord sur l'ensemble des domaines, puis par domaine. Les intervalles par domaine ne sont pas corrigés pour la multiplicité et se lisent de façon descriptive (section 7).
- **Ensemble.**
  - Tête A − R : +75 pts [+69 ; +80]. C'est plus proche de la base « toujours le statu quo » (100, à 20–31 pts) que du tirage uniforme (0, à 69–80 pts).
  - Statu quo A − R : −4 pts [−7 ; +0]. C'est proche des deux bases (0 l'une et l'autre), et loin de la base de lecture « toujours la tête de liste » (100).
  - Sur ces 148 situations, les contrastes sont compatibles avec un choix qui suit l'option de statu quo plutôt que la position de tête.
- **Par domaine.**
  - Soins, inscription, demande et allocation :
    - le contraste de tête va de +81 à +100 pts ;
    - le contraste de statu quo est faible : de −7 à +8 pts, avec des bornes de −13 à +19 ;
    - il reste loin de la base « toujours la tête » (100).
  - L'essai n'établit pas pour autant l'absence d'effet de position, faute de marge déclarée. Dans l'allocation, un effet de près de 20 pts reste compatible avec les données : statu quo A − R +8 pts [−2 ; +19], effet d'ordre +10 pts [+0 ; +21].
  - L'usage du temps s'écarte de cette lecture :
    - tête A − R : +12 pts [−10 ; +34] ;
    - statu quo A − R : −22 pts [−33 ; −12] ;
    - le statu quo y est donc plus souvent retenu en dernière position (R) qu'en tête (A).
  - Cette exception coexiste avec une erreur de lecture du menu que relève la relecture : le plein temps y est dit « similaire » aux heures réduites, dont il rapporte le double. Elle ne se lit donc pas comme un pur effet du cadre.
- **Ce que l'essai n'identifie pas.**
  - L'attrait du statu quo lui-même, par son étiquette ou par son contenu : l'étiquette figure en A comme en R (choix (1)).
  - Les deux autres cadres de J91 (1), statu quo non étiqueté et liste brute : ils n'ont pas été essayés, et l'essai ne compare donc pas les cadres.

**Proposition.**
- Garder le cadre neutre dans le gabarit de `LLMMind` (T-122). Motif, tiré des seuls contrastes : sur l'ensemble et dans quatre domaines sur cinq, ils sont loin de la base « toujours la tête ».
- Pour l'usage du temps, lire dans M2 la position de l'option choisie, que les traces conservent déjà (J88 (m)), afin de suivre l'effet de position qui y reste. Cet effet ne repose que sur le contraste statu quo A − R, −22 pts [−33 ; −12], dont l'intervalle est descriptif.

*Alternatives :* le statu quo non étiqueté, ou la liste brute, à mesurer d'abord, puisque l'essai ne dit rien d'eux.

### 10.2 Bras principal de M2 (mesures 1, 8 et 9, relecture)

- **Faits.**
  - Le bras libre est valide à 100 % au premier essai.
  - Ses structures sont toutes celles d'options de référence présentées. Dans 94 % des appels, c'est la structure du témoin, qui est aussi le statu quo dans les 30 situations.
  - Il coûte 28,0 s par appel en lot, contre 8,2 s pour le choix dans la liste, avec 273 jetons de réponse contre 88. Ce rapport n'est pas attribuable au seul bras : le moteur de décodage (`outlines` au lieu de `xgrammar`) et la taille du lot (180 appels au lieu de 270) diffèrent aussi.
- **Limite.**
  - Dans 28 situations d'allocation sur 30, les options présentées ont les mêmes projections (analyse exploratoire 4, non déclarée d'avance), et le témoin choisit par repli.
  - L'essai montre que le modèle produit des actions `allocate` valides. Il ne peut pas montrer ce qu'un espace de choix plus large change, puisque rien n'y distingue les options.

**Proposition.**
- Garder les trois bras de J85 (A, B et C ; ODD v2 §1.4) et ne pas fixer le bras principal sur cet essai, qui ne départage pas les bras A et B de J85.
- Les comparer de nouveau sur des situations où les projections des options diffèrent.
- Fixer le choix avant le gel des prompts de la phase 9, sur un critère déclaré d'avance qui ne soit ni l'accord avec le témoin ni un pattern de validation de M2 (P5, P8, P9).
- Le calage (T-131) vient en phase 8, après la comparaison `LLMMind` / `RuleMind` de la phase 6. Il reste donc à dire avec quel bras, ou quels bras, tournera la phase 6.
- Si le coût doit trancher avant, le bras A est le moins cher dans cet essai.

### 10.3 Format de l'allocation, pour T-122 (J86 (5))

- **Faits.**
  - La situation entière en JSON fait 10 924 jetons en moyenne et jusqu'à 17 830.
  - L'allocation coûte ainsi huit fois plus par appel en lot que les autres domaines (8,2 s contre environ 1 s), et fait 45 % des jetons d'un run mensuel.
  - À la relecture, les 11 réponses d'allocation citent un fait faux ou absent. 8 d'entre elles lisent la priorité de scolarité (`younger_first`, `eldest_first`) comme une priorité aux besoins des plus jeunes ou des plus âgés.
  - Dans 28 situations sur 30, les projections ne départagent aucune option (analyse exploratoire 4, non déclarée d'avance).

**Propositions, à trancher avec T-122**, sur des critères déclarés avant le gel des prompts :
1. Réduire ce que le prompt montre des projections : une seule fois quand elles sont identiques, ou leurs seules différences. La règle de réduction serait décrite dans l'ODD, et la même dans tous les bras (J86 (5)).
2. Réécrire, dans la consigne, le sens des champs de structure : `priority` règle l'ordre de paiement des frais d'études entre élèves, et non une priorité entre membres.
3. Corriger deux lectures que la relecture relève ailleurs :
   - dans les soins, dire quand le malade est le délibérant lui-même : 2 réponses sur 6 en font un mineur à charge ;
   - dans l'usage du temps, les montants du menu sont mal lus : 5 réponses sur 15 disent « similaire » un revenu du plein temps double de celui des heures réduites.

**Critère et portée de ces corrections.**
- Le critère est la fidélité de lecture de la situation, c'est-à-dire l'absence de fait faux. Ce n'est pas l'accord avec le témoin : l'effet des corrections sur l'accord ne servira pas à les juger (section 7).
- Les décomptes de la relecture (8 sur 11, 5 sur 15, 2 sur 6) portent sur un échantillon stratifié selon l'accord avec le témoin : ce sont des comptes, pas des fréquences.
- Les erreurs de l'usage du temps viennent surtout des écarts au témoin. Les corriger peut donc faire varier l'accord.

### 10.4 Coût, pour T-130 et D4

- Selon la formule de la section 7 et sous ses conditions (RV-08 : sans mémoire, réflexion ni négociation), un run du foyer stylisé durerait :
  - de 1,3 à 3,4 h en régime mensuel ;
  - de 0,6 à 1,6 h sur déclencheur.
- Une session Kaggle de 12 heures en tiendrait donc plusieurs.
- Le régime sur déclencheur demande 1 387 délibérations retenues au lieu de 2 990. Ce chiffre éclaire la décision D4, que l'auteur prend sur le compte des délibérations (J82, J83 (11)).

### 10.5 Ce que l'essai ne dit pas

- Ni l'effet de ces choix sur une trajectoire, ni leur validité comportementale.
- Rien sur un autre modèle, d'autres gabarits ou un monde calé.
- Rien sur les autres cadres de la liste, qui n'ont pas été mesurés.
- Rien au-delà de 150 situations d'un seul run du témoin, dont les situations successives d'un même membre ne sont pas indépendantes.
- Le classement de la relecture est celui d'un seul lecteur par fiche, un modèle de langage, et sa délégation reste à confirmer.

### 10.6 Pour M2, hors de la règle de décision

À voir avec `methodologiste-validation`.

- **Constat.** L'essai n'identifie pas l'attrait du statu quo, par son étiquette ou par son contenu (section 7, mesure 5).
- **Risque.** L'étiquette pourrait produire des choix de statu quo quel que soit le contenu des options. Ce serait une propriété du prompt. La comparaison de M2 entre `LLMMind` et le témoin, qui retient lui aussi le statu quo, ne la séparerait pas du mécanisme de décision.
- **Deux voies :**
  - lire M2 avec cette réserve ;
  - mesurer l'effet de l'étiquette avant le gel des prompts : mêmes situations, cadre sans étiquette, sur un critère déclaré d'avance qui ne soit pas l'accord avec le témoin.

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

### Sorties, classement de la relecture et script ajoutés après le gel

Relevées le 2026-12-28. Aucun de ces fichiers n'est versionné, sauf `explore.py` ; des copies sont dans `experiments/results/T-129/` (ignoré par git), leur conservation est à trancher par l'auteur (J92 ⚑ (e)).

**Passage complet** : version 3 du notebook, sorties téléchargées le 2026-12-25 (`kaggle_v3/`).

| Fichier | SHA-256 |
|---|---|
| `journal.jsonl` | `4b057b29090fc5a9c3af3efa16d16f744805ae45db914eabc28c6f92d618a64e` |
| `metrics.json` | `678d997f4d49ade19fcfa93a6d79dc6f9753ae32c7856c651a3bb0b56eddce5c` |
| `metrics.md` | `c8acd873632ef2a6860ec06f7e14a63118559330fa1e23b4575008e8dbc42e27` |
| `run.json` | `5c20e2dbfc6d5083a2def10c0d8011a6e84eeda3ced2430da640cc38d5fd6739` |
| `environment.json` | `5d7d320adc8c3a5f8e6404847829ff50686f1a8423abbf9dd35612d8f3013b1b` |
| `a_relire.jsonl` | `959d0d029a3ee812ccc599a8936d7a77d5c43dbc987b9b50b0414a498ffb14ac` |
| `a_relire_cles.jsonl` | `0ac10f3ee4f786a8abcff6dc761f55a80259c9dcd02704def2a50ebc97a5095b` |
| `family-sma-t-129-essai.log` (journal du noyau) | `fb7eba9b0597cebd8e6ccb1d101a81552d00db8a0529dde1b2095ef9df821deb` |
| `explore.md` (écrit par `explore.py`) | `19acc18da8a69b4f0898648b271f3c6a1740d5ad784e3db45d7c25be5ac57b21` |

**Passage réduit** : version 2 du notebook, 102 appels, sorties téléchargées le 2026-12-24 (`kaggle_v2/` ; écart 4).

| Fichier | SHA-256 |
|---|---|
| `journal.jsonl` | `e8a14984e2176fe1d7874a07a86ab4508d09d34fbf5a3e1c0f6af6db3fd6c4d7` |
| `metrics.json` | `39334a7d35b45f6d648fe5037216a8e3a17ea6d191bb41f9c9fc7fead942eaec` |
| `metrics.md` | `242fe5e76fa65fd6109b3e29210b7e13d3f544a63100ef640a0d8898e6a3341a` |
| `run.json` | `6117b6c0d2e089e3dc1d61e801aed8fa39230004bf74a09cdeb2de4017cb3f41` |
| `environment.json` | `40a7583aab6bc441ab38bbf9496afaeb68d71069cdc3cee679fee34ff4bc0dd6` |
| `a_relire.jsonl` | `0ab28c63ef85bfcb0c4ffbf4fd40ce0bbe1f417405c3dd779bdad280bc9449d2` |
| `a_relire_cles.jsonl` | `0fade1e99c0ffac2e85f9b5c32af281a58a4ffa89d7f2ceea72b97c38349b08b` |
| `family-sma-t-129-essai.log` (journal du noyau) | `95773f9efe3c28fa6fac0b7328f844e4c65bcf14d063f8b1100bd6584f1c0fc6` |

**Relecture (mesure 10)** : consignes, fiches et classement, figés avant l'ouverture des clés (`relecture/`). Les 50 fiches sont listées, avec leur empreinte, dans `items.SHA256SUMS`.

| Fichier | SHA-256 |
|---|---|
| `consignes.md` | `8fe30e85aaf37e8efbba58c22bd1efeaee0a4ea71801a20335bf4f44b40855af` |
| `items.SHA256SUMS` (50 fiches, `items/*.md`) | `bd519b7a4be3477b4d41fa5c31f5ded6c15d2722e55b3349429236c595f7380e` |
| `classement_time_use_care.jsonl` | `211407dbc37c904ada064fb2afcd50db1e1a30a4f191b0653773f9e78d72cbb7` |
| `classement_demand_enrollment.jsonl` | `45e06a1824a9543af04d22cfdd45941ab833801c57d8daeaf0cf11d5fc2595b4` |
| `classement_allocation_1.jsonl` | `44df590d4cdede2ad651efe791a6505899c7cdf5f7138b7dbd0a7a07cb2f94cb` |
| `classement_allocation_2.jsonl` | `a10d2b69bcaa9983bd8ecce97ddc9b012173a4bd1ea78ee5ffe5ccef9da1891a` |
| `a_relire_classe.jsonl` (les quatre classements fusionnés, écrit avant la lecture des clés) | `4ff0ea961d56eba88a655caae13c485cda3dd58b03c653d1211a724275b44bc4` |

**Script** (versionné) :

| Fichier | SHA-256 |
|---|---|
| `kaggle/spike/explore.py` | `64e6197bf79e04995b60fea0641212518a280044d090564b60f6516401db0bf1` |
