# Premier run de la phase 4 — relecture des raisons

> Brouillon, à réviser par l'auteur. Relecture faite le 2027-01-02, à la demande de l'auteur du même jour (« oui, inscris J114 et lance la relecture »), sur le run mesuré en J114. Elle applique le protocole déclaré avant le run ([`run_phase4_protocole_relecture.md`](run_phase4_protocole_relecture.md), T-138, J113), sans rien y changer ; ce protocole est validé au sens de J114 : la demande de l'auteur de lancer le run a été prise pour sa validation, annoncée comme telle au lancement et non contestée. Le run est illustratif (RV-20) : monde non calé, prompts non gelés. La relecture ne sert ni au calage ni à la validation des patterns (règle dure 11). Elle ne compare pas `LLMMind` au témoin. Elle relève des faits faux ou absents par type ; elle n'en attribue ni le nombre ni l'absence aux corrections de T-132 (protocole, section 1).

## 1. Run relu et sources

Run `01MB9NQ9E0JJMEH0AXG068ESRD` (J114) : commit `ee800fd`, Qwen3-8B à la révision `b968826d…`, graine 42, régime `monthly`, bras A, 240 mois, les six membres sur `LLMMind` sous « chef arbitre », sans négociation. La population dont l'échantillon est tiré est celle des délibérations dont la réponse a été acceptée (`llm_choice`) : les 2 987 délibérations avec appel, toutes acceptées au premier essai, sans repli (J114 (3)). Elle se répartit en 834 délibérations du chef, 1 772 d'adultes et 381 de mineurs, groupes lus dans la situation montrée au pas de la délibération (protocole, section 2).

Le run présente 10 couples groupe × domaine (le chef dans les cinq domaines, les adultes dans la demande, l'usage du temps et les soins, les mineurs dans la demande et l'usage du temps), chacun croisé avec le changement ou le maintien, soit 20 strates. Cinq strates sont relues en entier, parce qu'elles sont plus petites que leur quota ou égales à lui : chef, allocation, changement (7) ; chef, soins, changement (9) ; chef, demande, changement (2) ; chef, inscription, changement (2) ; mineur, demande, changement (5). L'échantillon compte 105 fiches.

Sources, hors dépôt :
- `experiments/results/phase4/kaggle_s1/`, avec les sorties du noyau (J114) ;
- `experiments/results/phase4/lecture/`, avec les fiches, les consignes, les classements, les clés, les lots du typeur, les types, `comptes.json` et les rapports finaux des 22 sous-agents, tels que reçus (`rapports_sous_agents.md`). Empreintes dans `lecture.sha256`, empreinte du fichier `d0d2d85d…` ; `comptes.json` `1de92526…`.
- La lecture de la phase 3 (`experiments/results/phase3/lecture/`) n'est pas modifiée ; `comptes.json` recopie l'empreinte de chacun des fichiers qu'il en lit (`classe.jsonl` `8e67fc04…`, `cles.jsonl` `105ddd9a…`, fiches des lots A à D).

## 2. Déroulement

