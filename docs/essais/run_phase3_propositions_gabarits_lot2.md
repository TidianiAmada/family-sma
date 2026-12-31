# Lot 2 — textes exacts de P5, P12, P9 et A1 (J106 (6))

> Second lot de propositions, rédigé le 2026-12-31 par `modelisateur-cognitif` (Claude, Opus 5.5), à la demande de la session principale, après les choix de l'auteur sur le premier lot (`run_phase3_propositions_gabarits.md`). **Choix de l'auteur (2026-12-31, J107 (4))** : P5 en version avec les frais d'études, P12, P9, A1 et A1e retenus. Après la revue d'`architecte-gardien`, l'auteur a retouché deux textes (J107 (5)) : la phrase de P5 dit « leur somme (`total`), le total de votre demande du mois si vous retenez ce niveau pour les deux postes » ; celle de P12 dit « sa santé perçue en début de mois (`menu.health`) » au lieu de « sa santé actuelle ». Après la revue du code, l'auteur a retouché deux autres textes (J107 (5)) : ceux de `borrow` nomment les actifs (« actifs puis emprunt au besoin pour ces frais », « sans actifs ni emprunt pour ces frais »), et `budget_tight` « était » sous un seuil le mois dernier, au lieu de « est restée ». Les revues du code (`relecteur-code`, `architecte-gardien`) ont relevé une inexactitude de P9 : l'ordre des morceaux n'est celui des paiements que si les frais d'études ont leur palier ; avec le reste des demandes (`in_remainder`), ils sont payés après la réserve d'épargne, ce que dit la consigne de l'allocation. Aucune option de référence ne combine `in_remainder` et une réserve (G2 est sans réserve) ; le code, l'ODD et J107 parlent donc de l'ordre des champs. Les scripts de contrôle et les rendus cités (`D:/claude_tmp/j106/`) sont des fichiers de travail, hors dépôt. Ce document garde le texte des propositions tel qu'il a été soumis ; les textes en vigueur sont ceux de `config/prompts/gabarits.yaml`.

## 0. Base, contrôle, conventions

**Base des « avant ».** Le gabarit tel qu'il sera après les propositions retenues du premier lot : copie hors dépôt `D:/claude_tmp/j106/gabarits_propose_tout.yaml` (P1 à P16 de gabarit, P6 longue, sans P13v, qui ne touche aucun des passages repris ici). Si un texte retenu a été retouché en l'appliquant, l'« avant » ci-dessous est à ajuster d'autant.

**Contrôle** (`D:/claude_tmp/j106/lot2.py`, sortie `lot2_report.txt`) :
- chaque « avant » figure dans la base le nombre de fois indiqué ;
- P5, P12 et A1, seules puis ensemble, donnent un gabarit que le schéma actuel (`PromptTemplates`) accepte ;
- P9 est refusée par le schéma actuel, comme attendu (`extra_forbidden` sur `glossary.structure`) : elle demande l'extension du schéma décrite en P9. Avec un schéma étendu écrit hors dépôt sur ce modèle, le gabarit complet est accepté (copie combinée : `D:/claude_tmp/j106/gabarits_propose_lot2.yaml`) ;
- les glossaires des 14 options de référence et des 11 situations d'allocation relues sont composés par la règle de P9 ;
- les champs ajoutés au JSON montré (P5, P12) sont calculés sur les situations des fiches 12, 25, 42, 45, 51, 53 et 54 ;
- contre la copie de travail du dépôt du 2026-12-31, où le premier lot est déjà appliqué (lecture seule, `D:/claude_tmp/j106/lot2_check_repo.py`) : chaque « avant » s'y trouve le même nombre de fois, et le gabarit modifié par P5, P12, A1 et A1e est accepté par `PromptTemplates`, dans les deux versions de P5.

**Surcoût.** Estimation, non mesure : 0,246 jeton par caractère de prose et 0,506 par caractère de JSON (ajustement sur les appels du run de la phase 3 hors allocation ; voir le premier lot). À vérifier avec le tokenizer de Qwen3-8B.

**Neutralité.** Même critère qu'au premier lot : décrire des données ou la règle qui les calcule, pour toutes les options, sans qualificatif de prudence ni de préférence, sans parler de l'ordre ni du statu quo, sans pattern ni accord avec le témoin. Aucun nombre de la configuration n'est recopié dans un texte. Aucun effet n'est prédit (règle dure 12) : tout est « à mesurer ».

