# Propositions de correction des gabarits de `LLMMind` (J106 (6))

> Propositions rédigées le 2026-12-31 par `modelisateur-cognitif` (Claude, Opus 5.5), à la demande de la session principale, pour l'auteur, qui a retenu ou écarté chacune (J107). **Choix de l'auteur (2026-12-31, J107)** : retenues P1, P2, P3, P4, P6 (version longue), P7, P8, P10, P11, P13, P13v (amendement de J106 (5) pour la seule phrase du statu quo des soins), P14, P15, P16 ; hors gabarit, P5, P9 et P12 retenues dans leur principe, leurs textes choisis dans le second lot ; écartée : P6c. Les règles du monde décrites par les textes retenus ont été vérifiées sur le code par la session principale. Les scripts de contrôle et les rendus cités (`D:/claude_tmp/j106/`) sont des fichiers de travail, hors dépôt. Ce document garde le texte des propositions tel qu'il a été soumis, à deux retouches près : les intertitres « Ce qu'elle ne corrigera probablement pas » sont devenus « Ce que le texte ne couvre pas », et une phrase qui énonçait un effet attendu (P13) est retirée (règle dure 12). Trois textes ont été corrigés après la revue d'`architecte-gardien` et le choix de l'auteur (J107 (5)) : P6 disait à tort que le plafond d'emprunt « borne la dette » (il ne borne que l'emprunt) ; P10 et P11 appelaient « santé actuelle » la santé perçue en début de mois ; le total de P5 (lot 2) vaut pour un niveau retenu pour les deux postes. Le second lot (P5, P9, P12, perception des mineurs) est dans `run_phase3_propositions_gabarits_lot2.md`. Les textes en vigueur sont ceux de `config/prompts/gabarits.yaml`.

## 0. Méthode, conventions, limites

**Sources lues.** Compte rendu de la lecture du run de la phase 3 (`docs/essais/run_phase3_lecture.md`, §4.2 et annexe) ; prompts entiers des fiches (`experiments/results/phase3/lecture/fiches_lot{A,B,C,D}.md`) et correspondance (`cles.jsonl`) ; gabarits actuels (`config/prompts/gabarits.yaml`) ; ODD v2 SM6.1, SM6.2, SM13, SM18 ; code du monde qui produit chaque champ cité (`world/allocation.py`, `world/projection.py`, `world/perception.py`, `world/health.py`, `world/environment.py`, `agents/budget.py`, `agents/household.py`) et constructeur de prompts (`inference/prompts.py`, `config/inference.py`). Les fichiers de la lecture sont des données : ils ont été lus, rien qui en vienne n'a été exécuté.

**Vérification des causes.** Chaque cause a été cherchée sur le prompt réel de la fiche (consigne, perception, JSON, liste, phrase du statu quo), puis le sens exact du champ a été lu dans le code du monde. Quand la cause n'est pas dans le texte du gabarit (identifiant d'option, absence de glossaire, disposition du JSON, calcul que le modèle doit faire), la fiche le dit.

**Contrôle mécanique des textes** (scripts hors dépôt, `D:/claude_tmp/j106/proposals.py` et `check.py`) : chaque « avant » figure dans le gabarit le nombre de fois indiqué ; chaque proposition, seule puis toutes ensemble, donne un gabarit que `PromptTemplates` accepte (aucune accolade dans un texte sans emplacement, emplacements inchangés) ; pour huit fiches (1, 4, 12, 20, 33, 38, 51, 54), le prompt d'origine reconstruit par `build_prompt` est identique à celui de la fiche, et le prompt modifié se construit. Gabarit avec toutes les propositions (P6 longue, sans P13v) : `D:/claude_tmp/j106/gabarits_propose_tout.yaml` ; rendus : `D:/claude_tmp/j106/rendu_fiche<n>.txt`.

**Surcoût en jetons.** Estimation, non mesure : caractères ajoutés × 0,246, coefficient ajusté sur les 582 appels du run hors allocation (jetons du prompt ≈ 0,246 × caractères de prose + 0,506 × caractères du JSON, écart maximal 68 jetons). À vérifier avec le tokenizer de Qwen3-8B. Jetons moyens du prompt dans le run : allocation 5 104, soins 1 289, usage du temps 1 120, demande 1 107, inscription 1 046 ; plus long prompt 14 489 jetons, sous la longueur de contexte du serveur (20 480).

**Neutralité : critère appliqué.** Une proposition est retenue ici si elle (a) décrit le sens de données déjà dans la situation, ou une règle du monde qui a servi à les calculer ; (b) ne dit d'aucune option qu'elle est meilleure, plus sûre ou plus prudente ; (c) ne parle ni de l'ordre de la liste ni du statu quo ; (d) ne s'appuie sur aucun pattern P1–P11 ni sur l'accord avec le témoin (règle dure 11) ; (e) vaut pour toutes les options du domaine. Un texte neutre en ce sens peut quand même changer les choix : c'est à mesurer, et rien ici ne prédit dans quel sens (règle dure 12).

**Ce qui n'est pas touché.** L'ordre des options et les phrases du statu quo (`status_quo`), gardés par J106 (5). Une seule variante y touche (P13v), marquée en conflit. Aucune hypothèse comportementale n'est ajoutée : ce sont des descriptions de données ou de règles du monde, non des hypothèses du registre.

**Asymétrie entre esprits (J72 (4)).** Aucune proposition de gabarit n'ajoute de fait à la situation : le témoin et `LLMMind` reçoivent les mêmes données. Trois propositions (P6, P13, P14) décrivent toutefois en texte une règle du monde (ordre des paiements, condition des soins, absence de coût du travail) que le témoin n'utilise qu'à travers les nombres (projections, menus). C'est un fait du monde transmis par le gabarit et non par la situation : un écart possible à la lettre de J72 (4), à arbitrer par l'auteur, et à déclarer dans M2 si ces propositions sont retenues. Les propositions hors gabarit P5, P9 et P12 changent la seule présentation à `LLMMind`, à partir de données déjà dans la situation, comme `income_change` (J98 (4)) : asymétrie de présentation, à déclarer de la même façon.

**Effets de bord prévisibles, hors comportement.** L'empreinte de la configuration change (les gabarits y entrent) ; les empreintes du run de référence portent sur le Ledger et les décisions du témoin, qui ne lit pas les prompts : aucune proposition ne touche à leur calcul (à confirmer par la suite de tests à l'implémentation). Le rejeu du run de la phase 3 reste possible sur son commit (bloc E de SM18).

## 1. Récapitulatif

