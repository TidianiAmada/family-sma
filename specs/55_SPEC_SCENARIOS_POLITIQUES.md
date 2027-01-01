# 55 — Scénarios de politique publique et mesure de leurs conséquences par les NTA

> **Statut : proposition du 2026-12-28, à valider par l'auteur ; numéros de tickets réservés à la feuille de route (J109, J110).** Ce document complète `50_SPEC_EXPERIMENTS.md` (fiche CF) et la ligne M17 de `docs/MATRICE_QUESTION_MODELE.md`. Il ne régit rien tant que l'auteur ne l'a pas adopté et que le sous-modèle « scénarios » n'est pas décrit dans l'ODD (règle dure 9). Il ne prédit aucun résultat (règle dure 12) : les sens d'effet attendus restent ceux de la table V-3 (40 §2.1), et les amplitudes ne sont pas prédites.

---

## 1. La question à laquelle ce document répond

Comment le simulateur doit-il répondre à des questions comme : *quel serait l'effet, sur les foyers, d'une subvention des soins, de la gratuité de l'école ou de l'université, de la suppression d'une subvention, d'une hausse du prix des denrées, ou d'une bourse familiale ?*

Le principe tient en une phrase, la même que pour tout le modèle : **le monde traduit la politique, les esprits y réagissent, la mesure NTA en lit les conséquences.**

| Étape | Qui s'en charge | Ce qui se passe | Pourquoi ce partage |
|---|---|---|---|
| 1. Traduire la mesure en règles | **Le monde** (code et configuration) | Une politique devient une modification datée de paramètres du monde : un prix, un coût, un transfert, une règle d'éligibilité | Une politique est un fait chiffré : elle doit être exacte, reproductible et identique pour le LLM et pour le témoin. Le LLM n'invente jamais une politique et n'en calcule jamais l'effet. |
| 2. Percevoir la nouvelle situation | Le monde, puis les esprits | Les menus et les projections que voient les décideurs changent : l'école coûte 0, la consultation coûte moitié moins, la nourriture coûte 20 % de plus, un transfert arrive chaque trimestre | Les esprits ne voient la politique qu'à travers ce qu'un foyer percevrait : des prix, des coûts, des revenus |
| 3. Réagir | **Les esprits** (LLM ou témoin) | Inscrire ou non un enfant, consulter ou reporter les soins, changer de niveau de consommation, travailler plus ou moins, répartir autrement le budget | C'est la réponse comportementale, que l'on veut étudier |
| 4. Exécuter et compter | L'exécuteur et le journal comptable | Chaque flux nouveau (subvention, transfert, prise en charge) est une écriture en partie double, avec l'État comme contrepartie | Les comptes restent vérifiables ; le coût public se lit dans le journal |
| 5. Mesurer | **La couche NTA** (lecture seule) | Consommation privée et publique, revenu du travail, transferts publics et privés, déficit du cycle de vie, par âge, comparés au scénario de référence | C'est la finalité du mémoire : les conséquences socio-économiques par âge |

### Décomposer l'effet en deux parts

Comme le témoin et le LLM voient exactement les mêmes situations, chaque scénario peut être lancé avec les deux. Cela permet de distinguer, sans rien prédire :

- **l'effet mécanique** : ce que change la politique quand on garde des règles de décision fixes (le témoin) ;
- **la réponse comportementale du LLM** : l'écart entre la trajectoire du LLM et celle du témoin sous la même politique, comparé au même écart sans la politique.

Cette décomposition reste descriptive. Elle n'a de valeur pour un décideur qu'après le calage et la validation (phases 8 et 9).

---

## 2. Le mécanisme de scénario : une surcouche datée de la configuration

### 2.1 Format (proposé)

Un scénario est un fichier `config/scenarios/<id>.yaml`, validé par Pydantic comme le reste de la configuration. Il ne contient aucun code. Il décrit **quoi change, pour qui, à partir de quand, pendant combien de temps, et qui paie**.