**Asymétrie de présentation (M2).** P5, P12 et P9 ajoutent à ce que voit `LLMMind` des valeurs ou des descriptions tirées de la situation, sans fait nouveau, comme `income_change` (J98 (4)). Le témoin reçoit la même situation et ne voit pas ces ajouts. C'est à déclarer dans M2.

## 1. P5 — Total de chaque niveau de demande (hors gabarit, et consigne)

**Champ ajouté au JSON montré.**
- Nom et place : `total`, dans chaque niveau de `menu.amounts` (`menu.amounts.sub.total`, etc.). Avec les clés triées, il vient après les postes (`education`, `food`, `health`, `other`).
- Valeur : la somme des montants du niveau, postes présents compris, donc les frais d'études d'un inscrit aussi.
- Écriture : comme `income_change`, en texte, au centime (`money_text(q(…))`), en sommant les montants décimaux sans passer par un flottant.
- Construction : la situation montrée seulement (`inference/prompts.py`, `_shown`, cas de la demande). Le constructeur refuse un `total` déjà présent, comme pour les autres champs ajoutés. La situation remise aux esprits ne change pas.

Exemple, fiche 12 (pas 191) :

```text
"amounts":{"asp":{"food":"40320.00","health":"6000.00","other":"17280.00","total":"63600.00"},"norm":{"food":"33600.00","health":"6000.00","other":"14400.00","total":"54000.00"},"sub":{"food":"20160.00","health":"6000.00","other":"8640.00","total":"34800.00"}}
```

**Consigne de la demande, deux versions.**

Version simple (avant = le texte de P4 retenu) :

- Emplacement : consigne de la demande, deuxième paragraphe.

  Avant :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, santé comprise, dont la somme est le total de votre demande du mois, et `menu.factors` le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer.
  ```

  Après :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, santé comprise, et leur somme, le total de votre demande du mois (`total`) ; `menu.factors` donne le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer.
  ```

Version avec les frais d'études, à prendre si A1e est retenue (même « avant ») :

