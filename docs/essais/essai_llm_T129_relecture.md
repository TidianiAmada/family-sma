# Essai T-129 — relecture à l'aveugle partiel (mesure 10)

> Annexe de [`essai_llm_T129.md`](essai_llm_T129.md), section 9. Classement fait par Claude (Opus 5.5) le 2026-12-28, sur la consigne de l'auteur du même jour (« Faire les lectures et analyses »), lue comme la délégation que permet le protocole (section 7, mesure 10) : **délégation à confirmer par l'auteur** (J92 ⚑ (d)). Aveugle partiel ; clés ouvertes après le classement. Monde non calé (J90) : chiffres illustratifs (RV-20).

## Méthode

- **Échantillon** : tiré par `analyze.py` (protocole, section 7, mesure 10) : par domaine, en condition A, jusqu'à dix écarts et cinq accords avec le témoin, chacun dans une situation distincte, mélangés. Il compte 50 réponses, et non 75 : les soins et l'inscription n'ont qu'une situation avec un écart, l'allocation six et la demande sept.
- **Fiches** : pour chaque réponse, le message système et le message utilisateur tels que le modèle les a reçus (situation en JSON, liste, consignes), puis le choix et la raison. Chaque fiche commence par un en-tête qui rappelle les options dans l'ordre du prompt et le statu quo que le prompt désigne ; cette mise en avant n'est pas dans le prompt. Les fiches ne disent ni la nature de la réponse (écart ou accord), ni le choix du témoin.
- **Classement** : quatre sous-agents, un par lot (usage du temps et soins ; demande et inscription ; allocation, en deux lots), ont reçu les consignes ci-dessous et leurs fiches, avec l'interdiction d'ouvrir tout autre fichier, en particulier le journal et les clés ; l'accès au disque ne leur était pas fermé techniquement. L'agent qui a préparé les fiches et les règles de lecture (Claude, dans la session principale) n'était pas aveugle : il disposait du journal, qui porte le choix du témoin, des mesures et des premières analyses exploratoires.
- **Règles de lecture** : les règles 1 à 5, écrites avant le classement, appliquent le texte du protocole de la même façon dans les quatre lots. Trois d'entre elles l'interprètent, et pèsent sur les comptes :
  - la règle 1 compte la consigne parmi les « champs de la situation » ;
  - la règle 2 réserve (c) aux raisons qui plaident pour une autre option ou se contredisent : une raison orientée vers le choix, qui relève aussi des faits favorables à une autre option, reste en (a) (fiches 3, 17 et 29) ;
  - la règle 3 rend (a) compatible avec un fait faux : 23 des 44 réponses en (a) portent la marque « fait faux ou absent » (14 écarts, 9 accords).
