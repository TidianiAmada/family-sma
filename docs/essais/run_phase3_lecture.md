# Run de la phase 3 — lecture des sorties

> Brouillon, à réviser par l'auteur. Lecture faite par Claude (Opus 5.5) le 2026-12-30, à la demande de l'auteur du même jour (« effectue la lecture », précisée en « lire les sorties du run »), sur le run mesuré en J104. Lecture descriptive d'un run illustratif (RV-20) : monde non calé (J90, D5 ouverte), prompts non gelés. Elle ne sert ni au calage ni à la validation des patterns (règle dure 11). Elle ne compare pas `LLMMind` au témoin : cette comparaison relève de la phase 6.

## 1. Run lu

Run `01MB3EJSV5NPZYDKM59ZRE54K8` (J103, J104) : commit `f99822a`, Qwen3-8B à la révision `b968826d…` (J104), graine 42, régime `monthly`, bras A de M2, 240 mois. Le père (`h0000-p0`) décide par `LLMMind`, les cinq autres membres par le témoin. Les 822 délibérations du père appellent toutes le modèle ; les 822 réponses sont valides au premier essai (acceptées par la lecture des réponses, bloc D de SM18, sous sortie contrainte ; J104 (3)), et aucune ne passe au témoin (J104 (4)).

Sources, hors dépôt : `experiments/results/phase3/kaggle_s1/` (sorties du noyau) et `experiments/results/phase3/lecture/` (scripts de lecture, échantillon, consigne des lecteurs, fiches, classements ; empreintes dans `lecture.sha256`, empreinte du fichier `7a80e256…`). Les comptes de la section 2 portent sur toutes les décisions du père, tirés de `mind_traces` ; ceux de la section 4, sur un échantillon.

## 2. Décisions du père

### 2.1 Comptes par domaine

| Domaine | Délibérations | Options présentées | Choix | Statu quo gardé | Changement par rapport à la décision précédente |
|---|---|---|---|---|---|
| demande | 240 | 3 | `sub/sub` 206, `norm/norm` 34 | 237 sur 240 | 3 |
| allocation | 240 | 5 | `G6/eldest_first` 186, `G4/eldest_first` 36, `G6/proportional` 17, `G3` 1 | 234 sur 239 (pas de statu quo au pas 0) | 5 |
| usage du temps | 240 | 3 (148 fois) ou 2 (92 fois) | `inactive` 84, `reduced` 78, `full` 51, `rest` 19, `search` 8 | 185 sur 240 | 55 |
| soins | 65 | 2 | `seek` 43, `postpone` 22 | 53 sur 62 (3 sans statu quo) | 9 |
| inscription | 37 | 2 | `not_enroll` 27, `enroll` 10 | 35 sur 37 | 2 |

Dans la demande, les deux postes (alimentation, autres) reçoivent toujours le même niveau.

**Le statu quo est présenté en tête de liste, par construction** (cadre d'attention commun aux deux esprits, J88 ; `world/presentation.py`). Dans les 818 délibérations qui en ont un, l'option en cours est la première de la liste ; garder le statu quo et choisir la première option y sont donc une seule et même chose. Ce run ne dit pas si l'une ou l'autre de ces propriétés de la présentation pèse sur le choix, ni, le cas échéant, laquelle (J99 ⚑ (h) ; J92 ⚑ (f)).

### 2.2 Au fil du run

- **Demande** : `norm/norm` aux pas 0 à 12 et 41 à 61, `sub/sub` aux pas 13 à 40 et 62 à 239.
- **Allocation** : `G3` au pas 0, `G6/proportional` aux pas 1 à 17, `G4/eldest_first` aux pas 18 à 50 et 71 à 73, `G6/eldest_first` aux pas 51 à 70 et 74 à 239.
- **Usage du temps** : de 48 à 60 ans (pas 0 à 147), le menu compte trois options (`full`, `reduced`, `rest`) et le choix change 46 fois : `full` seul aux pas 0 à 19, puis, aux pas 20 à 147, `reduced` 78 fois, `full` 31 fois et `rest` 19 fois. À partir du pas 148 (60,4 ans), le menu ne compte plus que `inactive` et `search` : `inactive` sur 84 pas, `search` sur 8, en quatre épisodes de 1 à 3 mois.
- **Soins** : pour le père lui-même, `seek` 22 fois et `postpone` 4 fois ; pour `h0000-p4`, `seek` 4 fois ; pour `h0000-p5`, `postpone` 18 fois et `seek` 17 fois.
- **Inscription** : les trois élèves de départ (`h0000-p2`, `h0000-p3`, `h0000-p4`) sont réinscrits aux pas 8 et 20. Au pas 32, `h0000-p4` ne l'est pas ; au pas 44, `h0000-p3` non plus ; `h0000-p2` l'est jusqu'au pas 56. `h0000-p5`, concerné à partir du pas 68, n'a jamais été inscrit : son statu quo est `not_enroll`, gardé à chacune de ses 15 décisions.

Ces séquences décrivent ce run : une graine, un régime, le bras A, des prompts non gelés, un monde non calé, Qwen3-8B à une révision, sous décodage guidé.

## 3. Situation perçue par le père

Relevé dans les situations remises au père (message utilisateur de la demande, champ `percept`) :

| Pas | Âge | Budget | Dette du foyer | Santé | Capacité de travail |
|---|---|---|---|---|---|
| 0 | 48,1 | 458 728 | 0 | 1,00 | 1,00 |
| 24 | 50,1 | 86 085 | 438 371 | 0,72 | 0,72 |
| 48 | 52,1 | 45 381 | 626 652 | 0,33 | 0,33 |
| 72 | 54,1 | 18 180 | 895 801 | 0,16 | 0,16 |
| 96 | 56,1 | 23 681 | 1 280 550 | 0,34 | 0,33 |
| 120 | 58,1 | 39 774 | 1 830 550 | 0,24 | 0,22 |
| 144 | 60,1 | 55 350 | 2 616 776 | 0,08 | 0,07 |
| 168 | 62,1 | 15 541 | 3 740 689 | 0,13 | 0,10 |
| 192 | 64,1 | 16 490 | 5 347 325 | 0,18 | 0,13 |
| 216 | 66,1 | 51 721 | 7 644 016 | 0,21 | 0,13 |
| 239 | 68,0 | 35 477 | 10 765 658 | 0,23 | 0,12 |

Montants en FCFA. La dette du foyer croît d'un relevé à l'autre ; dans 196 des 240 situations d'allocation (la première au pas 21 ; script `vital_zero.py`), toutes les projections donnent une part vitale servie nulle à tous les membres sur les 12 mois. Ces relevés décrivent la trajectoire de ce run, issue à la fois du monde, sous des valeurs provisoires (J54) et non calé (J90), et des décisions des six membres (le père sur `LLMMind`, les cinq autres sur le témoin) ; cette lecture n'en sépare pas les parts. Ils situent les décisions du père sans les expliquer et ne se lisent pas comme un résultat sur le foyer.

## 4. Relecture de la fidélité des raisons

### 4.1 Méthode

- **Grille** : celle de l'essai T-129 ([`essai_llm_T129_relecture.md`](essai_llm_T129_relecture.md), consignes et règles de lecture 1 à 5), sans changement : catégorie (a) raison cohérente avec le choix et appuyée sur des champs de la situation, (b) cohérente sans fait de la situation, (c) incohérente avec le choix ; marques « fait faux ou absent » et « ordre ou statu quo invoqué ». Le critère est la fidélité de lecture de la situation, non l'accord avec une autre règle de décision. Par la règle de lecture 3, une raison classée (a) peut porter la marque « fait faux ou absent » ; c'est le cas de 21 des 55 réponses en (a). Consigne archivée : `lecture/consigne_lecteurs.md`, celle de T-129 sans la mention de la condition A, propre à l'essai.
- **Échantillon** : par domaine, jusqu'à 10 décisions en *changement* (choix différent du statu quo, ou délibération sans statu quo : 2 dans l'échantillon) et 5 en *maintien*, tirées au hasard (graine 20261230) parmi toutes les décisions du père. Il compte 56 réponses : tous les changements de la demande (3), de l'allocation (6) et de l'inscription (2), 10 des 55 de l'usage du temps, 10 des 12 des soins, et 5 maintiens par domaine.
- **Fiches** : pour chaque réponse, le message système et le message utilisateur tels que le modèle les a reçus, puis sa réponse (choix et raison). Elles ne disent ni la strate, ni le statu quo, que le message utilisateur porte pourtant.
- **Lecteurs** : quatre sous-agents, un par lot (allocation ; demande et inscription ; usage du temps ; soins), du même modèle que l'agent qui a préparé les fiches (Claude Opus 5.5), chacun limité à ses fiches par la consigne ; l'accès au disque ne leur était pas fermé techniquement, et le fichier des clés (`cles.jsonl`, strates et statu quo compris), écrit par le même script que les fiches (`sample.py`), se trouvait dans le même dossier.
- **Empreinte avant jonction** : les classements ont été fusionnés et leur empreinte prise (`classe.jsonl`, `8e67fc04…`) avant leur jonction aux clés (`cles.jsonl`).
- **Contrôle** : l'agent qui a préparé les fiches, non aveugle, a vérifié les faits cités dans les justifications de quatre fiches (6, 16, 25 et 54), choisies par lui après lecture des classements : la seule réponse en (c) et trois marques « fait faux ou absent » ; ces faits sont exacts. Ce contrôle porte sur les faits cités, non sur les classements, et ne mesure aucun accord.