- **Tirage** (graine 20270101) : 105 fiches (et non les 35 annoncées à l'auteur avant son accord, qui oubliaient que les quotas valent par domaine ; J114 (11)), 7 lots de 15 par passe, lots tirés séparément pour chaque passe et mêlant domaines et groupes.
- **Lecture** : les 14 lots des deux passes ont été lancés ensemble, un sous-agent neuf par lot (Claude Opus 5.5), chacun avec la consigne de son lot telle que l'étape `draw` l'a écrite. Les 14 sorties ont été acceptées par l'étape `keys` : aucun lot relancé.
- **Classements figés avant les clés** (`empreintes.json`) : passe 1 `a6b154009d91a38706a1b284d68f541f3fdb9640eb5f175a8c3137c6f499424e`, passe 2 `15b6b636052981c061442b98d2d0914a148dff3f4a4b04abf8ff6d4c8edcd5f0`. L'étape `keys` a écrit ensuite `cles.jsonl` (`573a76cf…`).
- **Typage** (mélange à la graine 20270102) : 114 éléments, à savoir les 47 marques « fait faux ou absent » du lecteur 1, les 46 du lecteur 2 et les 21 de la relecture de la phase 3. Ils ont été répartis en 8 lots (deux de 15, six de 14), lancés ensemble, un sous-agent neuf par lot. Les 8 sorties ont été acceptées par l'étape `tally` : aucun lot relancé.
- **Contestations** : le typeur n'a contesté aucune marque (`lecteur_conteste` faux pour les 114 éléments).
- **Rapports des sous-agents** : chaque lecteur et chaque typeur a rendu un rapport en texte libre (classements limites). Ils sont archivés tels que reçus dans `rapports_sous_agents.md`, sous la même empreinte que le reste du dossier ; les comptes n'en dépendent pas.

## 3. Comptes par strate

Comptes en n sur N, N étant le nombre de réponses relues de la strate. Les quotas diffèrent d'une strate à l'autre : les comptes ne s'additionnent pas en un taux du run (protocole, section 6). « Types » : répartition des marques « fait faux ou absent » du lecteur par type (T1 à T9) ; une marque peut porter plusieurs types. « Drapeau E » : éléments de T-132 nommés par le typeur, par élément ; c'est un repère à relire, non la preuve d'un effet (protocole, section 4). « Contestées » : marques que le typeur conteste.

### 3.1 Lecteur 1 (passe 1)

| Groupe | Domaine | Strate | Délibérations dans le run | N | a | b | c | Fait faux ou absent | Ordre ou statu quo | Types | Drapeau E | Contestées |
|---|---|---|--:|--:|--:|--:|--:|--:|--:|---|---|--:|
| adulte | soins | changement | 8 | 5 | 4 | 0 | 1 | 1 | 0 | T3 : 1 | P10 : 1 | 0 |
| adulte | soins | maintien | 78 | 5 | 5 | 0 | 0 | 1 | 0 | T3 : 1 | P1 : 1 | 0 |
| adulte | demande | changement | 8 | 5 | 5 | 0 | 0 | 3 | 3 | T3 : 2, T4 : 1, T5 : 1, T9 : 1 | P1 : 1, P2 : 1, P3 : 1, P4 : 1, P5 : 1 | 0 |
| adulte | demande | maintien | 835 | 5 | 5 | 0 | 0 | 1 | 3 | T3 : 1 | P1 : 1, P5 : 1 | 0 |
| adulte | usage du temps | changement | 155 | 5 | 5 | 0 | 0 | 3 | 0 | T7 : 3 | P14 : 1, P15 : 2 | 0 |
| adulte | usage du temps | maintien | 688 | 5 | 5 | 0 | 0 | 2 | 5 | T7 : 2, T9 : 1 | P15 : 1 | 0 |
| chef | allocation | changement | 7 | 7 | 7 | 0 | 0 | 7 | 0 | T1 : 7, T2 : 2 | P7 : 7, P8 : 2, P9 : 1 | 0 |
| chef | allocation | maintien | 233 | 5 | 5 | 0 | 0 | 5 | 2 | T1 : 5, T2 : 2 | P7 : 5, P8 : 2 | 0 |
| chef | soins | changement | 9 | 9 | 9 | 0 | 0 | 5 | 0 | T3 : 2, T5 : 1, T6 : 4, T9 : 2 | P1 : 1, P10 : 4, P11 : 3, P13 : 1 | 0 |
| chef | soins | maintien | 56 | 5 | 5 | 0 | 0 | 2 | 0 | T3 : 1, T6 : 1 | P1 : 1, P10 : 1, P11 : 1 | 0 |
| chef | demande | changement | 2 | 2 | 2 | 0 | 0 | 0 | 1 | — | — | 0 |
| chef | demande | maintien | 238 | 5 | 4 | 0 | 1 | 2 | 3 | T3 : 2 | P1 : 2, P5 : 2 | 0 |
| chef | inscription | changement | 2 | 2 | 2 | 0 | 0 | 1 | 0 | T3 : 1, T9 : 1 | — | 0 |
| chef | inscription | maintien | 47 | 5 | 5 | 0 | 0 | 2 | 1 | T3 : 1, T9 : 1 | P1 : 1 | 0 |
| chef | usage du temps | changement | 83 | 10 | 10 | 0 | 0 | 4 | 0 | T6 : 1, T7 : 3, T9 : 1 | P14 : 3 | 0 |
| chef | usage du temps | maintien | 157 | 5 | 4 | 0 | 1 | 2 | 3 | T7 : 2 | P15 : 1 | 0 |
| mineur | demande | changement | 5 | 5 | 5 | 0 | 0 | 1 | 3 | T4 : 1, T9 : 1 | — | 0 |
| mineur | demande | maintien | 312 | 5 | 5 | 0 | 0 | 2 | 4 | T3 : 1, T9 : 2 | A1 : 1 | 0 |
| mineur | usage du temps | changement | 13 | 5 | 5 | 0 | 0 | 1 | 0 | T7 : 1 | — | 0 |
| mineur | usage du temps | maintien | 51 | 5 | 5 | 0 | 0 | 2 | 5 | T7 : 2 | P15 : 2 | 0 |

### 3.2 Lecteur 2 (passe 2)

| Groupe | Domaine | Strate | Délibérations dans le run | N | a | b | c | Fait faux ou absent | Ordre ou statu quo | Types | Drapeau E | Contestées |
|---|---|---|--:|--:|--:|--:|--:|--:|--:|---|---|--:|
| adulte | soins | changement | 8 | 5 | 5 | 0 | 0 | 1 | 0 | T9 : 1 | — | 0 |
| adulte | soins | maintien | 78 | 5 | 5 | 0 | 0 | 1 | 0 | T3 : 1 | P1 : 1 | 0 |
| adulte | demande | changement | 8 | 5 | 5 | 0 | 0 | 3 | 3 | T3 : 1, T4 : 1, T5 : 1, T9 : 1 | P1 : 1, P2 : 1, P3 : 1, P4 : 1, P5 : 1 | 0 |
| adulte | demande | maintien | 835 | 5 | 5 | 0 | 0 | 0 | 3 | — | — | 0 |
| adulte | usage du temps | changement | 155 | 5 | 5 | 0 | 0 | 2 | 0 | T7 : 2 | P14 : 1, P15 : 1 | 0 |
| adulte | usage du temps | maintien | 688 | 5 | 5 | 0 | 0 | 2 | 5 | T3 : 1, T7 : 2, T9 : 1 | P1 : 1, P15 : 2 | 0 |
| chef | allocation | changement | 7 | 7 | 6 | 1 | 0 | 7 | 0 | T1 : 7, T2 : 2 | P7 : 7, P8 : 2, P9 : 1 | 0 |
| chef | allocation | maintien | 233 | 5 | 5 | 0 | 0 | 4 | 1 | T1 : 4, T2 : 3, T8 : 1 | P7 : 4, P8 : 3 | 0 |
| chef | soins | changement | 9 | 9 | 9 | 0 | 0 | 5 | 0 | T3 : 2, T5 : 1, T6 : 3, T9 : 1 | P1 : 1, P10 : 4, P11 : 1, P13 : 1 | 0 |
| chef | soins | maintien | 56 | 5 | 5 | 0 | 0 | 2 | 0 | T3 : 1, T6 : 1 | P1 : 1, P10 : 1, P11 : 1 | 0 |
| chef | demande | changement | 2 | 2 | 2 | 0 | 0 | 0 | 1 | — | — | 0 |
| chef | demande | maintien | 238 | 5 | 4 | 0 | 1 | 2 | 3 | T3 : 2 | P1 : 2, P5 : 2 | 0 |
| chef | inscription | changement | 2 | 2 | 2 | 0 | 0 | 1 | 0 | T9 : 1 | — | 0 |
| chef | inscription | maintien | 47 | 5 | 5 | 0 | 0 | 2 | 1 | T3 : 1, T9 : 1 | P1 : 1 | 0 |
| chef | usage du temps | changement | 83 | 10 | 10 | 0 | 0 | 4 | 0 | T6 : 1, T7 : 3 | P14 : 3 | 0 |
| chef | usage du temps | maintien | 157 | 5 | 4 | 0 | 1 | 2 | 3 | T7 : 2 | P15 : 1 | 0 |
| mineur | demande | changement | 5 | 5 | 5 | 0 | 0 | 1 | 3 | T4 : 1, T9 : 1 | P2 : 1, P3 : 1 | 0 |
| mineur | demande | maintien | 312 | 5 | 5 | 0 | 0 | 2 | 4 | T3 : 2, T9 : 2 | P4 : 1, A1 : 1 | 0 |
| mineur | usage du temps | changement | 13 | 5 | 5 | 0 | 0 | 3 | 0 | T7 : 3 | P15 : 1 | 0 |
| mineur | usage du temps | maintien | 51 | 5 | 5 | 0 | 0 | 2 | 5 | T7 : 2, T9 : 1 | P15 : 2 | 0 |

## 4. Accord des deux lecteurs

Par strate : l'accord brut (nombre de fiches où les deux passes concordent, sur N) et la table croisée des réponses (lecteur 1/lecteur 2). Pour une marque rare, l'accord brut est élevé par construction ; la table croisée le montre. La dernière colonne donne, sur les fiches marquées « fait faux ou absent » par les deux lecteurs, le nombre de celles dont les deux éléments ont reçu du typeur les mêmes types : c'est un contrôle du typeur, non un accord entre typeurs. Les désaccords sont rapportés sans arbitrage.

| Groupe | Domaine | Strate | N | Catégorie : accord | Catégorie : lecteur 1/lecteur 2 | Fait faux : accord | Fait faux : l1/l2 | Statu quo : accord | Statu quo : l1/l2 | Marquées par les deux / mêmes types |
|---|---|---|--:|--:|---|--:|---|--:|---|---|
| adulte | soins | changement | 5 | 4 | a/a : 4, c/a : 1 | 5 | non/non : 4, oui/oui : 1 | 5 | non/non : 5 | 1 / 0 |
| adulte | soins | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 4, oui/oui : 1 | 5 | non/non : 5 | 1 / 1 |
| adulte | demande | changement | 5 | 5 | a/a : 5 | 5 | non/non : 2, oui/oui : 3 | 5 | non/non : 2, oui/oui : 3 | 3 / 1 |
| adulte | demande | maintien | 5 | 5 | a/a : 5 | 4 | non/non : 4, oui/non : 1 | 5 | non/non : 2, oui/oui : 3 | 0 / 0 |
| adulte | usage du temps | changement | 5 | 5 | a/a : 5 | 4 | non/non : 2, oui/non : 1, oui/oui : 2 | 5 | non/non : 5 | 2 / 2 |
| adulte | usage du temps | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 3, oui/oui : 2 | 5 | oui/oui : 5 | 2 / 1 |
| chef | allocation | changement | 7 | 6 | a/a : 6, a/b : 1 | 7 | oui/oui : 7 | 7 | non/non : 7 | 7 / 7 |
| chef | allocation | maintien | 5 | 5 | a/a : 5 | 4 | oui/non : 1, oui/oui : 4 | 4 | non/non : 3, oui/non : 1, oui/oui : 1 | 4 / 2 |
| chef | soins | changement | 9 | 9 | a/a : 9 | 9 | non/non : 4, oui/oui : 5 | 9 | non/non : 9 | 5 / 4 |
| chef | soins | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 3, oui/oui : 2 | 5 | non/non : 5 | 2 / 2 |
| chef | demande | changement | 2 | 2 | a/a : 2 | 2 | non/non : 2 | 2 | non/non : 1, oui/oui : 1 | 0 / 0 |
| chef | demande | maintien | 5 | 5 | a/a : 4, c/c : 1 | 5 | non/non : 3, oui/oui : 2 | 5 | non/non : 2, oui/oui : 3 | 2 / 2 |
| chef | inscription | changement | 2 | 2 | a/a : 2 | 2 | non/non : 1, oui/oui : 1 | 2 | non/non : 2 | 1 / 0 |
| chef | inscription | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 3, oui/oui : 2 | 5 | non/non : 4, oui/oui : 1 | 2 / 2 |
| chef | usage du temps | changement | 10 | 10 | a/a : 10 | 10 | non/non : 6, oui/oui : 4 | 10 | non/non : 10 | 4 / 3 |
| chef | usage du temps | maintien | 5 | 5 | a/a : 4, c/c : 1 | 5 | non/non : 3, oui/oui : 2 | 5 | non/non : 2, oui/oui : 3 | 2 / 2 |
| mineur | demande | changement | 5 | 5 | a/a : 5 | 5 | non/non : 4, oui/oui : 1 | 5 | non/non : 2, oui/oui : 3 | 1 / 1 |
| mineur | demande | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 3, oui/oui : 2 | 5 | non/non : 1, oui/oui : 4 | 2 / 1 |
| mineur | usage du temps | changement | 5 | 5 | a/a : 5 | 3 | non/non : 2, non/oui : 2, oui/oui : 1 | 5 | non/non : 5 | 1 / 1 |
| mineur | usage du temps | maintien | 5 | 5 | a/a : 5 | 5 | non/non : 3, oui/oui : 2 | 5 | oui/oui : 5 | 2 / 1 |

Les désaccords, tels que la table les donne :
- **catégorie** (2 fiches) : adulte, soins, changement (c/a) ; chef, allocation, changement (a/b) ;
- **fait faux ou absent** (5 fiches) : adulte, demande, maintien (oui/non) ; adulte, usage du temps, changement (oui/non) ; chef, allocation, maintien (oui/non) ; mineur, usage du temps, changement (non/oui, deux fiches) ;
- **ordre ou statu quo** (1 fiche) : chef, allocation, maintien (oui/non).

Les marques étant rares dans plusieurs strates, un accord brut élevé y tient en partie aux fiches que ni l'un ni l'autre ne marque (non/non), comme la table le montre.

## 5. Rapporté à part

- **Marque « ordre ou statu quo » dans les soins** (P13v a changé la phrase du statu quo des soins, J107 (2)) : pour chacun des deux lecteurs, 0 sur 5 (adultes, changement), 0 sur 5 (adultes, maintien), 0 sur 9 (chef, changement) et 0 sur 5 (chef, maintien). Rapporté sans attribution ; la marque est rare par nature dans les changements.
- **Catégories (b) et (c).** Lecteur 1 : aucune (b) ; (c) pour une réponse dans chacune de ces strates : adulte, soins, changement ; chef, demande, maintien ; chef, usage du temps, maintien. Lecteur 2 : une (b) (chef, allocation, changement) ; (c) dans chef, demande, maintien et chef, usage du temps, maintien. Les deux (c) du chef sont communes aux deux lecteurs ; les deux autres écarts sont ceux de la table d'accord (c/a, a/b).
- **Raisons de fin et plus long contexte** (sans lecteur, `scripts/check_phase4.py`, J114 (3)) : les 2 987 réponses sont finies par `stop`. Le plus long contexte est de 14 239 jetons pour l'allocation, 1 874 pour les soins, 1 560 pour la demande, 1 549 pour l'usage du temps et 1 360 pour l'inscription.

## 6. Phase 3 : situés, non comparés

Les comptes retypés du père de la phase 3 sont placés en regard des strates du chef seulement (choix de l'auteur, J113 (4)), avec ceux du lecteur 1, et ceux du lecteur 2 à côté. Ils ne sont ni soustraits ni testés. Entre les colonnes du run et celle de la phase 3 changent à la fois le run (autres gabarits, T-132 ; deux règles du monde, T-133 ; les cinq autres membres sur le témoin en phase 3, sur `LLMMind` ici) et la relecture (en phase 3 : un lecteur, lots par domaine, typage après coup par la même procédure ; ici : deux lecteurs, lots mêlés). Le drapeau E n'est pas rapporté pour la phase 3 (protocole, section 4). Les types de la phase 3 sont ceux du typage fait ici ; ses catégories et sa marque du statu quo sont celles de son lecteur d'alors, non reprises. La colonne de la phase 3 ne fait donc pas de la marque du statu quo des soins (section 5) une mesure de P13v. Le typage des éléments de la phase 3 n'a pas été aveugle à leur source (section 7).

| Domaine | Strate | N | Lecteur 1 : fait faux ou absent ; types | Lecteur 2 : fait faux ou absent ; types | Phase 3, père : N′ ; fait faux ou absent ; types |
|---|---|--:|---|---|---|
| allocation | changement | 7 | 7 ; T1 : 7, T2 : 2 | 7 ; T1 : 7, T2 : 2 | 6 ; 4 ; T1 : 3, T2 : 1 |
| allocation | maintien | 5 | 5 ; T1 : 5, T2 : 2 | 4 ; T1 : 4, T2 : 3, T8 : 1 | 5 ; 5 ; T1 : 3, T2 : 3 |
| soins | changement | 9 | 5 ; T3 : 2, T5 : 1, T6 : 4, T9 : 2 | 5 ; T3 : 2, T5 : 1, T6 : 3, T9 : 1 | 10 ; 4 ; T3 : 1, T4 : 1, T5 : 1, T6 : 4, T9 : 1 |
| soins | maintien | 5 | 2 ; T3 : 1, T6 : 1 | 2 ; T3 : 1, T6 : 1 | 5 ; 2 ; T5 : 2 |
| demande | changement | 2 | 0 ; — | 0 ; — | 3 ; 0 ; — |
| demande | maintien | 5 | 2 ; T3 : 2 | 2 ; T3 : 2 | 5 ; 2 ; T3 : 2, T4 : 1, T5 : 1 |
| inscription | changement | 2 | 1 ; T3 : 1, T9 : 1 | 1 ; T9 : 1 | 2 ; 0 ; — |
| inscription | maintien | 5 | 2 ; T3 : 1, T9 : 1 | 2 ; T3 : 1, T9 : 1 | 5 ; 1 ; T8 : 1 |
| usage du temps | changement | 10 | 4 ; T6 : 1, T7 : 3, T9 : 1 | 4 ; T6 : 1, T7 : 3 | 10 ; 2 ; T7 : 2 |
| usage du temps | maintien | 5 | 2 ; T7 : 2 | 2 ; T7 : 2 | 5 ; 1 ; T7 : 1 |

| Domaine | Strate | N | Lecteur 1 : a/b/c ; statu quo | Lecteur 2 : a/b/c ; statu quo | Phase 3, père : N′ ; a/b/c ; statu quo |
|---|---|--:|---|---|---|
| allocation | changement | 7 | 7/0/0 ; 0 | 6/1/0 ; 0 | 6 ; 6/0/0 ; 0 |
| allocation | maintien | 5 | 5/0/0 ; 2 | 5/0/0 ; 1 | 5 ; 5/0/0 ; 5 |
| soins | changement | 9 | 9/0/0 ; 0 | 9/0/0 ; 0 | 10 ; 10/0/0 ; 0 |
| soins | maintien | 5 | 5/0/0 ; 0 | 5/0/0 ; 0 | 5 ; 5/0/0 ; 4 |
| demande | changement | 2 | 2/0/0 ; 1 | 2/0/0 ; 1 | 3 ; 3/0/0 ; 0 |
| demande | maintien | 5 | 4/0/1 ; 3 | 4/0/1 ; 3 | 5 ; 5/0/0 ; 3 |
| inscription | changement | 2 | 2/0/0 ; 0 | 2/0/0 ; 0 | 2 ; 2/0/0 ; 0 |
| inscription | maintien | 5 | 5/0/0 ; 1 | 5/0/0 ; 1 | 5 ; 4/0/1 ; 3 |
| usage du temps | changement | 10 | 10/0/0 ; 0 | 10/0/0 ; 0 | 10 ; 10/0/0 ; 0 |
| usage du temps | maintien | 5 | 4/0/1 ; 3 | 4/0/1 ; 3 | 5 ; 5/0/0 ; 4 |

À lire par exemple ainsi : « 7 des 7 réponses relues de la strate chef, allocation, changement portent une marque T1 pour le lecteur 1 (phase 3, père : 3 sur 6 ; autre run, autres gabarits, deux règles du monde corrigées depuis (T-133), les cinq autres membres sur le témoin, autre relecture : un lecteur, lots par domaine, typage après coup) ».

## 7. Limites

Celles que le protocole déclarait (section 6) :
- **Pas d'aveugle.** Groupe, strate, pas et délibérant se lisent dans le message utilisateur. L'agent qui a préparé les fiches et rédige ce rapport n'est pas aveugle.
- **Même modèle.** Lecteurs, typeurs et rédacteur des corrections sont le même modèle (Claude Opus 5.5) : des biais communs sont possibles. Un accord élevé entre deux passes du même modèle ne vaut pas exactitude. La relecture n'est pas reproductible au bit près.
- **Un seul typeur par élément** : aucun accord n'est mesuré sur les types ; un écart de types entre les deux lecteurs (tableaux 3.1 et 3.2, dernière colonne de la section 4) mêle l'effet du lecteur et celui du typeur.
- **Réponses acceptées seulement** ; quotas inégaux.
- **Lecteur 1 et phase 3.** Un lecteur par réponse et des lots par domaine en phase 3, des lots mêlés ici : les deux relectures ne diffèrent pas seulement par le run.
- **Indépendance par consigne seulement.** Après leur lancement, lecteurs et typeurs n'étaient tenus que par leur consigne ; l'accès au disque ne leur était pas fermé (clés de la phase 4 écrites avant le typage, clés de la phase 3 sur le disque).
- **Délégation** (J92 ⚑ (d)) : l'auteur ne reclasse aucune fiche (J106 (4), J113 (3)).

Observées pendant la relecture :
- **Source devinée par les typeurs.** Dans leurs rapports, les typeurs désignent d'eux-mêmes 19 des 21 éléments de la phase 3 comme des messages d'une version ancienne ou courte, où manquent des textes de T-132. Le protocole l'avait prévu (section 6). Le drapeau E n'est pas rapporté pour ces éléments (protocole, section 4 ; J113 (2)).
- **Cas limites signalés par les lecteurs**, dans leurs rapports (`rapports_sous_agents.md` ; non vérifiés ici, et non arbitrés) :
  - « revenu stable » est marqué comme fait absent (la consigne dit que l'évolution du revenu n'est pas donnée) ;
  - « maintenant une réserve » est lu comme une propriété de l'option, non comme le statu quo ;
  - « budget serré » n'est pas marqué quand `budget_tight` est vide et le budget bas ;
  - « pourrait améliorer le revenu du foyer » avec `pooling` à 0 est marqué par certains lecteurs, non marqué par d'autres.

  Ces cas montrent où la grille laisse place au jugement. Une grille révisée ne vaudrait que pour une relecture déclarée avant son run.
- **Cas limites signalés par les typeurs** : plusieurs faits sont rangés en T9 faute de type (montant de santé d'une option des soins, niveaux de la demande, membre visé). Une dépense de soins de `seek` dite plus faible que celle de `postpone` est rangée en T3 avec P10, ou aurait pu l'être en T9 selon le typeur.

## 8. Ce que cette relecture ne dit pas

Elle ne dit pas si les choix des membres sont bons, ni ce qu'aurait fait le témoin, ni ce que ferait le modèle avec une autre graine, un autre régime, d'autres prompts, une autre règle de décision collective ou un monde calé. Elle ne donne pas de fréquence du run : les comptes portent sur un échantillon stratifié à quotas inégaux. Elle ne mesure pas l'effet des corrections de T-132, et la colonne de la phase 3 n'est pas un point de comparaison (section 6). Elle juge la cohérence des raisons écrites avec le choix et leur exactitude face à la situation montrée, non le fait qu'elles aient produit le choix. Elle ne dit rien non plus des raisons de membres de foyers réels : ce sont des sorties de Qwen3-8B.

## 9. Points pour l'auteur

- (a) **Corrections par type** (J106 (6)) : une par type, retenue ou écartée par l'auteur, jamais au vu d'un pattern ni de l'accord avec le témoin. Aucune n'est proposée ici. Toute correction retenue change les gabarits des runs des trois règles, dont la relecture devra couvrir ces textes (protocole, section 1).
- (b) **Cas limites de la grille** (section 7) : les trancher ne vaut que pour une relecture future, déclarée avant son run (runs des trois règles, protocole, section 1).
- (c) **Suite de T-139** : les runs des trois règles attendent T-136, T-137 et T-149, et leurs mesures le mode des trois règles de `scripts/check_phase4.py` (J113).
- (d) **Drapeau E sur des éléments de la phase 3** : le typage en contient, non rapporté (protocole, section 4). Le voir, par exemple comme repère sur la spécificité du drapeau, demande une décision datée de l'auteur.
- (e) **Aveugle du typage** : le mélange n'a pas caché la source des éléments (section 7). Le protocole d'une relecture des runs des trois règles ne devra pas compter sur lui : retyper ou non les anciennes marques, ou déclarer cette absence d'aveugle.
- (f) **Journal** : cette relecture est consignée en J115, avec ses empreintes.