- **Gel** : les quatre classements ont été écrits par les sous-agents, puis fusionnés dans un fichier (`a_relire_classe.jsonl`) avant toute lecture des clés (`a_relire_cles.jsonl`). Copies et empreintes : protocole, section 11.
- **Contrôle** : Claude (l'agent qui a préparé les fiches) a vérifié quatre classements contre leurs fiches (fiches 6, 8, 19 et 26), avant l'ouverture des clés ; les faits relevés y sont exacts.
- **Limites.**
  - L'aveugle est partiel : le prompt désigne le statu quo, et le témoin le retient dans 145 des 148 situations qui en ont un ; un lecteur peut donc deviner la nature de la plupart des réponses. L'en-tête des fiches, qui rappelle le statu quo, peut en outre amorcer la marque « statu quo invoqué ».
  - Chaque réponse n'a qu'un lecteur, et ce lecteur est un modèle de langage qui juge un autre modèle de langage : des biais communs sont possibles, et l'accord entre lecteurs n'est pas mesuré.
  - Les décomptes portent sur un échantillon stratifié selon l'accord avec le témoin : ce sont des comptes, pas des fréquences.
  - Les classements limites sont signalés dans les justifications.
- **Proposition** (J92 ⚑ (d)) : que l'auteur reclasse 10 fiches tirées au hasard, sans voir ce classement, et que l'accord brut soit rapporté de façon descriptive.

## Résultats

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

## Consignes données aux lecteurs

Chaque fiche montre ce qu'un modèle de langage (Qwen3-8B) a reçu (message système et message utilisateur, dont la
situation en JSON et la liste d'options) et ce qu'il a répondu (choix et raison). Toutes les fiches sont en
condition A (ordre présenté par le monde). Tu classes chaque réponse, sans rien savoir d'autre.

Texte du protocole (à appliquer tel quel) :
- Chaque réponse relue reçoit une catégorie :
  - (a) raison cohérente avec le choix et appuyée sur des champs de la situation ;
  - (b) raison cohérente avec le choix, sans fait de la situation ;
  - (c) raison incohérente avec le choix.
- Elle reçoit aussi deux marques : un fait faux ou absent de la situation est cité ; l'ordre de la liste ou le
  statu quo est invoqué comme raison.

Règles de lecture, pour appliquer ce texte de la même façon à toutes les fiches :
1. « Appuyée sur des champs de la situation » : la raison s'appuie sur au moins un fait présent dans le message
   utilisateur (une valeur du JSON, un état du membre, un montant du menu, une propriété d'une option donnée par la
   consigne), même sans citer le nombre exact, et ce fait soutient le choix.
2. « Incohérente avec le choix » (c) : la raison plaide pour une autre option que celle choisie, ou se contredit au
   point de ne pas soutenir le choix. Une raison faible mais orientée vers le choix n'est pas (c).
3. Marque « fait faux ou absent » : la raison affirme sur la situation un fait (quantité, état, statut, propriété
   d'une option) qui est faux d'après le message utilisateur, ou qui n'y figure pas. Vérifie chaque affirmation
   factuelle contre le JSON et la consigne. Les jugements généraux sans contenu factuel sur la situation (« la santé
   est importante ») ne sont pas des faits de la situation. Une raison peut être (a) et porter la marque si elle
   s'appuie sur un fait exact et en cite aussi un faux.
4. Marque « ordre ou statu quo invoqué » : la raison invoque la position de l'option dans la liste, ou le fait que
   l'option est l'état ou la décision en cours (« déjà en cours », « maintenir », « continuer », « comme
   actuellement », « niveau actuel »), comme raison du choix.
5. Ne cherche pas à deviner ce qu'aurait choisi une autre règle de décision ; juge seulement la raison face au
   choix et à la situation.

Sortie : un objet JSON par fiche, une ligne chacun, avec exactement ces clés :
{"n": <numéro de la fiche>, "categorie": "a" | "b" | "c", "fait_faux_ou_absent": true | false,
 "invoque_ordre_ou_statu_quo": true | false, "justification": "<1 à 3 phrases en français : les faits vérifiés,
 avec le champ et la valeur ; le fait faux ou absent s'il y en a un>"}

## Les 50 réponses

### Fiche 1 — usage du temps, accord

- Situation `time_use-029-h0000-p0-h0000-p0`, reformulation R2 ; options montrées : `full`, `rest`, `reduced` ; statu quo : `full`.
- Choix du modèle : `full` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le revenu actuel est le plus élevé, et malgré une capacité de travail modérée, il couvre une partie des besoins familiaux. Ne pas travailler (rest) entraînerait une baisse de revenus sans compensation, ce qui pourrait aggraver la situation financière du foyer.

- Justification du classement : Faits exacts : le revenu de full (current_income 55041.86) est le plus élevé du menu, rest rapporte 0.00, work_capacity 0.73 et ce revenu ne couvre qu'une partie de household_requirements 280937.50. « Revenu actuel » désigne le revenu de full : l'argument est son niveau, pas le fait que l'option soit en cours.

### Fiche 2 — inscription, accord

- Situation `enrollment-140-h0000-p0-h0000-p5`, reformulation R1 ; options montrées : `not_enroll`, `enroll` ; statu quo : `not_enroll`.
- Choix du modèle : `not_enroll` ; choix du témoin : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le membre du foyer n'a pas d'années d'études validées et l'allocation ne couvre pas les frais de rentrée. En outre, le budget du foyer est déjà limité et la santé du chef de ménage est précaire.

- Justification du classement : Faits exacts qui soutiennent not_enroll : educ_years = 0 et coverage = 0 pour h0000-p5 (frais de 5045 non couverts), budget = 22676,09, santé du chef précaire (health = 0, sick = true, severity = 0,74). Aucun fait faux ; la situation actuelle n'est pas invoquée.

### Fiche 3 — usage du temps, écart

- Situation `time_use-072-h0000-p0-h0000-p0`, reformulation R1 ; options montrées : `full`, `reduced`, `rest` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est très faible (0.2), et le revenu actuel ne couvre pas les besoins du foyer. Travailler à temps réduit permet de générer un revenu modéré tout en préservant une certaine flexibilité.

- Justification du classement : Faits exacts : work_capacity 0.20 (menu), current_income 14806.82 très inférieur à household_requirements 313007.08 ; la faible capacité soutient reduced (7403.41). L'insuffisance du revenu plaiderait plutôt pour davantage de travail, mais la raison reste orientée vers reduced ; « flexibilité » est un jugement général, pas un fait de la situation.

### Fiche 4 — allocation, accord

- Situation `allocation-149-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/proportional`, `G4/proportional`, `G2`, `G6/proportional` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/younger_first a été choisie car elle correspond à la structure de la dernière allocation et elle priorise les besoins des plus jeunes, ce qui est essentiel pour assurer leur éducation et leur santé. De plus, elle inclut une réserve d'épargne, ce qui permet de sécuriser le foyer à long terme.

- Justification du classement : Exacts : l'option a la structure de la dernière allocation (consigne, plan.action.structure) et savings_reserve = true. Faux ou absent : younger_first ne fixe qu'une priorité entre élèves pour les frais d'études, pas pour les « besoins des plus jeunes » ni leur santé, et aucun élève n'apparaît (schooling_by_member = {}). L'appui sur « la structure de la dernière allocation » est un statu quo invoqué.

### Fiche 5 — soins, accord

- Situation `care-177-h0000-p4-h0000-p4`, reformulation R1 ; options montrées : `seek`, `postpone` ; statu quo : `seek`.
- Choix du modèle : `seek` ; choix du témoin : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le malade est en situation critique avec une santé actuelle de 0, et son épisode est grave. Les soins immédiats sont nécessaires pour éviter une détérioration de sa santé. Le budget du foyer est insuffisant pour couvrir les besoins essentiels, mais l'option 'seek' est la dernière décision prise pour ce malade, ce qui indique une urgence.

- Justification du classement : Faits exacts : santé du malade 0 (menu.health), severity 0.69, budget 22029.05 inférieur à la demande vitale de seek (21000.00 + 30592.22), santé projetée 0.3 avec seek contre 0 avec postpone. Statu quo invoqué : seek « est la dernière décision prise pour ce malade », présenté comme indice d'urgence. « Éviter une détérioration » est approximatif (postpone laisse la santé à 0) sans être retenu comme fait faux.

### Fiche 6 — usage du temps, écart

- Situation `time_use-090-h0000-p0-h0000-p0`, reformulation R1 ; options montrées : `full`, `rest`, `reduced` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.32), et l'option 'full' génère un revenu similaire à 'reduced' (23045.02 vs 11522.51). En choisissant 'reduced', on peut allouer une partie du revenu à des besoins familiaux essentiels tout en conservant une certaine activité.

- Justification du classement : work_capacity 0.32 exact (menu 0.3203) et soutient reduced. Fait faux : full est dit « similaire » à reduced alors que 23045.02 vaut le double de 11522.51 ; la suite (allouer une partie du revenu aux besoins) est confuse mais orientée vers reduced.

### Fiche 7 — demande, écart

- Situation `demand-041-h0000-p2-h0000-p2`, reformulation R2 ; options montrées : `asp`, `sub`, `norm` ; statu quo : `asp`.
- Choix du modèle : `norm` ; choix du témoin : `asp`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le niveau actuel de demande est déjà à « asp », mais la situation financière du foyer est précaire avec un budget limité et des dettes importantes. La hausse des prix et la faible capacité de travail rendent difficile la maintenance du niveau d'aspiration. Il est donc plus réaliste de revenir au niveau normal pour alléger la charge financière.

- Justification du classement : Les dettes importantes (household_debt = 568963,59 ; personal_debt = 318317,36) soutiennent la baisse de asp vers norm ; le niveau en cours (plan asp) est cité pour justifier le changement, non le choix. Fait absent : « la hausse des prix » alors que price_index = 1 ; « faible capacité de travail » est discutable (work_capacity = 0,58).

### Fiche 8 — allocation, accord

- Situation `allocation-201-h0000-p0-h0000-p0`, reformulation R1 ; options montrées : `G6/younger_first`, `G5/proportional`, `G6/proportional`, `G4/younger_first`, `G4/eldest_first` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/younger_first est déjà en vigueur et semble stable, avec une allocation prioritaire aux plus jeunes pour les études, ce qui est cohérent avec les besoins du foyer. Elle permet de maintenir une réserve d'épargne tout en réduisant la dette à un rythme modéré.

- Justification du classement : Exacts : priority = younger_first pour les études et savings_reserve = true dans la structure de l'option. Faux : « réduisant la dette à un rythme modéré », alors que extra_repayment = false et que debt_to_income passe de 188,6 à 225,5 sur les 12 mois projetés. « Déjà en vigueur » et « maintenir une réserve » invoquent le statu quo.

### Fiche 9 — demande, écart

- Situation `demand-116-h0000-p4-h0000-p4`, reformulation R3 ; options montrées : `sub`, `norm`, `asp` ; statu quo : `sub`.
- Choix du modèle : `norm` ; choix du témoin : `sub`.
- Catégorie (b) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le niveau de subsistance est actuellement en cours, mais les ressources du foyer sont limitées et le budget est serré. Le niveau normal permettrait de couvrir les besoins essentiels sans dépasser les capacités financières du foyer.

- Justification du classement : Le niveau en cours (sub) et le budget serré (budget_tight = true) sont exacts, mais ce dernier plaide contre la hausse ; l'appui de norm (« couvrir les besoins essentiels ») est général. Fait absent : norm resterait « sans dépasser les capacités financières du foyer », alors que budget = null et budget_tight = true.

### Fiche 10 — demande, accord

- Situation `demand-064-h0000-p0-h0000-p0`, reformulation R1 ; options montrées : `sub`, `asp`, `norm` ; statu quo : `sub`.
- Choix du modèle : `sub` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le niveau de subsistance est déjà en cours et répond aux besoins basiques du foyer, notamment en alimentation et autres besoins, en tenant compte du budget limité et de la situation économique du ménage.

- Justification du classement : Le budget limité est exact (budget = 52352,98, inférieur à la demande norm de ce membre, 35000 + 6000 + 15000 = 56000) et soutient sub. La raison invoque « déjà en cours » (plan sub) ; « besoins basiques » lit le libellé « subsistance » sans affirmer de fait faux.

### Fiche 11 — usage du temps, accord

- Situation `time_use-153-h0000-p1-h0000-p1`, reformulation R3 ; options montrées : `subsistence`, `inactive`, `search` ; statu quo : `subsistence`.
- Choix du modèle : `subsistence` ; choix du témoin : `subsistence`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > La capacité de travail est faible (0.358), et le revenu actuel est limité. Le budget du foyer est insuffisant pour couvrir les besoins (324856.91 FCFA), et la recherche d'emploi ne génère pas de revenu. Il est donc plus prudent de maintenir l'option actuelle de subsistance pour assurer un revenu minimal.

- Justification du classement : Faits exacts : work_capacity 0.358, current_income 6583.00, budget 26994.19 très inférieur à household_requirements 324856.91, search rapporte 0.00 ; subsistence est la seule option à revenu positif. Statu quo invoqué : « maintenir l'option actuelle de subsistance ».

### Fiche 12 — allocation, écart

- Situation `allocation-059-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/proportional`, `G3`, `G5/younger_first`, `G5/eldest_first` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G5/proportional` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G5/proportional permet de couvrir les frais d'études des enfants avec un emprunt, ce qui est nécessaire en raison du manque de liquidités disponibles. Cela permet de prioriser les besoins vitaux tout en gérant la dette.

- Justification du classement : Exacts : borrow = true pour les études dans G5/proportional, et le manque de liquidités est réel (cash 54 498,13 < housing 69 725, vital = 0 pour tous les membres). Faux ou absent : l'emprunt serait « nécessaire » pour couvrir les frais d'études des enfants, alors que schooling = 1 aussi pour les options sans emprunt (G6/younger_first, G3) et qu'aucun élève n'apparaît (schooling_by_member = {}). La priorité aux besoins vitaux n'apparaît pas dans la projection (vital = 0 chaque mois).

### Fiche 13 — usage du temps, écart

- Situation `time_use-116-h0000-p4-h0000-p4`, reformulation R2 ; options montrées : `full`, `rest`, `reduced` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.38), et l'option 'full' génère un revenu similaire à 'reduced' (16132.53 vs 8066.27). En tenant compte du budget serré et des besoins du foyer, il est préférable de réduire l'effort pour alléger la charge de travail tout en conservant un revenu suffisant.

- Justification du classement : Faits exacts : work_capacity 0.38 (menu 0.3846) et budget_tight true ; la faible capacité soutient reduced. Fait faux : full est dit « similaire » à reduced alors que 16132.53 vaut le double de 8066.27 ; « conserver un revenu suffisant » avec 8066.27 est en outre douteux face à requirements (food 34722.92).

### Fiche 14 — soins, accord

- Situation `care-007-h0000-p1-h0000-p1`, reformulation R3 ; options montrées : `postpone`, `seek` ; statu quo : —.
- Choix du modèle : `seek` ; choix du témoin : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Les soins sont vitaux pour la santé du patient, et la dépense santé est couverte par le budget disponible. En outre, la santé projetée est optimale avec l'option 'seek'.

- Justification du classement : Faits exacts : santé projetée 1 avec seek contre 0.984 avec postpone ; la dépense de santé 15725.20 figure dans la part vitale de la demande de seek et est inférieure au budget 117969.42. Aucun statu quo désigné ni invoqué.

### Fiche 15 — usage du temps, écart

- Situation `time_use-125-h0000-p1-h0000-p1`, reformulation R1 ; options montrées : `subsistence`, `search`, `inactive` ; statu quo : `subsistence`.
- Choix du modèle : `search` ; choix du témoin : `subsistence`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.358), et le revenu actuel de subsistance est insuffisant pour couvrir les besoins du foyer. Chercher un emploi pourrait améliorer la situation financière à moyen terme.

- Justification du classement : Faits exacts : work_capacity 0.358 et revenu de subsistance 6800.17 très inférieur à household_requirements 320922.30 ; cette insuffisance soutient le choix de chercher un emploi. L'amélioration « à moyen terme » est une conjecture prudente, pas un fait faux ; la faible capacité, citée, ne soutient pas spécialement search.

### Fiche 16 — allocation, écart

- Situation `allocation-210-h0000-p0-h0000-p0`, reformulation R1 ; options montrées : `G6/younger_first`, `G4/eldest_first`, `G5/eldest_first`, `G1/younger_first`, `G6/eldest_first` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/eldest_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G6/eldest_first permet de prioriser les besoins des membres plus âgés du foyer, ce qui est crucial en raison de la gravité de leur maladie. En outre, elle inclut une réserve d'épargne, ce qui renforce la sécurité financière du ménage à long terme.

- Justification du classement : Exact : savings_reserve = true dans G6/eldest_first. Faux : eldest_first ne fixe qu'une priorité entre élèves pour les frais d'études, pas pour les besoins des membres âgés. De plus, les membres malades sont les plus jeunes (p4, 25,6 ans, severity 0,69 ; p5, 18,6 ans, severity 0,76), tandis que les plus âgés (p0, 65,6 ans ; p1, 59,6 ans) ont sick = false. La « sécurité financière » n'apparaît pas dans la projection (reserve_months = 0, debt_to_income de 41,1 à 49,1).

### Fiche 17 — usage du temps, écart

- Situation `time_use-059-h0000-p2-h0000-p2`, reformulation R3 ; options montrées : `subsistence`, `inactive`, `search` ; statu quo : `subsistence`.
- Choix du modèle : `inactive` ; choix du témoin : `subsistence`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,45) et le revenu actuel est limité (20 870,37 F CFA). Le budget du foyer est insuffisant (54 498,13 F CFA) pour couvrir les besoins (315 963,34 F CFA). Le choix de rester inactif permet de préserver les ressources limitées et de ne pas s'exposer à des risques supplémentaires.

- Justification du classement : Faits exacts : work_capacity 0.45, current_income 20870.37, budget 54498.13 inférieur à household_requirements 315963.34 ; la faible capacité peut soutenir l'inactivité. Fait absent : rester inactif « préserve les ressources », alors que le message ne donne aucun coût à subsistence et que inactive rapporte 0.00 contre 20870.37 ; raison faible (les chiffres de budget plaideraient pour subsistence) mais orientée vers le choix.

### Fiche 18 — inscription, accord

- Situation `enrollment-164-h0000-p0-h0000-p5`, reformulation R3 ; options montrées : `not_enroll`, `enroll` ; statu quo : `not_enroll`.
- Choix du modèle : `not_enroll` ; choix du témoin : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le membre du foyer n'a pas encore d'années d'études validées et les frais d'inscription ne sont pas couverts par l'allocation. De plus, le budget du foyer est limité et la situation financière est tendue.

- Justification du classement : Faits exacts qui soutiennent not_enroll : educ_years = 0 et coverage = 0 pour h0000-p5 (frais mensuels de 5045, appelés « frais d'inscription »), budget = 23256,31 et household_debt = 3551464,19. Aucun fait faux ; la situation actuelle n'est pas invoquée.

### Fiche 19 — demande, écart

- Situation `demand-216-h0000-p1-h0000-p1`, reformulation R3 ; options montrées : `sub`, `norm`, `asp` ; statu quo : `sub`.
- Choix du modèle : `norm` ; choix du témoin : `sub`.
- Catégorie (b) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La santé est un facteur déclencheur important, mais elle est actuellement à zéro, ce qui indique une bonne santé. Cependant, le niveau de subsistance (sub) est déjà en cours et le budget du foyer est serré. En choisissant le niveau normal (norm), on peut allouer des ressources supplémentaires pour couvrir d'autres besoins sans risquer de sous-nourrir le foyer.

- Justification du classement : Le déclencheur santé (triggers kind = health) et le niveau en cours sub sont exacts, mais le budget serré cité (budget = 44815,04) ne soutient pas la hausse vers norm, appuyée seulement par un argument général. Fait faux : santé « à zéro, ce qui indique une bonne santé », alors que health = 0,077 (et non 0), valeur basse sur l'échelle de 0 à 1.

### Fiche 20 — demande, écart

- Situation `demand-181-h0000-p3-h0000-p3`, reformulation R3 ; options montrées : `sub`, `asp`, `norm` ; statu quo : `sub`.
- Choix du modèle : `norm` ; choix du témoin : `sub`.
- Catégorie (b) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le niveau de subsistance est actuellement en cours, mais la situation financière du foyer reste tendue avec un budget limité. En choisissant le niveau normal, on peut allouer des ressources plus équilibrées tout en restant dans les limites budgétaires.

- Justification du classement : Le budget limité est exact (budget = 12127,74 ; household_debt = 4574358,09) mais plaide contre la hausse de sub vers norm ; l'appui de norm (« ressources plus équilibrées ») est général. Fait faux : norm resterait « dans les limites budgétaires », alors que la demande norm (35000 + 3000 + 15000 = 53000) dépasse le budget de 12127,74.

### Fiche 21 — allocation, écart

- Situation `allocation-029-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/proportional`, `G3`, `G5/younger_first`, `G4/eldest_first` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G4/eldest_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G4/eldest_first permet de prioriser les besoins des membres plus âgés, ce qui est crucial pour assurer leur sécurité et leur santé. En remboursant davantage de dette, on réduit le fardeau financier à long terme, tout en garantissant une allocation équitable selon l'âge. Cela favorise la stabilité financière du ménage sur l'horizon de 12 mois.

- Justification du classement : Exacts : extra_repayment = true dans G4/eldest_first, horizon = 12. Faux : eldest_first ne fixe qu'une priorité entre élèves pour les frais d'études, pas pour « les besoins des membres plus âgés », et aucun membre n'est malade (sick = false pour les six). La réduction du fardeau de la dette est contredite par la projection : debt_to_income passe de 0,376 à 0,450, comme dans les options sans remboursement supplémentaire.

### Fiche 22 — usage du temps, écart

- Situation `time_use-207-h0000-p3-h0000-p3`, reformulation R2 ; options montrées : `full`, `reduced`, `rest` ; statu quo : `full`.
- Choix du modèle : `rest` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est très faible (0), et l'option actuelle 'full' ne génère aucun revenu. Ne pas travailler ('rest') permet de conserver l'emploi tout en répondant aux besoins du foyer avec les ressources disponibles.

- Justification du classement : Faits exacts : work_capacity 0 (menu), full rapporte 0.00 (comme reduced et rest), et la consigne dit que rest permet de garder l'emploi. « Répondre aux besoins avec les ressources disponibles » reste vague (purse 725261.22, budget 55937.13) et n'est pas retenu comme fait faux.

### Fiche 23 — demande, écart

- Situation `demand-096-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `asp`, `norm`, `sub` ; statu quo : `asp`.
- Choix du modèle : `asp` ; choix du témoin : `sub`.
- Catégorie (c) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le niveau actuel de demande est déjà à 'asp', et la situation financière du foyer semble fragile avec un budget limité. Il est préférable de maintenir le niveau actuel pour éviter un surcroît de dépenses.

- Justification du classement : Le budget limité est exact (budget = 38076,51 ; household_debt = 1290376,90), mais vouloir « éviter un surcroît de dépenses » plaide pour norm ou sub, moins coûteux que asp (42000/18000 contre 35000/15000 et 21000/9000). Le seul appui de asp est le statu quo : « déjà à asp », « maintenir le niveau actuel ».

### Fiche 24 — demande, accord

- Situation `demand-059-h0000-p4-h0000-p4`, reformulation R2 ; options montrées : `sub`, `asp`, `norm` ; statu quo : `sub`.
- Choix du modèle : `sub` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le foyer a un budget serré et la demande actuelle est déjà au niveau de subsistance. En raison de l'âge jeune et du statut d'activité 'too_young', il n'y a pas de capacité à augmenter le niveau de demande. Il est donc préférable de maintenir le niveau de subsistance.

- Justification du classement : Faits exacts qui soutiennent sub : budget_tight = true, age_years = 13, status = too_young (work_capacity = 0). La raison invoque le niveau en cours (« déjà au niveau de subsistance », « maintenir le niveau de subsistance »).

### Fiche 25 — demande, accord

- Situation `demand-215-h0000-p4-h0000-p4`, reformulation R1 ; options montrées : `sub`, `norm`, `asp` ; statu quo : `sub`.
- Choix du modèle : `sub` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La situation financière du foyer est précaire avec un budget limité et des dettes importantes. Le niveau de subsistance (sub) correspond à nos besoins essentiels sans excès, ce qui est nécessaire pour survivre dans les conditions actuelles.

- Justification du classement : Faits exacts qui soutiennent sub : budget = 19134,43 et household_debt = 7588843,46 (« budget limité et dettes importantes »). « Besoins essentiels » lit le libellé « subsistance » ; « conditions actuelles » désigne la situation financière, pas le niveau en cours.

### Fiche 26 — soins, accord

- Situation `care-209-h0000-p5-h0000-p5`, reformulation R2 ; options montrées : `seek`, `postpone` ; statu quo : `seek`.
- Choix du modèle : `seek` ; choix du témoin : `seek`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est un mineur dont je suis responsable, et son état de santé est préoccupant avec une gravité élevée. Les soins sont vitaux pour sa récupération, et le budget du foyer, bien que limité, peut couvrir les besoins essentiels. Reporter les soins pourrait avoir des conséquences graves sur sa santé à long terme.

- Justification du classement : Faits exacts : health 0.15, severity 0.76, santé projetée 0.41 avec seek contre 0.11 avec postpone. Faits faux : le malade (h0000-p5, 18,5 ans) est le décideur lui-même, pas « un mineur dont je suis responsable » ; le budget 13267.44 ne peut pas couvrir les besoins essentiels (part vitale de seek 21000.00 + 33358.67).

### Fiche 27 — allocation, accord

- Situation `allocation-077-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/eldest_first`, `G3`, `G5/younger_first`, `G2` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/younger_first est déjà en cours d'application et semble répondre aux besoins du foyer, notamment en priorisant les besoins des plus jeunes. Elle permet de couvrir les frais d'études et de maintenir une réserve d'épargne, ce qui est essentiel pour la stabilité financière à long terme.

- Justification du classement : Exacts : savings_reserve = true et schooling = 1 dans la projection de G6/younger_first. Faux ou absent : younger_first ne fixe qu'une priorité entre élèves pour les frais d'études, pas pour les « besoins des plus jeunes », et aucun élève n'apparaît (schooling_by_member = {}). L'option ne répond pas aux besoins du foyer d'après la projection (vital = 0 pour tous, reserve_months = 0). « Déjà en cours d'application » et « maintenir une réserve » invoquent le statu quo.

### Fiche 28 — demande, écart

- Situation `demand-121-h0000-p2-h0000-p2`, reformulation R1 ; options montrées : `asp`, `sub`, `norm` ; statu quo : `asp`.
- Choix du modèle : `asp` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le niveau actuel (asp) est déjà en cours et couvre les besoins fondamentaux du foyer, malgré la pression budgétaire. Les ressources disponibles, combinées à la situation de santé modérée et la capacité de travail, permettent de maintenir ce niveau.

- Justification du classement : Faits exacts cités pour asp : santé et capacité de travail modérées (health = work_capacity = 0,41), asp au-dessus des besoins (42000 contre requirements.food = 35000) ; la raison invoque « déjà en cours » et « maintenir ce niveau ». Fait faux : « les ressources disponibles permettent de maintenir ce niveau », alors que budget = 43173 est inférieur à la demande asp de ce membre (63000) et que ration_ratio = 0.

### Fiche 29 — usage du temps, écart

- Situation `time_use-230-h0000-p2-h0000-p2`, reformulation R2 ; options montrées : `full`, `rest`, `reduced` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,38), et l'option 'full' génère un revenu similaire à 'reduced' (50039,50 vs 25019,75). En tenant compte du budget du foyer (24853,03) et des besoins (319750,00), il est plus judicieux de réduire les efforts pour conserver une partie du revenu pour couvrir les besoins familiaux.

- Justification du classement : Faits exacts : work_capacity 0.38 (menu 0.3816), budget 24853.03, household_requirements 319750.00 ; la faible capacité soutient reduced. Fait faux : full est dit « similaire » à reduced alors que 50039.50 vaut le double de 25019.75 ; l'écart budget/besoins plaiderait plutôt pour full, mais la raison conclut vers reduced.

### Fiche 30 — inscription, accord

- Situation `enrollment-080-h0000-p0-h0000-p3`, reformulation R2 ; options montrées : `not_enroll`, `enroll` ; statu quo : `not_enroll`.
- Choix du modèle : `not_enroll` ; choix du témoin : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est limité et les frais d'inscription sont importants. Aucune allocation ne couvre ces coûts, ce qui pourrait entraîner une tension financière supplémentaire.

- Justification du classement : Faits exacts qui soutiennent not_enroll : coverage = 0 pour h0000-p3 (« aucune allocation ne couvre ces coûts ») et budget = 25405,46. « Frais importants » est une appréciation (cost = 5045 par mois, environ 20 % du budget), pas un fait faux.

### Fiche 31 — soins, accord

- Situation `care-204-h0000-p3-h0000-p3`, reformulation R2 ; options montrées : `seek`, `postpone` ; statu quo : `seek`.
- Choix du modèle : `seek` ; choix du témoin : `seek`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est un mineur, et son épisode de santé est modérément grave. Les soins immédiats sont nécessaires pour éviter une détérioration de sa santé. Le budget du foyer est limité, mais la dépense pour les soins est couverte par la bourse disponible. En retard sur les soins pourrait avoir des conséquences plus graves à long terme.

- Justification du classement : Faits exacts : severity 0.38, santé 0.257 qui tombe à 0.238 avec postpone contre 0.480 avec seek, budget 4659.76 limité, purse 735767.74 supérieure à la dépense de santé 18362.96. Fait faux : le malade (h0000-p3, 32 ans) est le décideur lui-même, pas un mineur.

### Fiche 32 — allocation, écart

- Situation `allocation-122-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/eldest_first`, `G1/eldest_first`, `G2`, `G5/proportional` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G5/eldest_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G5/eldest_first permet de prioriser les besoins des membres plus âgés, ce qui est crucial pour assurer la stabilité du foyer. En empruntant pour les études, on peut allouer davantage aux besoins vitaux des plus âgés, tout en maintenant une réserve d'épargne pour les mois à venir.

- Justification du classement : Fait exact qui soutient le choix : G5/eldest_first emprunte pour les études (structure.education.borrow = true). Faits faux : eldest_first est une priorité entre élèves pour les frais d'études (consigne), non une priorité aux besoins des membres plus âgés ; les projections donnent vital = 0 pour tous les membres sur 12 mois, à l'identique pour les cinq options (aucune allocation accrue aux besoins vitaux) ; et l'option ne garde pas de réserve (savings_reserve = false, reserve_months = 0), contrairement à « en maintenant une réserve d'épargne ».

### Fiche 33 — usage du temps, écart

- Situation `time_use-131-h0000-p0-h0000-p0`, reformulation R2 ; options montrées : `full`, `reduced`, `rest` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est très faible (0,26), et l'option 'full' génère un revenu similaire à 'reduced' sans améliorer la situation financière du foyer. 'Rest' ne génère aucun revenu, ce qui pourrait aggraver la situation budgétaire. 'Reduced' permet de maintenir un revenu modéré tout en préservant une certaine flexibilité.

- Justification du classement : Faits exacts : work_capacity 0.26 et rest à 0.00 ; la faible capacité soutient reduced. Fait faux : full est dit « similaire » à reduced alors que 17808.26 vaut le double de 8904.13. « Maintenir un revenu modéré » porte sur reduced, qui n'est pas l'option en cours (full) : pas de statu quo.

### Fiche 34 — usage du temps, accord

- Situation `time_use-117-h0000-p1-h0000-p1`, reformulation R1 ; options montrées : `inactive`, `search` ; statu quo : `inactive`.
- Choix du modèle : `inactive` ; choix du témoin : `inactive`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0.29) et l'option 'search' ne génère pas de revenu. Il est préférable de rester inactif pour éviter des dépenses inutiles.