```yaml
# config/scenarios/free_school.yaml  (exemple de forme, valeurs non sourcées)
id: free_school
title: "Gratuité de l'école (élémentaire au secondaire)"
question: "Que change la suppression des frais de scolarité pour les foyers ?"
base: baseline                    # scénario de référence, mêmes graines
announce: none                    # none | at_start | months_before:N  (voir §2.4)
levers:
  - path: needs.education_cost_by_years        # paramètre existant
    op: set_by_band                             # set | scale | add | set_by_band
    bands: [[0, 0.0], [13, keep]]               # années validées 0–12 : 0 ; 13 et plus : inchangé
    start_month: 10                             # rentrée scolaire
    duration_months: null                       # null = jusqu'à la fin du run
    payer: state                                # qui supporte le coût retiré au foyer
    cost_account: public_inkind.education       # où le coût public est écrit
provenance:
  status: ILLUSTRATIVE                          # ILLUSTRATIVE | SOURCED
  source: null                                  # référence du texte de politique si SOURCED
```

Règles :

1. Un levier ne touche qu'**un chemin de configuration existant et déclaré levable** dans `config/parameters_registry.yaml` (nouveau champ `policy_lever: true`). Un levier qui viserait un paramètre de comportement des esprits est refusé au chargement : on ne calibre ni ne manipule une variable de traitement (règle dure 11).
2. Les modifications sont **datées** : le monde lit à chaque pas la valeur en vigueur (`ScenarioSchedule.value(path, step)`). Avant `start_month`, la référence et le scénario sont identiques au bit près (test de non-régression).
3. Tout flux nouveau passe par l'exécuteur : une subvention ou une prise en charge est écrite `ÉTAT → MARCHÉ` (catégorie `PUBLIC_INKIND`), un transfert monétaire `ÉTAT → CAISSE` (catégorie `PUBLIC_CASH_TRANSFER`, déjà dans le plan de comptes avec la mention « allocation familiale », mais sans producteur aujourd'hui).
4. Même graine, même sous-flux aléatoires : le scénario et sa référence tirent les mêmes chocs (maladies, pertes d'emploi). La comparaison est appariée.

### 2.2 Catalogue des leviers nécessaires

| Politique | Leviers dans le monde | Existe déjà dans le code ? | À ajouter |
|---|---|---|---|
| **Subvention ou gratuité des soins** (par exemple pour les moins de 5 ans ou les personnes âgées) | `health.care_cost` multiplié par (1 − taux), selon l'âge ; la part retirée au foyer est payée par l'État (`PUBLIC_INKIND`, santé) | Coût des soins : oui. Cg santé : oui, mais uniforme par tête (752 FCFA/mois) | Taux de subvention par tranche d'âge ; écriture du coût pris en charge ; option « ticket modérateur » (part restante) |
| **Gratuité de l'école** | `needs.education_cost_by_years` mis à 0 pour les années 0–12 | Coût scolaire : oui (provisoire). Cg éducation par niveau : oui | Mise à zéro datée par tranche ; report du coût sur l'État |
| **Gratuité de l'université** | Même levier pour les années 13 et plus | Oui pour le coût ; le statut étudiant existe | Idem ; option bourse d'étudiant (ci-dessous) |
| **Bourse d'étudiant** | Transfert mensuel `ÉTAT → CAISSE` versé à l'étudiant inscrit, sous condition | Non | Producteur de transfert public avec règle d'éligibilité |
| **Bourse familiale** (type programme national de bourses de sécurité familiale) | Transfert périodique au chef de ménage, si le foyer est éligible (critère de ciblage), éventuellement conditionné à la scolarisation ou aux vaccinations | Non (catégorie de flux présente, sans producteur) | Producteur de transfert ; règle d'éligibilité ; rythme (trimestriel) ; conditionnalité vérifiée par le monde. Montant officiel et critères à sourcer (`bibliothecaire`) |
| **Hausse du prix des denrées** | Indice de prix par besoin : `prices.index.food` suit une trajectoire datée (choc, rampe, retour) | Indice de prix global seulement (`prices.base_index = 1`) | Indice par besoin (nourriture, logement et énergie, autre), appliqué aux coûts des niveaux de consommation et aux projections |
| **Suppression d'une subvention** (énergie, denrées) | C'est une hausse de prix sur le besoin concerné, du montant de la subvention supprimée ; optionnellement une baisse de Cg si la subvention était comptée en consommation publique | Non | Même indice par besoin ; convention NTA à fixer pour la subvention (consommation publique ou baisse de prix) |
| **Perte d'emploi, maladie, choc économique** (scénarios de la fiche CF) | Probabilités de perte d'emploi, de maladie, salaires | Oui (paramètres existants) | Surcouche datée seulement |

### 2.3 Ce que le simulateur ne fera pas, et qu'il faut dire au décideur

- **Pas d'effets d'équilibre général** : les prix et les salaires ne réagissent pas à la politique (pas de marché endogène). Une gratuité ne fait pas monter la demande de places à l'école, ni ne dégrade la qualité.
- **Pas de financement endogène** : le coût public est mesuré, mais personne ne paie d'impôt supplémentaire pour le financer. Ce coût est rapporté à côté des effets, sans arbitrage.
- **Pas d'optimisation de politique** : on compare des scénarios choisis, on ne cherche pas « la meilleure » politique.
- **L'offre n'est pas modélisée** : une gratuité des soins suppose que le centre de santé existe et soigne.

Ces limites figurent sur chaque écran de résultats (voir `75`, §5).

### 2.4 L'annonce : une hypothèse à part, désactivée par défaut

Un foyer réel peut anticiper une mesure annoncée. Le modèle peut le représenter par un champ d'information dans la situation (« à partir de la rentrée, l'école est gratuite »), présenté au LLM et au témoin. Mais c'est un canal d'influence sur le LLM, et il peut faire jouer des connaissances acquises pendant son entraînement. Proposition :

