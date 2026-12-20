# Sources T-105 — TVA, convention NTA des taxes sur les produits, consommation publique (Cg), transferts intra-ménage, normalisation

> Note de sourcing rédigée le 2026-12-19 par le bibliothécaire pour le ticket T-105 (mesure NTA, ODD v1.0 SM14–SM15, J49, J73).
> **Rien n'est tranché ici.** Cette note ne modifie ni `config/`, ni l'ODD, ni le code, ni `docs/DECISIONS.md`. Les choix listés en fin de note reviennent à l'auteur (J73).
>
> **Statuts.** *vérifié* : valeur ou passage lu dans la source primaire désignée. *à vérifier* : valeur non lue dans une source primaire, ou lue dans une source qui ne couvre pas l'année visée. *calcul* : valeur dérivée par le bibliothécaire à partir de valeurs vérifiées (formule donnée), non lue telle quelle dans une source.
>
> **Années.** Les profils CREFAT portent sur les données **2011** (ESPS 2) ; le PDF date de 2016 (voir `docs/sources/INVENTAIRE_NTA_SENEGAL_2016.md`). L'EHCVM porte sur 2018/2019 (rapport ANSD 2021).

## Documents lus

| Clé | Référence complète | Exemplaire lu |
|---|---|---|
| [ONU2013] | United Nations, Department of Economic and Social Affairs, Population Division (2013). *National Transfer Accounts Manual: Measuring and Analysing the Generational Economy*. New York : United Nations. ISBN 978-92-1-151503-9 ; eISBN 978-92-1-056283-6 ; n° de vente E.13.XIII.6. | PDF https://desapublications.un.org/file/677/download, lu en entier. Pages citées = pages de l'exemplaire lu ; **contrôler la correspondance avec la pagination imprimée avant toute citation dans le mémoire**. Une mise à jour de l'annexe E (2014) est signalée sur ntaccounts.org ; non lue. |
| [CGI2012] | République du Sénégal. *Code général des impôts*, loi n° 2012-31 du 31 décembre 2012, publiée au Journal officiel n° 6706 du 31-12-2012. | Version portant le filigrane de la DGID, déposée par le Sénégal auprès de l'OMS (CCLAT) : https://extranet.who.int/fctcapps/sites/default/files/2023-04/senegal_annex2_tax_code_2012.pdf. Texte **d'origine, non consolidé** ; formule finale « Fait à Dakar, le » sans date. Pages citées = pagination imprimée. |
| [WDI] | Banque mondiale, *World Development Indicators*, API v2, séries `SE.XPD.PRIM.PC.ZS`, `SE.XPD.SECO.PC.ZS`, `SE.XPD.TERT.PC.ZS`, `SH.XPD.GHED.PC.CD`, `NY.GDP.PCAP.CN`, pays SEN. | Interrogation de l'API le 2026-12-19 ; champ `lastupdated` = 2026-12-16. L'organisme d'origine des séries (ISU/UIS, OMS GHED) n'a pas été confirmé dans les métadonnées. |

---

## Point 1 — TVA au Sénégal

### 1.1 Texte légal et taux