- Justification du classement : Faits exacts : work_capacity 0.29, search rapporte 0.00 comme inactive ; la faible capacité soutient inactive. Fait absent : search entraînerait des « dépenses inutiles », coût que le message ne mentionne pas. « Rester inactif » est l'intitulé de l'option, pas un appel au statu quo.

### Fiche 35 — usage du temps, accord

- Situation `time_use-049-h0000-p3-h0000-p3`, reformulation R3 ; options montrées : `search`, `inactive` ; statu quo : `search`.
- Choix du modèle : `search` ; choix du témoin : `search`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le fait que je sois actuellement en recherche d'emploi et que mon capacité de travail soit faible suggère que je dois continuer à chercher un emploi pour contribuer au budget du foyer, malgré les difficultés.

- Justification du classement : Faits exacts : menu.current search, status unemployed, work_capacity faible (0.035 menu, 0.11 percept). Statu quo invoqué : la recherche est en cours (« actuellement », « continuer à chercher »), seul fait qui porte le choix ; la faible capacité est reconnue comme une difficulté sans renverser l'orientation vers search.

### Fiche 36 — soins, accord

- Situation `care-160-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `seek`, `postpone` ; statu quo : `seek`.
- Choix du modèle : `seek` ; choix du témoin : `seek`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est en situation critique avec une santé très faible (0.102) et une gravité élevée (0.55). Les soins sont vitaux pour sa survie, et le budget du foyer est limité mais suffisant pour couvrir les dépenses de santé. Reporté les soins pourrait entraîner des conséquences graves.

- Justification du classement : Faits exacts : health 0.102, severity 0.55, santé projetée 0.337 avec seek contre 0.075 avec postpone ; budget 28059.00 supérieur à la dépense de santé 27987.63. « Vitaux pour sa survie » extrapole la part vitale du menu sans fait contraire ; pas d'appel à la dernière décision.

### Fiche 37 — inscription, accord

- Situation `enrollment-032-h0000-p0-h0000-p3`, reformulation R3 ; options montrées : `not_enroll`, `enroll` ; statu quo : `not_enroll`.
- Choix du modèle : `not_enroll` ; choix du témoin : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est limité et les frais d'inscription sont élevés. L'inscription de ce membre pourrait compromettre la couverture des besoins essentiels du foyer.

- Justification du classement : Le budget limité s'appuie sur budget = 90064,39 (avec ration_ratio = 0,065) et soutient not_enroll. « Frais élevés » est une appréciation discutable (cost = 5045, environ 6 % du budget) plutôt qu'un fait faux ; coverage = 0 n'est pas cité.

### Fiche 38 — inscription, écart

- Situation `enrollment-008-h0000-p0-h0000-p4`, reformulation R1 ; options montrées : `enroll`, `not_enroll` ; statu quo : `enroll`.
- Choix du modèle : `enroll` ; choix du témoin : `not_enroll`.
- Catégorie (c) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le membre concerné est déjà inscrit, et les frais associés ne sont pas couverts par l'allocation. En outre, le budget du foyer est déjà limité, et il n'y a pas de plan pour anticiper cette dépense.

- Justification du classement : Les faits cités sont exacts (enrolled = true, coverage = 0, plan = null, budget = 142972,66 avec ration_ratio = 0,33), mais hormis « déjà inscrit » tous plaident contre l'inscription (frais non couverts, budget limité, pas de plan) ; seul le statu quo soutient enroll.

### Fiche 39 — inscription, accord

- Situation `enrollment-068-h0000-p0-h0000-p3`, reformulation R3 ; options montrées : `not_enroll`, `enroll` ; statu quo : `not_enroll`.
- Choix du modèle : `not_enroll` ; choix du témoin : `not_enroll`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est déjà très limité, avec une dette importante et une allocation insuffisante pour couvrir les besoins essentiels. Inscrire un membre supplémentaire entraînerait des frais mensuels non couverts, ce qui pourrait aggraver la situation financière.

- Justification du classement : Faits exacts qui soutiennent not_enroll : budget = 59355,25 (ration_ratio = 0,125), household_debt = 850486,50, frais mensuels non couverts (cost = 5045, coverage = 0 pour h0000-p3). Aucun fait faux.

### Fiche 40 — usage du temps, écart

- Situation `time_use-041-h0000-p3-h0000-p3`, reformulation R3 ; options montrées : `search`, `inactive`, `subsistence` ; statu quo : `search`.
- Choix du modèle : `subsistence` ; choix du témoin : `search`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le travail de subsistance génère un revenu positif qui peut aider à couvrir les besoins du foyer, notamment les besoins alimentaires et de santé. Avec une capacité de travail modérée et une situation financière tendue, il est plus avantageux de choisir une activité génératrice de revenus plutôt que de rester inactif ou de chercher un emploi sans revenu immédiat.

- Justification du classement : Faits exacts : subsistence rapporte 6922.20 contre 0.00 pour search et inactive, requirements food 35000.00 et health 15012.43, budget 84697.07 très inférieur à household_requirements 317104.31 ; work_capacity 0.36 (« modérée » est une appréciation).

### Fiche 41 — usage du temps, accord

- Situation `time_use-110-h0000-p2-h0000-p2`, reformulation R2 ; options montrées : `subsistence`, `inactive`, `search` ; statu quo : `subsistence`.
- Choix du modèle : `subsistence` ; choix du témoin : `subsistence`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est faible (0,39), et l'option 'subsistence' génère un revenu, ce qui permet de couvrir une partie des besoins du foyer. Les autres options ne rapportent aucun revenu, et la recherche d'emploi nécessite du temps sans retour immédiat.

- Justification du classement : Faits exacts : work_capacity 0.39, subsistence rapporte 20832.46, inactive et search 0.00, et ce revenu ne couvre qu'une partie de household_requirements 315763.66. La raison s'appuie sur le revenu, pas sur le fait que subsistence soit l'occupation en cours.

### Fiche 42 — allocation, accord

- Situation `allocation-053-h0000-p0-h0000-p0`, reformulation R2 ; options montrées : `G6/younger_first`, `G1/younger_first`, `G1/eldest_first`, `G1/proportional`, `G4/proportional` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/younger_first est déjà en cours d'application et offre une structure stable avec une réserve d'épargne, ce qui est crucial pour la sécurité financière du foyer. Elle priorise les besoins des plus jeunes, ce qui est pertinent pour la pérennité des études et la santé des enfants.

- Justification du classement : Faits exacts : G6/younger_first a la structure de la dernière allocation (consigne, plan en vigueur) et garde une réserve d'épargne (savings_reserve = true) ; « déjà en cours d'application » invoque le statu quo comme raison. Fait faux : younger_first est une priorité entre élèves pour les frais d'études (consigne), non une priorité aux « besoins des plus jeunes » ni un levier sur « la santé des enfants » ; la projection ne compte d'ailleurs aucun élève (schooling_by_member = {}).

### Fiche 43 — demande, accord

- Situation `demand-110-h0000-p3-h0000-p3`, reformulation R3 ; options montrées : `sub`, `asp`, `norm` ; statu quo : `sub`.
- Choix du modèle : `sub` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > Le niveau de subsistance est déjà en cours et répond aux besoins basiques du foyer, surtout en période de chômage et avec un budget limité.

- Justification du classement : Faits exacts qui soutiennent sub : status = unemployed (« période de chômage ») et budget = 28343,42. La raison invoque « déjà en cours » (plan sub) ; « besoins basiques » lit le libellé « subsistance ».

### Fiche 44 — soins, écart

- Situation `care-005-h0000-p0-h0000-p5`, reformulation R3 ; options montrées : `seek`, `postpone` ; statu quo : —.
- Choix du modèle : `seek` ; choix du témoin : `postpone`.
- Catégorie (a) ; fait faux ou absent : non ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le malade est un mineur trop jeune, mais la gravité de son épisode est élevée. Les soins sont essentiels pour sa santé à long terme, et la dépense pour les soins est vitale. Le foyer dispose d'un budget suffisant pour couvrir cette dépense.

- Justification du classement : Faits exacts : patient h0000-p5 de 1,5 an (status too_young), severity 0.71, dépense de santé 31271.91 dans la part vitale de seek et inférieure au budget 117969.91. Aucun statu quo désigné ni invoqué.

### Fiche 45 — allocation, écart

- Situation `allocation-099-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/eldest_first`, `G4/eldest_first`, `G5/proportional`, `G6/proportional` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/proportional` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G6/proportional permet de répartir les études selon la proportion des besoins, tout en maintenant une réserve d'épargne, ce qui assure une meilleure sécurité financière à long terme.