| Id | Domaine | Changement | Fiches visées | Surcoût estimé | Hors gabarit |
|---|---|---|---|---|---|
| P1 | tous (perception, en-tête) | `budget` dit être la trésorerie du foyer, commune à tous ses membres ; l'en-tête le range parmi les montants à la date du mois | 12, 25, 51 | +56 car., ~14 jetons par prompt | non |
| P2 | tous (perception) et soins | échelle de `ration_ratio` (0 : rien servi ; 1 : toute la demande) | 12, 42 (43, 54 en partie) | +67 car., ~16 jetons (soins ~19) | non |
| P3 | tous (perception) | `plan` dit ce qui a été décidé, non ce qui en est résulté | 43, 54 (en partie) | +60 car., ~15 jetons | non |
| P4 | demande | montants d'un niveau santé comprise, leur somme est le total demandé ; la demande est servie en tout ou en partie par l'allocation du chef | 12, 25 | +173 car., ~42 jetons | non |
| P5 | demande | total de chaque niveau ajouté à la situation montrée | 12, 25 | à chiffrer | **oui** |
| P6 | allocation | ordre des paiements du monde (logement, part vitale, service de la dette, puis les composantes de la structure, chacune sur ce qui reste) ; variante courte P6c | 1, 3, 4, 5, 6, 7 (2) | +1 272 car., ~312 jetons (P6c : +591, ~145) | non |
| P7 | allocation | sens des projections ; projection commune = mêmes valeurs ; `reserve_months` et `schooling` explicités | 1, 3, 5, 6, 7 | +409 car., ~100 jetons | non |
| P8 | allocation | suffixe de l'identifiant = `priority` ; sans effet avec moins de deux élèves | 2, 8, 9 | +187 car., ~46 jetons | non |
| P9 | allocation | sens de chaque option écrit dans la consigne (glossaire composé champ par champ) | 2, 3, 4, 8, 9 | à chiffrer | **oui** |
| P10 | soins | les trois `health` du menu nommés par leur chemin | 51 | +111 car., ~27 jetons | non |
| P11 | soins | l'écart entre santé projetée et santé actuelle est le changement prévu en un mois | 42, 45, 53 | +214 car., ~53 jetons | non |
| P12 | soins | écart de santé de chaque option ajouté à la situation montrée | 42, 45, 51, 53 | à chiffrer | **oui** |
| P13 | soins | un malade n'est soigné que si sa dépense de santé est servie en entier ; la situation ne porte pas les soins passés | 43, 54 | +219 car., ~54 jetons | non |
| P13v | soins | variante de l'étiquette du statu quo des soins | 43, 54 | +29 car., ~7 jetons | non, **en conflit avec J106 (5)** |
| P14 | usage du temps | le menu ne chiffre que le revenu ; aucune option n'entraîne de dépense ce mois-ci | 33, 40 | +111 car., ~27 jetons | non |
| P15 | usage du temps | `work_capacity` du menu (celle des revenus) distinguée de celle de `percept` ; `income_change` ne dit pas l'évolution du revenu | 38 | +264 car., ~65 jetons | non |
| P16 | inscription | échelle de `coverage` (0 : rien couvert ; 1 : tout) | 20 | +79 car., ~19 jetons | non |

Toutes les propositions de gabarit ensemble (P6 longue, sans P13v), par prompt : allocation +2 051 car. (~504 jetons, environ +10 % du prompt moyen), soins +737 (~181, +14 %), usage du temps +558 (~137, +12 %), demande +356 (~87, +8 %), inscription +262 (~64, +6 %).

Dépendances : P6 et P6c sont deux variantes d'une même proposition ; P4 et P5, P8 et P9, P10, P11 et P12 se complètent sans se supposer ; P2, P3 et P13 portent sur des causes voisines des fiches 43 et 54 et peuvent se retenir séparément.

## 2. Fiches de proposition

### P1 — Le budget est la trésorerie de tout le foyer (perception, en-tête ; tous les domaines)

**1. Erreurs observées.**
- Fiche 12 (demande, pas 191) : « permet de respecter les contraintes financières ». Les montants de `sub` font 20 160 + 6 000 + 8 640 = 34 800, au-dessus du budget (16 454,12).
- Fiche 25 (demande, pas 212) : « sans dépasser les moyens disponibles ». `sub` fait 19 792,50 + 6 000 + 8 482,50 = 34 275, au-dessus du budget (22 390,91).
- Fiche 51 (soins, pas 176) : « la dépense nécessaire pour les soins est dans la fourchette des besoins du ménage ». La dépense de santé de `seek` (23 837,15) dépasse à elle seule le budget (15 885,47).

**2. Cause probable, vérifiée sur le prompt.** La perception dit « le budget du foyer (`budget`) » sans dire ce qu'il est. Dans le monde, c'est la trésorerie du foyer (`Percept.budget`, lue dans `HouseholdView.cash`). Sur la situation d'allocation, ce nombre est égal à `view.finances.cash` (fiche 1 : 44 571,23 des deux côtés). L'en-tête de la situation range en outre le budget parmi les montants « par mois » (« revenus, dépenses, besoins, frais et budget par mois »), alors que c'est un stock à la date du mois : c'est une inexactitude du gabarit lui-même. Rien dans la demande ni dans les soins ne dit que ce budget sert les demandes de tous les membres, et non la seule demande montrée. Cause en partie hors du texte : comparer une somme de trois postes au budget est un calcul que le modèle doit faire (voir P5).

**3. Correction proposée.**

- Emplacement : `user`, en-tête de la situation.

  Avant :

  ```text
  Situation (JSON ; montants en francs CFA : revenus, dépenses, besoins, frais et budget par mois ; trésorerie, actifs, dettes, arriérés, plafond d'emprunt et bourse à la date du mois) :
  ```

  Après :

  ```text
  Situation (JSON ; montants en francs CFA : revenus, dépenses, besoins et frais par mois ; budget, trésorerie, actifs, dettes, arriérés, plafond d'emprunt et bourse à la date du mois) :
  ```
- Emplacement : `perception`.

  Avant :

  ```text
  le budget du foyer (`budget`),
  ```

  Après :

  ```text
  le budget du foyer (`budget`), c'est-à-dire sa trésorerie, commune à tous ses membres,
  ```

Surcoût : +56 caractères, environ 14 jetons, sur chaque prompt (tous domaines).

**4. Neutralité.** Le texte dit ce qu'est le nombre et à qui il sert. Il ne compare aucun niveau au budget et ne nomme aucune option. Le mot « commune » décrit la règle du monde (une trésorerie par foyer, SM6.2), sans dire comment la partager : la « part équitable » du témoin (budget / nombre de membres, critère C_retenue) est une préférence du témoin et reste dans sa configuration (J72 (4)).

