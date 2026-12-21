# Sources T-108 — Durée des cycles, année scolaire, âge d'entrée à l'école

> Note de sourcing du 2026-12-21, rédigée d'après le compte rendu du bibliothécaire pour le ticket T-108 (inscription à la rentrée, ODD v1.0 SM1, SM10, SM11 ; ODD v2 SM6.1 ; J87).
> **Statuts.** *vérifié* : passage lu dans le document désigné. *calcul* : valeur dérivée de passages lus, non écrite telle quelle. *à vérifier* : non lu dans une source primaire.
> Toutes les pages web ont été consultées le 2026-12-21. Aucun taux de scolarisation observé n'est relevé ici : P8 et P10 sont des patterns de validation (règle 11). Le chapitre de l'ANSD cité au point 1 en contient : ne pas l'ouvrir pour régler le modèle.

## 1. Durée des cycles : 6 + 4 + 3 = 13 années (`schooling.higher_education_years`)

| Cycle | Durée | Passage | Statut |
|---|---|---|---|
| Élémentaire | 6 ans | Décret n° 79-1165 du 20 décembre 1979, JO n° 4753 du 1er mars 1980, p. 225, rapport de présentation : « Il a donc été proposé de ramener la scolarité à 6 ans et de supprimer la classe de transition. » L'art. 1er énumère les six cours. [PDF](https://www.vie-publique.sn/docs/1e6dab4d-6614-427b-80d7-d471a0eb98cc/JO-4753-du-01-mars-1980.pdf) | vérifié |
| Moyen | 4 classes | Décret n° 72-863 du 13 juillet 1972, JO n° 4274 du 1er février 1973, art. 1er, p. 279 : « Il comprend les classes de 6e, 5e, 4e et 3e. » [PDF](https://www.vie-publique.sn/docs/64dfdb51-9b8e-44c3-9d09-d7ca491634af/JO-4274-du-01-fevrier-1973.pdf) | vérifié ; « 4 » : calcul |
| Secondaire | 3 classes | Décret n° 72-864 du 13 juillet 1972, même JO, art. 1er, p. 298 : « Il comprend les classes de seconde, première et terminales. » Art. 6, p. 299 : « Les études secondaires générales sont sanctionnées par le baccalauréat. » | vérifié ; « 3 » : calcul |

Structure actuelle confirmée par l'ANSD, *Situation économique et sociale du Sénégal 2019*, chap. II « Éducation », janvier 2022, ISSN 0850-1491, p. 43, note 5 : « 3-5 ans pour le préscolaire, 6-11 ans pour le primaire, 12-15 ans pour le moyen et 16-18 ans pour le secondaire. » ([PDF](https://www.vie-publique.sn/docs/3b8cfa6d-0d3e-427f-bc23-f5f640ba80fd/situation-economique-et-sociale-du-senegal-ses-2019-education-ansd.pdf) ; vérifié.) Recoupement : Banque mondiale, WDI, `SE.PRM.DURS` = 6 et `SE.SEC.DURS` = 7.

**Réserves.** Le total de 13 est un calcul. La loi d'orientation n° 91-22 ne donne aucune durée (son art. 8 renvoie à un décret) : ne pas la citer ici. Les trois décrets sont antérieurs à cette loi, et leur vigueur actuelle n'a pas été contrôlée.

## 2. Rentrée en octobre, dix mois (`schooling.opening_month`, `schooling.validation_months`)

Décret n° 2023-1928 du 14 septembre 2023, JO n° 7665 du 7 octobre 2023, art. 1er, p. 1185 : « L'année scolaire 2023/2024 démarre le lundi 02 octobre 2023 à 08 heures et se termine le mercredi 31 juillet 2024 à 18 heures. » Les grandes vacances vont jusqu'au 7 octobre 2024 (p. 1186). ([PDF](https://www.vie-publique.sn/docs/a1d82cad-951f-4d86-a62d-aafb3c0fde22/JO-7665-du-07-octobre-2023.pdf) ; vérifié.)

**Réserves.** « Dix mois », d'octobre à juillet, est un calcul. La date est fixée chaque année : en 2020/2021, l'année est allée de novembre à août (décret n° 2020-2297, lu par extraits, à vérifier). Les universités fixent leur propre calendrier, hors du champ du décret : le modèle applique la même rentrée aux étudiants.

## 3. Entrée à 6 ans (`schooling.first_age`)

Décret n° 79-1165, art. 2, p. 225 : « Sont admis au cours d'initiation les enfants âgés de six ans révolus au 31 décembre de l'année d'inscription. » (vérifié.)

**Simplification du modèle.** L'enfant est concerné s'il a six ans révolus à la rentrée (ODD v1.0 SM1). Un enfant qui a six ans entre octobre et décembre entre donc un an plus tard que ne le permet le décret.

## 4. Obligation et gratuité de 6 à 16 ans

Loi n° 2004-37 du 15 décembre 2004, art. 1er (art. 3 bis de la loi n° 91-22), JO n° 6202 du 22 janvier 2005, p. 52 : « La scolarité est obligatoire pour tous les enfants des deux sexes âgés de 6 ans à 16 ans. » et « La scolarité obligatoire est assurée gratuitement au sein des établissements publics d'enseignement. » ([PDF](https://www.vie-publique.sn/docs/6253e214-c8ea-419e-8baa-12738a4a9c33/JO-6202-du-22-janvier-2005.pdf) ; vérifié.)

**Dans le modèle.** L'inscription reste une décision du chef qui dépend d'un coût : `needs.education_cost_by_years` est la dépense moyenne observée par élève (EHCVM), non un droit d'inscription. L'obligation légale n'est pas représentée : elle n'entre ni dans les options, ni dans la situation (ODD v2 SM6.1 ⚑, J87).

## 5. Borne de 25 ans (`schooling.last_age`)

Aucune source externe : hypothèse de l'ODD v1.0 (SM10), non fondée par les textes lus.