- `announce: none` par défaut : la politique n'est connue qu'à travers ses effets sur les menus ;
- l'annonce devient une hypothèse du registre (`H-xx`), testée comme un facteur à part, jamais mêlée aux autres effets.

---

## 3. La mesure des conséquences par les NTA

### 3.1 Ce qui est déjà implémenté (phase 1)

| Élément | Où | État |
|---|---|---|
| Comptes NTA **observés** à partir du journal comptable, par personne et par mois : C (privée par besoin, publique Cg), Yl, transferts privés reçus et donnés, transferts publics, Ya − S | `nta/accounts.py`, `nta/measure.py` | fait |
| Transferts **imputés** par la règle du manuel ONU, pour comparer à l'observé (SQ3) | `nta/imputation.py` | fait |
| Identités NTA vérifiées chaque mois (I3 à I5) ; échec dur | `nta/invariants.py` | fait |
| Profils par âge annuels, matrice des transferts entre membres | `nta/profiles.py`, `model/nta_tables.py` → tables `nta_person_steps`, `nta_age_profile`, `nta_transfer_matrix` | fait |
| TVA contenue dans les prix (conventions NTA) | `config/nta.yaml` | fait |

### 3.2 Ce qui manque pour mesurer une politique

| Manque | Pourquoi c'est nécessaire | Quand |
|---|---|---|
| Transferts publics **monétaires** (bourses, allocations) avec producteur | Sans eux, une bourse familiale n'apparaît pas dans τ⁺ public | Avec le mécanisme de scénario (§6) |
| Cg santé **par âge** et coût pris en charge par l'État | Une gratuité ciblée doit apparaître à l'âge des bénéficiaires, pas en moyenne | Idem |
| Indice de prix **par besoin** | Hausse des denrées et suppression de subvention | Idem |
| **Comparaison appariée** scénario − référence, par âge, avec intervalles sur les graines | C'est la sortie principale d'une étude de politique | Avec le mécanisme de scénario |
| Agrégation **pondérée** à une population de foyers (poids d'enquête EHCVM) | Passer d'un foyer type à « les foyers sénégalais » | Phases 7 et 8 |
| Comparaison aux **profils NTA nationaux** (validation) | Savoir si le modèle est représentatif avant d'en tirer une conclusion de politique | Phase 9, après les données (phase 8) |

### 3.3 Indicateurs d'une étude de politique

Tous sont calculés par `analysis/`, jamais par l'interface (S7). Chacun est rapporté en écart à la référence, avec un intervalle (q05–q95 sur les graines) :

- **Par âge (NTA)** : variation de C privée, de Cg, de Yl, du déficit du cycle de vie, des transferts publics et privés reçus ; qui gagne et qui perd, à quel âge.
- **Par foyer** : taux de pauvreté (seuil national), reste à vivre par équivalent adulte, dette sur revenu, années d'études validées des enfants, soins reportés, santé moyenne, mois en subsistance.
- **Pour l'État** : coût public mensuel et cumulé (écritures `ÉTAT → …` du journal), et coût par unité d'effet, à titre descriptif.
- **Pour la méthode** : part des décisions prises par le LLM ou par le repli, effet mécanique et réponse comportementale (§1).

---

## 3 bis. Effets isolés et effets combinés

Un décideur demande souvent : « et si l'on faisait les deux à la fois ? » Par exemple, une bourse familiale versée en même temps qu'une hausse du prix des denrées, ou la gratuité de l'école combinée à la gratuité des soins des enfants. Le simulateur doit montrer séparément l'effet de chaque mesure prise seule et l'effet de leur combinaison.

### 3 bis.1 Combiner des mesures

- Un scénario peut contenir **plusieurs leviers**, ou bien **composer** d'autres scénarios : `compose: [free_school, family_allowance]`. Au chargement, le monde vérifie que deux leviers ne modifient pas le même paramètre ; si c'est le cas, l'ordre d'application doit être écrit explicitement.
- Tous les scénarios d'une même étude utilisent les **mêmes graines** et les mêmes sous-flux aléatoires. Toute différence entre deux trajectoires vient donc des mesures, et non du hasard.

### 3 bis.2 Plan d'expérience factoriel

Avec k mesures, chacune présente ou absente, on lance les 2^k combinaisons. Pour deux mesures A et B, cela donne quatre runs appariés : référence, A seule, B seule, A + B. Pour chaque indicateur NTA, on calcule ensuite, par âge et par foyer :

| Quantité | Calcul | Lecture |
|---|---|---|
| Effet isolé de A | Y(A) − Y(réf.) | Ce que produit A prise seule |
| Effet isolé de B | Y(B) − Y(réf.) | Ce que produit B prise seule |
| Effet combiné | Y(A+B) − Y(réf.) | Ce que produisent les deux ensemble |
| **Interaction** | Y(A+B) − Y(A) − Y(B) + Y(réf.) | Ce qui n'est pas la simple somme des deux : renforcement (> 0) ou compensation (< 0) |

Chaque quantité est rapportée avec un intervalle calculé sur les graines. Une interaction n'est déclarée que si son intervalle exclut zéro ; sinon, on écrit « non distinguable d'une somme des effets isolés ». Comme pour tout le reste, aucun sens d'interaction n'est annoncé à l'avance.

### 3 bis.3 Limiter le nombre de runs

- **Jusqu'à trois mesures** : plan complet (8 combinaisons au plus).
- **Au-delà** : plan factoriel fractionnaire (résolution IV au moins), ou effets isolés plus quelques combinaisons choisies par le décideur. Le plan retenu est déclaré avant l'exécution.
- **Coût avec le LLM** : chaque combinaison est un run complet de 20 ans, soit environ 0,6 à 1,6 heure de calcul par graine sur Kaggle en régime sur déclencheur (estimation de l'essai T-129). On fait donc d'abord tourner le plan avec le témoin (quelques secondes par run), puis on ne relance avec le LLM que les combinaisons retenues.
- **Intensité d'une mesure** (taux de subvention, montant d'une bourse) : on la fait varier sur quelques niveaux pour obtenir une courbe dose-réponse. Ce n'est pas une optimisation.

### 3 bis.4 Ce qu'affiche la mesure NTA

- **Profils par âge superposés** : référence, A, B, A + B, sur les mêmes échelles.
- **Barres d'écart par indicateur**, chaque barre décomposée en effet de A, effet de B et interaction.
- **Matrice des transferts internes au foyer** sous chaque combinaison : par exemple, une bourse versée au chef se retrouve-t-elle en consommation des enfants ?
- **Coût public cumulé** de chaque combinaison, placé à côté de ses effets, à titre descriptif.

---

## 4. Exemples de traduction, de bout en bout

| Question du décideur | Ce que le monde change | Ce que les esprits peuvent faire | Ce que la mesure NTA montre |
|---|---|---|---|
| « Et si l'on subventionnait à 50 % les soins des enfants de moins de 5 ans ? » | `care_cost` × 0,5 avant 5 ans ; l'État paie l'autre moitié | Le chef consulte au lieu de reporter, ou garde la même décision | Variation de C santé privée et publique aux âges 0–4, de la santé de l'enfant, du coût public |
| « Et si l'université devenait gratuite ? » | Frais à 0 pour les années 13 et plus | L'aîné reste inscrit ou abandonne ; l'arbitrage avec le travail change | Variation de Yl et de C éducation aux âges 18–25, des transferts parents → aîné, de la dette étudiante |
| « Et si le prix des denrées augmentait de 20 % pendant un an ? » | `prices.index.food` = 1,2 sur 12 mois | Baisse de niveau de consommation, travail en plus, emprunt, report d'autres dépenses | Variation de C alimentaire par âge, du déficit, de la dette, du taux de pauvreté |
| « Et si l'on versait une bourse familiale aux foyers éligibles ? » | Transfert trimestriel au chef si éligible | Répartition du budget, scolarisation, soins | τ⁺ public au chef puis transferts internes vers les enfants (matrice), variation de C par âge |

---

## 5. Exigences de test

1. **Identité avant la date d'effet** : référence et scénario produisent le même journal au bit près jusqu'à `start_month − 1`.
2. **Levier nul** : un scénario dont tous les leviers laissent les valeurs inchangées produit les mêmes empreintes que la référence.
3. **Comptes** : chaque flux public nouveau est en partie double ; I1 à I7 restent verts sous tous les scénarios du catalogue.
4. **Coût public** : la somme des écritures `ÉTAT → …` égale le coût rapporté par `analysis/`.
5. **Refus** : un levier sur un chemin non déclaré levable, ou sur un paramètre de comportement, fait échouer le chargement.
6. **Témoin** : sous gratuité scolaire, le menu d'inscription du témoin affiche un coût nul (test de perception, pas de résultat).

---

## 6. Plan d'implémentation proposé (tickets à valider)

| Ticket | Phase proposée | Contenu | Dépend de |
|---|---|---|---|
| T-140 | 3–4 (en parallèle, sans GPU) | ODD : nouveau sous-modèle « scénarios de politique » (surcouche datée, leviers, payeur, annonce) ; ligne M17 de la matrice étendue aux nouveaux leviers | décision de l'auteur |
| T-141 | 3–4 | `config/scenarios/` + schéma Pydantic + `ScenarioSchedule` ; champ `policy_lever` du registre ; option `--scenario` de la commande `run` (aujourd'hui « seul baseline existe ») | T-140 |
| T-142 | 3–4 | Indice de prix par besoin (nourriture, logement et énergie, autre), appliqué aux menus et aux projections | T-141 |
| T-143 | 3–4 | Producteur de transferts publics monétaires (bourse familiale, bourse d'étudiant) avec règles d'éligibilité et de conditionnalité | T-141 |
| T-144 | 3–4 | Subvention des soins par âge ; Cg santé par âge ; coût pris en charge écrit au journal | T-141 |
| T-145 | 3–4 | `analysis/policy.py` : comparaison appariée scénario − référence, par âge et par foyer, intervalles sur les graines, coût public ; tables `policy_*` dans `04_DATA_MODEL` (amendement) | T-141 |
| T-145b | 3–4 | Composition de scénarios (`compose`, détection des conflits de leviers) ; plans factoriels complets et fractionnaires dans `ExperimentRunner` ; calcul des effets isolés, combinés et des interactions avec intervalles | T-145 |
| T-146 | 9 | Campagne de scénarios avec le LLM et le témoin, décomposition effet mécanique / réponse comportementale, rapport sans prédiction | phases 3–8 |
| T-147 | 8 | Sourcing des politiques réelles (gratuités, bourses familiales : montants, critères, dates) par `bibliothecaire` ; passage des scénarios de `ILLUSTRATIVE` à `SOURCED` | — |

Le mécanisme (T-140 à T-145) ne dépend ni du LLM ni des données : il peut être construit et testé avec le témoin dès que l'auteur l'autorise. Les conclusions de politique, elles, attendent le calage et la validation (phases 8 et 9).

## 7. Décisions à prendre par l'auteur

- **P1.** Adopter le partage « le monde traduit, les esprits réagissent, la NTA mesure » et le format de surcouche datée.
- **P2.** Calendrier : construire le mécanisme en phases 3–4 avec le témoin, ou le garder pour la phase 9 comme prévu par la feuille de route.
- **P3.** Convention NTA d'une subvention de prix supprimée : baisse de consommation publique, ou simple hausse de prix.
- **P4.** Annonce des politiques : désactivée par défaut et testée comme hypothèse à part (proposé), ou ignorée.
- **P5.** Liste des politiques à traiter dans le mémoire (proposé : gratuité des soins ciblée, gratuité scolaire, bourse familiale, hausse des denrées), les autres restant des démonstrations de l'outil.
- **P6.** Combinaisons à étudier dans le mémoire (proposé : bourse familiale × hausse des denrées ; gratuité scolaire × gratuité des soins des enfants), avec un plan factoriel complet.