**5. Ce que le texte ne couvre pas.** Elle ne fait pas l'addition des postes ni la comparaison au budget. Des jugements comme « budget limité » ou « serré » restent des jugements. L'effet sur les marques de ce type est à mesurer.

**6. Hors gabarit.** Le total d'un niveau, rendu explicite : P5.

### P2 — Échelle de la part servie (`ration_ratio`) (perception ; soins)

**1. Erreurs observées.**
- Fiche 12 (demande) : « les besoins en alimentation sont déjà couverts au niveau de subsistance ». Or `ration_ratio` vaut 0 : rien de la demande n'a été servi le mois dernier.
- Fiche 42 (soins, `h0000-p5`, pas 67) : « les besoins en santé sont déjà couverts à un niveau bas ». Or `menu.ration_ratio` vaut 0.
- Fiches 43 et 54 (soins pour soi) : soin « déjà » reçu alors que `ration_ratio` vaut 0. La cause principale est ailleurs (P3, P13).

**2. Cause probable, vérifiée sur le prompt.** `ration_ratio` est décrit comme « la part de votre demande servie le mois dernier », sans échelle ni bornes, alors que la santé, la gravité et la capacité de travail ont la leur (« de 0 à 1 »). Le JSON écrit 0 comme un entier. Dans le monde, c'est le montant accordé rapporté au montant demandé, entre 0 et 1 (`agents/budget.py`). Autre cause possible, que cette proposition ne touche pas : la phrase du statu quo de la demande (« le niveau de votre demande en cours ») peut se lire comme un niveau servi. Elle est gardée (J106 (5)).

**3. Correction proposée.**

- Emplacement : `perception`.

  Avant :

  ```text
  mois dernier (`ration_ratio`), vos besoins
  ```

  Après :

  ```text
  mois dernier (`ration_ratio`, de 0 à 1 : 0 si rien n'a été servi, 1 si toute la demande l'a été), vos besoins
  ```
- Emplacement : consigne des soins, variantes `self` et `other` (deux occurrences).

  Avant :

  ```text
  servie le mois dernier (`ration_ratio`) et sa santé de référence
  ```

  Après :

  ```text
  servie le mois dernier (`ration_ratio`, de 0 à 1) et sa santé de référence
  ```

Surcoût : +67 caractères, environ 16 jetons, sur chaque prompt ; environ 19 jetons pour les soins.

**4. Neutralité.** Le texte donne l'échelle et le sens de ses deux bornes, comme pour les autres grandeurs de 0 à 1. Il ne dit rien des options.

**5. Ce que le texte ne couvre pas.** Une lecture du niveau demandé comme un niveau reçu, si elle vient de la phrase du statu quo, n'est pas traitée. Effet à mesurer.

**6. Hors gabarit.** Rien.

### P3 — Un plan dit ce qui a été décidé (perception ; tous les domaines)

**1. Erreurs observées.**
- Fiche 54 (soins pour soi, pas 196) : « Le malade a déjà été soigné le mois dernier […] le plan actuel prévoit de faire soigner le malade ».
- Fiche 43 (soins pour soi, pas 110) : « Le malade a déjà été soigné une fois ».

Dans les deux cas, la situation porte `plan.action.option` = `seek` et `ration_ratio` = 0. Aucun soin reçu n'y figure.

**2. Cause probable, vérifiée sur le prompt.** La perception dit « `plan` est votre plan en vigueur, s'il y en a un », sans distinguer la décision de son résultat. La phrase du statu quo (« votre dernière décision de soins pour ce malade ») renforce la même lecture : elle est gardée (J106 (5)), voir P13v.

**3. Correction proposée.**

- Emplacement : `perception`, dernière phrase.

  Avant :

  ```text
  `plan` est votre plan en vigueur, s'il y en a un.
  ```

  Après :

  ```text
  `plan` est votre plan en vigueur, s'il y en a un ; il dit ce que vous avez décidé, non ce qui en est résulté.
  ```

Surcoût : +60 caractères, environ 15 jetons, sur chaque prompt.

**4. Neutralité.** Le texte décrit le champ `plan`. Il ne dit pas s'il faut le suivre ou s'en écarter, et ne parle ni du statu quo ni de l'ordre. Le plan est souvent l'option du statu quo : la phrase ne qualifie pourtant que le champ, non l'option.

**5. Ce que le texte ne couvre pas.** L'invocation du plan comme raison (« continuer à suivre le plan initial », fiche 54) n'est pas un fait faux et n'est pas visée. Effet à mesurer.

**6. Hors gabarit.** Rien.

### P4 — Ce que montre un niveau de demande (demande)

**1. Erreurs observées.** Fiches 12 et 25, comme en P1 : le niveau `sub` est dit « dans les moyens » alors que ses montants dépassent le budget. Fiche 12 : le niveau demandé est dit « couvert ».

**2. Cause probable, vérifiée sur le prompt.** La consigne dit « les montants demandés par poste ». Elle ne dit ni que la santé (6 000 dans les deux fiches) y est comprise et compte dans le total, ni que la demande est servie par l'allocation du chef, en tout ou en partie. « Ce que vous demandez au foyer » peut se lire comme ce que l'on reçoit. La situation de la demande ne montre ni les demandes des autres membres ni le logement : le modèle n'a que son propre menu, `household_size` et le budget.

**3. Correction proposée.**

- Emplacement : consigne de la demande, deuxième paragraphe.

  Avant :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, et `menu.factors` le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer.
  ```

  Après :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, santé comprise, dont la somme est le total de votre demande du mois, et `menu.factors` le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer. Votre demande est servie, en tout ou en partie, par l'allocation du foyer que décide le chef de ménage.
  ```

Surcoût : +173 caractères, environ 42 jetons.

**4. Neutralité.** Le texte décrit la composition des montants et le chemin de la demande dans le monde (SM6.1, SM6.2). La phrase vaut pour tous les niveaux. Elle ne dit pas qu'un niveau tient dans le budget ou non.

**5. Ce que le texte ne couvre pas.** Le modèle doit toujours faire la somme et la comparer. Effet à mesurer. Si P2 est retenue, P4 n'en répète pas l'échelle.

**6. Hors gabarit.** P5.

### P5 — Total de chaque niveau dans la situation montrée (demande) — hors gabarit

**1. Erreurs observées.** Fiches 12 et 25 (P1, P4).

**2. Cause.** Ce n'est pas le texte : c'est un calcul (somme de trois postes, comparée au budget) laissé au modèle.