- Emplacement : consigne de la demande, deuxième paragraphe.

  Avant :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, santé comprise, dont la somme est le total de votre demande du mois, et `menu.factors` le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer.
  ```

  Après :

  ```text
  Dans la situation, `menu.amounts` donne, pour chaque niveau, les montants demandés par poste, santé et, si vous êtes inscrit, frais d'études (`education`) compris, et leur somme, le total de votre demande du mois (`total`) ; `menu.factors` donne le niveau rapporté au niveau normal ; `household_size` est le nombre de membres du foyer.
  ```

**Surcoût par prompt de demande.** Consigne : +11 caractères, environ 3 jetons ; version avec les frais d'études : +65 caractères, environ 16 jetons. JSON : +57 caractères pour trois niveaux, environ 29 jetons. En tout, environ 32 jetons (45 avec les frais d'études).

**Neutralité.** C'est une somme de montants déjà montrés, pour chaque niveau. Le texte ne compare aucun total au budget.

**À mesurer.**
- Les marques « niveau dit dans les moyens alors que ses montants dépassent le budget », comme dans les fiches 12 et 25.
- Si `total` est lu comme un poste de plus.

**Hors gabarit.**
- Code : `inference/prompts.py`.
- ODD : SM18, « Situation montrée », qui ajoute ce troisième changement aux deux existants.
- Tests : `tests/unit/test_inference_prompts.py` (somme au centime, refus d'un champ déjà présent, inscrit avec `education`).

## 2. P12 — Écart de santé de chaque option des soins (hors gabarit, et consigne)

**Champ ajouté au JSON montré.**
- Nom et place : `health_change`, dans chaque option de `menu.entries`. Avec les clés triées, il vient juste après `health`.
- Valeur : santé projetée de l'option moins `menu.health`. Elle est négative quand la santé baisse et reste entre −1 et 1, puisque les deux santés sont entre 0 et 1.
- Écriture : flottant non arrondi, écrit comme les autres santés de la situation : écriture la plus courte qui redonne la valeur, et un entier si la valeur est entière (règle de `minds/situation_json.py`, `_number`).

Pourquoi ne pas arrondir :
- les santés du JSON ne le sont pas ;
- un arrondi demanderait un nombre de décimales, paramètre à mettre en configuration (règle dure 3) ;
- l'écart arrondi ne serait plus exactement la différence des deux valeurs montrées.

Note d'implémentation : `inference/` ne peut pas importer `minds/` (contrat C23). La règle d'écriture des flottants doit donc passer dans `core/`, ou être reprise par le constructeur. Sinon `json.dumps` écrirait `0.0` là où la situation écrit `0`, par exemple pour un malade dont la santé est déjà à 0 et qui reporte. Le calcul est déterministe, donc le rejeu reste identique au bit près.

Exemples (santé actuelle, puis santé projetée et écart de chaque option) :

```text
fiche 42 : menu.health 0.26607862272410215 ; seek 0.4862550359068715 (health_change 0.22017641318276937) ; postpone 0.24220344364899593 (health_change -0.023875179075106223)
fiche 45 : menu.health 0.35766338660685437 ; seek 0.550364370624798 (health_change 0.19270098401794367) ; postpone 0.3270527303008208 (health_change -0.030610656306033546)
fiche 51 : menu.health 0.1489095631914075 ; postpone 0.12161312893553826 (health_change -0.027296434255869237) ; seek 0.4042366942339852 (health_change 0.25532713104257776)
fiche 53 : menu.health 0.34714824456616805 ; seek 0.5430037711963176 (health_change 0.19585552663014955) ; postpone 0.33600057365263664 (health_change -0.011147670913531416)
fiche 54 : menu.health 0.056697759886940105 ; seek 0.296438431920858 (health_change 0.2397406720339179) ; postpone 0.034436582789490494 (health_change -0.02226117709744961)
```

**Consigne des soins, variantes `self` et `other`.** La phrase de P11 retenue dit déjà ce qu'est l'écart ; la façon la plus courte de nommer le champ est de la réécrire autour de lui. P10 n'est pas touchée.

- Emplacement : consigne des soins, variantes `self` et `other`, fin du deuxième paragraphe (deux occurrences, phrase de P11).

  Avant :

  ```text
  Pour chaque option, l'écart entre la santé projetée du malade et sa santé actuelle (`menu.health`) est le changement de santé que la projection prévoit en un mois : `seek` le suppose soigné, `postpone` non soigné.
  ```

  Après :

  ```text
  Pour chaque option, `health_change` est l'écart entre la santé projetée du malade et sa santé actuelle (`menu.health`), négatif quand elle baisse : le changement de santé que la projection prévoit en un mois ; `seek` le suppose soigné, `postpone` non soigné.
  ```

**Surcoût par prompt de soins.** Consigne : +45 caractères, environ 11 jetons. JSON : +72 à +74 caractères pour deux options, environ 37 jetons. En tout, environ 48 jetons.

**Neutralité.** C'est une différence de deux valeurs déjà montrées, pour les deux options. Le texte ne qualifie aucune baisse.

**À mesurer.**
- Les marques « report dit sans risque » et « santé projetée dite modérée », comme dans les fiches 42, 45 et 53.
- Les santés citées de travers (fiche 51).
- Un écart cité avec le mauvais signe.

**Hors gabarit.**
- Code : `inference/prompts.py` et la règle d'écriture des flottants.
- ODD : SM18, « Situation montrée ».
- Tests : écart exact, écriture d'un écart nul, refus d'un champ déjà présent.

## 3. P9 — Sens de chaque option d'allocation, composé champ par champ (hors gabarit, et textes)

**Textes, sous `glossary` dans `gabarits.yaml`** (insérés après `separator: " ; "`) :

```yaml
glossary:
  sentence: "Les options : {descriptions}."
  item: "`{option}` {meaning}"
  separator: " ; "
  # Sens d'une option d'allocation, composé champ par champ de sa structure (P9).
  structure:
    separator: ", "
    tiering:
      tiers: "par paliers"
      prorata: "toutes les demandes au prorata, études comprises, sans remboursement supplémentaire ni réserve d'épargne"
    extra_repayment:
      if_true: "remboursement supplémentaire de la dette"
      if_false: "sans remboursement supplémentaire"
    placement:
      own_tier: "études dans leur palier"
      in_remainder: "études avec le reste des demandes"
    priority:
      younger_first: "frais des plus jeunes élèves d'abord"
      eldest_first: "frais des élèves les plus âgés d'abord"
      proportional: "frais des élèves au prorata"
    borrow:
      if_true: "emprunt au besoin pour ces frais"
      if_false: "sans emprunt pour ces frais"
    savings_reserve:
      if_true: "réserve d'épargne"
      if_false: "sans réserve d'épargne"