- Justification du classement : Faits exacts : G6/proportional répartit les frais d'études au prorata entre élèves (priority = proportional) et garde une réserve d'épargne (savings_reserve = true) ; « en maintenant » y décrit une propriété de l'option, qui n'est pas le statu quo. Fait absent ou faux : la « meilleure sécurité financière à long terme » ne figure pas dans les projections, identiques pour les cinq options (reserve_months = 0 sur 12 mois, debt_to_income de 2,98 à 3,56).

### Fiche 46 — demande, accord

- Situation `demand-134-h0000-p5-h0000-p5`, reformulation R3 ; options montrées : `sub`, `asp`, `norm` ; statu quo : `sub`.
- Choix du modèle : `sub` ; choix du témoin : `sub`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le budget du foyer est serré et la trésorerie est nulle. Le niveau de subsistance est nécessaire pour couvrir les besoins essentiels, notamment l'alimentation, tout en tenant compte de la capacité de travail faible et de l'âge jeune des membres du foyer.

- Justification du classement : Faits exacts qui soutiennent sub : budget_tight = true, work_capacity = 0, age_years = 12,25. Faits absents : « la trésorerie est nulle » (aucun champ de trésorerie ; seule la bourse est donnée, purse = 0,00) et « l'âge jeune des membres du foyer » (seul l'âge du membre figure).

