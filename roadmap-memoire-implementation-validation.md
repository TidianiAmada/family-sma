# ROADMAP v3 — Implémentation de l'architecture à agents LLM

**Mémoire :** « La cellule familiale comme système multi-agents génératif : agents pilotés par des modèles de langage et mesure des conséquences socio-économiques via les National Transfer Accounts »
**Auteur :** Cheikh Ahmadou Tidiani TOP — Master 2 MSDA — IIA, Université Iba Der Thiam de Thiès
**Date :** 5 décembre 2026, dernière mise à jour le 29 décembre 2026 (T-130, J101) — remplace la v2 du 17 septembre 2026 ; la v2 et les états intermédiaires restent lisibles dans l'historique git de ce fichier
**Référence de conception :** rapport de pré-soutenance n° 2 (5 décembre 2026) et document de travail « LLM et architecture de l'agent familial »

Cette feuille de route ne fixe pas de dates. Elle fixe un ordre, des livrables et des critères de passage. Une phase ne commence que lorsque les critères de la précédente sont verts.

---

## 1. Décisions de cadrage du 5 décembre 2026

| # | Décision | Conséquence pour l'implémentation |
|---|---|---|
| C1 | **Le LLM remplace le moteur de décision explicite** pour tous les membres dotés d'un esprit | `decision/` et `cognition/` cessent d'être le cœur du modèle ; ils sont remplacés par `minds/` |
| C2 | **Le satisficing est conservé comme témoin** de comparaison | Le moteur actuel est adapté au langage d'actions et devient l'esprit à règles `RuleMind` ; toute expérience se lance avec les deux |
| C3 | **Priorité : un moteur de simulation fonctionnel, testé sur Kaggle** | Les phases 1 à 3 visent un run de 240 mois complet avant toute sophistication cognitive |
| C4 | **Hypothèses comportementales tirées de la littérature, documentées et modifiables** | Registre `config/hypotheses.yaml` lu par le constructeur de prompts ; liste des hypothèses actives enregistrée dans chaque run |
| C5 | **Le monde reste déterministe et comptable** | Aucun LLM n'écrit de montant ; le `Ledger` reste la seule source de vérité monétaire |
| C6 | **Modèle principal à poids ouverts** (proposition : Qwen3-8B, sans mode réflexion) | Un client compatible OpenAI unique ; seule l'adresse change entre Kaggle, Workers AI et un serveur loué |

Restent ouvertes (rapport n° 2) : objet du mémoire (Q2), périmètre (Q3), règle institutionnelle de référence (Q4), réseau dès la première version (Q5), paramètres d'échafaudage par âge (Q12).

---

## 2. Ce qui est conservé du dépôt

| Élément | Fichiers actuels | Devenir |
|---|---|---|
| Chargeur de configuration, Pydantic gelé, empreinte, provenance par valeur | `config/loader.py`, `config/schemas.py` | Conservé ; schémas étendus aux nouveaux YAML |
| Flux aléatoires nommés | `core/rng.py` | Conservé ; nouveau sous-flux `inference` pour les graines de requête |
| Types, erreurs, courbes | `core/` | Conservé |
| `Ledger` en partie double, `Decimal` | `economy/ledger.py`, `economy/accounts.py` | Conservé tel quel → `world/ledger.py` |
| Invariants en échec dur | `nta/invariants.py` | Conservé ; nouveaux invariants pour les transferts entre foyers |
| Couche NTA (comptes observés, imputation ONU, profils) | `nta/` | Conservé, toujours en lecture seule |
| Environnement, santé, besoins, finance | `economy/environment.py`, `health.py`, `needs.py`, `finance.py` | Conservé → `world/` |
| Calendrier de maturation | `cognition/maturation.py`, `config/profile_schedule.yaml` | Réutilisé comme **profil d'échafaudage** (K, H, ι, M, R), que le monde applique aux deux esprits ; θ_ret, β, δ, ς : préférences du témoin ; température fixée par run, sans lien avec l'impulsivité (J82 (2), J88) |
| Perception bornée par l'âge | `decision/perception.py` | Réutilisée → `world/perception.py` |
| Moteur satisficing, domaines, gabarits G1–G6 | `decision/satisficing.py`, `domains.py`, `economy/allocation.py` | Déplacé dans `baseline/` : esprit à règles témoin |
| Sorties Parquet, `run.json`, catalogue DuckDB | `io/` | Conservé ; nouvelles tables `mind_traces`, `llm_calls`, `messages`, `plans`, `memories` |
| Tests d'invariants et de propriétés | `tests/invariants/` | Conservés et exécutés à chaque phase |

---

## 3. Architecture cible du code