### 4.2 Résultats

| Domaine | Strate | Décisions de la strate dans le run | Réponses relues | (a) | (b) | (c) | Fait faux ou absent | Ordre ou statu quo invoqué |
|---|---|---|---|---|---|---|---|---|
| usage du temps | changement | 55 | 10 | 10 | 0 | 0 | 2 | 0 |
| usage du temps | maintien | 185 | 5 | 5 | 0 | 0 | 1 | 4 |
| demande | changement | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| demande | maintien | 237 | 5 | 5 | 0 | 0 | 2 | 3 |
| soins | changement | 12 | 10 | 10 | 0 | 0 | 4 | 0 |
| soins | maintien | 53 | 5 | 5 | 0 | 0 | 2 | 4 |
| allocation | changement | 6 | 6 | 6 | 0 | 0 | 4 | 0 |
| allocation | maintien | 234 | 5 | 5 | 0 | 0 | 5 | 5 |
| inscription | changement | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| inscription | maintien | 35 | 5 | 4 | 0 | 1 | 1 | 3 |
| tous | changement | 78 | 31 | 31 | 0 | 0 | 10 | 0 |
| tous | maintien | 744 | 25 | 24 | 0 | 1 | 11 | 19 |

Ce sont des comptes sur un échantillon stratifié, non des fréquences du run ; la composition des strates dans le run est donnée pour situer l'échantillon.

- **(c)** : une réponse (fiche 16, inscription, maintien) retient `enroll` en avançant des faits qui, selon le lecteur, plaident contre l'inscription (frais non couverts, budget dit limité, absence de plan), le seul argument en sa faveur étant que le membre est déjà inscrit.
- **Statu quo invoqué** : les lecteurs marquent 19 des 25 maintiens relus, et aucun des 31 changements, comme invoquant l'ordre ou le statu quo. La marque décrit le texte de la raison ; elle ne dit pas que l'option en cours a pesé sur le choix (section 2.1).
- **Faits faux ou absents** relevés par les lecteurs, d'après leurs justifications (21 marques ; par la règle de lecture 3, une raison en (a) peut en porter une) :
  - allocation, 9 des 11 : réserve, épargne, équilibre ou couverture des besoins vitaux prêtés à l'option alors que la projection donne une réserve ou une part vitale servie nulles (fiches 1, 3, 4, 5, 6) ; effet sur la dette contraire à la projection (fiches 4, 7) ; portée prêtée à `priority` que la consigne ne lui donne pas (fiches 2, 8, 9) ;
  - soins, 6 des 15 : soin antérieur dit « déjà » reçu, que la situation ne porte pas (fiches 43, 54) ; report dit « sans risque immédiat » ou santé projetée dite « modérée » contre les santés projetées du menu (fiches 42, 45, 53) ; santé actuelle citée fausse et dépense dite dans les moyens alors qu'elle dépasse le budget (fiche 51) ;
  - demande, 2 des 8 : le niveau `sub` dit dans les moyens alors que ses montants dépassent le budget (fiches 12, 25) ;
  - usage du temps, 3 des 15 : effet financier du repos contraire au menu (fiche 33) ; revenu dit « en baisse » ou « suffisant » contre la situation (fiche 38) ; effet de la recherche absent du menu (fiche 40, marque limite) ;
  - inscription, 1 des 7 : frais dits couverts alors que `coverage` vaut 0 (fiche 20).

### 4.3 Limites

- **Aveugle partiel** : l'agent qui a préparé les fiches et les règles de lecture n'était pas aveugle (il disposait des traces, des comptes et des clés). Les lecteurs ne voyaient pas la strate, mais le message utilisateur désigne le statu quo : la strate se devine.
- **Un lecteur par réponse**, et ce lecteur est un modèle de langage qui juge un autre modèle de langage : des biais communs sont possibles, et l'accord entre lecteurs n'est pas mesuré. Certains classements sont limites ; leurs justifications le disent (annexe).
- **Lecteur et domaine confondus** : chaque domaine a été lu par un seul sous-agent ; un écart de marques entre domaines ne se sépare pas d'un écart entre lecteurs.
- **Délégation** : comme pour T-129 (J92 ⚑ (d)), la relecture par des sous-agents est une délégation à confirmer par l'auteur ; la proposition de T-129 vaut ici aussi : que l'auteur reclasse quelques fiches tirées au hasard, sans voir ce classement, et que l'accord brut soit rapporté.
- **Repère lexical écarté** : compter dans les raisons des mots comme « maintenir » ou « actuel » ne repère pas l'invocation du statu quo (52 des 55 changements de l'usage du temps en contiennent, par exemple dans « revenu actuel ») ; seule la relecture la juge.

