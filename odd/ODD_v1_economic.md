# ODD-V1 — Baseline économique

> **Brouillon généré — à réviser et s'approprier par l'auteur ; devient Chap. 3–5.**
> Décrit **exactement** le modèle V1 tel qu'implémenté (spécification : `specs/10_SPEC_V1_ECONOMIC.md`). Autoportant. Toute divergence code/ODD se corrige dans le même commit.

---

## Correspondance avec le mémoire

| Section ODD | Chapitre / section du mémoire |
|---|---|
| 1 Purpose and patterns | Chap. 1 (problématique) ; Chap. 6 §patterns |
| 2 Entities, state variables, scales | Chap. 3 §3.2 |
| 3 Process overview and scheduling | Chap. 3 §3.3 + schéma du pipeline |
| 4 Design concepts | Chap. 3 §3.1 |
| 5 Initialization | Chap. 5 §5.3 ; Chap. 6 §6.1 |
| 6 Input data | Chap. 4 §4.6 ; Chap. 6 §6.3 |
| 7 Submodels 7.1–7.9 (économiques) | Chap. 4 §4.1–4.4 |
| 7 Submodels 7.10–7.12 (NTA) | Chap. 4 §4.3 ; Chap. 5 |

---

## 1. Purpose and patterns

La V1 vérifie qu'un foyer de six membres, représenté par une architecture d'agent unique et des règles économiques simples, produit des flux **comptablement cohérents** et une **signature du déficit du cycle de vie** correcte par membre. Elle ne prétend à aucun réalisme comportemental.

Pattern visé au niveau d'un foyer : signe du LCD — positif pour le bébé, l'enfant et l'adolescent, négatif pour les parents — sur toute la période (forme individuelle de P1). Critère binaire associé : identités NTA bouclées à 0,01 FCFA près à chaque pas.

## 2. Entities, state variables and scales

### 2.1 `PersonAgent` (une seule classe)

| Variable | Type / domaine | Description |
|---|---|---|
| `person_id`, `household_id` | identifiants | |
| `role` | étiquette | descriptive, jamais utilisée par la logique |
| `profile_key` | clé | profil cognitif courant ; change avec l'âge |
| `age_months` | entier ≥ 0 | |
| `capabilities` | ensemble | du profil : `work, consume, save, seek_care, study, rest, …` |
| `max_alternatives` | entier ≥ 1 | nombre maximal d'alternatives examinées |
| `planning_horizon` H | entier ≥ 0 (mois) | horizon de projection |
| `attended_needs` | liste ordonnée | besoins vérifiés, par priorité |
| `impulsivity` ι | [0, 1] | probabilité de ne vérifier que le premier besoin |
| `aspiration` θ_k | [0, 1] par besoin | seuils, **fixes** en V1 (= `aspiration_init`) |
| `employment` | {formel, informel, chômeur, étudiant, inactif} | |
| `wage_monthly` | FCFA | salaire de référence à temps plein |
| `labor_supply` | [0, 1] | 1 si employé, 0 sinon (constant en V1) |
| `pooling_rate` | [0, 1] | part du revenu net versée au pot |
| `wallet` | FCFA ≥ 0 | portefeuille personnel |
| `health` | [0, 1] | |
| `sick`, `cared`, `episode_months`, `care_need` | | épisode de maladie |
| `labor_capacity` | [0, 1] | `clip((health − h_min)/(1 − h_min), 0, 1)` |
| `school_status` | {pas en âge, inscrit, abandon, terminé} | |
| `level_k`, `sat_k` | [0, 1] | niveau lissé et satisfaction instantanée des 6 besoins |
| `habitual`, `last_grant_ratio_k`, `envelope` | | mémoire de travail minimale (pas précédent uniquement) |