```
src/family_abm/
├── core/            # types, erreurs, RngStreams ; arrondi stochastique, générateurs par usage (J88)
├── config/          # chargeur et schémas Pydantic ; nta.py et base.py à part (C15, J85) ; inference.py : réglages d'inférence et gabarits (T-122, J98) ; infrastructure.py : réglages du transport, hors de l'empreinte (T-130, J101 (4))
├── world/           # monde déterministe
│   ├── environment.py   # emploi, chocs, prix, transferts publics (SM2), Cg (SM14, J78) ; usage du temps : options, issues, w_sub, menu chiffré (SM6.1, J79)
│   ├── health.py        # SM3 ; recours aux soins : santé projetée, menu chiffré (SM6.1, J80)
│   ├── needs.py         # SM4
│   ├── perception.py    # filtre par âge et droits (SM5 ; J111)
│   ├── executor.py      # exécution des actions et des plans, refus motivés (SM6)
│   ├── institutions.py  # règles du foyer (SM7 ; trois en phase 4, J111)
│   ├── kinship.py       # parenté, demandes d'aide, tontines (SM8)
│   ├── finance.py       # épargne, actifs, dette (SM9)
│   ├── allocation.py    # calcul de l'allocation, fonctions pures (SM6.2, J69)
│   ├── projection.py    # options de référence projetées sur l'horizon du chef (SM13, J85) ; couverture des frais d'inscription (J87)
│   ├── schooling.py     # calendrier scolaire, membres concernés, rentrée, menu chiffré (SM1, SM6.1, J87)
│   ├── presentation.py  # liste d'options présentée aux deux esprits : statu quo, ι, K ; option la plus gratifiante par domaine (SM13, J88)
│   ├── accounts.py      # plan de comptes du Ledger (J66)
│   ├── ledger.py        # partie double (SM10)
│   └── triggers.py      # détection des déclencheurs, plans en vigueur, consultations (SM6.3)
├── protocol/        # le contrat entre monde et esprits
│   ├── actions.py       # actions typées (Pydantic) + schémas JSON
│   ├── messages.py      # DEMANDER, PROPOSER, ACCEPTER, REFUSER, CÉDER (CONDITIONNER retiré, J111)
│   └── plans.py         # format des plans compilés et leur validation
├── minds/           # esprits (remplace decision/ et cognition/)
│   ├── mind.py          # interface Mind et situations, module feuille (SM13, J72)
│   ├── llm_mind.py      # LLMMind : option seule sans appel, choix, repli injecté par le modèle (SM13, J72, J99)
│   ├── traces.py        # MindTrace et TraceSink, module feuille (J72)
│   ├── situation_json.py  # forme écrite unique d'une situation, JSON canonique (T-127, J86)
│   ├── scaffold.py      # profil d'échafaudage par âge (non créé en phase 2 : bornes appliquées par le monde, J88, J99)
│   ├── persona.py       # construction des personas depuis les variables EHCVM (phase 7 ; rôle générique en phase 2, J95, J99)
│   ├── memory.py        # mémoire épisodique et réflexion (SM14)
│   ├── appraisal.py     # schéma d'appraisal (SM15)
│   ├── deliberation.py  # compilation du plan de LLMMind, des options choisies à l'action (SM16, J99) ; cycle complet en phase 5
│   └── negotiation.py   # ⚑ place à trancher (J111 (r)) : l'ODD v2 SM17 fait tenir le protocole par le monde
├── baseline/        # esprit à règles témoin (SM21) : satisficing actuel adapté
├── inference/       # SM18
│   ├── client.py        # requête, graine par délibération, concurrence bornée (J98) ; transport HTTP vers un serveur compatible OpenAI, attente du serveur, seul accès au réseau (T-130, J101)
│   ├── prompts.py       # gabarits texte (str.format) de config/prompts/, situation montrée (J98) ; demande à trois clés (J99)
│   ├── validation.py    # sortie JSON contrainte, lecture, reprise unique ; le repli sur l'esprit à règles est dans LLMMind (J99)
│   ├── journal.py       # modes record | replay, empreinte et rang de chaque appel (J93)
│   └── mock.py          # LLM simulé : réponses écrites à l'avance, règle injectée (J93)
├── nta/             # lecture seule ; measure.py réunit accounts et imputation (C3, J78)
├── population/      # SM19 population EHCVM ; SM20 ajustement fin (hors moteur)
├── model/           # boucle mensuelle, ordonnancement par lots
│   ├── deliberation.py  # cycle d'une sous-phase : détection, résolution, adoption (J84)
│   ├── traces.py        # collecteur de traces et de plans, vidé à chaque pas (J72)
│   ├── llm_calls.py     # collecteur des appels au LLM, table llm_calls, relecture (J93)
│   ├── nta_tables.py    # observateur de la mesure NTA, tables nta_* (J78)
│   └── runner.py        # pilote d'un run : tables, run.json, compte des délibérations (J83)
├── __main__.py      # commande run (T-118) ; rejeu (T-121), enregistrement et reprise (T-130, J101)
└── io/              # Parquet, run.json, catalogue
config/
├── simulation.yaml, economic_params.yaml, needs.yaml, household.yaml
├── nta.yaml                  # conventions de mesure, lues par nta/ seulement (J78)
├── profile_schedule.yaml     # devient le profil d'échafaudage
├── institutions.yaml         # règles du foyer, règle de référence
├── kinship.yaml              # structure du réseau, tontines
├── hypotheses.yaml           # registre H-xx (C4)
├── inference.yaml            # modèle, révision, échantillonnage, jetons, reprise ; graines par délibération (J95 (2))
├── infrastructure.yaml       # adresse du serveur, concurrence, délais ; hors de l'empreinte, recopié dans run.json (J101 (4))
└── prompts/gabarits.yaml     # gabarits versionnés, remplis par str.format (J98)
kaggle/
├── run_simulation.py         # noyau d'exécution (script plutôt que notebook, J101 (10)) : installe, lance, exporte
├── bundle.py                 # archive git d'un commit, jeu de données privé du code
├── simulation.json           # graine, régime, horizon, durée d'une session
├── start_vllm.sh             # démarrage du serveur vLLM local
├── spike/                    # essai T-129 hors moteur (J91, J92) : n'importe rien de src/ ; rapport dans docs/essais/, sorties hors dépôt (experiments/results/T-129/)
└── README.md                 # procédure, reprise après coupure
```

---

## 4. Règles dures révisées

Proposées le 5 décembre 2026 pour remplacer celles de l'architecture explicite, ces règles sont en vigueur depuis T-100 (phase 0, commit `bff8f11`), dans la rédaction de `CLAUDE.md`.

| # | Règle de l'architecture explicite | Règle révisée |
|---|---|---|
| 1 | Un seul `PersonAgent` | **Inchangée**, et **un seul esprit générique** : aucune classe d'esprit par rôle, l'hétérogénéité vient du profil d'échafaudage |
| 2 | Un seul point polymorphe : `DecisionEngine` | **Un seul point polymorphe : `Mind.deliberate()`**, avec deux implémentations, `LLMMind` et `RuleMind` (témoin) |
| 3 | Aucun nombre du modèle dans `src/` | **Inchangée**, étendue aux prompts : aucun texte de prompt dans `src/`, tout est dans `config/prompts/` et `config/hypotheses.yaml` |
| 4 | Le `Ledger` est la seule source de vérité monétaire | **Inchangée**, et : **aucune sortie de LLM n'écrit un montant** ; les montants passent par `world/executor.py` |
| 5 | Les invariants échouent durement | **Inchangée** |
| 6 | `nta/` en lecture seule | **Inchangée** ; `minds/` et `inference/` n'importent pas `nta/` |
| 7 | Le moteur de décision ne lit jamais l'affect | **Remplacée** : l'appraisal est produit par l'esprit et stocké dans son état ; le monde ne lit jamais l'état mental d'un esprit ; les traces des esprits passent par un collecteur injecté, lu seulement par `model/` et `io/` (J72) |
| 8 | Tout aléa passe par `RngStreams` | **Étendue** : chaque requête LLM reçoit une graine tirée du flux `inference` ; **en mode `replay`, même seed → trajectoire identique au bit près** |
| 9 | ODD d'abord | **Inchangée**, étendue à ODD+D et ODD+LLM pour `minds/` et `inference/` |
| 10 | Portes | **Inchangée**, avec les critères de la section 5 |
| 11 | Calibration et validation séparées | **Inchangée** ; s'applique aussi aux prompts et hypothèses : gelés et datés avant tout run de validation |
| 12 | Ne pas prédire les résultats | **Inchangée** |
| 13 | Le moteur reste exécutable seul | **Étendue** : `run --mind rule` et `run --mind llm --journal replay` tournent sans réseau ni GPU |
| 14 | Pas d'affirmation d'originalité | **Inchangée** |
| 15 | — | **Nouvelle** : tout appel LLM passe par `inference/client.py` et est journalisé ; aucun appel direct ailleurs |
| 16 | — | **Nouvelle** : les tests unitaires et d'intégration n'appellent jamais un vrai LLM ; ils utilisent `inference/mock.py` ou un journal enregistré |

---

## 5. Phases

### Phase 0 — Cadrer et documenter

**Objectif.** Rendre le dépôt cohérent avec la nouvelle architecture avant d'écrire du code.

- Valider les règles dures révisées (section 4) et mettre à jour `CLAUDE.md`.
- Consigner les décisions C1 à C6 dans `docs/DECISIONS.md` (nouvelles entrées J).
- Créer `odd/ODD_v2_squelette.md` : monde repris de l'ODD 1.0 ; esprits et inférence en ODD+D et ODD+LLM, sections vides marquées.
- Mettre à jour `docs/MATRICE_QUESTION_MODELE.md` avec les sous-questions reformulées et les sous-modèles SM1 à SM21.
- Écrire `config/hypotheses.yaml` avec trois à cinq hypothèses de départ, chacune sourcée.

**Critères de sortie.** `CLAUDE.md`, ODD squelette et matrice à jour ; décisions datées.

Tickets T-100 à T-103 faits.

### Phase 1 — Monde sans esprits

**Objectif.** Un monde qui tourne 240 mois, piloté par l'esprit à règles, à travers le nouveau langage d'actions.

- Déplacer les modules économiques vers `world/`, sans changer leur comportement.
- Écrire `protocol/actions.py` (actions typées et schémas JSON) et `world/executor.py` (exécution, refus motivés, écritures du Ledger).
- Adapter le satisficing actuel en `baseline/RuleMind`, qui produit des actions typées.
- Écrire `world/triggers.py` et `protocol/plans.py` (plans compilés), utilisés d'abord par `RuleMind`.
- Points ouverts de J70 et J71 (J72) : `aspiration_init` hors des situations (T-117) ; faits du monde dans la situation (T-116) ; collecteur de traces et de plans (T-115) ; tests des règles dures 1 et 3 (T-119) ; commande `run` (T-118) ; personas et fiches de conception à jour (T-104).
- Mesure NTA : SM14, SM15, identités I3–I5 et tables `nta_*` (T-105) ; lot L4b : usage du temps (T-106), recours aux soins (T-107), inscription et `educ_years` (T-108) (J73).