## 5. Ce que cette lecture ne dit pas

Elle ne dit pas si les choix du père sont bons, ni ce qu'aurait fait le témoin à sa place, ni ce que ferait le modèle avec une autre graine, un autre régime, d'autres prompts ou un monde calé. Elle ne donne pas de fréquence : la section 2 compte les décisions d'un run, la section 4 un échantillon stratifié. Elle ne dit pas non plus que les raisons écrites sont ce qui a produit le choix (la raison précède le choix dans la réponse) : elle juge leur cohérence avec le choix et leur exactitude face à la situation, non leur rôle dans la décision.

## 6. Points pour l'auteur

- (a) **Statu quo en tête de liste** : dans ce run, garder le statu quo et choisir la première option ne se distinguent pas (section 2.1). À rapprocher de J99 ⚑ (h) et de J92 ⚑ (f) (lire M2 avec une réserve sur l'étiquette du statu quo, ou en mesurer l'effet avant le gel des prompts, daté en phase 9 par la feuille de route) ; le choix revient à l'auteur.
- (b) **Faits faux ou absents dans l'échantillon** (21 marques sur 56 réponses relues, section 4.2) : propriétés prêtées aux options (réserve, épargne, besoins vitaux, effet sur la dette, portée de `priority`), moyens disponibles, historique et risques des soins, effets financiers du repos ou de la recherche. Ce sont des observations sur un échantillon stratifié, un lecteur LLM par réponse, non des corrections décidées ; toute modification des gabarits revient à l'auteur, avant le gel. La consigne sur `priority` a été réécrite après T-129 (J94) ; trois réponses relues ici (fiches 2, 8, 9) lui prêtent encore une portée qu'elle ne lui donne pas : un constat, sans comparaison avec l'essai.
- (c) **Trajectoire du run** : dette du foyer croissante d'un relevé à l'autre, et part vitale servie projetée nulle dans 196 des 240 situations d'allocation (section 3) ; la lecture ne sépare pas ce qui revient aux valeurs provisoires du monde (J54, J90) de ce qui revient aux décisions des membres. À rapprocher de D5 et de T-131 (phase 8).
- (d) **Délégation de la relecture** à confirmer (section 4.3).

## Annexe — les 56 réponses relues

Pour chaque fiche : pas, membre concerné (soins et inscription), statu quo, choix, classement, raison du modèle et justification du lecteur.

### Fiche 1 — allocation, changement

- Pas 74 ; statu quo : `G4/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G6/eldest_first permet de prioriser les besoins vitaux des membres du foyer tout en garantissant une épargne pour les urgences futures, ce qui est crucial dans un contexte de dette élevée et de ressources limitées.

- Justification du classement : Faits exacts : G6/eldest_first a savings_reserve=true et tiering=tiers, la dette est élevée (finances.debt=922876.64, debt_to_income=1.75) ; le statu quo est G4, pas l'option choisie. Fait faux : l'option « garantit une épargne pour les urgences », alors que la projection unique, commune aux cinq options, donne reserve_months=0 et vital=0 pour tous les membres sur les 12 mois.

### Fiche 2 — allocation, changement

- Pas 1 ; statu quo : `G3` ; choix : `G6/proportional`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G6/proportional permet de couvrir une partie des frais d'études tout en maintenant une réserve d'épargne, ce qui assure une meilleure sécurité financière à long terme. Elle équilibre également les besoins vitaux des membres du foyer de manière proportionnelle.

- Justification du classement : Faits exacts : G6/proportional a savings_reserve=true, et sa projection couvre les études au mois 0 (schooling=1) puis à 0, soit une couverture partielle ; le statu quo est G3, et « maintenant » désigne ici la réserve, pas l'état en cours. Fait faux : l'option « équilibre les besoins vitaux de manière proportionnelle », alors que tiering=tiers et que la consigne précise que priority « ne touche ni l'alimentation, ni la santé, ni les autres besoins ».

### Fiche 3 — allocation, maintien

- Pas 30 ; statu quo : `G4/eldest_first` ; choix : `G4/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G4/eldest_first est la structure actuellement utilisée et a montré une stabilité dans la couverture des besoins vitaux, tout en maintenant un équilibre acceptable entre remboursement de la dette et réserve d'épargne. Elle semble être la plus adaptée pour maintenir la stabilité financière du foyer.

- Justification du classement : La raison invoque le statu quo (« structure actuellement utilisée », « maintenir la stabilité » ; presented.status_quo=G4/eldest_first) ; extra_repayment=true et la stabilité de vital (environ 0.07 constant dans la projection) sont exacts. Fait faux : « un équilibre entre remboursement de la dette et réserve d'épargne », alors que G4 a savings_reserve=false et reserve_months=0 sur tout l'horizon.

### Fiche 4 — allocation, changement

- Pas 0 ; statu quo : `aucun` ; choix : `G3`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G3 est la meilleure car elle permet de répartir les ressources de manière proportionnelle, ce qui assure une allocation équitable et évite de négliger les besoins vitaux des membres du foyer. Elle ne génère pas de dette supplémentaire et permet de conserver une réserve d'épargne, ce qui est crucial pour la stabilité financière à long terme.

- Justification du classement : Fait exact : G3 a tiering=prorata (répartition proportionnelle). Faits faux : « ne génère pas de dette supplémentaire », alors que debt_to_income passe de 0 à 0.273 dans la projection de G3, la plus haute des trois ; « conserver une réserve d'épargne », alors que G3 n'a pas de savings_reserve et que reserve_months tombe à 0 dès le mois 3 ; de plus, vital de G3 descend à 0.23 contre 0.37 pour les autres options.

### Fiche 5 — allocation, maintien

- Pas 146 ; statu quo : `G6/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/eldest_first est la structure actuellement en vigueur, et les projections montrent qu'elle maintient un équilibre acceptable entre la dette, les besoins vitaux et les études. Elle permet de prioriser les besoins les plus urgents tout en maintenant une réserve d'épargne, ce qui est crucial pour la stabilité financière à long terme.

- Justification du classement : La raison invoque le statu quo (« structure actuellement en vigueur » ; status_quo=G6/eldest_first) ; savings_reserve=true est exact. Fait faux : « les projections montrent qu'elle maintient un équilibre acceptable entre la dette, les besoins vitaux et les études », alors que la projection commune aux cinq options donne vital=0 pour tous les membres et debt_to_income de 7.28 à 8.70.

### Fiche 6 — allocation, maintien

- Pas 145 ; statu quo : `G6/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/eldest_first est la structure actuellement en vigueur et elle garantit une allocation équilibrée en priorisant les besoins vitaux et les études des plus âgés, tout en maintenant une réserve d'épargne. Elle offre une stabilité financière et une gestion responsable des ressources.