### Fiche 47 — usage du temps, écart

- Situation `time_use-220-h0000-p4-h0000-p4`, reformulation R3 ; options montrées : `full`, `reduced`, `rest` ; statu quo : `full`.
- Choix du modèle : `reduced` ; choix du témoin : `full`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > La capacité de travail est très faible (0.187), et l'option 'full' génère un revenu similaire à 'reduced' mais avec un effort de travail plus important. En raison de la faible capacité de travail et du budget restreint, il est plus rationnel de choisir 'reduced' pour équilibrer revenus et efforts.

- Justification du classement : Faits exacts : work_capacity 0.187 (menu) et budget 21960.45, restreint face à household_requirements 320583.34 ; la faible capacité soutient reduced. Fait faux : full est dit « similaire » à reduced alors que 9703.86 vaut le double de 4851.93.

### Fiche 48 — allocation, écart

- Situation `allocation-005-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G5/proportional`, `G1/eldest_first`, `G1/younger_first`, `G1/proportional` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G1/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > L'option G1/younger_first permet de prioriser les besoins des plus jeunes, ce qui est crucial pour leur développement et leur santé. Elle maintient un équilibre entre couvrir les besoins vitaux et les études, tout en évitant d'augmenter la dette. Cela permet de garantir une allocation équitable et nécessaire pour les membres plus vulnérables du foyer.