**Critères de sortie.** Run de 240 mois sur le foyer stylisé, lancé par `python -m family_abm run --mind rule`, 100 graines, invariants I1 à I7 verts ; signe du LCD par membre correct, par âge et en moyenne annuelle (> 0 avant 15 ans, < 0 de 25 à 59 ans pour un membre en emploi, sur chacune des 100 graines ; J73) ; temps d'exécution mesuré ; tables `mind_traces` et `plans` écrites ; empreintes de référence inchangées : Ledger `497ef6d2…` (5 730 écritures) et décisions `f77bfae7…` (3 049) depuis T-124 (J88, liste présentée ; avant : Ledger `3cebcf23…` et décisions `8bc0c796…` depuis T-108, J87 ; Ledger `e64c49a8…` et décisions `8f493358…` depuis T-107, J80 ; Ledger `85a92a8b…` et décisions `31d64c1d…` depuis T-106, J79 ; Ledger `c1970d7d…` depuis T-105, J78, et `8214d6a4…` avant T-105, décisions `504aa06a…`) ; tests d'architecture des règles dures 1, 2, 3 et 4 verts.

**Porte franchie le 2026-12-24** (commit `d2a7cca`), avec un écart déclaré (J90) : tous les critères sont verts, sauf le signe du LCD des membres de 25 à 59 ans en emploi, en écart dans 99 graines sur 100 (720 années-personnes sur 3 419 en régime `monthly`, surtout la mère). Cause probable : le niveau provisoire de l'équation de gains face aux parts de consommation ; aucun paramètre ni seuil n'a été modifié. Estimation de l'équation de gains et calage de la consommation en phase 8 (T-131) ; mesure : `scripts/check_lcd.py`.

### Phase 2 — Esprit générique et inférence, sans GPU

**Objectif.** Toute la mécanique LLM, testée sans modèle réel.

- `minds/llm_mind.py`, `deliberation.py` ; `inference/client.py`, `prompts.py`, `validation.py`, `journal.py`, `mock.py`. `scaffold.py` et `persona.py` ne sont pas créés en phase 2 : rien ne les utiliserait (bornes de l'échafaudage appliquées par le monde, rôle générique ; J99 (13), à confirmer par l'auteur, J99 ⚑ (d)).
- Gabarits de prompts dans `config/prompts/`, sortie JSON contrainte par schéma.
- Ordonnancement par lots dans `model/` : collecte des délibérations du mois, résolution groupée, application.
- Table Parquet `llm_calls` (les tables `mind_traces` et `plans` existent depuis T-115).

**Critères de sortie.** Run de 240 mois avec le LLM simulé ; un run enregistré puis rejoué donne une trajectoire identique au bit près ; une sortie invalide déclenche une reprise puis le repli sur `RuleMind`, journalisé.

**Porte franchie le 2026-12-29** (J100), après la rédaction des sections de l'ODD v2 de la phase (§2.3, §2.4, §3.2, §4.2 ODD+D ; l'Annexe E sera écrite au gel des prompts) : les trois critères de sortie tiennent sur 10 runs de 240 mois (graines 1000 à 1004, régimes `monthly` et `on_trigger`), enregistrés sur le LLM simulé puis rejoués par la commande au bit près (`scripts/check_phase2.py`) ; 1 256 tests, couverture de 98 %. Restent pour l'auteur J100 ⚑ (a) à (g), dont le seuil de repli à 1 %, Q12, l'esprit du bébé et, avant la phase 3, un esprit par membre (J99 ⚑ (i)).

**Historique de la phase.** L'essai T-129, hors moteur, est exécuté (J92 ; `docs/essais/essai_llm_T129.md`) : 1 555 appels de Qwen3-8B sur 150 situations d'un run du témoin, tous valides au premier essai (monde non calé, chiffres illustratifs). Il laisse à l'auteur, pour cette phase (J92 ⚑) :
- le cadre de la liste présentée, à trancher sur les seuls contrastes A − R (⚑ (a), règle de J91 (9)) ;
- les corrections des gabarits proposées pour T-122, jugées sur la fidélité de lecture et non sur l'accord avec le témoin (⚑ (c)) ;
- la confirmation de la délégation du classement de la relecture (⚑ (d)) ;
- la conservation des sorties de l'essai, qui ne se régénèrent pas au bit près (⚑ (e)).

T-120 (journal et LLM simulé) est fait (J93). Le 2026-12-29, l'auteur a tranché (a), cadre neutre, et (c), les quatre corrections des gabarits, ainsi que la panne du serveur : le run s'arrête (J94). Le même jour, l'auteur a choisi une interface `deliberate` asynchrone avec un résolveur commun, une graine par délibération, une persona au rôle générique en phase 2 et le regroupement des projections identiques (J95). Ordre proposé : T-123, T-122, puis T-121, chacun avec sa rédaction de l'ODD (SM13, SM16, SM18 ; règle dure 9). T-123 est fait (J96) : `deliberate` est une coroutine, et un résolveur commun lance ensemble les délibérations d'une sous-phase, sans changer le run de référence du témoin. T-122 est fait (J98) : client d'inférence, gabarits en configuration (texte et `str.format`), situation montrée aux projections regroupées, sortie contrainte et reprise par message correctif ; le transport HTTP vient avec T-130. T-121 est fait (J99) : `LLMMind`, son repli sur le témoin, le branchement au run et le rejeu par la commande ; l'auteur a choisi un niveau par poste pour la demande, le bras A seul avec `LLMMind`, pas de verrou par décideur avant la mémoire, et pas d'appel quand une seule option est présentée. Sur le LLM simulé, un run de 240 mois est complet, son rejeu redonne ses tables au bit près, et des sorties invalides donnent des reprises et des replis journalisés (tests). Porte franchie (J100) ; suite : la phase 3 avec le transport (T-130) ; restent ouverts pour l'auteur J99 ⚑ (a) (textes à relire avant le gel), (d) (`scaffold.py` et `persona.py` non créés, Q12), (i) (un esprit par membre pour la phase 3) et J92 ⚑ (b) (bras principal de M2).

### Phase 3 — Premier esprit réel sur Kaggle

**Objectif.** Le père piloté par un vrai LLM, les autres membres par `RuleMind`.