| Élément | Valeur | Source | Statut |
|---|---|---|---|
| Taux normal | **18 %** | [CGI2012] art. 369, p. 143 | vérifié (texte de 2012, en vigueur à partir de 2013) |
| Taux réduit | 10 %, limité à l'hébergement et à la restauration des établissements touristiques agréés | [CGI2012] art. 369, p. 143 | vérifié (hors du panier d'un foyer du modèle) |
| Base hors TVA | le prix de vente est la base, TVA exclue | [CGI2012] art. 364-2 et 365-1, p. 142 | vérifié |
| Taux en 2011 (année des données CREFAT) | — | CGI antérieur, loi n° 92-40 du 9 juillet 1992 (abrogée par [CGI2012] art. 720) ; non lu | **à vérifier** |
| Taux en 2018–2019 (années de l'EHCVM) | — | modifications du CGI non lues : loi n° 2015-06, loi n° 2018-10 (liens en fin de note) | **à vérifier** (des sources secondaires indiquent 18 %, ce qui ne suffit pas pour une vérification) |

Citations exactes :

- [CGI2012] art. 369, p. 143 : « Le taux de la TVA est fixé à 18%. Ce taux est réduit à 10% pour les prestations d'hébergement et de restauration fournies par les établissements d'hébergement touristique agréés. »
- [CGI2012] art. 365-1, p. 142 : « Ils sont toutefois déterminés avant l'application de la taxe sur la valeur ajoutée. »
- [CGI2012] art. 364-2 : la base comprend « les impôts, droits, prélèvements et taxes, à l'exception de la TVA elle-même ».

Pour un bien taxé, on a donc prix payé = base × (1 + 0,18). C'est cohérent avec la formule de l'ODD (SM14) `Cf_i = Cf_payé_i / (1 + tva)`, **mais seulement pour la part taxée du panier** (voir 1.2).

### 1.2 Exonérations qui touchent la consommation d'un foyer

[CGI2012] art. 361, pp. 139–141, « Sont exonérées de taxe sur la valeur ajoutée : ». Alinéas qui concernent la consommation d'un foyer (citations exactes) :

- a. « les prestations d'hospitalisation, y compris le transport des blessés et malades, les prestations de soins à la personne, réalisées par les centres hospitaliers, centres de soins ou par des organismes assimilés, et les prestations de soins rendus par les membres du corps médical et paramédical »
- b. « les livraisons de médicaments et produits pharmaceutiques, ainsi que les livraisons de matériels et produits spécialisés pour les activités médicales figurant sur la liste prévue à l'annexe I du présent livre ». L'annexe I (pp. 171–176) comprend notamment les préparations pour l'alimentation des enfants conditionnées pour la vente au détail, les biberons et les moustiquaires imprégnées.
- c. « les livraisons de produits alimentaires non transformés et de première nécessité dont la liste est fixée par arrêté du Ministre chargé des finances ». **L'arrêté n'a pas été lu** : la liste est à vérifier.
- d. « l'enseignement scolaire ou universitaire rendu par des établissements publics ou privés, ou par des organismes assimilés »
- e. « les livraisons d'eau et d'électricité fournies à un foyer dont la consommation n'excède pas la tranche sociale. Cette tranche sociale est fixée par arrêté du Ministre chargé des Finances ». Arrêté non lu.
- k. « les locations d'immeubles nus à usage d'habitation »
- t. le transport public de voyageurs, sauf option (voir aussi art. 353)
- x. « le gaz butane à usage domestique »
- Autres alinéas : f. opérations bancaires et d'assurance (taxation spécifique) ; i. livres et journaux ; v. semences, engrais et aliments du bétail.

### 1.3 Opérations hors champ ou sans TVA facturée

- [CGI2012] art. 352, p. 136 : la TVA s'applique aux opérations « effectuées à titre onéreux par un assujetti agissant en tant que tel, à l'exclusion des activités agricoles et des activités salariées au sens du Code du travail ». Vérifié.
- [CGI2012] art. 353 : les ventes de produits de la pêche, les ventes de leur production par les agriculteurs et le transport public de voyageurs ne sont imposables que sur option. Vérifié.
- [CGI2012] art. 134–135, p. 56 : la contribution globale unique (CGU), réservée aux personnes physiques dont le chiffre d'affaires ne dépasse pas 50 M FCFA, est, selon le texte, « représentatif des impôts et taxes ci-après », liste qui comprend la « taxe sur la valeur ajoutée ». Art. 448-2 : les redevables de la CGU « ne sont pas autorisés à mentionner le montant de la TVA exigible sur l'opération ». Vérifié.
- Autres taxes indirectes sur la consommation, distinctes de la TVA : boissons (art. 413), café (art. 426), thé (art. 428), corps gras alimentaires (art. 431), tabacs (art. 434), cosmétiques (art. 442), produits pétroliers (art. 444). Vérifié. Un paramètre `tva` unique n'en tient pas compte.

**Conséquence documentaire.** L'achat au détail auprès d'un petit commerçant au régime de la CGU, l'autoconsommation et l'achat direct à un agriculteur ou à un pêcheur ne portent pas de TVA facturée. Une part importante du panier d'un foyer modeste est en outre exonérée : soins, médicaments, enseignement, aliments de base non transformés, eau et électricité de la tranche sociale, loyer nu, butane. **Appliquer 18 % à la totalité de `Cf_payé` surestime donc la TVA réellement contenue dans la consommation d'un tel foyer.** Le texte de loi l'établit qualitativement ; l'ampleur de la surestimation n'a pas été mesurée.

### 1.4 Taux effectif ou part taxée

**Aucune valeur vérifiée.** Pistes trouvées, non lues :

- FERDI, note B272 sur la capacité fiscale dans l'UEMOA. Un résumé de recherche indique que la C-efficacité y rapporte les recettes de TVA au taux normal × la consommation finale des ménages. Lien en fin de note. À vérifier.
- FMI, Selected Issues Paper 2025 sur le Sénégal (lien en fin de note). Non lu. À vérifier.
- Recalcul possible par l'auteur, deux voies :
  - recettes de TVA intérieure (TOFE) ÷ consommation finale des ménages (comptes nationaux ANSD), sur la même année ;
  - part taxable du panier calculée par fonction de consommation (EHCVM) × 18 %.

  Aucune de ces sources n'a été lue ici.

### 1.5 Choix pour l'auteur (point 1)

1. Taux légal (18 %) ou taux effectif (valeur à établir, statut à vérifier tant qu'aucune source n'est lue).
2. Taux unique sur tout `Cf_payé`, ou taxe sur les seules catégories taxées. Le manuel ONU recommande la seconde voie (point 2, [ONU2013] p. 93).
3. Année de référence du taux : le texte vérifié vaut à partir de 2013. Il ne couvre ni 2011 (CREFAT) ni, avec certitude, 2018–2019 (EHCVM).

---

## Point 2 — Convention NTA des taxes sur la consommation (Q-L ; J49 (1) [À VÉRIFIER])

### 2.1 Ce que dit le manuel (vérifié, [ONU2013])

- p. 29, §2.2.5 : « Second, in SNA, taxes on products and production are a component of GDP and are not allocated to labour or capital. In NTA, we estimate labour income, capital income and consumption before taxes on products and production are assessed. »
- p. 30, §2.3.2 : « The aggregate values in NTA are taken prior to the assessment of taxes on products and production. »
- p. 76, §4.3.1 : « If the tax is assessed on goods and services when they are produced, delivered, sold or transferred, these are classified in SNA as "taxes on products" and NTA attributes these to consumption. An example is value added tax. In SNA taxes on products are included in final consumption expenditure, but in NTA taxes on products are not counted as consumption. Hence, taxes on products are subtracted from final consumption expenditure. »
- p. 76, §4.3.1 : « Taxes on products and production less subsidies are included in outflows from age groups that, along with other taxes and revenues, fund public transfer outflows. »
- p. 77, tableau 4.4 : « Taxes on products | Tax on consumption; consumption reduced. »
- p. 78, §4.3.3 : « First, all taxes including taxes less subsidies on products and production are classified as a public transfer outflow in NTA. »
- p. 91, §5.2 : « Private consumption in NTA is equal to final consumption expenditures for the household and NPISH ... sectors, minus taxes less subsidies on products. »
- p. 93 : « Subtracting taxes less subsidies on products. This adjustment applies to private consumption, and should be made to the subcategory that is being taxed. For example, if the taxes on products come from sales taxes on goods and services but health care and education are not taxed, subtract the total amount from the total for private other consumption (excluding owner-occupied housing)… »
- p. 125, §6.3.3, étape 3 : « …taxes on consumption such as value added taxes (VAT) or sales taxes can be assumed to have the same age pattern as total private consumption or components of private consumption that depend on the details of the tax systems, e.g., treatment of consumption and education. » Le tableau 6.6 rattache la TVA à la base fiscale « Consumption ».
- p. 198, glossaire, entrée *Labour income* : « It also includes a portion of indirect taxes less subsidies, and so reflects basic prices instead of market prices. » (Cette part concerne les taxes sur la **production**, pas la TVA.)

### 2.2 Lecture pour le modèle

- La consommation privée NTA se mesure **hors taxes sur les produits** (prix de base). La formule SM14 `Cf_i = Cf_payé_i / (1 + tva)` est conforme au principe.
- La TVA est un **flux sortant de transferts publics** (τg⁻), imputé à l'âge selon la consommation taxée : tableau 4.4, p. 78, p. 125. La formule SM14 `τg⁻_i = tva/(1+tva) · Cf_payé_i` est conforme au principe, avec la réserve de la p. 93 sur les seules catégories taxées.
- La parenthèse de J49 (1), « taxes sur les produits rattachées aux revenus », **ne correspond pas au manuel pour la TVA**. Ce sont les taxes sur la *production* qui sont rattachées aux revenus du travail et du capital (glossaire p. 198). Les taxes sur les *produits* sont rattachées à la consommation (p. 76).
- **Point ouvert sur P3.** J49 (`docs/DECISIONS.md`, l. 178) écrit : « `Cf_payé`, au prix du marché comme les profils CREFAT, est enregistré pour P3 ». Or l'inventaire du PDF CREFAT relève des « prix 2011 non déclarés comme tels » et des « prix courants implicites » (`docs/sources/INVENTAIRE_NTA_SENEGAL_2016.md`, l. 188 et 192) : la base de prix des profils CREFAT 2011 (marché ou hors taxes sur les produits) **n'est pas documentée**. Si le CREFAT a suivi le manuel, sa consommation C est hors taxes sur les produits (p. 91), et la grandeur à comparer à P3 serait `Cf` et non `Cf_payé`. Statut : **à vérifier** (source à demander au CREFAT ou au rapport méthodologique, non lu).

---

## Point 3 — Dépense publique d'éducation par élève et par niveau

### 3.1 Méthode du manuel (vérifié, [ONU2013] pp. 101–102, §5.3.2)

- Coût unitaire par niveau = dépense publique du niveau ÷ effectif scolarisé dans le public. Consommation publique d'éducation par âge = taux de scolarisation dans le public × coût unitaire, sommé sur les niveaux.
- Citation : « Note that the calculation is based on the assumption that the unit cost of public education within each level does not vary by age. »

Dans le modèle, Cg d'éducation est affecté à l'élève simulé selon son niveau (ODD SM14). Seul le **coût unitaire** est un paramètre DIRECT. Les taux de scolarisation observés ne doivent pas entrer (voir le contrôle de la règle 11 ci-dessous, P10).

### 3.2 Valeurs (WDI, % du PIB par habitant, dépense publique par élève)

| Niveau | Série | 2011 | 2018 (dernière année disponible) | Statut |
|---|---|---|---|---|
| Primaire | `SE.XPD.PRIM.PC.ZS` | 14,63009 | 10,90433 | vérifié (valeur de l'API) |
| Secondaire (moyen + secondaire, **non séparés**) | `SE.XPD.SECO.PC.ZS` | 21,36241 | 11,4156 | vérifié (valeur de l'API) |
| Supérieur | `SE.XPD.TERT.PC.ZS` | 144,37938 | 131,01343 | vérifié (valeur de l'API) |

Autres années disponibles (primaire / secondaire / supérieur) :

| Année | Primaire | Secondaire | Supérieur |
|---|---|---|---|
| 2016 | 11,80185 | 11,42773 | 143,13554 |
| 2015 | 13,74234 | 20,54068 | 176,3571 |
| 2014 | 14,66828 | 24,6833 | 165,66626 |
| 2013 | 15,07399 | 20,89553 | 196,56276 |
| 2012 | 14,49724 | 18,64888 | 134,91446 |
| 2010 | 16,7507 | 25,26933 | 191,35265 |

Aucune valeur après 2018 n'a été renvoyée par l'API. Aucune série distinguant le moyen (secondaire inférieur) n'a été interrogée.

### 3.3 Conversion en FCFA par an (calcul)

Formule : coût unitaire (FCFA/an) = ratio (%) / 100 × PIB par habitant en monnaie locale courante (`NY.GDP.PCAP.CN`, vérifié : 647 814,14 FCFA en 2011 ; 927 684,43 FCFA en 2018).

| Niveau | 2011 (FCFA/an) | 2018 (FCFA/an) | 2018 (FCFA/mois = an ÷ 12) | Statut |
|---|---|---|---|---|
| Primaire | ≈ 94 776 | ≈ 101 158 | ≈ 8 430 | calcul |
| Moyen et secondaire (série « secondaire ») | ≈ 138 389 | ≈ 105 901 | ≈ 8 825 | calcul |
| Supérieur | ≈ 935 310 | ≈ 1 215 391 | ≈ 101 283 | calcul |

Détail du calcul pour 2018 : 927 684,43 × 0,1090433 = 101 157,77 FCFA/an, soit 8 429,81 FCFA/mois ; 927 684,43 × 0,114156 = 105 900,74 FCFA/an, soit 8 825,06 FCFA/mois ; 927 684,43 × 1,3101343 = 1 215 391,19 FCFA/an, soit 101 282,60 FCFA/mois.

Réserves :

1. La série `NY.GDP.PCAP.CN` saute de 681 498 FCFA (2013) à 832 612 FCFA (2014), soit + 22 % en un an. Un changement d'année de base des comptes nationaux est possible (non vérifié). Si les ratios WDI ont été calculés sur un autre millésime du PIB, cette conversion ne restitue pas le coût unitaire d'origine. Il faut donc **vérifier contre une source en FCFA** : RESEN Sénégal, lois de finances ou annuaire statistique du ministère de l'Éducation, non lus.
2. La chute du ratio secondaire entre 2015 (20,5) et 2016 (11,4) n'est pas expliquée. Il peut s'agir d'une rupture de série ; à vérifier avant de retenir 2016 ou 2018.
3. `config/needs.yaml` contient un coût de scolarité **privé** (ANSD 2021, EHCVM 2018/2019, tableau V-8, p. 55). Il ne doit pas être confondu avec ce coût **public**.

---

## Point 4 — Consommation publique de santé par âge

### 4.1 Profil NTA de consommation publique de santé (CGH) pour le Sénégal

- Le PDF CREFAT (données 2011) ne contient ni Cf, ni Cg, ni la santé (inventaire, section correspondante). **Pas de profil CGH 2011 disponible dans le dépôt.**
- Des documents ntaccounts.org sur le Sénégal portent sur les **données 2005** (ESPS 2005) : présentation Dramani et Ndiaye `SS10_S2c_Senegal.pdf`, « Senegal report », présentation Dramani. Un résumé de recherche indique une désagrégation de la santé par grands groupes d'âge. **Non lus.** L'inventaire interdit de les citer à la place du CREFAT. Statut : à vérifier ; à n'utiliser, le cas échéant, que comme forme par âge datée de 2005, déclarée comme telle.

### 4.2 Niveau : dépense publique intérieure de santé par habitant

| Année | `SH.XPD.GHED.PC.CD` (USD courants) | Statut |
|---|---|---|
| 2011 | 17,98927 | vérifié (valeur de l'API) |
| 2018 | 16,25322 | vérifié |
| 2019 | 15,13760 | vérifié |
| 2020 | 25,12154 (année de la COVID-19) | vérifié |
| 2021 | 19,22567 | vérifié |

Le libellé de la série correspond au concept GHED de l'OMS ; l'origine n'a pas été confirmée dans les métadonnées.

**Conversion en FCFA (niveau retenu par l'auteur : 2018).**

- Taux de change officiel FCFA/USD 2018 (`PA.NUS.FCRF`, « Official exchange rate (LCU per US$, period average) ») : **555,446458398226**, vérifié (valeur de l'API, https://api.worldbank.org/v2/country/SEN/indicator/PA.NUS.FCRF?format=json&date=2018, relevée le 2026-12-19, mise à jour de la série du 2026-12-16).
- Cg santé par habitant : 16,25322 × 555,446458 = **9 027,79 FCFA par an**, soit **752,32 FCFA par mois** (calcul), arrondi à **752** dans `config/economic_params.yaml` (`public_inkind.health_per_capita`).
- Cohérence : utiliser le même taux pour toute autre conversion USD → FCFA de 2018.

### 4.3 Forme par âge : convention du manuel

[ONU2013] p. 103 (lu, paraphrase sans citation relevée) : à défaut de profils administratifs, la dépense publique de santé est répartie par âge selon des indicateurs d'utilisation. Les services collectifs sont répartis par tête, et les dépenses de grossesse et d'accouchement sont attribuées à la mère. **Citation exacte à relever avant usage dans le mémoire.**

Options pour l'auteur :

- (a) répartition uniforme par tête : aucune donnée requise, simplification à déclarer ;
- (b) indicateur d'utilisation par âge, par exemple les consultations par âge de l'EHCVM (non lu ; vérifier d'abord la règle 11) ;
- (c) forme 2005 de ntaccounts.org (non lue).

---

## Point 5 — Règle d'imputation des transferts intra-ménage (ODD SM15 [À VÉRIFIER, mot pour mot])

### 5.1 Texte du manuel (vérifié, [ONU2013])

- p. 28, §2.2.4 : « The household head is assumed to hold all of the household's assets and, hence, asset income and saving are assigned to the household head. » et « All inter-household transfers are assumed to flow to and from the household head. »
- pp. 146–147, §7.4.1 : « For private consumption excluding the consumption of owned housing, intra-household transfers are estimated as the balancing item between private consumption excluding owned housing and disposable income (labour income plus net private inter-household transfers plus public cash transfer inflows less taxes paid). Household members with a deficit ... receive transfers from household members with a surplus .... If disposable income is insufficient to fund the consumption, the household head makes additional intra-household transfers, funded by asset income or, if asset income is insufficient, by dissaving. If disposable income is more than sufficient to fund household consumption, the surplus of non-head members is transferred to the household head and saved. »
- p. 148, définition du revenu disponible : « labour income plus net private inter-household transfers plus public cash transfer inflows less taxes paid including taxes on products and production (indirect taxes) ». La note 5 (p. 148) exclut des intrants le surplus ou déficit des transferts publics.
- pp. 148–149, §7.4.3 : « This flat-rate tax is imposed on the surplus income of each member and the taxed surplus is transferred to support current consumption of members with a deficit. … A flat-rate tax for household j is calculated as min(1,household deficit/household surplus). »
- p. 149 : « The current intra-household transfer outflow for non-heads is equal to the tax rate times the surplus. For heads the outflow is the tax rate times the surplus plus any shortfall that the head must fund using asset-based reallocations. »
- Annexe E, pp. 193–195 (intitulée « G.1 » dans l'exemplaire lu), formules du programme :
  - X = yl + tgxci − tgtax + tfb − cc ;
  - Surplus = max(0, X) ; Deficit = −min(0, X) ;
  - hh_tax = min[1, D/S] ; Shortfall = max[0, D − S] ;
  - flux sortant des non-chefs = hh_tax · Surplus ;
  - flux sortant du chef = max[0, hh_tax · Surplus + Shortfall − Deficit(1, j)] ;
  - TFWSO = Surplus − TFWO_C.
- Incohérence interne de l'exemplaire : la p. 149 renvoie à une « appendix F » et à une « appendix D, section 2.3 », alors que les formules figurent à l'annexe E. Une mise à jour de 2014 est signalée ; non lue.

### 5.2 Écarts entre l'ODD SM15 (l. 726–756) et le manuel

| # | ODD SM15 | Manuel | Effet |
|---|---|---|---|
| 1 | Imputation sur tout `Cf` | Consommation privée **hors logement occupé par son propriétaire**, celui-ci étant imputé au chef (§7.4.1) | Le chef porte le logement possédé |
| 2 | Financement « au prorata » des surplus | Taux uniforme min(1, D/S) sur les surplus | Équivalent arithmétiquement ; seule la formulation diffère |
| 3 | Rien sur le surplus résiduel | Le surplus résiduel des non-chefs est **transféré au chef et épargné** (TFWSO) | Flux intra-ménage supplémentaire vers le chef |
| 4 | Le chef finance le reste | Le déficit propre du chef est déduit de son flux sortant (max[0, …]) | Pas de double comptage pour le chef |
| 5 | `DI = Yl + τg⁺(monétaire) − τg⁻ + inter-ménages` | Même structure ; les impôts déduits **comprennent les taxes indirectes** ; seuls les transferts publics **en espèces** entrent | Compatible si τg⁻ contient la TVA (SM14) ; à confirmer dans le code |
| 6 | Un seul flux | Flux sectoriels (éducation, santé, autre) proportionnels à la consommation par fonction | Sans objet si le modèle ne publie pas de flux sectoriels |
| 7 | Transferts inter-ménages par membre | Tous les transferts inter-ménages transitent par le chef (§2.2.4) | À trancher : la convention du modèle diverge-t-elle ? |

---

## Point 6 — Normalisation (revenu du travail moyen à 30–49 ans)

Texte du manuel (vérifié, [ONU2013]) :

- p. 107, §5.8 : « ...a standard method adopted for NTA profiles is to normalize values on the per capita labour income of persons 30-49. For this purpose a simple average of the single-year labour income values is used so that the normalization is not affected by the age distribution of the population. The age group 30-49 is used because it will not be influenced by decisions about leaving school and entering the labour force or decisions about retirement. »
- p. 199, glossaire : « Normalization To facilitate comparisons across countries with different currencies and standards of living, per capita values for a country are frequently expressed relative to the per capita labour income of persons 30-49 years of age in that country. »
- p. 13 : « normalized by dividing by the simple average of labour income of 30 to 49 year olds ». p. 67 : « scale profiles for comparison by dividing each by the average of the labour income profile value for ages 30-49 ».

Écart avec l'ODD : l'ODD (l. 742) normalise par le Yl moyen à 30–49 ans de la population simulée. Le manuel prend la **moyenne simple des valeurs par âge d'un an** (20 valeurs par tête) et non la moyenne pondérée par les effectifs. Dans une petite population simulée, les deux diffèrent ; certains âges de 30 à 49 ans peuvent même ne compter aucun individu. Choix pour l'auteur.

---

## Point 7 — Répartition entre les membres du loyer d'un locataire, de l'eau et de l'énergie (`F_house`)

### 7.1 Ce qui est vérifié, et dans quelle source

**Le passage du manuel 2013 sur l'échelle d'équivalence n'a pas été relu.** L'exemplaire local (PDF de 4,5 Mo, flux compressés) ne peut être lu que d'un seul tenant par les outils de cette session, et mes notes de lecture antérieures n'en ont pas gardé le texte. La convention ci-dessous est donc vérifiée dans deux sources du réseau NTA, mais **pas dans [ONU2013]**.

| Clé | Référence | Exemplaire lu | Nature |
|---|---|---|---|
| [Chawla] | Chawla, A. *Consumption* (diaporama, « Adjusted from Sang-Hyop Lee's Summer Seminar 2008 Presentation »), National Transfer Accounts, sans date. | https://www.ntaccounts.org/doc/repository/Presentation%20SS10AJune9.pdf, lu en entier (22 diapositives) | Support de formation du réseau NTA ; source secondaire par rapport au manuel |
| [LeeMason2011] | Lee, R. D. et Mason, A. (2011). « Generational economics in a changing world ». *Population and Development Review*, 37 (suppl. 1), 115–142. DOI 10.1111/j.1728-4457.2011.00380.x. | Version PMC https://pmc.ncbi.nlm.nih.gov/articles/PMC3143474, lue au moyen de l'outil de lecture web : extraits courts, **page non disponible** dans la version HTML | Article à comité de lecture |

Citations exactes :

- [Chawla], diapositive 12, « Estimating Other Household Consumption » : « Assumed to be proportional to an equivalence scale that is equal to 1 for adults aged twenty or older, declines linearly from age 20 to 0.4 at age 4, and is constant at 0.4 for those age 4 or younger. » Formule de la même diapositive : β(a) = 1 − 0,6 pour a ≤ 4 ; β(a) = 1 − [0,6 × (20 − a)]/16 pour 4 < a < 20 ; β(a) = 1 pour a ≥ 20.
- [Chawla], diapositive 4 (méthode NTA) : « Estimate education and health consumption directly » ; « Estimate private capital consumption (rental value of owner occupied housing + flow of services from durables) » ; « Allocate other consumption indirectly (using Equivalence Scale) ».
- [Chawla], diapositive 3 : les catégories de la consommation privée sont « Education », « Health », « Owner occupied housing (imputed rent) », « Durables » et « Other ».
- [Chawla], diapositive 13 : « Collective health services: allocate on a per capita basis. » et « Other public consumption: equally to all members ».
- [LeeMason2011], section « Age profiles of labor income and consumption » (extraits relevés par l'outil) : les autres dépenses privées sont réparties entre les membres selon des « Equivalent Adult Consumer weights, which start at 0.4 for those age 4 and younger » « and rise to 1.0 for age 20 and above. » L'article ne décrit pas la forme entre 4 et 20 ans. Page à relever sur la version éditeur.

### 7.2 Réponses aux trois questions

1. **Le loyer d'un locataire est-il dans la consommation privée « autre » ?** Par déduction, oui ; **aucune phrase lue ne le dit explicitement**. Les catégories NTA sont éducation, santé, logement occupé par son propriétaire (loyer imputé), biens durables et « autre » ([Chawla], diap. 3). Le loyer payé par un locataire n'est pas un loyer imputé : il tombe dans « autre ». L'eau et l'énergie aussi, faute d'autre catégorie. Le manuel (p. 93, cité au point 2) parle de « private other consumption (excluding owner-occupied housing) », ce qui va dans le même sens. Statut : **déduction, à confirmer dans [ONU2013] §5.2**.
2. **Échelle.** Elle est purement fonction de l'âge, sans rang ni rôle dans le ménage :

   | Âge | ≤ 4 | 5 | 10 | 14 | 15 | 18 | 19 | ≥ 20 |
   |---|---|---|---|---|---|---|---|---|
   | β(a) | 0,4 | 0,4375 | 0,625 | 0,775 | 0,8125 | 0,925 | 0,9625 | 1,0 |

   Elle vaut 0,4 jusqu'à 4 ans, croît linéairement de 0,0375 par année d'âge (0,6/16) et atteint 1,0 à 20 ans. Les valeurs intermédiaires sont calculées avec la formule de [Chawla] (statut : calcul). Le souvenir du coordinateur (0,4 jusqu'à 4 ans, hausse linéaire jusqu'à 1,0 à 20 ans) concorde avec [Chawla], et avec [LeeMason2011] pour les deux bornes.
3. **Citation exacte et page** : voir 7.1. Pour le manuel 2013, **à vérifier** : passage et page non relevés.

### 7.3 Écart avec l'échelle OCDE modifiée de la spec 03

D'après la spec 03 citée par le coordinateur (non relue ici), l'échelle OCDE modifiée vaut 1 pour le premier adulte, 0,5 pour les autres adultes et 0,3 pour les enfants, avec l'âge adulte à 14 ans. Elle dépend du **rang** dans le ménage (premier adulte) ; l'échelle NTA ne dépend que de l'âge. L'ODD SM14 (« selon e_i / Σ e ») ne précise pas l'échelle. Le choix revient à l'auteur. La règle dure 1 (pas de logique par rôle) est à garder en vue si le rang « premier adulte » entrait dans le calcul.

### 7.4 Vérification dans le manuel (vérifié, [ONU2013])

§5.2, « Private consumption other than education and health », p. 100 (p. 117 du PDF), éq. 5.8 et figure 5.2 :

- « All other household consumption is allocated to individuals using an equivalence scale based on an extensive review of the literature on household consumption. »
- « Consumption of individuals living within any household j is assumed to be proportional to an equivalence scale that is constant at 0.4 for those age 4 or younger, increases linearly from age 4 to age 20, and is equal to 1 for adults age 20 and older (figure 5.2). »
- p. 101 : « The same sharing rule is used for all households (and countries). »

Le loyer payé par un locataire, l'eau et l'énergie relèvent de cette consommation « autre » : seuls l'éducation, la santé et le logement occupé par son propriétaire (p. 93) en sont séparés. Statut : **vérifié**. Retenu dans `config/nta.yaml` (`housing_scale`) pour répartir `F_house` (J78).

---

## Contrôle de la règle 11 (J64 (3))

- Les patterns construits sur les profils CREFAT 2011 sont P1 (LCD), P2 (Yl) et P3 (Cf). Leur rôle est **Calibration** (ODD, l. 60–62). Les sources de cette note (CGI, manuel ONU, WDI) ne construisent aucun pattern de validation listé aux l. 63–69. Aucune hypothèse ni aucun paramètre proposé ici n'est sourcé sur un pattern de validation.
- Vigilance 1 : **P10** (scolarisation par âge et sexe, validation) et **P8** (gradient de scolarisation). Pour Cg d'éducation, n'utiliser que des coûts unitaires par niveau, jamais des taux de scolarisation observés (manuel pp. 101–102).
- Vigilance 2 : **P6** (reste-à-vivre, pauvreté, validation). Le taux de TVA ne doit pas être choisi en regardant P6.
- Vigilance 3 : **P4** (transferts privés par âge, validation). La règle d'imputation SM15 est une convention de mesure, pas un paramètre ; elle ne doit pas être ajustée sur P4.
- Le rôle de P11 n'a pas été relu dans l'ODD. À vérifier avant d'utiliser l'EHCVM pour la forme par âge de la santé (option 4.3 b).

---

## Tableau récapitulatif

| Référence | Statut | Source de vérification | Problème | Action |
|---|---|---|---|---|
| [CGI2012] art. 369 — TVA 18 %, réduit 10 % | vérifié (texte 2012) | PDF DGID via OMS, p. 143 | Texte d'origine non consolidé ; ne couvre ni 2011 ni avec certitude 2018–2019 | Lire les lois 2015-06 et 2018-10 et le CGI 1992 si l'année compte |
| [CGI2012] art. 361 — exonérations | vérifié | idem, pp. 139–141 | Listes renvoyées à des arrêtés non lus (aliments, tranche sociale) | Lire les arrêtés si le taux par catégorie est retenu |
| [CGI2012] art. 134, 352, 353, 448-2 — CGU, agriculture | vérifié | idem, pp. 56, 136 | Le taux légal surestime la TVA effective d'un foyer modeste | Choix de l'auteur : taux légal ou effectif |
| Taux effectif de TVA (FERDI B272, FMI 2025) | à vérifier | non lus | Aucune valeur sourcée | Lire, ou recalculer à partir du TOFE et des comptes nationaux |
| [ONU2013] pp. 29, 30, 76–78, 91, 93, 125, 198 — taxes sur les produits | vérifié | PDF ONU (desapublications) | J49 (1) : « rattachées aux revenus » inexact pour la TVA | L'auteur corrige J49 et Q-L s'il le juge utile |
| J49, l. 178 — « au prix du marché comme les profils CREFAT » | à vérifier | inventaire CREFAT, l. 188 et 192 | Base de prix CREFAT non déclarée ; risque de comparer P3 sur la mauvaise grandeur | Interroger le CREFAT ou sa méthodologie ; d'ici là, ne pas affirmer |
| [WDI] dépense par élève, % du PIB par habitant | vérifié (API) | API Banque mondiale, mise à jour du 2026-12-16 | Pas de valeur après 2018 ; moyen et secondaire confondus ; origine ISU non confirmée | Confirmer l'origine ; chercher le RESEN ou les lois de finances |
| Coûts unitaires en FCFA | calcul | WDI × `NY.GDP.PCAP.CN` | Millésime du PIB possiblement différent (saut 2013→2014) | Vérifier contre une source en FCFA |
| [WDI] `SH.XPD.GHED.PC.CD` | vérifié (API) | API Banque mondiale | En USD ; 2020 atypique ; origine GHED non confirmée | Convertir avec `PA.NUS.FCRF` ; éviter 2020 |
| Profil CGH Sénégal (ntaccounts.org, données 2005) | à vérifier | non lu | Données 2005, pas CREFAT 2011 | Ne pas citer à la place du CREFAT ; lire avant tout usage |
| [ONU2013] p. 103 — forme par âge de la santé | lu, citation non relevée | PDF ONU | Pas de citation exacte conservée | Relever le passage avant usage |
| [ONU2013] pp. 28, 146–149, 193–195 — imputation intra-ménage | vérifié | PDF ONU | 7 écarts avec SM15 (tableau 5.2) ; renvois internes incohérents | L'auteur tranche chaque écart ; corriger l'ODD dans le commit concerné |
| [ONU2013] pp. 13, 67, 107, 199 — normalisation 30–49 | vérifié | PDF ONU | Moyenne simple par âge ou moyenne pondérée | Choix de l'auteur |
| [WDI] `PA.NUS.FCRF` 2018 — taux de change FCFA/USD | à vérifier | API indisponible le 2026-12-19 | Conversion de la santé en FCFA bloquée | Relever la valeur (API WDI ou BCEAO), puis appliquer 16,25322 × T |
| [Chawla] diap. 3, 4, 12, 13 — échelle d'équivalence NTA de la consommation « autre » | vérifié (dans le diaporama) | PDF ntaccounts.org lu en entier | Source secondaire ; sans date | Confirmer dans [ONU2013] §5.2 |
| [LeeMason2011] — poids 0,4 (≤ 4 ans) et 1,0 (≥ 20 ans) | vérifié (extraits courts) | PMC, outil de lecture web | Page non relevée ; forme entre 4 et 20 ans non décrite | Relever la page sur la version éditeur |
| [ONU2013] — échelle d'équivalence et place du loyer de locataire | à vérifier | non relu | Le PDF local ne peut pas être lu par passages | Extraire le texte (7.4) et relever citation et page |
| `docs/BIBLIOGRAPHIE.md` | absent | — | Le registre n'existe pas | À créer sur décision de l'auteur, avec [ONU2013], [CGI2012], [WDI], [Chawla] et [LeeMason2011] |

## Décisions de l'auteur (2026-12-19)

Décisions transmises par le coordinateur ; elles seront consignées dans `docs/DECISIONS.md` par l'auteur.

1. **TVA** : 18 % appliqué à la seule catégorie AUTRES. Le taux est vérifié ([CGI2012] art. 369) ; le choix de la base suit [ONU2013] p. 93 et les exonérations de l'art. 361.
2. **Cg d'éducation** : coûts unitaires WDI 2018 par niveau (primaire ; moyen et secondaire réunis ; supérieur), soit environ 8 430, 8 825 et 101 283 FCFA par mois (point 3.3, calcul).
3. **Cg de santé** : uniforme par tête, au niveau GHED 2018 (`SH.XPD.GHED.PC.CD` = 16,25322 USD par habitant, vérifié). La conversion en FCFA attend le taux de change 2018 (point 4.2, à vérifier).
4. **SM15** : aligné sur le manuel ([ONU2013] annexe E, pp. 193–195, et §7.4.3, pp. 148–149) :
   - le surplus restant des non-chefs est versé au chef ;
   - le déficit propre du chef est déduit de son flux sortant ;
   - le revenu disponible déduit toutes les taxes, TVA comprise ;
   - seuls les transferts publics en espèces entrent dans le revenu disponible.

Ces décisions tranchent les choix 1, 2, 6, 7 et 8 de la liste ci-dessous, sauf l'année du taux de TVA (choix 3), le traitement de l'écart 7 du tableau 5.2 (transferts inter-ménages par le chef) et le logement possédé (écart 1), que la transmission ne mentionne pas.

## Choix qui reviennent à l'auteur

1. Taux de TVA : légal (18 %, vérifié à partir de 2013) ou effectif (non sourcé).
2. Taux unique sur `Cf_payé`, ou taxe sur les seules catégories taxées ([ONU2013] p. 93 ; [CGI2012] art. 361).
3. Année du taux : 2011 (CREFAT), 2018–2019 (EHCVM) ou texte de 2012 ; seule la troisième est vérifiée.
4. Correction de la parenthèse de J49 (1) et de Q-L (ODD l. 989) au vu du point 2.
5. Grandeur comparée à P3 (`Cf` ou `Cf_payé`), tant que la base de prix CREFAT n'est pas connue.
6. Coûts unitaires d'éducation : année (2011 ou 2018) ; traitement du moyen ; conversion en FCFA à confirmer.
7. Santé : niveau (année, conversion) et forme par âge (uniforme, utilisation, forme 2005).
8. SM15 : écarts 1 à 7 du tableau 5.2, en particulier le surplus résiduel versé au chef, le logement possédé et la convention des transferts inter-ménages.
9. Normalisation : moyenne simple par âge (manuel) ou moyenne pondérée de la population simulée (ODD l. 742).
10. Échelle de répartition de `F_house` (loyer, eau, énergie) dans SM14 : échelle NTA par âge (point 7) ou échelle OCDE modifiée (spec 03).

## Liens consultés

- Manuel ONU : https://desapublications.un.org/file/677/download ; notice https://digitallibrary.un.org/record/3968424 ; https://ntaccounts.org/web/nta/show/Methodology
- CGI 2012 : https://extranet.who.int/fctcapps/sites/default/files/2023-04/senegal_annex2_tax_code_2012.pdf
- Lois modificatives (non lues) : https://www.vie-publique.sn/docs/c6583e77-52d4-4781-b916-27f5b3be6837/loi-n-2015-06-modifiant-certaines-dispositions-du-code-general-des-impots-7024.pdf ; https://www.vie-publique.sn/docs/1925c329-9f29-4f07-8707-f87596955ee8/loi-2018-10-modifiant-code-general-des-impots-senegal-2018.pdf
- Taux effectif (non lus) : https://ferdi.fr/dl/df-qpuEwjzbZRFgmAXhGvaoBZ8p/ferdi-b272-tax-capacity-in-the-west-african-economic-and-monetary-union.pdf ; https://www.imf.org/-/media/Files/Publications/Selected-Issues-Papers/2025/English/SIPEA2025070.ashx
- WDI : https://api.worldbank.org/v2/country/SEN/indicator/SE.XPD.PRIM.PC.ZS , `SE.XPD.SECO.PC.ZS`, `SE.XPD.TERT.PC.ZS`, `SH.XPD.GHED.PC.CD`, `NY.GDP.PCAP.CN` (format=json)
- Taux de change (non relevé, API indisponible) : https://api.worldbank.org/v2/country/SEN/indicator/PA.NUS.FCRF?format=json&date=2018
- Échelle d'équivalence : https://www.ntaccounts.org/doc/repository/Presentation%20SS10AJune9.pdf ; https://pmc.ncbi.nlm.nih.gov/articles/PMC3143474
- NTA Sénégal, données 2005 (non lus) : https://www.ntaccounts.org/doc/repository/SS10_S2c_Senegal.pdf ; https://www.ntaccounts.org/doc/repository/Senegal%20report.pdf ; https://ntaccounts.org/doc/repository/presentation%20Dramani.pdf