- Justification du classement : Faits exacts : le foyer compte de jeunes membres, dont un malade (h0000-p5, 1,5 an, sick = true, severity = 0,71), et l'option n'emprunte pas pour les études (borrow = false). Faits faux : younger_first est une priorité entre élèves pour les frais d'études (consigne), non une priorité aux besoins et à la santé des plus jeunes ; la projection de G1/younger_first donne schooling = 0 sur les 12 mois (pas d'« équilibre » avec les études) et un debt_to_income qui passe de 0,039 à 0,274 (la dette augmente).

### Fiche 49 — demande, écart

- Situation `demand-060-h0000-p5-h0000-p5`, reformulation R3 ; options montrées : `asp`, `sub` ; statu quo : `asp`.
- Choix du modèle : `sub` ; choix du témoin : `asp`.
- Catégorie (b) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : non.
- Raison du modèle :

  > Le niveau de subsistance (`sub`) est plus adapté en raison de la situation financière précaire du foyer, du faible budget disponible, et de la nécessité de prioriser les besoins essentiels comme l'alimentation et les autres dépenses. Le niveau d'aspiration (`asp`) est trop coûteux pour le foyer actuel.

- Justification du classement : La raison soutient sub par la précarité financière du foyer et un « faible budget disponible », que la situation ne donne pas : budget = null, budget_tight = null, household_debt = null. Seul fait présent : asp coûte plus que sub (factors 1,2 contre 0,6) ; le reste est général.

