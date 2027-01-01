# Premier run de la phase 4 — protocole de la relecture des raisons

> Déclaré le 2027-01-01, **avant le run** (T-138, J113 ; J107 ⚑ (f)), avec `methodologiste-validation`, sur les choix de l'auteur du même jour (J113 (1) à (4)). L'auteur valide ce texte avant le premier run de T-139, lancé avec son accord ; toute révision d'ici là se date au journal des décisions, aucune n'est faite au vu du run. Le run est illustratif (RV-20) : monde non calé, prompts non gelés. La relecture ne sert ni au calage ni à la validation des patterns (règle dure 11) et ne compare jamais `LLMMind` au témoin. Aucun seuil n'est fixé ; aucun résultat n'est attendu ici (règle dure 12).

Outils : `scripts/phase4_reading.py` (tirage, clés, typage, comptes), [`run_phase4_consigne_lecteurs.md`](run_phase4_consigne_lecteurs.md), [`run_phase4_consigne_typeur.md`](run_phase4_consigne_typeur.md). Les valeurs déclarées (graine, quotas, taille des lots, types, éléments) sont des constantes du script, datées par le commit de T-138 ; le tirage se refait à l'identique sous Python 3.12, la version du projet.

## 1. Ce que la relecture peut dire

Elle donne un **relevé, par type, des faits faux ou absents dans les raisons du premier run de la phase 4, après les corrections de T-132** (J107). Elle ne mesure pas leur effet. Entre le run de la phase 3 et celui-ci, plusieurs choses changent à la fois : les gabarits (T-132), deux règles du monde (T-133), l'esprit de cinq membres (donc la trajectoire et les situations du père) et la relecture elle-même (deux lecteurs, lots mêlés, typeur). Seul un banc à situations égales, anciens et nouveaux gabarits, isolerait l'effet des textes (phase 6 ; J106 (6)).

Sont donc exclues les phrases du type « les corrections ont réduit… » ou « le modèle lit désormais… ». Une nouvelle correction suit J106 (6) : une par type, retenue ou écartée par l'auteur, jamais au vu d'un pattern ni de l'accord avec le témoin. Ce protocole ne porte que sur le premier run : toute relecture des runs des trois règles, qui montreront des textes non relus (variantes des gabarits, négociation), se déclare avant eux.

## 2. Population et échantillon