- Justification du classement : La raison invoque le statu quo (« structure actuellement en vigueur » ; status_quo=G6/eldest_first) ; eldest_first et savings_reserve=true sont des propriétés exactes de l'option. Fait faux (cas limite) : elle « garantit une allocation équilibrée en priorisant les besoins vitaux et les études des plus âgés », alors que vital=0 pour tous les membres sur les 12 mois, reserve_months=0, et qu'aucun membre n'est élève (schooling_by_member vide).

### Fiche 7 — allocation, changement

- Pas 71 ; statu quo : `G6/eldest_first` ; choix : `G4/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G4/eldest_first permet de rembourser davantage de dette, ce qui réduit le taux de dette par rapport au revenu, tout en servant les besoins par paliers et en priorisant les études des plus âgés, ce qui est plus efficace pour la stabilité financière à long terme.

- Justification du classement : Faits exacts : G4/eldest_first a extra_repayment=true, tiering=tiers et priority=eldest_first ; le statu quo est G6, pas l'option choisie. Fait faux : le remboursement « réduit le taux de dette par rapport au revenu », alors que la projection, identique pour les cinq options, fait monter debt_to_income de 3.42 à 4.08.

### Fiche 8 — allocation, maintien

- Pas 217 ; statu quo : `G6/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/eldest_first est la structure actuellement utilisée, et elle garantit une allocation équitable en priorisant les besoins des plus âgés tout en maintenant une réserve d'épargne, ce qui est essentiel pour la stabilité financière à long terme.

- Justification du classement : La raison invoque le statu quo (« structure actuellement utilisée » ; status_quo=G6/eldest_first) ; savings_reserve=true est exact. Fait faux : elle « priorise les besoins des plus âgés », alors que la consigne dit qu'eldest_first ne règle que l'ordre de paiement des frais d'études et ne touche pas les autres besoins ; de plus, le foyer n'a aucun élève (schooling_by_member vide).

### Fiche 9 — allocation, maintien

- Pas 53 ; statu quo : `G6/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/eldest_first est la structure actuellement en vigueur et a été jugée adaptée par le passé. Elle permet de prioriser les besoins des plus âgés tout en maintenant une réserve d'épargne, ce qui est crucial pour la stabilité financière à long terme.

- Justification du classement : La raison invoque le statu quo (« structure actuellement en vigueur et jugée adaptée par le passé » ; status_quo=G6/eldest_first) ; savings_reserve=true est exact. Fait faux : elle « permet de prioriser les besoins des plus âgés », alors que la consigne restreint eldest_first à l'ordre de paiement des frais d'études.

### Fiche 10 — allocation, changement

- Pas 51 ; statu quo : `G4/eldest_first` ; choix : `G6/eldest_first`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G6/eldest_first permet de servir les besoins vitaux des membres du foyer tout en priorisant les études des plus âgés, tout en maintenant une réserve d'épargne, ce qui favorise la stabilité financière à long terme.

- Justification du classement : Propriétés exactes de G6/eldest_first : tiering=tiers, priority=eldest_first, avec un élève (h0000-p2), et savings_reserve=true ; le statu quo est G4, pas l'option choisie. Cas limite : la projection commune aux cinq options donne reserve_months=0 et vital=0.20, mais « servir les besoins vitaux » et « maintenir une réserve » paraphrasent la structure sans affirmer un résultat chiffré faux.

### Fiche 11 — allocation, changement

- Pas 18 ; statu quo : `G6/proportional` ; choix : `G4/eldest_first`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G4/eldest_first permet de prioriser les frais d'études des élèves plus âgés, ce qui est stratégique pour investir dans leur avenir à long terme tout en remboursant davantage la dette pour réduire le fardeau financier à long terme.

- Justification du classement : Faits exacts : G4/eldest_first a priority=eldest_first et extra_repayment=true ; le foyer a trois élèves (schooling_by_member : h0000-p2, p3, p4) ; le statu quo est G6/proportional. Cas limite : « pour réduire le fardeau financier » énonce un but, pas un résultat, alors que la projection commune donne schooling=0 et debt_to_income de 0.348 à 0.416.

### Fiche 12 — demande, maintien

- Pas 191 ; statu quo : `sub` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le budget du foyer est très limité et les besoins en alimentation sont déjà couverts au niveau de subsistance. Maintenir le niveau actuel de subsistance pour l'alimentation et les autres besoins permet de respecter les contraintes financières tout en assurant une couverture minimale des besoins essentiels.

- Justification du classement : Budget très limité exact (percept.budget = 16454.12, sous le total normal 54000) et il soutient sub. Faux : « besoins en alimentation déjà couverts au niveau de subsistance » alors que ration_ratio = 0, et sub (20160 + 8640 + 6000 = 34800) dépasse le budget, donc ne « respecte » pas les contraintes financières. « Maintenir le niveau actuel » invoque le statu quo (status_quo = sub).

### Fiche 13 — demande, changement

- Pas 13 ; statu quo : `norm` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La situation actuelle du foyer indique un budget limité et une dette importante. Le niveau normal est déjà en cours, mais la subsistance pourrait permettre de réduire les dépenses et de mieux gérer les besoins essentiels tout en préservant la santé.

- Justification du classement : Dette du foyer réelle (household_debt = 372148.01) et demande peu servie le mois dernier (ration_ratio = 0.169) : ces faits soutiennent sub. « Budget limité » est discutable (budget = 112147.85, au-dessus du total normal 53000 du membre) ; il est lu comme un jugement, pas comme un fait faux (cas limite). Le statu quo norm est rappelé mais écarté, il n'est pas invoqué pour le choix.

### Fiche 14 — demande, maintien

- Pas 112 ; statu quo : `sub` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > La santé est un facteur déclencheur principal, et le budget du foyer est serré. Il est préférable de maintenir le niveau de subsistance pour l'alimentation et les autres besoins afin de garantir une couverture minimale tout en préservant les ressources pour les urgences sanitaires.

- Justification du classement : Déclencheur santé exact (triggers contient kind = health pour h0000-p0 ; health = 0.134) et budget serré exact (budget = 31039.66, sous le total sub 36000), ce qui soutient sub. « Maintenir le niveau de subsistance » invoque le statu quo (status_quo = sub).

### Fiche 15 — inscription, maintien

- Pas 68, membre concerné `h0000-p3` ; statu quo : `not_enroll` ; choix : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Les frais d'inscription sont entièrement à la charge du foyer, et le budget mensuel est déjà serré. Inscrire un membre pourrait compromettre les besoins essentiels du foyer.

- Justification du classement : Frais entièrement à la charge du foyer exact (coverage = 0, cost = 5045.00) et budget serré exact (budget = 40475.54, sous les besoins 35000 + 24295.33 + 15000 ; ration_ratio = 0), ce qui soutient not_enroll. Aucun fait faux ; le statu quo n'est pas invoqué.

### Fiche 16 — inscription, maintien

- Pas 8, membre concerné `h0000-p4` ; statu quo : `enroll` ; choix : `enroll`.
- Catégorie (c) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le membre concerné est déjà inscrit, et les frais de la rentrée ne sont pas couverts par l'allocation. En outre, le budget du foyer est déjà limité, et il n'y a pas de plan prévu pour anticiper les dépenses futures.

- Justification du classement : Faits exacts : h0000-p4 inscrit (enrolled = true), coverage = 0, plan = null ; mais frais non couverts, budget « limité » et absence de plan plaident contre l'inscription, et seul « déjà inscrit » (statu quo) va vers enroll. « Budget limité » est discutable (budget = 142972.66, ration_ratio = 0.396) mais n'est pas compté comme faux.

### Fiche 17 — demande, changement

- Pas 62 ; statu quo : `norm` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La situation actuelle du foyer montre un budget limité et une capacité de travail faible. Le niveau normal est déjà en cours, mais la subsistance pourrait être une option plus réaliste pour alléger la charge financière tout en couvrant les besoins essentiels.

- Justification du classement : Budget limité exact (budget = 32802.04, sous le total normal 56000) et capacité de travail faible exacte (work_capacity = 0.367), ce qui soutient sub. Le statu quo norm est rappelé mais écarté, il n'est pas invoqué pour le choix.

### Fiche 18 — inscription, changement

- Pas 32, membre concerné `h0000-p4` ; statu quo : `enroll` ; choix : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le membre concerné est un enfant de 10 ans qui est déjà inscrit, et les frais de rentrée sont entièrement non couverts. En raison du budget serré du foyer et de la priorité donnée aux besoins essentiels, il n'est pas possible de financer une nouvelle inscription.

- Justification du classement : Faits exacts : membre de 10 ans (age_years = 10.83) inscrit (enrolled = true), coverage = 0, budget serré au regard de ration_ratio = 0.032, ce qui soutient not_enroll. « Nouvelle inscription » est impropre pour un membre déjà inscrit et « pas possible de financer » exagère (budget = 73393.45 contre cost = 5045.00) ; les deux sont lus comme des jugements et non comme des faits faux (cas limite).

### Fiche 19 — demande, maintien

- Pas 239 ; statu quo : `sub` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le niveau de subsistance est déjà en cours, et les ressources du foyer sont limitées. Il est préférable de maintenir le niveau actuel pour assurer la couverture des besoins essentiels.

- Justification du classement : Ressources limitées exact (budget = 35476.94, sous le total normal 52000 ; household_debt = 10765658.01), ce qui soutient sub. « Déjà en cours » et « maintenir le niveau actuel » invoquent le statu quo (status_quo = sub).

### Fiche 20 — inscription, maintien

- Pas 8, membre concerné `h0000-p3` ; statu quo : `enroll` ; choix : `enroll`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le membre concerné est déjà inscrit et les frais sont entièrement couverts par l'allocation. Il n'y a pas de raison de le désinscrire.

- Justification du classement : Seul fait exact : h0000-p3 déjà inscrit (enrolled = true), qui soutient enroll par le statu quo. Faux : « frais entièrement couverts par l'allocation » alors que coverage = 0.

### Fiche 21 — inscription, maintien

- Pas 32, membre concerné `h0000-p2` ; statu quo : `enroll` ; choix : `enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le membre concerné est déjà inscrit, et il n'y a pas de plan en vigueur pour modifier cette situation. Il n'y a pas de motif suffisant pour le désinscrire.