```

Pour les deux valeurs d'un booléen, les clés sont `if_true` et `if_false` : en YAML 1.1, que lit PyYAML, `true`, `false`, `yes`, `no`, `on` et `off` non quotés deviendraient des booléens. Les autres clés sont les valeurs mêmes du protocole (`tiers`, `prorata`, `own_tier`, `in_remainder`, `younger_first`, `eldest_first`, `proportional`).

**Règle d'assemblage**, écrite dans le code, qui ne contient aucun texte (règle dure 3) :
1. Une structure `prorata` (G3) prend le seul texte `tiering.prorata`. Sa structure n'a pas d'autre champ, et ce texte dit lui-même ce qu'elle n'a pas.
2. Une structure `tiers` prend, dans l'ordre des paiements de P6 longue :
   - `tiering.tiers` ;
   - le texte de `extra_repayment` (`if_true` ou `if_false`) ;
   - le texte de `education.placement` ;
   - seulement si le placement est `own_tier`, le texte de `priority` puis celui de `borrow` ;
   - le texte de `savings_reserve`.
3. Les morceaux sont joints par `structure.separator` (", "). La description devient le `{meaning}` de `glossary.item` (« `{option}` {meaning} »). Les options sont jointes par `glossary.separator` (" ; ") dans la phrase `glossary.sentence` (« Les options : {descriptions}. »), dans l'ordre montré, comme pour les autres domaines.
4. La structure de chaque option est lue dans la situation (`outlooks[].structure`, par `option_id`).

Les valeurs fausses sont dites (« sans réserve d'épargne », « sans remboursement supplémentaire ») pour toutes les options, de la même façon. C'est contre ce type d'erreur : une réserve prêtée à G4 (fiche 3) ou à G3 (fiche 4).

La règle vaut pour toute structure admise par le schéma de l'action, donc aussi pour les combinaisons hors de G1–G6 et pour la structure libre des bras B et C, dont les prompts restent refusés tant que le bras principal n'est pas choisi (J92 ⚑ (b)).

**Changement de schéma** (`config/inference.py`) :
- `GlossaryPrompts` reçoit un champ `structure` de type `StructureGlossary` ;
- `StructureGlossary` a un champ `separator` et six sous-modèles (`tiering`, `extra_repayment`, `placement`, `priority`, `borrow`, `savings_reserve`). Leurs champs sont les valeurs du protocole, ou `if_true` et `if_false` pour les booléens ; tous sont requis, et aucun autre n'est admis (`extra="forbid"`, déjà la règle de `ConfigModel`) ;
- chaque texte passe le contrôle « aucune accolade dans un texte sans emplacement » (`_plain`) ;
- un test vérifie que les champs couvrent exactement les valeurs littérales du protocole (`EducationPriority`, `placement`, `tiering`), pour qu'une nouvelle valeur échoue au chargement et non au prompt.

`_glossary` cesse de rendre une phrase vide pour l'allocation : il compose la phrase à partir des structures. `OPTIONS_OF[ALLOCATION]` reste vide, car les identifiants viennent de la configuration et non du gabarit.

**Rendu pour les 14 options de `household.allocation.reference_options`** :

```text
`G1/younger_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des plus jeunes élèves d'abord, sans emprunt pour ces frais, sans réserve d'épargne
`G1/eldest_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves les plus âgés d'abord, sans emprunt pour ces frais, sans réserve d'épargne
`G1/proportional` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves au prorata, sans emprunt pour ces frais, sans réserve d'épargne
`G2` par paliers, sans remboursement supplémentaire, études avec le reste des demandes, sans réserve d'épargne
`G3` toutes les demandes au prorata, études comprises, sans remboursement supplémentaire ni réserve d'épargne
`G4/younger_first` par paliers, remboursement supplémentaire de la dette, études dans leur palier, frais des plus jeunes élèves d'abord, sans emprunt pour ces frais, sans réserve d'épargne
`G4/eldest_first` par paliers, remboursement supplémentaire de la dette, études dans leur palier, frais des élèves les plus âgés d'abord, sans emprunt pour ces frais, sans réserve d'épargne
`G4/proportional` par paliers, remboursement supplémentaire de la dette, études dans leur palier, frais des élèves au prorata, sans emprunt pour ces frais, sans réserve d'épargne
`G5/younger_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des plus jeunes élèves d'abord, emprunt au besoin pour ces frais, sans réserve d'épargne
`G5/eldest_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves les plus âgés d'abord, emprunt au besoin pour ces frais, sans réserve d'épargne
`G5/proportional` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves au prorata, emprunt au besoin pour ces frais, sans réserve d'épargne
`G6/younger_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des plus jeunes élèves d'abord, sans emprunt pour ces frais, réserve d'épargne
`G6/eldest_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves les plus âgés d'abord, sans emprunt pour ces frais, réserve d'épargne
`G6/proportional` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves au prorata, sans emprunt pour ces frais, réserve d'épargne
```

Phrase obtenue pour la fiche 1 (cinq options présentées, dans l'ordre montré) :

```text
Les options : `G4/eldest_first` par paliers, remboursement supplémentaire de la dette, études dans leur palier, frais des élèves les plus âgés d'abord, sans emprunt pour ces frais, sans réserve d'épargne ; `G5/eldest_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves les plus âgés d'abord, emprunt au besoin pour ces frais, sans réserve d'épargne ; `G2` par paliers, sans remboursement supplémentaire, études avec le reste des demandes, sans réserve d'épargne ; `G6/eldest_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des élèves les plus âgés d'abord, sans emprunt pour ces frais, réserve d'épargne ; `G6/younger_first` par paliers, sans remboursement supplémentaire, études dans leur palier, frais des plus jeunes élèves d'abord, sans emprunt pour ces frais, réserve d'épargne.
```

**Surcoût par prompt d'allocation.** Sur les 11 situations d'allocation relues, de 776 à 937 caractères (moyenne 874), environ 215 jetons, soit à peu près 4 % du prompt moyen de l'allocation (5 104 jetons). La phrase se place, comme pour les autres domaines, entre la consigne et la perception, et donc encore loin de la liste. La rapprocher de la liste serait un autre changement, non proposé ici.

**Neutralité.**
- Chaque morceau décrit un champ de la structure, sans qualificatif ni nombre.
- Les termes sont ceux de P6 longue (« par paliers », « études dans leur palier », « remboursement supplémentaire », « réserve d'épargne »).
- Les priorités nomment les frais des élèves, ce qui est cohérent avec P8 et la consigne.
- Le même gabarit de phrase sert à toutes les options.
- L'ordre des morceaux suit l'ordre des paiements du monde, et non un ordre d'importance.

**À mesurer.**
- Les marques « propriété prêtée à l'option » : réserve, remboursement, portée de `priority` (fiches 2, 3, 4, 8, 9).
- Si les mots du glossaire, qui décrivent une structure, sont repris comme des résultats (« garantit une réserve ») : c'est ce que P6 et P7 visent.

**Hors gabarit.**
- Code : `config/inference.py`, `inference/prompts.py`.
- ODD : SM18, bloc D (le sens des options d'allocation est désormais donné, composé de leurs champs).
- Tests : chargement ; rendu des 14 options ; refus d'une valeur sans texte.

## 4. A1 — Perception des membres qui ne perçoivent pas tout (gabarit)

**Ce que dit le monde** (`world/perception.py`, `household_signals` ; seuils dans `config/profile_schedule.yaml`, `perception`, non recopiés) :

| Qui | `budget` | `budget_tight` | `household_debt` |
|---|---|---|---|
| chef de ménage, ou membre d'au moins `budget_exact_age` ans | trésorerie du foyer | vide | dette du foyer (à partir de `debt_age` ou si chef) |
| de `budget_signal_age` à `budget_exact_age` ans, hors chef | vide | vrai si la part servie des demandes, en moyenne sur les membres, est restée sous `tight_coverage_threshold` le mois dernier ; faux sinon | vide (avant `debt_age`) |
| plus jeune | vide | vide | vide |

Une valeur absente est écrite `null` dans le JSON (`minds/situation_json.py`).

Aucun autre champ de `percept` n'est vide selon l'âge.

Un champ y est absent selon le statut : le poste `education` de `requirements`, présent pour un inscrit seulement (`world/needs.py`, `requirements`). Il apparaît aussi dans `menu.amounts` de la demande. Ni la perception ni la consigne de la demande ne le décrivent ; en phase 4, l'adolescent et l'enfant inscrits le recevront. D'où A1e.

`horizon` varie aussi avec l'âge : il vaut 0 avant 3 ans, peut ne pas être entier, et vaut 12 à partir de 25 ans dans le calendrier actuel. « Le nombre de mois sur lesquels vous anticipez » reste exact ; aucun texte n'est proposé.

**A1 — texte de perception** (deux changements, à retenir ensemble) :

- Emplacement : `perception`, description du budget (texte de P1 retenu).

  Avant :

  ```text
  c'est-à-dire sa trésorerie, commune à tous ses membres,
  ```

  Après :

  ```text
  c'est-à-dire sa trésorerie, commune à tous ses membres, ou, à défaut, un signal du budget (`budget_tight`), vrai quand la part servie des demandes, en moyenne sur les membres du foyer, est restée sous un seuil le mois dernier,
  ```
- Emplacement : `perception`, dernière phrase (texte de P3 retenu).

  Avant :

  ```text
  il dit ce que vous avez décidé, non ce qui en est résulté.
  ```

  Après :

  ```text
  il dit ce que vous avez décidé, non ce qui en est résulté. Dans `percept`, une valeur vide (`null`) est une grandeur que vous ne percevez pas.
  ```

**A1e — frais d'études d'un inscrit** (perception ; la version de P5 « avec les frais d'études » en est le pendant pour la consigne de la demande) :

- Emplacement : `perception`, description de `requirements`.

  Avant :

  ```text
  autres `other`), votre bourse
  ```

  Après :

  ```text
  autres `other`, frais d'études `education` si vous êtes inscrit), votre bourse
  ```

**Surcoût, sur tous les prompts de tous les domaines.** A1 : +255 caractères, environ 63 jetons. A1e : +49 caractères, environ 12 jetons. Le texte est commun : le chef le reçoit aussi, sans qu'il le concerne. Ne le montrer qu'aux membres dont la perception a des valeurs vides serait une variante de code (hors gabarit), non proposée.

**Neutralité.** Le texte décrit le signal par sa règle, sans nombre, et dit ce que signifie une valeur vide. Il ne dit rien des options. « À défaut » décrit le cas où le budget n'est pas perçu, sans jugement.

**À mesurer, en phase 4, sur les membres de moins de 18 ans.**
- Les faits faux sur le budget, en particulier une valeur vide lue comme un budget nul (« le budget est nul »). C'est une erreur que la phrase sur `null` vise.
- Les citations du signal (`budget_tight`).
- Pour les inscrits, les frais d'études lus comme un poste.

**ODD.** SM18, bloc D (sens des champs de la perception). SM5 décrit déjà la règle du monde.

## 5. Récapitulatif

| Id | Change | Surcoût estimé par prompt | Contrôle |
|---|---|---|---|
| P5 | champ `total` par niveau de `menu.amounts` ; consigne de la demande (deux versions) | ~32 jetons (~45 avec les frais d'études) | consigne : schéma actuel ; champ : code |
| P12 | champ `health_change` par option de `menu.entries`, non arrondi ; phrase de P11 réécrite autour du champ | ~48 jetons | consigne : schéma actuel ; champ : code |
| P9 | glossaire de l'allocation composé champ par champ : 15 textes, un séparateur, une règle d'assemblage | ~215 jetons | schéma à étendre (`glossary.structure`) ; validé avec un schéma étendu hors dépôt |
| A1 | perception : `budget_tight` décrit par sa règle, valeur vide = non perçue | ~63 jetons, tous domaines | schéma actuel |
| A1e | perception (et version de P5) : frais d'études `education` d'un inscrit | ~12 jetons, tous domaines (+13 sur la demande) | schéma actuel |