**3. Correction proposée (hors gabarit).** Dans la situation montrée de la demande, ajouter à chaque niveau de `menu.amounts` un champ `total` (somme des postes, au centime), comme `income_change` pour l'usage du temps (J98 (4)), et le décrire dans la consigne. Cela touche le code (`inference/prompts.py`, `_shown`), l'ODD (SM18, « Situation montrée ») et les tests (`tests/unit/test_inference_prompts.py`). La situation remise aux esprits ne change pas. Le même champ pourrait s'ajouter à la demande de chaque option des soins (fiche 51), à décider avec P12.

**4. Neutralité.** Aucune donnée nouvelle : une somme de montants déjà montrés, pour tous les niveaux.

**5. Ce que le texte ne couvre pas.** Rien n'oblige le modèle à comparer ce total au budget. Effet à mesurer.

**6. Asymétrie.** Présentation propre à `LLMMind`, tirée de la situation : à déclarer dans M2 comme `income_change`.

### P6 — L'ordre des paiements fixé par le monde (allocation)

**1. Erreurs observées.**
- Fiche 1 (pas 74, `G6/eldest_first`) : « garantissant une épargne pour les urgences futures ». Une seule projection couvre les cinq options : `reserve_months` = 0 et `vital` = 0 pour tous les membres, sur les 13 mois. Le logement (69 725) dépasse la trésorerie (44 571,23), et la dette (922 876,64) dépasse le plafond d'emprunt (98 417,83).
- Fiche 3 (pas 30, `G4/eldest_first`) : « un équilibre acceptable entre remboursement de la dette et réserve d'épargne ». G4 a `savings_reserve` = false, et `reserve_months` = 0 sur tout l'horizon.
- Fiche 4 (pas 0, `G3`) : « ne génère pas de dette supplémentaire et permet de conserver une réserve d'épargne ». La structure de G3 est `{"tiering":"prorata"}` seul. Son `debt_to_income` passe de 0 à 0,273, la plus haute des trois projections au mois 12. `reserve_months` tombe à 0 dès le mois 3.
- Fiches 5 et 6 (pas 146 et 145) : équilibre « entre la dette, les besoins vitaux et les études », « réserve d'épargne ». La projection commune donne `vital` = 0 et `reserve_months` = 0 ; `debt_to_income` va de 7,28 à 8,70.
- Fiche 7 (pas 71, `G4/eldest_first`) : « rembourser davantage de dette, ce qui réduit le taux de dette par rapport au revenu ». La projection commune fait monter `debt_to_income` de 3,42 à 4,08 ; la trésorerie (21 851,22) est sous le logement.
- Fiche 2 (pas 1) : « équilibre les besoins vitaux […] de manière proportionnelle », prêté à `proportional`. Dans toute structure `tiers`, la part vitale est réduite au prorata entre les membres quand les ressources manquent (`world/allocation.py`, `_tiered`) : ce n'est pas l'effet de `priority` (voir P8).

**2. Cause probable, vérifiée sur le prompt.** La consigne décrit chaque composante comme une intention : « rembourser ou non davantage de dette », « garder ou non une réserve d'épargne ». Elle ne dit pas l'ordre dans lequel le monde paie, alors que cet ordre est une règle du monde (ODD v2 SM6.1 et SM6.2 ; `world/allocation.py`) : logement d'abord, sur la trésorerie, puis les actifs, puis l'emprunt dans la limite du plafond ; puis la part vitale, le service de la dette, et les composantes de la structure, chacune sur ce qui reste. Elle ne dit pas non plus que `prorata` exclut remboursement supplémentaire, palier des études et réserve : la structure de G3 n'a pas ces clés (fiche 4). `housing` est cité parmi les champs de `view`, sans son rang. Disposition du JSON : les clés étant triées, les structures (`outlooks`) et les projections sont séparées par `percept`, `plan` et `presented`, soit environ 1 100 caractères dans les fiches 1, 8 et 9. Le modèle lit les drapeaux de la structure comme des résultats.

**3. Correction proposée.** Version longue, P6 :

- Ajout, consigne de l'allocation (`domains.allocation.instructions.default`), nouveau paragraphe à la fin de la consigne (après le paragraphe qui finit par « … ni les autres besoins des membres. », ou par la phrase de P8 si P8 est retenue) :

  ```text
  Chaque mois, le logement (`housing`) est payé d'abord : sur la trésorerie, puis sur les actifs, puis par l'emprunt dans la limite du plafond d'emprunt (`credit_limit`), qui borne la dette. La part vitale d'une demande est son alimentation au niveau de subsistance et, pour un malade qui ne reporte pas ses soins, sa dépense de santé. Avec `tiers`, la part vitale vient ensuite, payée comme le logement et réduite au prorata entre les membres si les ressources manquent ; puis viennent, dans cet ordre, chacun sur ce qui reste à son tour : le service de la dette (intérêts dus et `min_repayment` de la dette), le remboursement supplémentaire si `extra_repayment` (`extra_repayment_share` de la dette restante), les études dans leur palier si `own_tier` (avec, si `borrow`, les actifs puis l'emprunt au besoin), la réserve d'épargne si `savings_reserve` (`savings_reserve_share` de la trésorerie d'après le logement, versée aux actifs), enfin le reste des demandes au prorata. Avec `prorata`, toutes les demandes sont réduites d'un même facteur sur la trésorerie, le manque de part vitale est complété par les actifs puis l'emprunt, et le service de la dette est payé sur ce qui reste ; il n'y a ni remboursement supplémentaire, ni palier des études, ni réserve d'épargne.
  ```

Variante courte, P6c (sans le financement du logement ni la définition de la part vitale ; les paramètres ne sont pas nommés) :

- Ajout, consigne de l'allocation (`domains.allocation.instructions.default`), nouveau paragraphe à la fin de la consigne (après le paragraphe qui finit par « … ni les autres besoins des membres. », ou par la phrase de P8 si P8 est retenue) :

  ```text
  Chaque mois, le logement (`housing`) est payé d'abord. Avec `tiers` vient ensuite la part vitale des demandes (au besoin sur les actifs puis l'emprunt, dans la limite de `credit_limit`), puis, dans cet ordre et chacun sur ce qui reste à son tour : le service de la dette, le remboursement supplémentaire si `extra_repayment`, les études dans leur palier si `own_tier` (avec l'emprunt au besoin si `borrow`), la réserve d'épargne si `savings_reserve`, et le reste des demandes au prorata. Avec `prorata`, il n'y a ni remboursement supplémentaire, ni palier des études, ni réserve d'épargne.
  ```