- Noyau `kaggle/run_simulation.py` (un script plutôt qu'un notebook, J101 (10)) : installation, démarrage de vLLM en arrière-plan, simulation, export du journal et des sorties.
- Qwen3-8B en float16 sur les deux T4 (parallélisme de tenseurs), ou en AWQ 4 bits avec une instance par GPU.
- Journal écrit à chaque mois simulé et reprise depuis le journal après une coupure de session : le run repart du pas 0 et relit les appels enregistrés, sans sauvegarde de l'état (écart déclaré, J101 (2)).

**Critères de sortie.** Un run complet de 240 mois. Mesures enregistrées : requêtes par seconde, taux de sorties valides au premier essai, taux de repli, durée d'un run. Ces mesures remplacent les estimations de coût du document de travail.

**État (2026-12-31).** T-130 est fait sans GPU (J101) : un esprit par membre désigné en configuration, le père seul sur `LLMMind` ; transport HTTP sans nouvel essai ; commande `run --mind llm --journal record`, reprise d'un run coupé par son journal (`--resume`) ; garde réseau ; noyau Kaggle. Tout est testé sur un serveur simulé. Le run de 240 mois est lancé sur Kaggle le 2026-12-30, à la demande de l'auteur, au commit `f99822a` (J103 : archive du code encodée en base64, Kaggle décompressant les archives téléversées). Run fait et mesures enregistrées le même jour (J104), par `scripts/check_phase3.py` (J102 ; définitions du bloc E de SM18, confirmées par l'auteur, J106) : une session sans reprise, critères de sortie verts, sans arrêt ni alerte ; 822 délibérations avec appel, 822 sorties valides au premier essai sous sortie contrainte, aucun repli ; run de 4 165 s, 0,197 requête par seconde de bout en bout ; rejeu du journal identique. Le run s'est fait en bras A, le bras principal de M2 n'étant pas choisi (J101 ⚑ (b)). Lecture des sorties le même jour (J105, `docs/essais/run_phase3_lecture.md`). **Porte franchie le 2026-12-31** (J106) : l'auteur confirme les définitions des mesures, dont la lecture la plus stricte du seuil de 1 %, garde le rejeu hors des critères (contrôle bloquant de la règle dure 8, bloc E de SM18) et confirme la délégation de la lecture du run à des sous-agents. Les gabarits seront corrigés des faits faux relevés par cette lecture : une correction par type, retenue ou écartée par l'auteur, avant les runs de la phase 4 (J106 (6)).

**Premières mesures, hors moteur** (T-129 ; J92 (2) ; rapport de l'essai, §10.4). Sous les conditions de RV-08 (un appel par délibération retenue, sans reprise, sans mémoire, réflexion ni négociation), un run du foyer stylisé durerait de 1,3 à 3,4 h en régime `monthly` et de 0,6 à 1,6 h en `on_trigger`. vLLM y était servi hors ligne, par lots d'un domaine et d'un bras : ce débit ne se transpose pas tel quel au serveur qu'interrogera `inference/client.py`. Ces chiffres ne remplacent pas les mesures du run de cette phase. Le compte des délibérations retenues (1 387 en `on_trigger`, 2 990 en `monthly`) éclaire la décision D4, toujours ouverte.

### Phase 4 — Six esprits et négociation

- Esprits pour la mère, l'aîné, l'adolescent et l'enfant sur `LLMMind` ; le bébé garde un esprit à K = 1, qui ne voit que son statu quo (choix de l'auteur, J111 (3)).
- Protocole de messages (`protocol/messages.py` ; place du protocole : ⚑ J111 (r)) et trois règles institutionnelles, « chef arbitre » en référence (`world/institutions.py`) ; « foyer étendu » avec la parenté, en phase 7 (J111 (1), (2)).
- Argent de poche : niveau décidé après l'allocation par l'émetteur que désigne la règle (le chef sous les trois règles), dépense décidée par le mineur, demande par message (fiche 17, options C et D ; J111 (6), (12), (13)).

**Critères de sortie.** Run complet sous chacune des trois règles (J111 (2)) ; transferts intra-foyer cohérents avec le Ledger et les NTA ; journal des messages lisible.

**État (2027-01-02).** Phase ouverte par la porte de la phase 3 (J106). Faits : T-132, corrections des gabarits et de la situation montrée choisies par l'auteur (J106 (6), J107) ; T-133, deux cas limites du monde que démentaient les nouveaux textes, corrigés (J108). Fait : T-134, l'ODD de la phase, après les décisions de l'auteur (J111). Fait : T-135, les esprits des six membres sur `LLMMind`, par la configuration (J112). Fait : T-138, les mesures déclarées d'avance, choisies par l'auteur (J113). En cours : T-139, dont le premier run, six esprits sous « chef arbitre », est fait, mesuré et rejoué (2027-01-02, J114) ; sa relecture est faite (J115). Tickets inscrits le 2027-01-01, proposés (J109 ; section 9) : le premier run de T-139, six esprits sous « chef arbitre », sans négociation ; puis T-136, les institutions, T-137, la négociation, T-149, l'argent de poche, et les runs de T-139 sous les trois règles (J111). Seule la règle « chef arbitre » rend vraies les consignes actuelles : les autres attendent leurs variantes (J107 ⚑ (a), dans T-136). Les critères de la relecture des raisons après les corrections sont déclarés avant le premier run (J107 ⚑ (f), J113).

**Décisions de l'auteur avant T-134** (2027-01-01, J111) : règle de référence « chef arbitre » (Q4) ; « foyer étendu » reporté à la phase 7 ; un esprit à K = 1 pour le bébé ; négociation du témoin par un critère satisficing ; Q12 provisoire jusqu'à la phase 6 ; propositions de J110 : travail domestique non rémunéré (fiche 16, T-148) reporté à la phase 8, avec les microdonnées de l'EHCVM ; argent de poche (fiche 17, T-149) retenu en phase 4, avec la demande par message (option D), après la négociation (T-137).

### Phase 5 — Mémoire, réflexion, appraisal

- `minds/memory.py` (récence, importance, pertinence), réflexion tous les 6 ou 12 mois selon l'âge, `minds/appraisal.py`.

- **Témoin affectif** : l'appraisal à règles de la v1.0 (conservé dans `cognition/`), au même schéma de sortie que l'appraisal de `LLMMind` (choix de l'auteur, J97 ; fiche 15).
- *Avant la rédaction de SM14 et SM15 (règle dure 9)* : décision A1 de l'auteur sur la place de la dynamique des émotions et de la modulation de H et K ; l'option recommandée (fiche 15, B) exige de réviser la règle dure 7 ; dimensions de l'appraisal (D-18).

**Critères de sortie.** Les leçons de réflexion apparaissent dans les prompts suivants ; taux d'abandon d'intention sans déclencheur mesuré. Appraisal du LLM et du témoin produits au même schéma, journalisés.

### Piste parallèle proposée — Scénarios de politique (`specs/55`)

*Proposée le 2026-12-28, à décider par l'auteur (P2, J110).* Le mécanisme ne dépend ni du LLM ni des données : scénarios datés, prix par besoin, transferts publics monétaires, subvention des soins par âge, comparaison appariée et plans factoriels, construits et testés avec le témoin (T-140 à T-145b), en parallèle des phases 4 et 5. Sinon, en phase 9. Les conclusions de politique attendent le calage et la validation.

### Phase 6 — Fiche comportementale et gradation cognitive

- Banc de situations contrôlées (un facteur varié à la fois), 20 répétitions par situation, trois reformulations des prompts.
- Comparaison `LLMMind` / `RuleMind` sur le même banc.
- Test de la gradation : un esprit à K = 1 et horizon court est-il plus myope qu'un esprit à K = 5 ?
- Entrées de T-129 pour M2, à trancher par l'auteur (J92 ⚑ (b), (f)) : bras principal de M2, que l'essai ne départage pas (bras A et B de J85), à fixer avant le gel de la phase 9 sur un critère déclaré d'avance, et bras de cette phase ; effet de l'ordre et de l'étiquette du statu quo, mesuré sur le banc avant le gel des prompts (choix de l'auteur, J106 (5) ; la présentation commune de J88, statu quo en tête, est gardée jusque-là).

**Critères de sortie.** Fiche comportementale produite pour chaque rôle ; résultat du test de gradation rapporté tel quel (sous-question 1).

### Phase 7 — Foyers reliés et population de travail

- `world/kinship.py` : liens de parenté, `SOLLICITER` / `RÉPONDRE`, puis tontines.
- Population de 20 à 100 foyers, avec des personas synthétiques tant que les microdonnées EHCVM ne sont pas disponibles.
- Règle institutionnelle « foyer étendu » (SM7), définie avec la parenté (SM8), reportée de la phase 4 par l'auteur (J111 (2)).
- *Proposé (fiche 18, J110)* : traits, tolérance au risque et normes dans la persona, chacun une hypothèse du registre, désactivée par défaut ; test de manipulation en phase 6 (T-161).

**Critères de sortie.** Invariants verts sur les transferts entre foyers ; run de la population terminé sur Kaggle ou sur GPU loué.

### Phase 8 — Données réelles et ajustement fin

*Dépend de l'accès aux microdonnées EHCVM 2021-2022.*

- Travail domestique non rémunéré (fiche 16, T-148), reporté de la phase 4 par l'auteur (J111 (5)) : forme du besoin de temps à sourcer sur l'emploi du temps de l'EHCVM, si le module existe (à vérifier).
- Personas produites à partir des ménages réels. Données attendues et préparation : `specs/40` §4, `specs/75` §3 et §4 (propositions) ; variables à vérifier sur le questionnaire EHCVM (module chocs, emploi du temps).
- Paires situation → stratégies depuis le module chocs ; un tiers des ménages réservé à la validation.
- Ajustement fin LoRA de Qwen3-8B en 4 bits sur Kaggle ; service de l'adaptateur par vLLM.
- Équation de gains estimée directement sur l'EHCVM (D-10) ; répartition de la consommation calée sur P1 à P3 (T-131, J90 ; décision D5).

**Critères de sortie.** Adaptateur entraîné ; score sur les ménages réservés comparé au LLM généraliste et à `RuleMind`.

### Phase 9 — Expériences et validation

- Gel daté des prompts, des hypothèses actives et de la répartition des patterns.
- Validation à trois échelles : P11 (micro), P5, P6, P8, P9, P10 (foyer), P4 (population) ; P1 à P3, patterns de calibration (ODD v1.0 §1.4), y sont rapportés comme ajustement du calage *(précision de l'auteur du 2026-12-24, J90)*.
- Tests propres au LLM : robustesse aux prompts, au modèle, aux personas ; cohérence temporelle ; fuite de connaissances.
- Scénarios contrefactuels : chômage, maladie, allocation familiale, gratuité des soins, règle du foyer, densité du réseau ; *proposé (`specs/55`)* : gratuité de l'école et de l'université, bourse familiale, hausse du prix des denrées, suppression d'une subvention, effets isolés et combinés par plan factoriel, décomposition effet mécanique (témoin) et réponse des foyers (LLM).

**Critères de sortie.** Rapport de résultats par expérience, résultats défavorables compris.

### Phase 10 — Rédaction

En continu à partir de la phase 1 : chapitres d'architecture (phases 1 à 5), méthode et validation (phases 6 et 9), résultats (phase 9). Annexes : ODD complet, annexe ODD+LLM avec prompts in extenso, fiche comportementale, registre des hypothèses.

### Hors périmètre jusqu'à la phase 9

API FastAPI et interface React (specs `60_` et `70_`) : reportées. Mode décideur et interprète des résultats (`specs/75`, proposition) : après la phase 9, sauf démonstrateur limité au témoin si l'auteur le décide (I2). Population de 1 000 foyers : perspective, sauf si un GPU loué est disponible.

---

## 6. Procédure Kaggle

Procédure détaillée : `kaggle/README.md` (T-130, J101 (10)).

1. Paramètres du noyau : accélérateur **GPU T4 × 2**, accès Internet activé.
2. Installer le paquet du dépôt et vLLM ; télécharger les poids dans un répertoire temporaire, pas dans le répertoire de sortie du noyau.
3. Lancer `kaggle/start_vllm.sh` (serveur compatible OpenAI sur `localhost:8000`, float16, mode réflexion désactivé par le gabarit de conversation).
4. Lancer la simulation, mode `record` : `python -m family_abm run --mind llm --journal record`, l'adresse du serveur venant de `config/infrastructure.yaml` (`localhost:8000`), ou de `--server` (J101 (4), (8)).
5. À la fin ou avant la limite de session : exporter le journal, l'état et les sorties Parquet comme jeu de données Kaggle.
6. Reprise : relancer en mode `record` avec `--resume <run coupé>` ; le nouveau run repart du pas 0, relit sans serveur les appels des mois terminés, puis appelle le serveur. Pas de sauvegarde de l'état : écart déclaré à la version initiale de cette étape (« charger l'état », J101 (2)).

À éviter sur T4 : les modèles Gemma (instables en float16) et gpt-oss (architecture SM80 requise).

**Retours de T-129** (`docs/essais/essai_llm_T129.md`, J91, J92) :
- l'accès à internet d'un notebook exige un compte Kaggle vérifié par téléphone ;
- l'image de Kaggle est passée à Python 3.13, que vLLM 0.8.5.post1 n'accepte pas : vLLM tourne dans un environnement Python 3.12 créé par `uv`, avec des dépendances résolues à la date de sa sortie (écart n° 3 de l'essai) ;
- sur T4 : moteur V0 de vLLM, `float16`, parallélisme de tenseurs 2 ; `max_model_len` 20 480 pour la plus longue situation d'allocation (18 981 jetons, réponse comprise), à revoir si T-122 réduit les projections montrées ;
- l'essai a servi vLLM hors ligne (`LLM.generate`), et non le serveur de l'étape 3 ;
- le jeu de données téléversé n'accepte pas la licence `copyright-authors` ;
- les sorties d'un notebook ne se régénèrent pas au bit près : copies hors dépôt avec empreintes, conservation à trancher par l'auteur (J92 ⚑ (e)).

Le noyau de l'essai (`kaggle/spike/kernel/run_kernel.py`) a servi de point de départ à celui de T-130.

---

## 7. Matrice phases → sous-questions → sous-modèles

| Phase | Sous-question | Sous-modèles | Patterns ou tests |
|---|---|---|---|
| 1 | SQ3 | SM1–SM12, SM21 | Invariants, signe du LCD |
| 2 | SQ1, SQ2 | SM13, SM18 | Rejeu au bit près, repli |
| 3 | SQ1 | SM13, SM16, SM18 | Débit, validité des sorties |
| 4 | SQ2, SQ3 | SM7, SM17 | Transferts intra-foyer |
| 5 | SQ2 | SM14, SM15 | Cohérence temporelle |
| 6 | SQ1 | SM13–SM16 | Fiche comportementale, gradation |
| 7 | SQ4 | SM8, SM19 | Transferts entre foyers |
| 8 | SQ4, validation | SM19, SM20 | P11 |
| 9 | Toutes | Tous | P1–P11, robustesse |

---

## 8. Risques techniques

| Risque | Parade |
|---|---|
| Débit insuffisant sur T4 | Plans compilés et déclencheurs ; AWQ 4 bits ; réduire la taille des prompts ; GPU loué en dernier recours ; mesure hors moteur de T-129 : 1,3 à 3,4 h par run en `monthly`, sous les conditions de RV-08 (J92) |
| Coupures de session Kaggle | Sauvegarde mensuelle de l'état, reprise par le journal |
| Sorties non conformes | Sortie JSON contrainte, reprise unique, repli journalisé sur `RuleMind` ; seuil d'alerte au-delà de 1 % de replis |
| Dérive de version de vLLM ou du modèle | Versions figées dans `config/inference.yaml` et dans `run.json` ; journal archivé ; environnement de vLLM séparé de l'image de Kaggle, créé par `uv` (T-129, écart n° 3) |
| Lecture fautive de la situation par le LLM | Relecture des raisons (T-129 : 27 sur 50 citent un fait faux ou absent ; comptes dans un échantillon stratifié) ; gabarits corrigés en T-122 sur le critère de la fidélité de lecture, non de l'accord avec le témoin (J92 ⚑ (c)) |
| Choix guidés par la position ou l'étiquette des options | Liste inversée, liste isolée et reformulations mesurées par T-129 (J92 (2)) ; cadre de la liste à trancher (J92 ⚑ (a)) ; réserve sur l'étiquette du statu quo pour M2 (⚑ (f)) ; effet de l'ordre et de l'étiquette du statu quo mesuré en phase 6, avant le gel des prompts (J106 (5)) |
| Perte de sorties non régénérables (essais sur Kaggle, journaux en mode `record`) | Empreintes consignées ; copies hors dépôt ; conservation à trancher par l'auteur (J92 ⚑ (e)) |
| Retrait du modèle par un fournisseur | Modèle à poids ouverts ; mode `replay` |
| Microdonnées EHCVM indisponibles | Personas synthétiques, simulations marquées « illustratives » ; phase 8 reportée |

---

## 9. Premiers tickets

| Ticket | Phase | Contenu |
|---|---|---|
| T-100 | 0 | Mettre à jour `CLAUDE.md` avec les règles révisées — **fait** |
| T-101 | 0 | Entrées J pour C1–C6 dans `docs/DECISIONS.md` — **fait** |
| T-102 | 0 | `odd/ODD_v2_squelette.md` — **fait** |
| T-103 | 0 | `config/hypotheses.yaml` initial et son schéma Pydantic — **fait** |
| T-105 | 1 | Mesure NTA (J73 (1)) : `nta/accounts.py` (SM14, selon J49), `nta/imputation.py` (SM15), identités I3–I5 dans `nta/invariants.py`, étapes MEASURE et COLLECT du pas, tables `nta_person_steps`, `nta_age_profile`, `nta_transfer_matrix` ; paramètres TVA et `Cg` sourcés (`bibliothecaire`) et soumis à l'auteur ; `Cg` écrit au Ledger par le monde (J78) : trajectoire et décisions inchangées, nouvelle empreinte du Ledger (`GOLDEN:`) — **fait** |
| T-106 | 1 | Lot L4b, usage du temps (J73 (3)) : heures, recherche d'emploi, emploi de subsistance PL2, abandon des études, petit travail du retraité ; action typée, exécution par le monde, témoin selon la v1.0 SM6 ; nouvelles empreintes (`GOLDEN:`) ; déclencheur `options` (J79) — **fait** |
| T-107 | 1 | Lot L4b, recours aux soins (J73 (3)) : se soigner ou reporter (seuil A_h, J53 (c)) ; soins des mineurs par décision du chef ; nouvelles empreintes (`GOLDEN:`) (J80) — **fait** |
| T-108 | 1 | Lot L4b, inscription à la rentrée et `educ_years` (J73 (3) ; SM10, SM11, Q-H) : décision du chef par membre concerné, le mois qui précède la rentrée ; nouvelles empreintes (`GOLDEN:`) (J87) — **fait** |
| T-104 | 1 | Personas `.claude/agents/` et `docs/FICHES_CONCEPTION.md` à jour de l'architecture à agents LLM : plus de `DecisionEngine`, point polymorphe `Mind.deliberate()`, plans, traces (J72 (6b)) ; après T-117, avant la porte de la phase 1 — **fait** (les skills de `.claude/skills/` restent à revoir) |
| T-110 | 1 | Déplacer les modules économiques vers `world/` — **fait** |
| T-111 | 1 | `protocol/actions.py` et schémas JSON — **fait** (J67) |
| T-112 | 1 | `world/executor.py` et refus motivés — **fait** (J68, J69) |
| T-113 | 1 | `baseline/RuleMind` à partir du satisficing actuel — **fait** (J70) |
| T-114 | 1 | `world/triggers.py` et `protocol/plans.py` — **fait** (J71) |
| T-115 | 1 | Traces des esprits (J72 (2)) : `minds/traces.py` (`MindTrace`, `TraceSink`), collecteur `model/traces.py` injecté par le modèle, vidé à chaque pas ; tables Parquet `mind_traces` et `plans` ; `RuleMind` sans `journal` ; empreinte des décisions recalculée sur les traces, identique (`504aa06a…`) ; contrat C11 (`minds.mind` feuille) — **fait** |
| T-116 | 1 | Faits du monde dans la situation (J72 (4)) : menu chiffré des niveaux dans la situation de demande, conditions financières dans la situation d'allocation ; `RuleMindSettings` réduit aux préférences ; tableau de classement de chaque paramètre lu par le témoin, relu par `methodologiste-validation` ; déclencheurs remis au chef selon J72 (3) (motif `member`, retiré par T-126, J89) ; empreintes inchangées — **fait** |
| T-117 | 1 | `aspiration_init` hors du profil remis aux esprits (J72 (5)) : liste explicite des paramètres d'échafaudage ; A₀ lu par le modèle à l'initialisation ; test d'absence de la clé dans les situations ; empreintes inchangées — **fait** |
| T-118 | 1 | Commande `python -m family_abm run --scenario --seed --mind rule --regime --out` (`__main__.py`) : sorties Parquet et `run.json` ; tables NTA par l'observateur `NTATables` et appel de son `finish()` en fin de run (J78) ; boucle sur plusieurs graines pour la porte de la phase 1 ; `CLAUDE.md` mis à jour (J72 (6a)) ; compte des délibérations par domaine et par régime, temps par run (revue du 2026-12-20, J81) (J83) — **fait** |
| T-119 | 1 | Tests d'architecture des règles dures 1 et 3 (J72 (6c)) : aucune sous-classe de `PersonAgent`, aucune comparaison sur le rôle dans `src/` ; aucun nombre littéral hors d'une liste blanche documentée, aucune longue chaîne de caractères dans `minds/` et `inference/` (texte de prompt écrit en dur) — **fait** |
| T-124 | 1 | *J81, décision D2 adoptée (J82)* — Présentation des options par le monde : K, ι, H, flux `attention` ; θ_ret, β, δ, ς préférences du témoin ; quatorze options de référence ; choix obligatoire dans la liste présentée ; `GOLDEN:` (`docs/REVUE_2026-12-20.md` ; J88) — **fait** |
| T-125 | 1 | *J81, décision D1 adoptée (J82)* — Projections des critères remises aux deux esprits ; options de référence en configuration ; bras A, B, C de M2 ; empreintes inchangées (J85) — **fait** |
| T-126 | 1 | *J81, décision D3 adoptée (J82)* — Vue du chef : maladie, gravité, statut et part servie de tous les membres ; statut et part servie du malade dans le menu de soins (choix de l'auteur du 2026-12-21) ; retrait du motif `member` ; empreintes inchangées (J89) — **fait** |
| T-127 | 1 | *Proposé (J81), adopté (J82)* — Sérialisation canonique des situations (`minds/situation_json.py`) ; colonne `situation` de `mind_traces`, sur demande (`output.collect.situations`) ; empreintes inchangées (J86) — **fait** |
| T-128 | 1 | *Proposé (J81), adopté (J82)* — Cycle de délibération sorti de `HouseholdAgent` (`model/deliberation.py`) : détection, résolution, adoption après acceptation ; une `Consultation` par clé, produite par la détection, au lieu du tampon du foyer (`consultations`, `drain_consultations`), `StepTraces.consultations` restant l'interface (J83) ; empreintes inchangées, `monthly` et `on_trigger` (J83) ; le foyer ne fait plus que préparer les points de décision (`DecisionPoint`) (J84) — **fait** |
| T-129 | 2 | *Proposé (J81)* — Essai Qwen3-8B sur Kaggle, hors moteur (`kaggle/spike/`) : validité, accord avec le témoin, débit, jetons par situation (J86 (5)) ; situations tirées d'un run avec `output.collect.situations: true` (J86 (4)) ; avant : ce que le prompt dit de la liste présentée, sur un critère déclaré d'avance, jamais l'accord avec le témoin (J88 ⚑ (a)) ; avant T-120 — protocole gelé le 2026-12-24 (J91, `docs/essais/essai_llm_T129.md`) ; exécuté le 2026-12-25 ; résultats, relecture faite par Claude et propositions le 2026-12-28 (J92) — **exécuté** ; décisions de l'auteur en attente (J92 ⚑ (a) à (f)) : cadre de la liste (règle de J91 (9)), bras principal de M2, corrections des gabarits pour T-122, délégation du classement de la relecture, conservation des sorties, réserve sur l'étiquette du statu quo pour M2 |
| T-120 | 2 | `inference/mock.py` et `inference/journal.py` (modes `record`, `replay`), même patron d'injection que le collecteur de T-115 ; table `llm_calls` écrite et relue ; branchement à la commande `run` avec T-121 et T-122 (J93) — **fait** |
| T-121 | 2 | `minds/llm_mind.py` (repli injecté), `deliberation.py`, `scaffold.py`, `persona.py` ; θ_ret, β, δ, ς classés préférences du témoin (J88) ; ce que le gabarit dit de la liste présentée : règle de décision fixée avant T-129 (J88 ⚑ (a), J91 (9)), cadre neutre retenu par l'auteur sur les résultats de l'essai (J94 (1)) ; test : une trace par `deliberate`, pour les deux esprits (J76) ; demande à un niveau par poste, bras A seul, pas de verrou avant la mémoire, pas d'appel pour une option seule (J99 (1)–(4)) ; `scaffold.py` et `persona.py` non créés (J99 (13)) — **fait** |
| T-122 | 2 | `inference/client.py`, `prompts.py`, `validation.py` ; corrections des gabarits retenues par l'auteur (J94 (2)) : moins de projections dans le prompt, sens de `priority`, malade délibérant dans les soins, écarts de revenu du menu de l'usage du temps ; critère : la fidélité de lecture, non l'accord avec le témoin ; panne du serveur : le run s'arrête (J94 (3)) ; gabarits en texte (`str.format`), reprise par message correctif, écart au revenu actuel, transport HTTP en T-130 (J98) — **fait** |
| T-123 | 2 | Ordonnancement par lots dans `model/` : `Mind.deliberate` asynchrone, résolveur commun aux deux esprits qui lance ensemble les délibérations d'une sous-phase (J95 (1)) ; avant T-122 et T-121 (J95 (5)) ; une boucle d'événements par run (J96) — **fait** |
| T-130 | 3 | `kaggle/` : noyau (un script plutôt qu'un notebook), script vLLM, procédure de reprise ; retours de T-129 (section 6) ; le noyau lance la commande `run` dans un sous-processus, le modèle refusant un pas depuis une boucle d'événements en cours (J96 (4)). Fait avec, dans le moteur : un esprit par membre désigné en configuration, le transport HTTP sans nouvel essai, la commande `record`, la reprise par le journal, les réglages d'infrastructure et la garde réseau (J101) ; run sur Kaggle lancé le 2026-12-30 (J103) — **fait** |
| T-132 | 4 | *Choix de l'auteur (J106 (6), J107)* — Corrections des gabarits après la lecture du run de la phase 3 (J105) : sens des champs de la perception (dont `budget_tight`, valeur vide, frais d'études), composition et total de la demande, ordre des paiements, projections et sens composé des options de l'allocation, champs, santé perçue, écart de santé et condition des soins, menu de l'usage du temps, phrase du statu quo des soins ; `health_change` et `total` dans la situation montrée ; identifiants d'options contrôlés au chargement ; effet relevé au premier run de la phase 4 sur des critères déclarés d'avance, jamais l'accord avec le témoin — **fait** |
| T-133 | 4 | *Choix de l'auteur (J107 (6))* — Avec `comptable-nta` : palier des études accordé exactement quand il n'a qu'une part (un centime d'écart entre `proportional` et les ordres successifs avec un seul élève) ; seuil de soin aligné sur la demande de santé (routine à l'âge et au prix du mois de la dépense) ; empreintes de référence vérifiées (commit `GOLDEN:` justifié si elles changent) ; avant les runs de la phase 4. Choix de l'auteur (J108) : un seul élève servi comme par les ordres successifs ; soigné si la demande SANTÉ du mois de la dépense, sans report, est servie en entier ; empreintes inchangées — **fait** |
| T-134 | 4 | *Fait (J111), après les décisions de l'auteur (J111 (1) à (13))* — ODD de la phase 4 (règle dure 9), rédigé avec `modelisateur-cognitif` et `comptable-nta`, relu par `redacteur-odd`, `architecte-gardien` et `methodologiste-validation`, réserves intégrées ou inscrites en Annexe D (J111 (a) à (s)). SM7 : trois règles en données (« chef arbitre » en référence, « sphères séparées » servie par le porteur depuis sa bourse, « négociation collective » close par un accord ou, sans accord, par le statu quo), émetteurs autorisés de chaque domaine passés à l'exécuteur, décideur des soins d'un mineur dans `world/institutions.py`, configuration, ordre des écritures, non-régression. SM17 : cinq messages (CONDITIONNER retiré), demandes consultatives des adultes et des bénéficiaires, tours de la négociation collective (N = 2, ouverture tournante), traduction d'un accord, table `messages`, coût, consignes à prévoir par règle. SM5 : table « qui perçoit quoi » (la perception suit l'âge et les droits). SM6 : actions `allocate_sphere`, `pocket_money` (après l'allocation, sur la trésorerie restante) et `spending` (remplace le complément automatique de la bourse pour un bénéficiaire) ; déclencheur `message` ; plans de la négociation. SM10, SM11 : catégories `POCKET_MONEY` et `SPHERE_ALLOCATION`, aucun invariant nouveau, cohérence des transferts intra-foyer. SM13 : situations de la phase 4, six esprits (T-135). SM16, SM21 (le témoin dans la négociation, l'argent de poche, la dépense, la sphère). SM18 (rang du message). §1.4 (asymétries de la négociation), §2.1, §2.5, §3.1, §3.2, §4.2, Annexes D et E (J111) ; matrice (M2, M10, M20). À trancher par l'auteur avant T-136 et T-137 : J111 ⚑ (i), (l), (q), (r), (s) |
| T-135 | 4 | *Fait (J112)* — Esprits des autres membres sur `LLMMind` (`household.stylized.llm_members`), selon T-134, le bébé avec un esprit à K = 1 (J111 (3)) ; échafaudage par âge appliqué par le monde (K, ι, H, R ; J88) ; âge, santé et statut lus en clair par le modèle, hétérogénéité à déclarer (J100 (d)) ; concurrence de plusieurs esprits sur le serveur (J101 ⚑ (e)) ; tests sur le LLM simulé et rejeu au bit près avec plusieurs esprits ; empreintes du témoin inchangées |
| T-136 | 4 | *Proposé (J109)* — `world/institutions.py` et `config/institutions.yaml` (SM7) : les trois règles de la phase 4 en données (J111), la règle du foyer en variable d'état (ODD v2 §2.5) ; émetteurs autorisés passés à l'exécuteur (refus `not_authorized`, J69) ; décideur des soins d'un mineur (J80 ⚑ (h)) ; seuils d'âge de la perception (`profile_schedule.perception`) et titulaires des droits (`institutions.yaml`) en configuration, ce que chaque droit fait percevoir étant la forme de la situation du domaine (SM5, SM13), sans table générique ; registre des paramètres et provenance (SM7) ; `world.institutions` ajouté aux modules interdits à la mesure (C15) ; contrôle dynamique du seul écrivain étendu à un run sous « sphères séparées » avec l'argent de poche ouvert ; action `allocate_sphere` et catégorie `SPHERE_ALLOCATION` (SM7, SM10) ; consignes des gabarits selon la règle, variante choisie par une donnée, jamais par une branche de code (J107 ⚑ (a)) ; avec `comptable-nta` pour les montants (mise en commun, bourses) ; empreintes inchangées sous « chef arbitre » ; critère (3) de la phase 4 dans `scripts/check_phase4.py` (mode des trois règles, J113) ; la lecture de la situation montrée par ce script et par `scripts/phase4_reading.py` (une ligne JSON dans le message utilisateur) est à revérifier avec les variantes des gabarits |
| T-137 | 4 | *Proposé (J109)* — Négociation (SM17) : `protocol/messages.py` (messages typés et schéma JSON), protocole tenu par le monde (module à trancher, ⚑ J111 (r)) ; `LLMMind` sans module propre (gabarits en configuration) ; témoin dans `baseline/` (SM21) ; tours et clôture tenus par le monde selon la règle du foyer (issue d'un désaccord : le statu quo, J111 (9)), déclencheur « message reçu », table Parquet `messages`, rang du message dans la clé de la graine du domaine `negotiation` seulement, dans `llm_calls` et `mind_traces`, un journal sans `turn` restant lisible ; `own_needs` et `received_requests` dans les situations (⚑ J111 (e)) ; provenance des plans d'un accord ou d'un statu quo (`origin`, SM6.3). Un accord devient des actions typées exécutées par l'exécuteur ; aucun message n'écrit de montant (règle dure 4). Aucune écriture nouvelle : un accord s'exécute comme l'allocation du chef (SM7) ; matrice (M10) ; critère (6) et mesure (n) de la structure et des tours dans `scripts/check_phase4.py`, unité et schéma déclarés par une entrée datée avant les runs des règles (J113) ; lecture de la situation montrée à revérifier avec les gabarits de la négociation |
| T-138 | 4 | *Fait (J113)* — Mesures de la phase 4, déclarées avant ses runs, avec `methodologiste-validation` : critères de la relecture des raisons après les corrections de T-132 (J107 ⚑ (f) : même grille de relecture, marques par type, effets de bord ; aucun seuil ; jamais l'accord avec le témoin) ; `scripts/check_phase4.py` pour les critères de sortie (run complet sous chacune des trois règles, transferts intra-foyer cohérents avec le Ledger et les NTA, journal des messages lisible ; prédicats proposés en ⚑ J111 (m), (n)), sur le modèle de `scripts/check_phase3.py` (J102) ; configuration de chaque run de T-139 (`requests_enabled`, `pocket_money.enabled`) déclarée d'avance. Fait : choix de l'auteur du 2027-01-01 (J113) ; ODD v2 SM18, *Mesures de la phase 4* ; `scripts/check_phase4.py first` (premier run : conditions, bloc E par délibérant, débit, relevés du serveur, mesure (n), critères (1) et (2), rejeu) ; `scripts/phase4_reading.py` et `docs/essais/run_phase4_protocole_relecture.md` (relecture : trois groupes, deux lecteurs, typeur, phase 3 située) ; le mode des trois règles, critères (0), (3), (4), (6), s'écrit avec T-136, T-137 et T-149 |
| T-139 | 4 | *En cours (J114, J115)* — premier run fait, mesuré et rejoué (J114), relu (J115) ; runs de la phase 4 sur Kaggle, chacun avec l'accord de l'auteur : d'abord les six esprits sous « chef arbitre », sans négociation, qui relève, sur les marques par type de T-138 (J107 ⚑ (f)), les faits faux ou absents dans les raisons après les corrections de T-132, sans attribuer aux corrections ni leur nombre ni un écart de trajectoire au run de la phase 3 (ce run ajoute cinq esprits `LLMMind`), et le débit de plusieurs esprits (durée de session, J101 ⚑ (f)) ; puis un run sous chacune des trois règles (J111 (2)), illustratif (RV-20), mesuré par le mode des trois règles de `scripts/check_phase4.py` (critères (0) à (6), écrit avant ces runs, J113) : aucune conclusion sur M2 ni sur M10 ; lecture des sorties ; porte de la phase 4 |
| T-131 | 8 | *Choix de l'auteur (J90), décision D5 encore ouverte* — Équation de gains estimée directement sur l'EHCVM (DIRECT, ODD v1.0 D-10), hors de toute fonction de perte ; répartition de la consommation (échelle d'équivalence) calée avec `methodologiste-validation` sur les patterns de calibration P1 à P3 seulement ; puis `scripts/check_lcd.py` sur les graines 1000 à 1099, dans les deux régimes, et l'écart de la porte de la phase 1 (J73 (2)) rapporté tel quel, avant et après |
| T-140 à T-147 | 3–4 ou 9 | *Proposés (`specs/55`, J110), réservés* — ODD du sous-modèle « scénarios de politique » (T-140) ; surcouche datée et `--scenario` (T-141) ; prix par besoin (T-142) ; transferts publics monétaires (T-143) ; subvention des soins par âge (T-144) ; comparaison appariée (T-145) ; composition et plans factoriels (T-145b) ; campagne de phase 9 (T-146) ; sourcing des politiques réelles (T-147). Rien avant la décision P2 de l'auteur |
| T-148 | 8 | *Proposé (fiche 16, J110) ; reporté à la phase 8 par l'auteur (J111 (5))* — Travail domestique non rémunéré : options `domestic` et `work_and_domestic` ouvertes par l'âge et le statut, besoin de temps du foyer, couverture par achat ou pénalité de santé, table `time_accounts` hors Ledger ; ODD SM4 et SM6.1 d'abord ; ligne de matrice à ouvrir |
| T-149 | 4 | *Proposé (fiche 17, J110) ; retenu par l'auteur, options C et D (J111 (6))* — Argent de poche (ODD v2 SM6, SM7, SM21 ; J111 (12), (13)) : niveau décidé après l'allocation par l'émetteur que désigne la règle (domaine `pocket_money`, versé sur la trésorerie restante, écriture `POCKET_MONEY`) ; dépense décidée par le mineur (domaine `spending`, qui remplace pour lui le complément automatique de la bourse) ; demande du mineur par message (option D), donc après T-137 ; montants et âge minimal sans source (PLACEHOLDER, `bibliothecaire`) ; empreintes inchangées sans argent de poche ; matrice (M20) ; critère (4) de la phase 4 dans `scripts/check_phase4.py`, après vérification par `comptable-nta` du cas des retours d'allocation (colonne `channel` de `nta_transfer_matrix` s'il peut se produire, J113 (8)) |
| T-150 à T-160 | après 9 | *Proposés (`specs/75`, J110), réservés* — API des études et des données, calage, file de jobs à deux niveaux, quatre écrans du mode décideur, note PDF, interprète et son évaluation |
| T-161 | 6–8 | *Proposé (fiche 18, J110)* — Traits, tolérance au risque et normes dans la persona, hypothèses du registre désactivées par défaut ; test de manipulation en phase 6 |
| T-162 | 4 | *Proposé (J110)* — Skills de `.claude/skills/` mis à jour de l'architecture à agents LLM (reste de T-104) : plus de renvoi aux specs `02`, `03` ni aux portes V1–V3 |

**Ordre (J73, révisé par la revue du 2026-12-20, J81 ; adopté par l'auteur, J82) :** T-118, T-128, T-125, T-127, T-108, T-124, T-126, porte de la phase 1 (franchie le 2026-12-24 avec un écart déclaré, J90), T-129 (exécuté, J92), puis T-120 (fait, J93). Les décisions J92 ⚑ (a) et (c), à prendre avant T-121 et T-122, sont prises (J94). T-124 et T-126 sortent de la liste si l'auteur refuse D2 ou D3 (`docs/REVUE_2026-12-20.md`).