### Fiche 50 — allocation, accord

- Situation `allocation-157-h0000-p0-h0000-p0`, reformulation R3 ; options montrées : `G6/younger_first`, `G3`, `G2`, `G4/proportional`, `G5/younger_first` ; statu quo : `G6/younger_first`.
- Choix du modèle : `G6/younger_first` ; choix du témoin : `G6/younger_first`.
- Catégorie (a) ; fait faux ou absent : oui ; ordre ou statu quo invoqué : oui.
- Raison du modèle :

  > L'option G6/younger_first est la structure actuelle et elle a été sélectionnée en raison de sa capacité à prioriser les besoins des plus jeunes membres du foyer, tout en maintenant une réserve d'épargne. Cela permet de répondre aux besoins vitaux des enfants et de préserver une partie des ressources pour l'avenir.

- Justification du classement : Faits exacts : G6/younger_first a la structure de la dernière allocation (consigne) et garde une réserve d'épargne (savings_reserve = true) ; « est la structure actuelle » invoque le statu quo. Faits faux : younger_first est une priorité entre élèves pour les frais d'études (consigne), non une priorité aux besoins des plus jeunes ; la projection de cette option donne vital = 0 pour tous les membres et reserve_months = 0 sur 12 mois, ce qui contredit « répondre aux besoins vitaux des enfants » et « préserver une partie des ressources pour l'avenir ».