Six profils : `baby`, `child`, `adolescent`, `young_adult`, `mother`, `father` (valeurs : `config/cognitive_profiles.yaml`). Gradation : `max_alternatives` 1/2/3/5/8/8 ; H = 0/1/3/12/24/24 mois. Seuls `capabilities`, `max_alternatives`, `planning_horizon`, `attended_needs`, `aspiration_init` et `impulsivity` agissent en V1 ; les autres paramètres du profil (`aspiration_adapt`, `memory`, `intention_commitment`, `discounting` en V2 ; `risk`, `stress_sensitivity` en V3) sont lus et validés au chargement mais restent sans effet (03 §3).

### 2.2 `HouseholdAgent`

| Variable | Description |
|---|---|
| `members` | identifiants des personnes |
| `pot`, `savings`, `debt` | FCFA ; la dette est un passif ≥ 0 |
| `credit_limit` | κ × revenu mensuel moyen (12 mois) |
| `arrears_months` | mois consécutifs d'échéance impayée |
| `weights` w_i | poids d'allocation (Σ = 1), fixes |
| `ownership` ω_i | parts de propriété du pot commun (défaut père 0,5 / mère 0,5) |
| `head_id` | chef de ménage (convention ONU, mesure uniquement) |
| `allocation_mode` | `fixed_weights` (référence) ou `unitary` |

### 2.3 Environnement

Indice des prix P_t = (1 + π)^(t/12) × chocs ; indice des salaires W_t = (1 + g)^⌊t/12⌋ ; probabilités de chocs d'emploi et de santé ; politiques publiques (impôt à la source sur l'emploi formel, consommation publique en nature d'éducation et de santé, transferts en espèces selon le scénario) ; banque (taux d'épargne et d'emprunt).

### 2.4 Ledger

Journal en double entrée. Comptes internes : portefeuille de chaque personne, pot, épargne, prêt (passif). Comptes externes : employeur, marché, État, banque, autres ménages. Chaque écriture : pas, foyer, source, destination, montant > 0, catégorie, besoin, bénéficiaire. Les grandeurs NTA sont des agrégations de ce journal.

### 2.5 Échelles

Pas d'un mois ; horizon 240 mois (variantes 120 / cycle de vie) ; aucun espace ; FCFA ; cohorte fixe.

## 3. Process overview and scheduling

Pour chaque pas t :