Surcoût : P6, +1 272 caractères, environ 312 jetons (+6 % du prompt moyen de l'allocation) ; P6c, +591 caractères, environ 145 jetons.

**4. Neutralité.** Le texte décrit le calcul du monde qui produit les projections, le même pour toutes les options, sans en préférer aucune. Il ne dit ni qu'une réserve est souhaitable ni qu'un remboursement l'est. Point à arbitrer : c'est une règle du monde transmise par le gabarit (section 0, asymétrie).

**5. Ce que le texte ne couvre pas.** Le texte allonge une consigne déjà longue : son effet sur la lecture des autres champs est à mesurer. Quand une seule projection couvre toutes les options présentées, comme dans 9 des 11 situations d'allocation relues (toutes sauf les fiches 2 et 4), rien dans les données ne départage les options. La part des choix qui suivent alors la tête de liste ou le statu quo relève de la mesure de la phase 6 (J106 (5)), non de ce texte.

**6. Hors gabarit.** Rien d'indispensable. On pourrait aussi porter l'ordre des paiements dans `conditions`, côté monde, pour qu'il passe par la situation (J72 (4)) ; cela toucherait l'ODD et le code.

### P7 — Ce que dit une projection (allocation)

**1. Erreurs observées.** Fiches 1, 5, 6 et 7 : la raison prête à l'option choisie un effet (réserve, équilibre, baisse de la dette) que la projection, commune aux cinq options, contredit. Fiche 3 : réserve prêtée à G4. Fiches 5 et 6 : « études » équilibrées ou priorisées alors qu'aucun membre n'a de frais d'études (`schooling_by_member` vide, `schooling` = 1).

**2. Cause probable, vérifiée sur le prompt.** La consigne dit que des options aux projections identiques n'en ont qu'une, mais pas ce que cela implique : ces options donnent les mêmes valeurs. `reserve_months` est décrit comme « réserves en mois de dépense », sans lien avec la réserve d'épargne de la structure. Dans le monde (`world/projection.py`), c'est la trésorerie restante plus les actifs, réserve versée comprise, rapportés à `reference_spending`. `schooling` vaut 1 quand aucun frais n'est demandé (`_schooling`), sans que la consigne le dise : un « 1 » partout peut se lire comme des études payées.

**3. Correction proposée.**

- Emplacement : consigne de l'allocation, fin du premier paragraphe.

  Avant :

  ```text
  `projections` donne la projection de chaque option, mois par mois, du mois en cours à la fin de votre horizon (`months`) ; des options dont les projections sont identiques n'en ont qu'une, avec la liste de ces options (`options`). Chaque mois donne la part de la demande vitale servie à chaque membre (`vital`), part des frais d'études couverte (`schooling`, et par élève `schooling_by_member`), dette rapportée au revenu (`debt_to_income`), réserves en mois de dépense (`reserve_months`), part couverte de vos propres besoins (`head_needs`).
  ```

  Après :

  ```text
  `projections` donne la projection de chaque option, mois par mois, du mois en cours à la fin de votre horizon (`months`) : ce que la structure servirait, calculé par le monde sur l'état financier du foyer, en supposant que les demandes et le revenu restent ceux de ce mois. Des options dont les projections sont identiques n'en ont qu'une, avec la liste de ces options (`options`) : selon la projection, ces options donnent les mêmes valeurs sur tout l'horizon. Chaque mois donne la part de la demande vitale servie à chaque membre (`vital`), la part des frais d'études couverte (`schooling`, et par élève `schooling_by_member` ; `schooling` vaut 1 et `schooling_by_member` est vide quand aucun membre n'a de frais d'études), la dette rapportée au revenu (`debt_to_income`), la trésorerie restante et les actifs, réserve d'épargne comprise, en mois de dépense de référence (`reserve_months`), et la part couverte de vos propres besoins (`head_needs`).
  ```

Surcoût : +409 caractères, environ 100 jetons.

**4. Neutralité.** Le texte décrit le calcul (`world/projection.py` : mêmes demandes et même revenu chaque mois) et la définition de trois grandeurs. Il vaut pour toutes les options.

**5. Ce que le texte ne couvre pas.** La comparaison des chiffres d'un mois à l'autre reste au modèle (par exemple la hausse de `debt_to_income`, fiche 7). Effet à mesurer.

**6. Hors gabarit.** Rapprocher chaque projection de la structure de ses options dans la situation montrée (disposition du JSON) : code de `inference/prompts.py` et ODD SM18. Non chiffré.

### P8 — Ce que règle `priority`, et quand (allocation)

**1. Erreurs observées.**
- Fiche 2 (pas 1, `G6/proportional`) : « équilibre également les besoins vitaux des membres du foyer de manière proportionnelle ».
- Fiche 8 (pas 217, `G6/eldest_first`) : « en priorisant les besoins des plus âgés ». Aucun élève : `schooling_by_member` est vide.
- Fiche 9 (pas 53, `G6/eldest_first`) : « prioriser les besoins des plus âgés ». Un seul élève (`h0000-p2`).

**2. Cause probable, vérifiée sur le prompt.** La consigne dit déjà (J94 (2) (ii)) que `priority` ne règle que l'ordre de paiement des frais d'études. Les causes restantes ne sont pas dans ce texte :
- l'identifiant de l'option (`G6/eldest_first`, fixé dans `config/household.yaml`) porte « eldest_first » sans le mot « études », et la liste ne montre que des identifiants ;
- l'allocation n'a pas de glossaire : `_glossary` ne rend rien pour ce domaine, dont les options ne sont pas fixes (`OPTIONS_OF[ALLOCATION]` vide, `config/inference.py`) ;
- la phrase sur `priority` est à environ 8 600 caractères de la liste (fiches 1 et 8), 23 500 dans la fiche 2.

La consigne ne dit pas non plus que `priority` est sans effet sans élève ou avec un seul : c'est le cas des fiches 6, 8 et 9.

**3. Correction proposée.**

- Emplacement : consigne de l'allocation, fin du deuxième paragraphe.

  Avant :

  ```text
  Elle ne touche ni l'alimentation, ni la santé, ni les autres besoins des membres.
  ```

  Après :

  ```text
  Elle ne touche ni l'alimentation, ni la santé, ni les autres besoins des membres. Dans l'identifiant d'une option, ce qui suit la barre oblique, s'il y en a une, est sa `priority`. `priority` n'a d'effet que si au moins deux élèves figurent dans `schooling_by_member`.
  ```

Surcoût : +187 caractères, environ 46 jetons.

**4. Neutralité.** Le texte décrit la forme des identifiants et une condition mécanique de l'effet de `priority`. Il ne dit aucune priorité préférable. « Ce qui suit la barre oblique » vaut pour les 14 identifiants de `household.allocation.reference_options` (vérifié) : la proposition dépend de cette convention. Un test qui la garde serait du code (hors gabarit).

**5. Ce que le texte ne couvre pas.** La distance entre la consigne et la liste ne change pas (P9). Effet à mesurer.

**6. Hors gabarit.** P9.

### P9 — Sens de chaque option d'allocation écrit dans la consigne (allocation) — hors gabarit

**1. Erreurs observées.** Fiches 2, 8, 9 (portée de `priority`), 3 (réserve prêtée à G4), 4 (réserve prêtée à G3).

**2. Cause.** Ce n'est pas le texte : les options d'allocation n'ont pas de glossaire (code), et leur sens est à reconstituer dans `outlooks`, loin de la liste.

**3. Correction proposée (hors gabarit).** Composer le sens de chaque option présentée à partir de sa structure : un texte par valeur de champ dans `config/prompts/gabarits.yaml` (par exemple « par paliers », « études dans leur palier, les plus âgés d'abord, sans emprunt », « réserve d'épargne »), assemblés dans l'ordre montré par `inference/prompts.py` dans la phrase « Les options : … » déjà utilisée par les autres domaines. Cela touche la validation des gabarits (`config/inference.py`), le constructeur, l'ODD (SM18, bloc D) et les tests. Aucun texte de prompt n'irait dans `src/` (règle dure 3) : le code choisit et assemble, les textes restent dans la configuration.

**4. Neutralité.** Même description pour toutes les options, tirée de leurs champs.

**5. Ce que le texte ne couvre pas.** La différence entre la structure et son résultat (P6, P7). Effet à mesurer.

**6. Asymétrie.** Présentation propre à `LLMMind`, tirée de la situation : à déclarer dans M2.

### P10 — Les trois `health` de la situation des soins (soins)

**1. Erreur observée.** Fiche 51 (`h0000-p5`, pas 176) : « Le malade a une santé très faible (0.12) ». Sa santé actuelle (`menu.health`) vaut 0,149 ; 0,12 est sa santé projetée avec `postpone`.

**2. Cause probable, vérifiée sur le prompt.** Le menu des soins a trois clés `health` de sens différents : la santé actuelle (`menu.health`), la santé projetée de chaque option (`menu.entries[].health`) et la dépense de santé de chaque option (`menu.entries[].demand.amounts.health`), plus celle du délibérant (`percept.health`). La consigne les nomme toutes deux `health` (« sa santé (`health`, de 0 à 1) », « sa santé projetée au mois suivant (`health`) »), sans chemin. Disposition du JSON : avec les clés triées, `entries` (projections) précède `health` (santé actuelle) dans `menu`.

**3. Correction proposée.**

- Emplacement : consigne des soins, variantes `self` et `other` (deux occurrences).

  Avant :

  ```text
  sa santé (`health`, de 0 à 1), la gravité
  ```

  Après :

  ```text
  sa santé actuelle (`menu.health`, de 0 à 1), la gravité
  ```
- Emplacement : consigne des soins, variantes `self` et `other` (deux occurrences).

  Avant :

  ```text
  sa demande du mois (montants par poste et part vitale) et sa santé projetée au mois suivant (`health`).
  ```

  Après :

  ```text
  sa demande du mois (`demand` : montants par poste, dont sa dépense de santé `amounts.health`, et part vitale) et sa santé projetée au mois suivant (le `health` de l'option, distinct de `menu.health`).
  ```

Surcoût : +111 caractères, environ 27 jetons.

**4. Neutralité.** Le texte désigne les champs sans en commenter les valeurs.

**5. Ce que le texte ne couvre pas.** Une valeur recopiée de travers reste possible ; la disposition du JSON ne change pas. Renommer les clés dans la situation montrée serait hors gabarit (`inference/prompts.py`). Effet à mesurer.

**6. Hors gabarit.** Renommage dans la situation montrée, ou P12.

### P11 — Ce que dit la santé projetée d'une option (soins)

**1. Erreurs observées.**
- Fiche 42 (`h0000-p5`, pas 67) : « sa santé projetée est encore modérée si on reporte les soins ». Avec `postpone`, elle vaut 0,242, contre 0,486 avec `seek` ; la santé actuelle est 0,266, la santé de référence 1.
- Fiche 45 (`h0000-p5`, pas 95) : « peuvent être reportés sans risque immédiat ». Avec `postpone`, la santé passe de 0,358 à 0,327, contre 0,550 avec `seek`.
- Fiche 53 (`h0000-p5`, pas 125) : « reportés sans risque immédiat ». De 0,347 à 0,336 avec `postpone`, contre 0,543 avec `seek` ; marque limite.

**2. Cause probable, vérifiée sur le prompt.** La consigne donne la santé projetée de chaque option, sans dire qu'elle se lit par rapport à la santé actuelle ni comment elle est calculée. Dans le monde, c'est un mois de SM3 depuis la santé perçue : malade soigné pour `seek`, non soigné pour `postpone` (`world/health.py`, `care_menu`). Le modèle s'appuie sur la gravité (« faible », « modérée ») et sur le statut d'activité `too_young`, lu comme un critère d'urgence. Ces appuis viennent en partie de ses connaissances générales, non du texte. « Modérée » est un jugement que la consigne ne peut pas régler.

**3. Correction proposée.**

- Ajout, consigne des soins, variante `self`, fin du deuxième paragraphe, après « `household_size` est le nombre de membres du foyer. » :

  ```text
  Pour chaque option, l'écart entre la santé projetée du malade et sa santé actuelle (`menu.health`) est le changement de santé que la projection prévoit en un mois : `seek` le suppose soigné, `postpone` non soigné.
  ```
- Même ajout, consigne des soins, variante `other`, au même endroit.

Surcoût : +214 caractères, environ 53 jetons.

**4. Neutralité.** Le texte décrit la lecture et l'hypothèse de calcul de la projection, pour les deux options. Il ne dit pas qu'une baisse doit être évitée ni qu'un report est risqué.

**5. Ce que le texte ne couvre pas.** Les jugements de grandeur (« faible », « modérée », « sans risque ») restent au modèle ; le statut d'activité n'est pas commenté. La projection omet la guérison spontanée et la malnutrition (`projected_health`), ce que le texte ne dit pas. Effet à mesurer.

**6. Hors gabarit.** P12.

### P12 — Écart de santé de chaque option dans la situation montrée (soins) — hors gabarit

**1. Erreurs observées.** Fiches 42, 45, 53 (P11) et 51 (P10).

**2. Cause.** En partie un calcul laissé au modèle (soustraire la santé actuelle de chaque santé projetée), en partie la disposition du JSON.

**3. Correction proposée (hors gabarit).** Ajouter à chaque option de `menu.entries` un champ `health_change`, égal à sa santé projetée moins `menu.health`, comme `income_change` (J98 (4)), et le décrire dans la consigne. Cela touche le code (`inference/prompts.py`, `_shown`), l'ODD (SM18, « Situation montrée ») et les tests ; la situation remise aux esprits ne change pas.

**4. Neutralité.** Une différence de deux valeurs déjà montrées, pour les deux options.

**5. Ce que le texte ne couvre pas.** Les jugements de grandeur. Effet à mesurer.

**6. Asymétrie.** Présentation propre à `LLMMind` : à déclarer dans M2.

### P13 — Une décision de soins n'est pas un soin reçu (soins)

**1. Erreurs observées.**
- Fiche 43 (soins pour soi, pas 110) : « Le malade a déjà été soigné une fois ».
- Fiche 54 (soins pour soi, pas 196) : « Le malade a déjà été soigné le mois dernier ».

La situation porte la dernière décision (`seek`, par la phrase du statu quo et `plan`) et `ration_ratio` = 0. Aucun soin reçu n'y figure.

**2. Cause probable, vérifiée sur le prompt.** Le sens de `seek` (« faire soigner le malade, avec la dépense de santé que montre sa demande ») et la phrase du statu quo (« votre dernière décision de soins pour ce malade ») laissent croire qu'une décision `seek` vaut un soin reçu. Dans le monde, le malade n'est soigné que si sa dépense de santé du mois est servie en entier (`world/health.py`, `is_treated` ; ODD v2 SM6.1 : « ce qui dépend de l'allocation du chef »). La phrase du statu quo est en cause en partie : elle est gardée (J106 (5)) ; voir P13v.

**3. Correction proposée.**

- Ajout, consigne des soins, variante `self`, fin du deuxième paragraphe, après « `household_size` est le nombre de membres du foyer. » :

  ```text
  Le malade n'est soigné que si l'allocation du foyer sert en entier sa dépense de santé ; la situation ne porte pas ses soins passés : `ration_ratio` dit seulement quelle part de sa demande a été servie le mois dernier.
  ```
- Même ajout, consigne des soins, variante `other`, au même endroit.

Surcoût : +219 caractères, environ 54 jetons.

**4. Neutralité.** Le texte dit la condition du monde et l'absence d'une donnée. Il vaut quelle que soit l'option et ne qualifie pas le statu quo. Point à arbitrer : règle du monde transmise par le gabarit (section 0). C'est un fait du monde ; son effet sur les choix est à mesurer.

**5. Ce que le texte ne couvre pas.** Si la phrase du statu quo pèse plus que la consigne, cette proposition n'y touche pas. Effet à mesurer, en même temps que la mesure de l'étiquette en phase 6 (J106 (5)).

**6. Hors gabarit.** Rien.

**P13v — variante qui touche l'étiquette du statu quo : en conflit avec J106 (5), à l'auteur.** Elle n'est proposée que pour que l'auteur voie l'alternative. Elle change la phrase du statu quo des soins, que J106 (5) garde jusqu'à la mesure de la phase 6.

- Emplacement : `status_quo.one.care` (touche l'étiquette du statu quo).

  Avant :

  ```text
  care: "L'option {labels} est votre dernière décision de soins pour ce malade."
  ```

  Après :

  ```text
  care: "L'option {labels} est votre dernière décision de soins pour ce malade, qu'il ait été soigné ou non."
  ```

Surcoût : +29 caractères, environ 7 jetons.

### P14 — Le menu ne chiffre que le revenu (usage du temps)

**1. Erreurs observées.**
- Fiche 33 (pas 64, `rest` choisi) : « Ne pas travailler (rest) permet de conserver les ressources pour couvrir les besoins du foyer sans augmenter la charge financière ». `rest` a `income_change` = −13 505,84, et aucune dépense n'est attachée au travail.
- Fiche 40 (pas 203, `inactive` gardé) : « maintenir l'inaction pour éviter d'aggraver la situation financière ». `search` a un revenu de 0,00 comme `inactive`, sans coût ; marque limite.

**2. Cause probable, vérifiée sur le prompt.** Le menu ne donne que des revenus. Dans le monde, le revenu du travail est `w × heures × wc` (`world/environment.py`, `labour_income`) et aucune option n'a de coût. Le prompt ne le dit pas, et le modèle prête au travail ou à la recherche un coût qui vient de ses connaissances générales.

**3. Correction proposée.**

- Emplacement : consigne de l'usage du temps, fin du deuxième paragraphe.

  Avant :

  ```text
  `reference_health`, la santé de référence à votre âge.
  ```

  Après :

  ```text
  `reference_health`, la santé de référence à votre âge. Le menu ne chiffre que le revenu du travail de chaque option ; aucune option n'entraîne de dépense ce mois-ci.
  ```

Surcoût : +111 caractères, environ 27 jetons.

**4. Neutralité.** Le texte décrit le contenu du menu et l'absence de dépense ce mois-ci, pour toutes les options. « Ce mois-ci » est exact pour tous les statuts : un abandon des études met fin à l'inscription, mais la demande d'éducation du mois est encore servie (ODD v2 SM6.2). Point à arbitrer : règle du monde transmise par le gabarit (section 0).

**5. Ce que le texte ne couvre pas.** Les effets non chiffrés restent absents : la chance de trouver un emploi en cherchant (`p_find`), l'arrêt des frais après un abandon les mois suivants. Le modèle peut continuer d'invoquer la santé (constat annexe A3). Effet à mesurer.

**6. Hors gabarit.** Voir constat annexe A3 (santé projetée par option, chance de trouver un emploi), qui porterait ces effets dans la situation des deux esprits.

### P15 — La capacité de travail des revenus, et ce que ne dit pas `income_change` (usage du temps)

**1. Erreur observée.** Fiche 38 (pas 20, `full` → `reduced`) : « Le revenu actuel est déjà en baisse par rapport au budget du foyer » (aucune évolution n'est donnée) ; « Travailler à temps réduit permet de maintenir un revenu suffisant » (28 368,47 contre `household_requirements` 289 266,25).

**2. Cause probable, vérifiée sur le prompt.** La situation ne donne aucun historique du revenu. Le « en baisse » peut venir d'une lecture des `income_change` négatifs (`reduced`, `rest`) comme une évolution, ou d'une inférence à partir d'une capacité de travail sous 1. La situation montre deux capacités de travail sous des descriptions presque identiques : `menu.work_capacity` (0,749), celle d'après la mise à jour de la santé, qui sert au calcul des revenus du menu (`world/environment.py`, `TimeUseMenu`), et `percept.work_capacity` (0,773), perçue avant cette mise à jour. « Suffisant » est une erreur de comparaison, non de texte.

**3. Correction proposée.**

- Emplacement : consigne de l'usage du temps, deuxième paragraphe.

  Avant :

  ```text
  votre option actuelle (`current`) et son revenu (`current_income`) ; votre capacité de travail (`work_capacity`).
  ```

  Après :

  ```text
  votre option actuelle (`current`) et son revenu (`current_income`) ; votre capacité de travail de ce mois-ci (`work_capacity`), avec laquelle ces revenus sont calculés : elle suit la mise à jour de votre santé et peut différer de celle de `percept`, perçue avant. `income_change` porte sur ce mois-ci : la situation ne donne pas l'évolution de votre revenu d'un mois à l'autre.
  ```

Surcoût : +264 caractères, environ 65 jetons.

**4. Neutralité.** Le texte dit d'où viennent les revenus et ce que la situation ne contient pas, pour toutes les options.

**5. Ce que le texte ne couvre pas.** La comparaison d'un revenu aux besoins du foyer (« suffisant »). Effet à mesurer.

**6. Hors gabarit.** Rien.

### P16 — Échelle de `coverage` (inscription)

**1. Erreur observée.** Fiche 20 (`h0000-p3`, pas 8) : « les frais sont entièrement couverts par l'allocation ». `coverage` vaut 0 pour les trois membres concernés, pour des frais de 5 045 chacun.

**2. Cause probable, vérifiée sur le prompt.** La consigne dit « la part de ces frais que l'allocation du mois couvrirait (`coverage`) », sans échelle ni bornes, et le JSON écrit 0 comme un entier. Cause incertaine : dans les autres fiches d'inscription relues (15, 16, 18, 22, 24), la valeur 0 est lue correctement.

**3. Correction proposée.**

- Emplacement : consigne de l'inscription, deuxième paragraphe.

  Avant :

  ```text
  et la part de ces frais que l'allocation du mois couvrirait (`coverage`).
  ```

  Après :

  ```text
  et la part de ces frais que l'allocation du mois couvrirait (`coverage`, de 0 à 1 : 0 si elle n'en couvrirait rien, 1 si elle les couvrirait en entier).
  ```

Surcoût : +79 caractères, environ 19 jetons.

**4. Neutralité.** L'échelle et ses bornes, comme pour les autres parts. Rien sur les options.

**5. Ce que le texte ne couvre pas.** Une inversion ponctuelle sans cause textuelle. L'hypothèse de calcul de `coverage` (toute la fratrie inscrite) n'est pas dite (constat annexe A5). Effet à mesurer.

**6. Hors gabarit.** Rien.

## 3. Constats annexes, hors des 21 marques

Relevés en vérifiant les causes. Aucune proposition n'est faite ici : l'auteur dit s'il faut en écrire.

- **A1. Perception des membres de moins de 18 ans (phase 4).** La phase 4 met sur `LLMMind` la mère, l'aîné, l'adolescent et l'enfant (feuille de route). Pour eux, `budget` est nul avant 18 ans, `budget_tight` (signal « serré » de 12 à 17 ans) prend une valeur, et `household_debt` peut être nul (`world/perception.py`). La perception ne décrit que `budget`, et ni `budget_tight` ni le sens d'une valeur nulle. P1 reste exacte pour qui perçoit le budget, mais n'en dit rien.
- **A2. Champ `presented`.** Il porte la liste et le statu quo dans le JSON et n'est décrit nulle part. Le décrire touche la présentation du statu quo : à l'auteur (J106 (5)).
- **A3. Santé et heures de travail.** Dans le monde, la santé ne dépend pas des heures (v1.0 SM6, amendement J79 ; SM3). Plusieurs raisons de l'usage du temps invoquent pourtant la santé à préserver, le surmenage ou la récupération (fiches 28, 29, 32, 37, 38, 39), sans que les lecteurs l'aient marqué : le menu ne donne pas de santé par option, donc rien ne contredit ces raisons. Hors gabarit, la santé projetée de chaque option (la même pour toutes) et la chance de trouver un emploi en cherchant pourraient être ajoutées au menu, côté monde, pour les deux esprits. Ce serait un contenu nouveau de la situation, à passer par l'ODD et le code.
- **A4. `debt_to_income`.** Son dénominateur est de 12 mois de revenu mis en commun (`household.allocation.debt_income_months`), alors que la consigne dit « dette rapportée au revenu ». L'écrire en toutes lettres recopierait un nombre de la configuration dans un texte de prompt. Hors gabarit, le dénominateur pourrait passer dans `conditions`.
- **A5. `coverage` suppose toute la fratrie inscrite** (SM13, ⚑ J87 (b)) : la consigne de l'inscription ne le dit pas.

## 4. Mesure proposée (critères à déclarer par l'auteur avant le run de la phase 4, J106 (6))

- **Grille** : celle de la relecture de la phase 3, sans changement (`lecture/consigne_lecteurs.md`), pour que les marques gardent le même sens.
- **Comptes** : pour chaque proposition retenue, le nombre de marques « fait faux ou absent » dont la justification relève de son type, en n sur N par domaine et par strate. Compter aussi les faits faux qui citeraient de travers le texte ajouté (ordre des paiements, condition des soins), et la marque « ordre ou statu quo invoqué », pour voir les effets de bord.
- **Exclusions** : aucun seuil fixé ici ; jamais l'accord avec le témoin ; aucun pattern (règle dure 11).
- **Limite** : la phase 4 change aussi le foyer décidé par `LLMMind` (six esprits, négociation) et la trajectoire. Un écart de comptes avec la phase 3 ne s'attribue donc pas aux seuls gabarits. Une comparaison contrôlée (mêmes situations, anciens et nouveaux gabarits) relèverait du banc de situations de la phase 6 (J106 (5)) ; un run de contrôle avant la phase 4 a été écarté par l'auteur (J106 (6)).

## 5. Pour chaque proposition retenue

Mettre à jour l'ODD v2, SM18 (bloc D, paragraphe qui résume les consignes ; « Situation montrée » pour P5, P9, P12) dans le même commit ; inscrire les choix de l'auteur au journal des décisions ; lancer la suite de tests (les tests de `tests/unit/test_inference_prompts.py` chargent les gabarits réels) ; à la phase 9, recopier les textes gelés dans l'Annexe E. Faire relire par `architecte-gardien` (règle dure 3 : aucun texte dans `src/`) et par `redacteur-odd`.