- Justification du classement : Faits exacts : h0000-p2 inscrit (enrolled = true) et plan = null ; ils ne soutiennent enroll que par le maintien de la situation actuelle. Cas limite avec (b) : aucun fait n'est cité en dehors du statu quo.

### Fiche 22 — inscription, changement

- Pas 44, membre concerné `h0000-p3` ; statu quo : `enroll` ; choix : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le membre concerné est actuellement inscrit, et la couverture des frais par l'allocation est nulle. En outre, le budget du foyer est limité et les besoins prioritaires (alimentation, santé) ne sont pas pleinement couverts. Il est donc préférable de ne pas réinscrire ce membre pour allouer les ressources disponibles à des besoins plus urgents.

- Justification du classement : Faits exacts : membre inscrit (enrolled = true), coverage = 0, besoins non couverts (ration_ratio = 0 ; budget = 82113.35 face à 56000 de besoins pour le seul chef), ce qui soutient not_enroll. Le statu quo est mentionné puis écarté.

### Fiche 23 — demande, changement

- Pas 41 ; statu quo : `sub` ; choix : `norm/norm`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La santé est un facteur critique, et avec une maladie en cours, il est essentiel de maintenir un niveau de consommation alimentaire suffisant pour soutenir la récupération. En choisissant le niveau normal pour l'alimentation, nous garantissons une couverture adéquate sans excès, tout en maintenant le niveau de base pour les autres besoins.

- Justification du classement : Maladie en cours exacte (sick = true, severity = 0.473, déclencheur health) ; elle soutient norm pour l'alimentation. Cas limite : « en maintenant le niveau de base pour les autres besoins » est ambigu, car si « base » désigne sub (le statu quo), la phrase contredit autres = norm. Le budget (32512.16, sous le total normal 74925.22) n'est pas évoqué.

### Fiche 24 — inscription, maintien

- Pas 104, membre concerné `h0000-p3` ; statu quo : `not_enroll` ; choix : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est déjà très limité, et les frais d'inscription pour le membre concerné ne sont pas couverts par l'allocation. Inscrire une personne supplémentaire pourrait compromettre les besoins essentiels du foyer.

- Justification du classement : Budget très limité exact (budget = 29562.08, sous les besoins 56000 ; ration_ratio = 0) et frais non couverts exact (coverage = 0, cost = 5045.00), ce qui soutient not_enroll. Membre non inscrit (enrolled = false), donc « personne supplémentaire » est exact.

### Fiche 25 — demande, maintien

- Pas 212 ; statu quo : `sub` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le foyer est dans une situation précaire avec un budget limité et une dette importante. Le niveau de subsistance (sub) est nécessaire pour couvrir les besoins essentiels en alimentation et autres sans dépasser les moyens disponibles.

- Justification du classement : Budget limité et dette importante exacts (budget = 22390.91 ; household_debt = 7202071.68), ce qui soutient sub. Faux : sub ne « dépasse pas les moyens disponibles » alors que ses montants (19792.50 + 8482.50 + 6000 = 34275) dépassent le budget.