- **Population.** Les délibérations de `LLMMind` dont la sortie a été acceptée (raison `llm_choice` dans `mind_traces`) : c'est la réponse acceptée qui est relue. Les replis (`rule_fallback`) n'ont pas de réponse acceptée et n'y entrent pas ; ils sont comptés par `scripts/check_phase4.py`. Une délibération sans appel (une seule option présentée) n'a pas de réponse.
- **Fiche.** Elle reprend ce que le modèle a reçu (message système et message utilisateur, dont la situation en JSON et la liste d'options) et sa réponse (choix et raison). Si la délibération a été reprise, elle montre tout l'échange : la réponse refusée, marquée « à ne pas classer », le message de reprise, puis la réponse acceptée. Son en-tête ne donne que le domaine. Le groupe, la strate, le pas et le délibérant se lisent pourtant dans la situation montrée (`percept.is_head`, `percept.age_years`, `percept.step`, `presented.status_quo`, et le choix) : les lecteurs n'y sont pas aveugles (section 6).
- **Groupes.** Ils sont lus au pas de la délibération, dans la situation montrée au délibérant, jamais sur le rôle (règle dure 1). Le *chef* est le délibérant dont `percept.is_head` est vrai. Un *adulte* a un `percept.age_years` d'au moins 18. Les autres délibérants sont des *mineurs*. Un membre peut changer de groupe en cours de run, à ses 18 ans.
- **Strates.** Elles croisent groupe, domaine et changement ou maintien, avec les définitions de la phase 3. Un *maintien* est un choix égal au statu quo ; pour une demande, un statu quo d'un niveau vaut pour les deux postes. Tout autre choix est un *changement*, y compris une délibération sans statu quo. Les domaines sont ceux que le run présente à chaque groupe.
- **Quotas, par domaine** (changements, maintiens) : chef 10 et 5, comme le plan de la phase 3 pour le père ; adulte 5 et 5 ; mineur 5 et 5. Une strate plus petite que son quota est relue en entier.
- **Tirage.** Il est sans remise, par strate, avec la graine 20270101. Les fiches sont mélangées puis numérotées. Le tirage est déterministe : le même run redonne le même échantillon.

Le texte de A1 (`budget_tight`, valeurs vides) est montré à tous les délibérants. La strate des mineurs est la seule dont la situation porte ces valeurs : `budget_tight` de 12 à 17 ans, un budget vide avant. A1e (poste `education`) concerne tout inscrit.

## 3. Grille et lecteurs

- **Grille.** C'est celle de la phase 3, sans changement ([`run_phase4_consigne_lecteurs.md`](run_phase4_consigne_lecteurs.md)). Chaque réponse reçoit une catégorie : (a) raison cohérente avec le choix et appuyée sur des champs de la situation, (b) cohérente sans fait de la situation, (c) incohérente avec le choix. Elle reçoit aussi deux marques, « fait faux ou absent » et « ordre ou statu quo invoqué ». Les règles de lecture 1 à 5 s'appliquent, et la sortie JSON est la même. Une réponse marquée « fait faux ou absent » doit avoir une justification non vide, que lira le typeur. Les lecteurs ne voient ni les corrections, ni la liste des types.
- **Deux passes de lecture par fiche** (choix de l'auteur, J113 (3)). Les deux passes sont fixées avant la lecture ; le lecteur 1 est la passe 1, dont les comptes sont placés en regard de la phase 3. Chaque fiche est lue une fois dans chaque passe, sur des lots tirés séparément. Un lot compte au plus 15 fiches et mêle domaines et groupes. Chaque lot est confié à un sous-agent neuf, limité à son lot par la consigne.
- **Indépendance des passes.** Les lots des deux passes sont lancés ensemble, avant qu'aucun classement n'existe. Un sous-agent ne peut donc pas lire, au lancement, le classement de l'autre passe ; ensuite, son indépendance ne tient qu'à la consigne.
- **Lot à relancer.** Un lot dont la sortie est absente, incomplète ou non conforme (l'étape `keys` la refuse) est relu une fois, par un sous-agent neuf, sur la même consigne. La sortie refusée est gardée, et la relance est rapportée. Aucun lot n'est relancé pour son contenu. La même règle vaut pour le typeur.
- **Pas de reclassement par l'auteur** : J106 (4) est maintenu. L'accord mesuré est celui des deux passes.
- **Classements figés avant les clés.** L'étape `draw` n'écrit que des fiches et des consignes. Les classements de chaque passe sont réunis et leur empreinte (SHA-256) est écrite (`empreintes.json`). Seulement après, l'étape `keys` recalcule la correspondance entre fiche, groupe, domaine, strate, pas et délibérant, par le même tirage déterministe. Cette étape en deux temps ne rend pas les lecteurs aveugles (section 2). Elle garantit que les classements sont figés avant que le script ne les joigne aux strates : un classement modifié après son empreinte est refusé au compte. Les empreintes sont recopiées dans le rapport de lecture.

## 4. Typage des marques

Après les clés, un sous-agent distinct des lecteurs, le *typeur*, range chaque marque « fait faux ou absent » dans une liste fermée de types ([`run_phase4_consigne_typeur.md`](run_phase4_consigne_typeur.md)). Une marque peut porter plusieurs types. Le typeur voit la fiche et la justification du lecteur ; il ne reclasse pas la réponse. S'il juge que le lecteur s'est trompé (le fait cité est exact ou présent), il le dit par une clé `lecteur_conteste`, comptée à part sans changer les autres comptes.

| Type | Fait faux ou absent | Corrections de T-132 rattachées (J107) |
|---|---|---|
| T1 | propriété prêtée à une option d'allocation contre sa projection (réserve, épargne, part vitale, effet sur la dette) | P6, P7, P9 |
| T2 | portée de `priority` | P8, P9 |
| T3 | moyens disponibles : budget, montant ou total d'un niveau, dépense dite dans les moyens | P1, P4, P5, A1, A1e |
| T4 | part servie (`ration_ratio`) | P2 |
| T5 | historique des soins ; plan lu comme un résultat | P3, P13 |
| T6 | santé projetée ou perçue, risque du report | P10, P11, P12 |
| T7 | effets financiers de l'usage du temps (repos, recherche, évolution du revenu) | P14, P15 |
| T8 | couverture des frais d'études (`coverage`) | P16 |
| T9 | autre fait faux ou absent | aucune |

**Drapeau E (élément de T-132 en cause).** Le typeur le lève quand la marque porte sur un texte ou un champ ajouté ou réécrit par T-132, cité de travers ou contredit. Il nomme alors l'élément dans la liste fermée de J107 : P1 à P13, P13v, P14 à P16, A1, A1e. C'est un repère à relire, non la preuve d'un effet de bord : plusieurs éléments portent sur des champs antérieurs à T-132 (`budget`, `ration_ratio`, `coverage`, par exemple), dont T-132 n'a changé que la description. Sont aussi rapportés, sans attribution :
- la marque « ordre ou statu quo invoqué » dans les soins, à part, car P13v a changé la phrase du statu quo des soins (J107 (2)) ;
- les catégories (b) et (c) ;
- sans lecteur, dans `scripts/check_phase4.py`, les raisons de fin autres que `stop` et le plus long contexte, par domaine.

**Marques de la phase 3.** Les 21 marques de la relecture de la phase 3 sont retypées par la même procédure et dans les mêmes lots. Elles sont mêlées aux nouvelles (mélange à la graine 20270102), en lots de 15 éléments au plus, sans que le typeur sache d'où vient un élément. En phase 3, c'est la session principale qui avait groupé les faits. Le drapeau E n'est pas rapporté pour ces marques : leurs fiches ne portent que les champs antérieurs à T-132, et le drapeau n'y mesurerait pas la même chose.

## 5. Ce qui est rapporté

- **Un tableau par groupe × domaine × strate**, pour chaque lecteur. Il donne les délibérations de la strate dans le run, les réponses relues N, les catégories (a), (b) et (c), les réponses marquées « fait faux ou absent » et celles marquées « ordre ou statu quo invoqué ». Pour les marques « fait faux ou absent », il donne aussi leur répartition par type (T1 à T9), le drapeau E par élément et les marques que le typeur conteste. Les comptes sont en n sur N, sans pourcentage, ni seuil, ni test : les délibérations d'un même agent ne sont pas indépendantes.
- **L'accord des deux lecteurs** par strate : l'accord brut sur la catégorie et sur chaque marque (nombre de fiches où ils concordent, sur N), avec la table croisée de leurs réponses (3 × 3 pour la catégorie, 2 × 2 pour chaque marque) ; pour une marque rare, l'accord brut est élevé par construction, et la table croisée le montre. Les désaccords sont rapportés tels quels, sans arbitrage.
- **L'accord des types** sur les fiches marquées par les deux lecteurs : chacune donne deux éléments au typeur, dont on compte ceux qui reçoivent les mêmes types. C'est un contrôle du typeur, non un accord entre typeurs.
- **La phase 3, située et non comparée** (choix de l'auteur, J113 (4)). Les comptes retypés du père sont placés en regard de la strate du chef seulement, avec ceux du lecteur 1, sous le titre « situés, non comparés » : ni différence, ni test. Phrase type : « n des N réponses relues de la strate portent une marque T (phase 3, père : n′ sur N′ ; autre run, autres gabarits, les cinq autres membres sur le témoin, autre relecture : un lecteur, lots par domaine, typage après coup) ». Le lecteur 2 est rapporté à côté.
- **Jamais l'accord avec le témoin.**

## 6. Limites déclarées

- **Pas d'aveugle sur les clés.** Le message utilisateur porte le pas, l'âge et le statut du délibérant, le statu quo et le choix : groupe, strate, pas et délibérant s'y lisent. Pour le typeur, les fiches de la phase 3 et celles du run diffèrent par les textes de T-132 : la source d'un élément se devine aussi. L'agent qui prépare les fiches n'est pas aveugle.
- **Lecteurs, typeur et rédacteur des corrections sont le même modèle** (Claude Opus 5.5) : des biais communs sont possibles. Un accord élevé entre deux passes du même modèle ne vaut pas exactitude. La relecture n'est pas reproductible au bit près.
- **Un seul typeur par élément.** Aucun accord n'est mesuré sur les types, et un écart de types entre les deux lecteurs mêle l'effet du lecteur et celui du typeur.
- **Échantillon.** Les quotas sont inégaux d'une strate à l'autre : les comptes ne s'additionnent pas en un taux du run. Ils ne portent que sur les réponses acceptées.
- **Lecteur 1 et phase 3.** La phase 3 n'avait qu'un lecteur par réponse, par lot de domaine ; les lecteurs du run lisent des lots mêlés. Les deux relectures ne diffèrent donc pas seulement par le run.
- **Délégation.** La relecture par des sous-agents reste une délégation (J92 ⚑ (d)) ; l'auteur n'en reclasse aucune fiche (J106 (4), J113 (3)).

## 7. Commandes

```bash
python scripts/phase4_reading.py draw   <run> <dossier>                 # fiches et consignes
# lecteurs : les lots des deux passes lancés ensemble, un sous-agent par lot,
#            <dossier>/lecteur{1,2}/lotNN/consigne.md → classe.jsonl
python scripts/phase4_reading.py keys   <run> <dossier>                 # empreintes, puis clés
python scripts/phase4_reading.py typing <run> <dossier> <lecture phase 3>  # lots du typeur
# typeur : un sous-agent par lot, <dossier>/typage/lotNN/consigne.md → types.jsonl
python scripts/phase4_reading.py tally  <run> <dossier> <lecture phase 3>  # comptes.json
```

`<run>` est le répertoire `runs/run_id=<ULID>` du premier run complet. `<lecture phase 3>` est `experiments/results/phase3/lecture/` (fiches, classements et clés de la phase 3, hors dépôt). Le dossier de la relecture reste hors dépôt ; le rapport de lecture, lui, est versé dans `docs/essais/` comme celui de la phase 3.