**0. Environnement.** Application des événements de scénario datés (perte d'emploi, épisode de santé, choc de prix ou de revenu, changement de politique).

**Temps 1 — perception et demande** (personnes en ordre aléatoire ; l'ordre n'a pas d'effet car les demandes sont arbitrées simultanément) :
1. mise à jour de la santé (7.4), puis de la scolarité liée à l'âge : inscription, fin d'études (7.6) ;
2. construction de la perception (besoins, exigences r_k, taux d'allocation passé, enveloppe, habitude) ;
3. décision (7.7) → demandes priorisées + trace.

**Temps 2 — arbitrage du foyer** :
4. transitions d'emploi, versement du revenu du travail, impôt à la source (7.2–7.3) ;
5. transferts publics en espèces ; intérêts sur l'épargne et la dette ; mise en commun (7.3) ; mise à jour du plafond de crédit (7.9) ;
6. engagements (logement, échéance) puis allocation par paliers (7.8) ; écritures de retrait, d'emprunt, de remboursement, de dépôt ;
7. notification des allocations ; vérification de l'équation de la dette et de la cohérence des allocations (7.12).

**Temps 3 — action et comptabilité** :
8. consommation financée par le pot (au bénéfice nominatif de chaque membre), complément depuis les portefeuilles, consommation publique en nature (7.6) ;
9. mise à jour des satisfactions et niveaux de besoins, et de la scolarité selon le paiement des frais (abandon) ;
10. vérification de la structure du Ledger, calcul NTA depuis le Ledger (7.10–7.11), vérification des identités NTA (7.12) — une violation arrête le run ;
11. observation (collecte) ; **puis** vieillissement d'un mois et transitions de profil (7.1).

## 4. Design concepts

- **Basic principles** : satisficing non compensatoire (Simon) ; continuum réactif → délibératif par `max_alternatives` et H ; NTA comme mesure ex post.
- **Emergence** : trajectoires de dette et d'épargne, volumes de transferts intra-familiaux, LCD par membre.
- **Adaptation** : aucune adaptation des règles ; le taux d'allocation et l'enveloppe du pas précédent orientent l'ordre et la projection des alternatives.
- **Objectives** : acceptabilité lexicographique des besoins attendus vs θ ; pas d'utilité.
- **Learning** : aucun.
- **Prediction** : projection naïve sur H mois à taux d'allocation constant ; pas d'actualisation.
- **Sensing** : propres états, allocations passées, épargne du foyer ; pas les demandes des autres.
- **Interaction** : via le budget commun (rationnement) et la mise en commun.
- **Stochasticity** : emploi (perte, retour), revenu informel log-normal d'espérance 1, épisodes de santé et gravité, impulsivité, ordre de perception ; un tirage par run décide de l'échantillonnage des invariants, sans effet sur les trajectoires. Sous-flux nommés seedés.
- **Collectives** : le foyer.
- **Observation** : tables Parquet par pas (personnes, foyer, écritures, demandes, décisions, événements, mesure NTA), écrites par blocs de 12 pas après la mesure et avant le vieillissement ; profils par âge et matrice annuelle des transferts ; métadonnées du run (`run.json`), y compris en cas d'échec d'un invariant (tables jusqu'au dernier pas complet, écritures du pas fautif) ; indicateurs calculés à partir de ces tables.

## 5. Initialization

| Membre | Profil | Âge | Emploi | Salaire de réf. (FCFA/mois) | Mise en commun |
|---|---|---|---|---|---|
| Père | father | 45 | formel | 250 000 | 1,0 |
| Mère | mother | 40 | informel | 120 000 | 0,8 |
| Jeune adulte | young_adult | 20 | étudiant (inscrit) | 60 000 si employé | 0,5 |
| Adolescent | adolescent | 15 | étudiant (inscrit) | — | — |
| Enfant | child | 9 | étudiant (inscrit) | — | — |
| Bébé | baby | 1 | inactif | — | — |

Actifs : pot 50 000, épargne 150 000, dette 0, posés au Ledger par écritures d'ouverture au pas −1 (exclues des NTA). Besoins : niveau 1 ; sécurité = épargne / (3 × dépense mensuelle initiale estimée). Santé 1. ω : père 0,5, mère 0,5 ; chef ONU : père. Poids d'allocation (avant normalisation) : 1 / 1 / 0,8 / 0,7 / 0,6 / 0,6. Les membres sans salaire de référence ni taux de mise en commun propres (adolescent, enfant, bébé) reçoivent ceux de la clé désignée par `economic_params.default_wage_key` et `household_rules.default_pooling_key` (`young_adult` par défaut) ; ils ne perçoivent un revenu qu'une fois employés. Toutes ces valeurs sont des **placeholders** : le run est marqué illustratif.

## 6. Input data

Aucune donnée externe n'est lue à l'exécution en V1 (source `synthetic`). Quelques paramètres reprennent toutefois des agrégats publiés de l'EHCVM 2018/2019 (ANSD, rapport final 2021), avec leur source page par page dans `economic_params.provenance_by_path` : salaires de référence du père (salaire moyen des hommes salariés du public, 258 918 FCFA/mois) et de la mère (salaire moyen des femmes salariées du privé, 76 963), pris dans la colonne non ventilée par sexe, frais d'éducation (60 539 FCFA par élève et par an, mensualisés et arrondis à 5 045, identiques à tous les âges scolaires), coût du logement (valeur dérivée : loyer moyen des locataires plus électricité et eau mensualisées, 69 725 FCFA/mois) et seuil de pauvreté par tête (333 440 FCFA par an). Ces montants sont en FCFA de 2018/2019, non déflatés ; les autres restent des placeholders et le run demeure illustratif. Les âges de bascule du déficit du cycle de vie publiés par le CREFAT (données 2011 : déficit de 0 à 29 ans, surplus de 30 à 63 ans, déficit à partir de 64 ans) servent de repère de contexte au contrôle qualitatif du signe du déficit par membre ; ce ne sont ni des paramètres ni des cibles de calibration. La part de malades ou blessés sur 30 jours (EHCVM, 23,5 %) borne la fréquence mensuelle des épisodes de santé simulés. Les scénarios fournissent des événements datés : `job_loss` (père, mois 36), `illness` (enfant, mois 48, gravité 0,6, 6 mois), `family_allowance` (10 000 FCFA par enfant de moins de 15 ans au pot dès le mois 24), `free_care` (soins pris en charge par l'État dès le mois 24), `economic_shock` (prix +20 %, revenu informel −15 % au mois 60).

## 7. Submodels

### 7.1 Vieillissement et transitions de profil
`age_months` augmente de 1 par pas. Le profil change lorsque l'âge atteint 5 ans (bébé → enfant), 13 ans (enfant → adolescent), 18 ans (adolescent → jeune adulte) ; θ est alors réinitialisé à l'aspiration initiale du nouveau profil. Les besoins actifs suivent les plages d'âge (`active_ages`), lues comme des intervalles semi-ouverts [min, max[. Le vieillissement et les transitions ont lieu en fin de pas, après la collecte : les tables d'un pas portent l'âge et le profil en vigueur pendant ce pas.

### 7.2 Travail et emploi
Revenu brut : `Yl = wage × W_t × labor_supply × labor_capacity × m`, avec m = 1 (formel) ou m ~ LogNormal(−σ²/2, σ), σ = 0,15 (informel). Transitions mensuelles : perte d'emploi p = 0,004 (formel) / 0,010 (informel) ; retour à l'emploi p = 0,05 / 0,10 selon le secteur du dernier emploi (informel si jamais employé), formel avec probabilité 0,2. Fin d'études (25 ans) ou abandon scolaire, à partir de l'âge minimal de travail (15 ans) ⇒ chômeur en recherche ; un inactif devient étudiant à l'inscription scolaire. Seules les personnes dotées de la capacité `work` sont éligibles au travail : sans elle, un chômeur ne retrouve pas d'emploi et aucun revenu n'est versé (décision J9). L'âge minimal de travail s'applique aussi à la fin d'études, sans effet tant que l'âge de fin d'études dépasse 15 ans. Chaque personne garde le secteur de son dernier emploi et compte ses mois consécutifs en emploi et au chômage ; son offre de travail vaut 1 en emploi et 0 sinon. Les transitions sont appliquées au début du Temps 2, avant le versement : une personne qui perd son emploi ce mois ne perçoit pas de revenu ce mois. Chaque personne tire à chaque pas, quel que soit son état, deux uniformes (flux `employment` : transition, puis secteur de l'emploi trouvé) et une normale (flux `income_shocks` : m) ; le nombre de tirages ne dépend pas de la trajectoire, de sorte que deux scénarios de même seed partagent les mêmes nombres aléatoires.

### 7.3 Impôt et mise en commun
Impôt à la source : 10 % du revenu formel, 0 % informel. Mise en commun : `pooling_rate × (Yl − impôt)` vers le pot ; le reste reste au portefeuille. Ordre des écritures : pour chaque personne payée, `LABOR_INCOME` puis `TAX` ; les `POOLING` suivent, après tous les revenus (10 §8.1). Les salaires sont revalorisés une fois par an, `W_t = (1 + g)^⌊t/12⌋`. Les montants sont arrondis au centime (arrondi bancaire) à chaque écriture.

### 7.4 Santé
Hors épisode : probabilité mensuelle d'épisode selon l'âge (0,06 / 0,03 / 0,02 / 0,04 à 0, 5, 18, 50 ans) ; gravité ~ N(0,25 ; 0,10) bornée [0,05 ; 0,9] retranchée à la santé ; coût de l'épisode (25 000 FCFA avant 18 ans, 40 000 ensuite, × P_t) demandé une fois. Récupération : +0,15/mois si soigné, +0,03 sinon ; fin d'épisode quand la santé revient à 0,05 du niveau antérieur ou après 6 mois. Hors épisode : +0,01/mois jusqu'à 1. Capacité de travail : `clip((santé − h_min)/(1 − h_min), 0, 1)`, h_min = 0,3, recalculée à chaque pas, y compris aux pas de survenue et de guérison (décision J12). Le coût de l'épisode est indexé sur P_t au mois de survenue. Chaque personne tire à chaque pas, quel que soit son état, une uniforme (survenue) puis une normale (gravité) dans son flux `health` : le nombre de tirages ne dépend pas de la trajectoire.

### 7.5 Besoins
`level_k,t = ρ_k·level_k,t−1 + (1 − ρ_k)·sat_k,t` avec ρ = 0,5 (alimentation, repos), 0,8 (santé), 0,9 (éducation, logement, sécurité). Satisfactions : alimentation et soins de routine = dépense / exigence par âge (bornée à 1) ; éducation = 1 si frais payés, 0 sinon ; logement = part payée / part due ; repos = `clip(1 − 0,6·max(0, labor_supply − 0,8) − fatigue, 0, 1)` (fatigue = 0 en V1) ; santé en épisode = 1 si soigné, sinon 0,2 × ratio de routine ; sécurité = épargne / (3 × dépense mensuelle moyenne sur 12 mois), commune au foyer ; au pas 0, la dépense de référence est la somme du logement et des exigences d'alimentation, de soins de routine et de frais d'éducation des inscrits, et le niveau initial de sécurité vaut cette satisfaction. Un besoin qui devient actif avec l'âge part du niveau 1, sauf la sécurité, qui prend la valeur commune du foyer. Exigences : r_k(âge) × P_t, tables constantes par morceaux ; une exigence nulle est réputée satisfaite. Logement : coût du foyer × P_t réparti selon l'échelle OCDE modifiée (chef 1 ; autres membres de 14 ans et plus 0,5 ; plus jeunes 0,3), au centime, le dernier membre (ordre des identifiants) recevant le résidu d'arrondi.

### 7.6 Scolarité et consommation publique
Inscription au premier mois où l'âge atteint 6 ans, frais demandés dès ce mois (décision J11) ; frais mensuels indivisibles par âge ; poursuite automatique après le secondaire (19 ans) ; trois refus consécutifs des frais demandés ⇒ abandon (un mois sans demande ne compte pas et ne remet pas le compteur à zéro ; décision J21) ; satisfaction d'éducation d'un inscrit : 1 si les frais du mois sont payés en entier, 0 sinon ; 0 après abandon ; 1 avant l'âge scolaire et après la fin d'études ; fin d'études à 25 ans. Consommation publique en nature (Cg) : éducation (6 000 / 9 000 / 12 000 FCFA selon l'âge) pour tout inscrit ; santé de routine (1 000 à 3 000 selon l'âge).

### 7.7 Décision (satisficing)
1. Besoins demandables : actifs, monétaires, hors logement (engagement du foyer), à exigence non nulle, sous réserve des capacités (`consume` pour l'alimentation et les soins de routine, `study` et inscription pour l'éducation, `save` pour l'épargne) ; épargne seulement pour les propriétaires (ω > 0). Au premier mois d'un épisode de maladie, le soin d'épisode est une dimension distincte de la routine, demandable avec `seek_care` si la santé est attendue (décision J13).
2. Alternatives = paniers de montants par besoin, niveaux {plein = r_k, réduit = 0,7·r_k, minimal} (indivisibles : {r_k, 0}, soit l'éducation et le soin d'épisode ; la routine de santé est divisible, minimum 0 ; épargne : {ω·écart/12, ω·écart/24, 0}). Ordre de saillance : panier habituel, ramené aux niveaux du pas courant (dimension nouvelle au niveau plein ; indivisible repris au r courant ; divisible borné entre minimum et plein ; épargne plafonnée au niveau plein), puis ordre lexicographique « plein d'abord » selon `attended_needs` ; si H ≥ 1, les paniers dont le total ne dépasse pas l'enveloppe attendue passent en tête ; l'enveloppe (montant accordé au mois précédent + portefeuille) est ramenée aux prix du mois, × P_t / P_t−1 (décision J22). Seules les `max_alternatives` premières sont examinées.
3. Projection sur t = 0..H, à partir du niveau courant : `n̂_t = ρ·n̂_t−1 + (1 − ρ)·ŝ`, ŝ = min(1, montant × ê / r), ê = 1 si le panier tient dans l'enveloppe, sinon le taux accordé au pas précédent. Santé : la satisfaction de 7.5 appliquée au panier, soit hors épisode le ratio de routine, en épisode 1 si la personne est déjà soignée ou si le soin d'épisode demandé est attendu en entier (ê de la santé appliqué au soin d'épisode), sinon 0,2 × ratio de routine (décision J14). Épargne : ŝ_t = min(1, (épargne + (t+1)·montant/ω·ê) / cible), l'autre propriétaire étant supposé épargner symétriquement ; cible = 3 × moyenne des consommations privées du foyer sur les 12 derniers pas disponibles (mois courant compris quand il est mesuré au Temps 3 ; dépense initiale avant le premier Temps 3 ; décision J24). Besoins attendus mais non demandables (logement, repos) : satisfaction du pas précédent. Score `s_k = moyenne des n̂_t`.
4. Acceptable si `s_k ≥ θ_k` pour tout besoin attendu (ou pour le seul premier, avec probabilité ι). Choix : première alternative acceptable ; à défaut, repli lexicographique sur le premier besoin non satisfaisable. Règle « réactive » si `max_alternatives = 1` et H = 0.
5. Sortie : une demande par dimension à montant positif (palier : essentiel pour l'alimentation et le soin d'épisode ; éducation ; autre pour les soins de routine ; épargne), priorité = rang du besoin (le soin d'épisode prend celui de la santé), montant minimal défini au point 2. Offre de travail : 1 si la personne est employée, 0 sinon. Un tirage du flux `decision_ties` par décision (impulsivité ι).

### 7.8 Allocation du foyer
Financement dans l'ordre pot → épargne → emprunt. Engagements d'abord : logement (coût du foyer × P_t, réparti selon l'échelle OCDE modifiée 1 / 0,5 / 0,3 ; au prorata des parts s'il ne peut être payé en entier), puis échéance = 5 % × (dette du mois précédent + intérêts du mois) (`min_repayment_share`). Puis paliers essentiel → éducation → autre → épargne : demande satisfaite si les ressources suffisent ; sinon indivisibles accordés en entier par poids décroissant tant qu'ils tiennent, divisibles au prorata poids × montant avec plancher. L'emprunt n'est mobilisable que pour les engagements et l'essentiel, dans la limite du plafond ; l'épargne n'est pas mobilisée pour le palier épargne. Mode unitaire : poids égaux et priorités du chef. Les montants accordés sont dépensés par le pot au bénéfice nominatif du membre ; le logement l'est à hauteur du montant effectivement payé. Une demande partielle ou refusée (hors épargne) peut être complétée depuis le portefeuille personnel : un indivisible seulement si tout le manque est payable, un divisible jusqu'au solde du portefeuille, par priorité croissante. Un soin d'épisode payé en entier (pot ou portefeuille) rend la personne « soignée » pour tout l'épisode. Pas d'argent de poche en V1 (décision J23).

Rationnement dans un palier : indivisibles examinés un à un par poids décroissant (puis priorité, puis identifiant), accordés s'ils tiennent dans le reste ; divisibles au prorata poids × demande, arrondis au centime inférieur, une part plafonnée à la demande voyant son excédent redistribué ; les demandes sous leur minimum sont refusées une à une, la plus éloignée de son minimum d'abord, et leur part redistribuée. Le mode unitaire prend les priorités (`attended_needs`) du membre désigné par `unitary.priority_owner`. Chaque personne retient de son allocation, pour la perception du pas suivant : son panier demandé (habitude, soin d'épisode exclu), le taux accordé par besoin (ê) et son enveloppe (montant accordé + portefeuille).

### 7.9 Crédit, dette, épargne
Taux mensuels issus des taux annuels (épargne 3 %, dette 18 %). `debt_t = debt_t−1 + intérêts + emprunts − remboursements`. Intérêts courus au début du Temps 2, avant la mise en commun : sur l'épargne (`ASSET_INCOME`) et sur la dette du mois précédent. Plafond : 3 × moyenne du revenu total du foyer (revenu du travail, revenus d'actifs, transferts reçus) des 12 mois précédents ; au pas 0, 3 × revenu du travail réalisé du mois. Événements : début et fin d'arriérés, plafond atteint (un palier emprunteur reste insatisfait, marge épuisée). Arriérés comptés si l'échéance n'est pas intégralement payée.

### 7.10 Mesure NTA (comportementale)
Par personne et par pas, depuis le Ledger : Yl, Cf, Cg, impôts, transferts publics, transferts intra-ménage, revenus d'actifs Ya, épargne S. Les transferts intra-ménage découlent de la **règle d'attribution du pot commun** : le pot, l'épargne et la dette appartiennent aux propriétaires selon ω ; une mise en commun par k transfère `x·ω_j` à chaque autre propriétaire j ; une dépense du pot au bénéfice de b est un transfert `x·ω_j` de chaque propriétaire j ≠ b vers b ; Ya et S du foyer sont attribués selon ω. Identité vérifiée :
`C_i − Yl_i = (τ⁺_i − τ⁻_i) + (Ya_i − S_i)`, avec `C = Cf + Cg`, `S_i = Δwallet_i + ω_i·Δ(pot + épargne − dette)`.

La mesure a lieu en fin de Temps 3, avant le vieillissement ; elle n'écrit rien. Les variations de soldes comparent la fin du pas à la fin du pas précédent ; au pas 0, la référence inclut les soldes d'ouverture, exclus du calcul. Les montants restent exacts, sans arrondi intermédiaire.

Les lignes mensuelles sont agrégées par âge entier en moyennes annuelles par tête, puis normalisées par la moyenne simple, sur les âges 30 à 49 présents, du revenu du travail moyen de chaque âge ; sans référence, les colonnes normalisées sont nulles. Les transferts intra-ménage sont sommés par année simulée.

### 7.11 Imputation ONU (comparaison)
Le chef de ménage détient tous les actifs du foyer. Pour chaque non-chef : `τ_imp_i = Cf_i + Δwallet_i − (Yl_i − impôt_i + transferts publics en espèces_i)` ; le chef finance la somme : `τ_imp_head = −Σ τ_imp_i`. L'écart `τ_behav − τ_imp` est enregistré (résultat étudié au Chap. 8). Les deux calculs sont indépendants.

### 7.12 Invariants (échec dur)
Double entrée (somme des soldes nulle) ; variation de chaque compte = entrées − sorties ; non-négativité des actifs ; identité NTA individuelle (ε = 0,01 FCFA) ; somme nulle des transferts intra-ménage ; équation de désépargne du foyer `ΣYl + ΣYa + transferts publics en espèces nets d'impôts + transferts inter-ménages nets − ΣCf = ΣS` ; équation de la dette ; toute consommation a un besoin et un bénéficiaire membre du foyer ; cohérence des allocations ; Σω = Σw = 1 et ω ≥ 0 ; somme nulle des transferts imputés ; concordance entre la collecte et le Ledger (branchée avec la collecte). L'équation de la dette et la cohérence des allocations sont vérifiées en fin de Temps 2, la structure du Ledger en fin de Temps 3, les identités NTA après la mesure. La concordance entre la collecte et le Ledger est vérifiée après la collecte, sur les valeurs écrites, quand les lignes par personne sont collectées. Une violation arrête le run. Les invariants sont vérifiés à chaque pas ; après la porte V1, une campagne peut ne vérifier à chaque pas qu'une fraction `checks.invariant_run_sample_rate` des runs, les autres l'étant tous les `checks.invariant_period_unsampled` pas et à leur dernier pas.