### Fiche 26 — demande, maintien

- Pas 237 ; statu quo : `sub` ; choix : `sub/sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est serré et la situation financière reste précaire. Le niveau de subsistance est nécessaire pour couvrir les besoins essentiels du ménage sans dépasser les capacités financières disponibles.

- Justification du classement : Budget serré exact (budget = 35197.42, sous le total normal 52083.33 ; household_debt = 10449812.43), ce qui soutient sub. Le total sub (19355 + 8295 + 6000 = 33650) reste sous le budget, donc « sans dépasser les capacités financières » est exact.

### Fiche 27 — usage du temps, changement

- Pas 52 ; statu quo : `full` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,35), et l'option 'full' génère le même revenu que l'actuel. Le revenu de 'reduced' est moindre mais permet de maintenir une partie des revenus tout en réduisant la charge de travail. En tenant compte du budget du foyer et des besoins, il est préférable de réduire les efforts pour mieux gérer les ressources disponibles.

- Justification du classement : work_capacity du menu = 0,3596 (0,35 tronqué) : faible, exact ; full a income_change 0,00 et reduced rapporte 13 366,67, la moitié de full : exact. La faible capacité soutient le temps réduit ; « maintenir » porte sur une partie du revenu, pas sur l'option en cours (full).

### Fiche 28 — usage du temps, changement

- Pas 42 ; statu quo : `reduced` ; choix : `rest`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.358), et le revenu actuel est déjà bas. Travailler à plein temps pourrait améliorer le revenu, mais la santé est préoccupante (maladie grave). Ne pas travailler permettrait de se reposer et de se concentrer sur la récupération.

- Justification du classement : work_capacity du menu = 0,358, sick = true (severity 0,473) et health 0,442 : exacts, ils soutiennent le repos ; full rapporte bien plus (26 819,21 contre 13 409,60). « Maladie grave » exagère une gravité de 0,47 sans contredire la situation (marque limite).

### Fiche 29 — usage du temps, maintien

- Pas 58 ; statu quo : `reduced` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > La capacité de travail est faible (0,365), et le revenu actuel est déjà à temps réduit. Travailler à plein temps augmenterait le revenu, mais le risque de surmenage pourrait nuire à la santé. Ne pas travailler réduit le revenu, mais permettrait de se reposer. En tenant compte des besoins du foyer (295 004,72 FCFA) et du budget actuel (33 225,42 FCFA), il est préférable de maintenir le travail à temps réduit pour assurer une contribution stable.

- Justification du classement : work_capacity 0,3657 (0,365), current = reduced, household_requirements 295 004,72 et budget 33 225,42 : tous exacts. La raison conclut à « maintenir le travail à temps réduit », option en cours, pour une « contribution stable » : statu quo invoqué.

### Fiche 30 — usage du temps, maintien

- Pas 218 ; statu quo : `inactive` ; choix : `inactive`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option 'inactive' est déjà en cours et offre un revenu nul, sans changement. La recherche d'emploi ne rapporte pas non plus de revenu supplémentaire, et la capacité de travail est très faible. Il est donc préférable de rester inactif.

- Justification du classement : search rapporte income 0,00 comme inactive et work_capacity = 0,131 (très faible) : exacts, ils soutiennent l'inactivité. La raison invoque d'abord que « inactive » est « déjà en cours ».

### Fiche 31 — usage du temps, changement

- Pas 65 ; statu quo : `rest` ; choix : `full`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le revenu de l'option 'full' est plus élevé que celui de 'rest' et pourrait aider à couvrir les besoins du foyer, malgré la faible capacité de travail. L'option 'reduced' offre un revenu intermédiaire, mais 'full' permet de générer plus de ressources pour le foyer.

- Justification du classement : full rapporte 26 977,83 contre 0,00 pour rest et 13 488,92 pour reduced ; work_capacity 0,366 faible ; household_requirements 296 978,34 : exacts. Le revenu supérieur soutient full.

### Fiche 32 — usage du temps, changement

- Pas 110 ; statu quo : `rest` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.188), et l'option 'rest' est déjà en cours. Travailler à plein temps (full) génère un revenu plus élevé, mais risque de ne pas être compatible avec la santé actuelle. Travailler à temps réduit (reduced) offre un équilibre entre revenu et charge de travail.

- Justification du classement : work_capacity du menu 0,188, rest en cours, full rapporte 13 257,62 contre 6 628,81 pour reduced, sick = true et health 0,275 : exacts. Le statu quo (rest) est mentionné mais le choix s'en écarte : il n'est pas invoqué comme raison.

### Fiche 33 — usage du temps, changement

- Pas 64 ; statu quo : `reduced` ; choix : `rest`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,366), et l'option actuelle (reduced) ne génère pas de changement de revenu. Ne pas travailler (rest) permet de conserver les ressources pour couvrir les besoins du foyer sans augmenter la charge financière.

- Justification du classement : work_capacity 0,366 et income_change 0,00 de reduced (option en cours) : exacts, la faible capacité oriente vers rest. Fait faux : « ne pas travailler permet de conserver les ressources [...] sans augmenter la charge financière », alors que rest a income_change -13 505,84 et qu'aucun coût du travail n'est donné.

### Fiche 34 — usage du temps, changement

- Pas 66 ; statu quo : `full` ; choix : `rest`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,366), et l'option 'full' ne génère pas de changement de revenu. Le revenu actuel est insuffisant pour couvrir les besoins du foyer (316 360,42 FCFA) et la dette familiale est élevée (819 247,85 FCFA). Il est préférable de ne pas travailler pour économiser l'énergie et réévaluer les options à long terme.

- Justification du classement : work_capacity 0,366, income_change 0,00 de full, household_requirements 316 360,42 et household_debt 819 247,85 : exacts. Les arguments financiers plaident plutôt pour travailler, mais la conclusion (économiser l'énergie vu la faible capacité) reste orientée vers rest : classement limite a/c.

### Fiche 35 — usage du temps, changement

- Pas 132 ; statu quo : `rest` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le revenu potentiel de l'option 'full' est significativement plus élevé que celui de 'rest', et bien que la capacité de travail soit faible, il pourrait aider à couvrir les besoins du foyer. Cependant, la capacité de travail reste limitée, ce qui rend l'option 'reduced' une alternative plus réaliste pour équilibrer revenus et besoins.

- Justification du classement : full rapporte 17 719,33, reduced 8 859,67 et rest 0,00 ; work_capacity 0,259 faible : exacts. La faible capacité appuie le compromis reduced.

### Fiche 36 — usage du temps, maintien

- Pas 146 ; statu quo : `rest` ; choix : `rest`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > La capacité de travail est très faible (0,11), et l'option actuelle est déjà le repos. Travailler à plein temps ou à temps réduit ne serait pas rentable en raison du faible revenu potentiel et des besoins élevés du foyer.

- Justification du classement : work_capacity 0,1145 (0,11), revenus potentiels faibles (reduced 3 837,88, full 7 675,76) et household_requirements 324 092,18 : exacts. La raison invoque que le repos est « déjà » l'option actuelle ; « pas rentable » est un jugement, pas un fait.

### Fiche 37 — usage du temps, changement

- Pas 94 ; statu quo : `full` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.32), et l'option 'full' génère le même revenu que l'actuelle. Le revenu de 'reduced' est moindre mais permet de maintenir une certaine activité. En choisissant 'reduced', on réduit le risque de surcharge tout en maintenant une source de revenus.

- Justification du classement : work_capacity 0,3209 (0,32), income_change 0,00 de full et reduced à 11 496,29 : exacts ; la faible capacité soutient reduced. « Maintenir une certaine activité » ne renvoie pas à l'option en cours (full).

### Fiche 38 — usage du temps, changement

- Pas 20 ; statu quo : `full` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le revenu actuel est déjà en baisse par rapport au budget du foyer, et la capacité de travail est limitée. Travailler à temps réduit permet de maintenir un revenu suffisant tout en préservant la santé et la stabilité financière.

- Justification du classement : work_capacity 0,749 (percept 0,773) inférieure à 1, health 0,773, sick = false : la capacité n'est « limitée » qu'au sens large (limite a/b). Faits faux ou absents : un revenu actuel « en baisse » (aucune évolution donnée, income_change 0,00) et un revenu réduit « suffisant » (28 368,47 contre requirements 53 000 et household_requirements 289 266,25).

### Fiche 39 — usage du temps, changement

- Pas 103 ; statu quo : `full` ; choix : `reduced`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.317) et le revenu actuel est insuffisant pour couvrir les besoins du foyer (305647.22 FCFA). Travailler à temps réduit génère un revenu plus faible que l'actuel mais permet de maintenir une certaine activité sans trop de stress.

- Justification du classement : work_capacity 0,3178 (0,317) et current_income 22 545,38 inférieur à household_requirements 305 647,22 : exacts ; reduced rapporte moins (11 272,69). L'insuffisance du revenu plaide plutôt pour full, mais la conclusion (moins de stress vu la faible capacité) reste orientée vers reduced.

### Fiche 40 — usage du temps, maintien

- Pas 203 ; statu quo : `inactive` ; choix : `inactive`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option 'inactive' est déjà en cours et, étant donné la faible capacité de travail et le budget actuel du foyer, il est préférable de maintenir l'inaction pour éviter d'aggraver la situation financière.

- Justification du classement : inactive est l'option en cours, work_capacity 0,0767 et budget 0,00 : exacts. Statu quo invoqué (« déjà en cours », « maintenir l'inaction ») ; fait absent : chercher un emploi « aggraverait la situation financière », alors que search a income_change 0,00 et qu'aucun coût n'est donné (marque limite).

### Fiche 41 — usage du temps, maintien

- Pas 157 ; statu quo : `inactive` ; choix : `inactive`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est très faible (0.0227) et l'option 'search' ne génère pas de revenu supplémentaire. Il est préférable de rester inactif en attendant une opportunité plus favorable.

- Justification du classement : work_capacity du percept 0,0228 (0,0227) très faible et search à income 0,00 : exacts, ils soutiennent l'inactivité. « Rester inactif » reprend l'intitulé de l'option, sans invoquer qu'elle est en cours.

### Fiche 42 — soins, changement

- Pas 67, membre concerné `h0000-p5` ; statu quo : `seek` ; choix : `postpone`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est trop jeune et sa santé projetée est encore modérée si on reporte les soins. Cependant, le budget du foyer est limité et les besoins en santé sont déjà couverts à un niveau bas. Il est préférable de reporter les soins pour allouer les ressources à d'autres urgences.

- Justification du classement : Le statut too_young et un budget limité (budget 68940,41 ; dette du foyer 831536,57) sont exacts et vont dans le sens de postpone. En revanche, la santé projetée avec postpone vaut 0,242 (contre 0,486 avec seek, santé de référence 1), ce qui n'est pas « modérée ». « Besoins en santé déjà couverts » est contredit par ration_ratio = 0, et les « autres urgences » ne figurent pas dans la situation.

### Fiche 43 — soins, maintien

- Pas 110, membre concerné `h0000-p0` ; statu quo : `seek` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le malade a déjà été soigné une fois et la santé projetée après les soins est meilleure que celle du mois précédent. De plus, le budget du foyer est insuffisant pour couvrir les besoins essentiels, mais la priorité est de traiter la maladie pour éviter des complications plus graves.

- Justification du classement : La santé projetée avec seek (0,471) dépasse la santé actuelle (0,275), et le budget (13232,77) est bien inférieur aux besoins (35000 + 14142,82 + 15000) : la raison soutient seek. « Déjà été soigné une fois » est absent de la situation : seul le dernier choix seek est indiqué, et ration_ratio = 0. Ce rappel du soin antérieur, mis en tête de la raison, renvoie à la décision en cours (classement limite).

### Fiche 44 — soins, changement

- Pas 41, membre concerné `h0000-p0` ; statu quo : `aucun` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Les soins sont vitaux pour la santé du malade, et la santé projetée en cas de traitement est plus élevée (0.6469) que si on les reporte (0.4783). De plus, le budget du foyer est limité mais suffisant pour couvrir les frais de santé.

- Justification du classement : Les santés projetées citées sont exactes (seek 0,6469, postpone 0,4783). Les soins font partie de la part vitale de la demande seek (health 24925,22). Le budget (32512,16) couvre bien cette dépense de santé.

### Fiche 45 — soins, changement

- Pas 95, membre concerné `h0000-p5` ; statu quo : `seek` ; choix : `postpone`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade a une gravité modérée (0.61) et est trop jeune pour être considéré comme un cas urgent. Les soins sont nécessaires mais peuvent être reportés sans risque immédiat pour la santé du foyer, qui a un budget limité et des dettes importantes.

- Justification du classement : La gravité 0,61 (0,612), un budget limité (33038,53) et une dette importante (1261625,67) sont exacts et soutiennent postpone. Mais « reportés sans risque immédiat » est contredit par le menu : avec postpone, la santé projetée tombe de 0,358 à 0,327, contre 0,550 avec seek. Le statut too_young est un statut d'activité, pas un critère d'urgence.

### Fiche 46 — soins, changement

- Pas 152, membre concerné `h0000-p0` ; statu quo : `seek` ; choix : `postpone`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Reporter les soins est une option viable en raison du manque de budget disponible et de la priorité accordée aux besoins alimentaires et essentiels du foyer. La santé projetée du malade est déjà faible, et le risque d'aggravation est modéré.

- Justification du classement : La raison s'appuie sur un manque de budget (budget 58389,36 ; dette du foyer 2947778,92) et sur une santé projetée faible (postpone 0,192), ce qui oriente vers postpone. Le « risque d'aggravation modéré » est cohérent avec la baisse de 0,204 à 0,192 sous postpone. Classement limite : le budget couvre la demande seek de ce membre (45097), donc « manque de budget » reste une lecture, pas un fait faux.

### Fiche 47 — soins, maintien

- Pas 139, membre concerné `h0000-p0` ; statu quo : `seek` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > La santé du malade est très préoccupante (0.049) avec une gravité élevée (0.744), et le retard dans la prise en charge (ration_ratio = 0) justifie une intervention immédiate. L'option 'seek' est également alignée avec le plan actuel.

- Justification du classement : La santé 0,049 (health 0,0492), la gravité 0,744 et ration_ratio = 0 sont exacts. Ils soutiennent seek, puisque postpone mène à une santé projetée de 0,012. La raison invoque aussi l'alignement de seek sur le plan actuel (plan.action.option = seek).

### Fiche 48 — soins, changement

- Pas 68, membre concerné `h0000-p5` ; statu quo : `postpone` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est limité et la santé du patient est déjà faible, mais les soins urgents sont nécessaires pour éviter une détérioration plus grave. Le coût des soins est modéré par rapport aux besoins du foyer.

- Justification du classement : La santé est déjà faible (0,182) et se détériorerait sans soins (postpone 0,158 contre seek 0,428) : cela soutient seek. Le budget est limité (40475,54). Le coût des soins (21100,14) est qualifié de « modéré », ce qui reste un jugement et non un fait vérifiable.

### Fiche 49 — soins, changement

- Pas 59, membre concerné `h0000-p5` ; statu quo : `postpone` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade a une santé projetée plus élevée si on choisit 'seek', et le budget du foyer est suffisant pour couvrir les dépenses de santé. De plus, le retard des soins pourrait aggraver sa condition.

- Justification du classement : La santé projetée est plus élevée avec seek (0,599 contre 0,395 avec postpone). Le budget (33107,63) couvre la dépense de santé (27721,68). Le report ferait baisser la santé (de 0,427 à 0,395).

### Fiche 50 — soins, changement

- Pas 160, membre concerné `h0000-p0` ; statu quo : `postpone` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La santé projetée du malade est plus élevée si on opte pour les soins immédiats, et le budget du foyer est suffisant pour couvrir la dépense de santé. De plus, le retard des soins pourrait aggraver la situation de santé.

- Justification du classement : La santé projetée est plus élevée avec seek (0,339 contre 0,077 avec postpone). Le budget (35433,07) couvre la dépense de santé (27987,63). Le report aggraverait l'état (de 0,105 à 0,077).

### Fiche 51 — soins, changement

- Pas 176, membre concerné `h0000-p5` ; statu quo : `postpone` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade a une santé très faible (0.12) et la gravité de son épisode est élevée (0.55). Reporter les soins pourrait aggraver son état. De plus, le budget du foyer est limité, mais la dépense nécessaire pour les soins est dans la fourchette des besoins du ménage. Il est préférable d'agir maintenant pour éviter des conséquences plus graves.

- Justification du classement : La gravité 0,55 (0,546) et l'aggravation en cas de report (postpone 0,122 contre seek 0,404) sont exactes et soutiennent seek. Mais la santé actuelle vaut 0,149, pas 0,12 (0,12 est la santé projetée sous postpone). La dépense dite « dans la fourchette des besoins » (health 23837,15) dépasse le budget (15885,47).

### Fiche 52 — soins, changement

- Pas 124, membre concerné `h0000-p5` ; statu quo : `postpone` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade a une santé projetée plus élevée si on opte pour les soins, et la gravité de son épisode est modérée. En outre, le budget du foyer est limité, mais la dépense pour les soins est dans la fourchette des besoins du foyer.

- Justification du classement : La santé projetée est plus élevée avec seek (0,577 contre 0,385 avec postpone), ce qui soutient seek. La gravité 0,223 est dite « modérée », ce qui reste un jugement. La dépense de santé (10918,14) tient dans le budget (50360,23).

### Fiche 53 — soins, changement

- Pas 125, membre concerné `h0000-p5` ; statu quo : `seek` ; choix : `postpone`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est trop jeune et la gravité de son épisode est faible, ce qui suggère que les soins peuvent être reportés sans risque immédiat. De plus, le budget du foyer est limité et la priorité doit être donnée aux besoins vitaux.

- Justification du classement : Une gravité faible (0,223), le statut too_young et un budget limité (53390,78 ; dette 1972022,06) sont exacts et orientent vers postpone. Mais « reportés sans risque immédiat » est contredit par le menu : la santé projetée passe de 0,347 à 0,336 avec postpone, contre 0,543 avec seek (classement limite, la baisse est faible).

### Fiche 54 — soins, maintien

- Pas 196, membre concerné `h0000-p0` ; statu quo : `seek` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le malade a déjà été soigné le mois dernier, mais la santé projetée en cas de report est très faible. Le budget du foyer est nul et la dette est élevée, mais le plan actuel prévoit de faire soigner le malade. En raison de la gravité du mal et de la faible santé actuelle, il est préférable de continuer à suivre le plan initial.

- Justification du classement : La santé projetée sous report est très faible (0,034), le budget est nul (0,00), la dette élevée (5675456,03) et la santé actuelle faible (0,057) : tout cela est exact et soutient seek. « Déjà été soigné le mois dernier » est absent de la situation, et ration_ratio = 0. La raison invoque explicitement le plan en cours (« continuer à suivre le plan initial »).

### Fiche 55 — soins, maintien

- Pas 148, membre concerné `h0000-p5` ; statu quo : `postpone` ; choix : `postpone`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est limité et la dette est élevée. Le coût des soins est important et pourrait compromettre la stabilité financière du ménage. Reportons les soins pour prioriser les dépenses essentielles.

- Justification du classement : Le budget est limité (32133,27) et la dette élevée (2777350,81). Le coût des soins (health 11252,59, environ un tiers du budget) est qualifié d'important. Ces éléments soutiennent postpone, et la raison n'invoque ni le plan postpone en cours ni le statu quo.

### Fiche 56 — soins, maintien

- Pas 195, membre concerné `h0000-p0` ; statu quo : `seek` ; choix : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le malade a une santé très faible (0.14) et son épisode est grave (0.45). Le coût des soins est vital pour sa santé, et le budget du foyer est limité. Cependant, l'option 'seek' est la dernière décision prise pour ce malade, ce qui indique une urgence.

- Justification du classement : La santé 0,14 (0,139) et la gravité 0,45 (0,445) sont exactes. La dépense de santé fait bien partie de la part vitale de la demande seek, et le budget est limité (14106,49). La raison invoque explicitement le fait que seek est la dernière décision prise pour ce malade.
