# ROADMAP v3 — Implémentation de l'architecture à agents LLM

**Mémoire :** « La cellule familiale comme système multi-agents génératif : agents pilotés par des modèles de langage et mesure des conséquences socio-économiques via les National Transfer Accounts »
**Auteur :** Cheikh Ahmadou Tidiani TOP — Master 2 MSDA — IIA, Université Iba Der Thiam de Thiès
**Date :** 5 décembre 2026 — remplace la v2 du 17 septembre 2026 (toujours lisible dans l'historique git de ce fichier)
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
| Calendrier de maturation | `cognition/maturation.py`, `config/profile_schedule.yaml` | Réutilisé comme **profil d'échafaudage** (K, H, M, R, impulsivité → température) |
| Perception bornée par l'âge | `decision/perception.py` | Réutilisée → `world/perception.py` |
| Moteur satisficing, domaines, gabarits G1–G6 | `decision/satisficing.py`, `domains.py`, `economy/allocation.py` | Déplacé dans `baseline/` : esprit à règles témoin |
| Sorties Parquet, `run.json`, catalogue DuckDB | `io/` | Conservé ; nouvelles tables `llm_calls`, `messages`, `plans`, `memories` |
| Tests d'invariants et de propriétés | `tests/invariants/` | Conservés et exécutés à chaque phase |

---

## 3. Architecture cible du code

```
src/family_abm/
├── core/            # types, erreurs, RngStreams (inchangé)
├── config/          # chargeur et schémas Pydantic
├── world/           # monde déterministe
│   ├── environment.py   # emploi, chocs, prix, transferts publics (SM2)
│   ├── health.py        # SM3
│   ├── needs.py         # SM4
│   ├── perception.py    # filtre par âge et rôle (SM5)
│   ├── executor.py      # exécution des actions et des plans, refus motivés (SM6)
│   ├── institutions.py  # quatre règles du foyer (SM7)
│   ├── kinship.py       # parenté, demandes d'aide, tontines (SM8)
│   ├── finance.py       # épargne, actifs, dette (SM9)
│   ├── ledger.py        # partie double (SM10)
│   └── triggers.py      # détection des déclencheurs de délibération
├── protocol/        # le contrat entre monde et esprits
│   ├── actions.py       # actions typées (Pydantic) + schémas JSON
│   ├── messages.py      # DEMANDER, PROPOSER, ACCEPTER, REFUSER, CÉDER, CONDITIONNER
│   └── plans.py         # format des plans compilés et leur validation
├── minds/           # esprits (remplace decision/ et cognition/)
│   ├── mind.py          # esprit générique et cycle cognitif (SM13)
│   ├── scaffold.py      # profil d'échafaudage par âge
│   ├── persona.py       # construction des personas depuis les variables EHCVM
│   ├── memory.py        # mémoire épisodique et réflexion (SM14)
│   ├── appraisal.py     # schéma d'appraisal (SM15)
│   ├── deliberation.py  # délibération et compilation du plan (SM16)
│   └── negotiation.py   # protocole du foyer (SM17)
├── baseline/        # esprit à règles témoin (SM21) : satisficing actuel adapté
├── inference/       # SM18
│   ├── client.py        # client OpenAI-compatible asynchrone, concurrence bornée
│   ├── prompts.py       # gabarits Jinja depuis config/prompts/, registre d'hypothèses
│   ├── validation.py    # sortie JSON, reprise unique, repli sur l'esprit à règles
│   ├── journal.py       # modes live | record | replay, empreinte de chaque appel
│   └── mock.py          # LLM simulé pour les tests (réponses écrites à l'avance)
├── nta/             # inchangé, lecture seule
├── population/      # SM19 population EHCVM ; SM20 ajustement fin (hors moteur)
├── model/           # boucle mensuelle, ordonnancement par lots
└── io/              # Parquet, run.json, catalogue
config/
├── simulation.yaml, economic_params.yaml, needs.yaml, household.yaml
├── profile_schedule.yaml     # devient le profil d'échafaudage
├── institutions.yaml         # règles du foyer, règle de référence
├── kinship.yaml              # structure du réseau, tontines
├── hypotheses.yaml           # registre H-xx (C4)
├── inference.yaml            # fournisseur, modèle, température, max tokens, graines
└── prompts/*.j2              # gabarits versionnés
kaggle/
├── run_simulation.ipynb      # notebook d'exécution
├── start_vllm.sh             # démarrage du serveur vLLM local
└── README.md                 # procédure, reprise après coupure
```

---

## 4. Règles dures révisées (proposition pour `CLAUDE.md`)

`CLAUDE.md` décrit encore l'architecture explicite. Les règles suivantes sont proposées pour le remplacer ; elles n'entrent en vigueur qu'une fois validées par l'auteur (phase 0).

| # | Règle actuelle | Règle proposée |
|---|---|---|
| 1 | Un seul `PersonAgent` | **Inchangée**, et **un seul esprit générique** : aucune classe d'esprit par rôle, l'hétérogénéité vient du profil d'échafaudage |
| 2 | Un seul point polymorphe : `DecisionEngine` | **Un seul point polymorphe : `Mind.deliberate()`**, avec deux implémentations, `LLMMind` et `RuleMind` (témoin) |
| 3 | Aucun nombre du modèle dans `src/` | **Inchangée**, étendue aux prompts : aucun texte de prompt dans `src/`, tout est dans `config/prompts/` et `config/hypotheses.yaml` |
| 4 | Le `Ledger` est la seule source de vérité monétaire | **Inchangée**, et : **aucune sortie de LLM n'écrit un montant** ; les montants passent par `world/executor.py` |
| 5 | Les invariants échouent durement | **Inchangée** |
| 6 | `nta/` en lecture seule | **Inchangée** ; `minds/` et `inference/` n'importent pas `nta/` |
| 7 | Le moteur de décision ne lit jamais l'affect | **Remplacée** : l'appraisal est produit par l'esprit et stocké dans son état ; le monde ne lit jamais l'état mental d'un esprit |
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

### Phase 1 — Monde sans esprits

**Objectif.** Un monde qui tourne 240 mois, piloté par l'esprit à règles, à travers le nouveau langage d'actions.

- Déplacer les modules économiques vers `world/`, sans changer leur comportement.
- Écrire `protocol/actions.py` (actions typées et schémas JSON) et `world/executor.py` (exécution, refus motivés, écritures du Ledger).
- Adapter le satisficing actuel en `baseline/RuleMind`, qui produit des actions typées.
- Écrire `world/triggers.py` et `protocol/plans.py` (plans compilés), utilisés d'abord par `RuleMind`.

**Critères de sortie.** Run de 240 mois sur le foyer stylisé, 100 graines, invariants verts ; signe du LCD par membre correct ; temps d'exécution mesuré.

### Phase 2 — Esprit générique et inférence, sans GPU

**Objectif.** Toute la mécanique LLM, testée sans modèle réel.

- `minds/mind.py`, `scaffold.py`, `persona.py` ; `inference/client.py`, `prompts.py`, `validation.py`, `journal.py`, `mock.py`.
- Gabarits de prompts dans `config/prompts/`, sortie JSON contrainte par schéma.
- Ordonnancement par lots dans `model/` : collecte des délibérations du mois, résolution groupée, application.
- Tables Parquet `llm_calls` et `plans`.

**Critères de sortie.** Run de 240 mois avec le LLM simulé ; un run enregistré puis rejoué donne une trajectoire identique au bit près ; une sortie invalide déclenche une reprise puis le repli sur `RuleMind`, journalisé.

### Phase 3 — Premier esprit réel sur Kaggle

**Objectif.** Le père piloté par un vrai LLM, les autres membres par `RuleMind`.

- Notebook `kaggle/run_simulation.ipynb` : installation, démarrage de vLLM en arrière-plan, simulation, export du journal et des sorties.
- Qwen3-8B en float16 sur les deux T4 (parallélisme de tenseurs), ou en AWQ 4 bits avec une instance par GPU.
- Sauvegarde de l'état à chaque mois simulé et reprise depuis le journal après une coupure de session.

**Critères de sortie.** Un run complet de 240 mois. Mesures enregistrées : requêtes par seconde, taux de sorties valides au premier essai, taux de repli, durée d'un run. Ces mesures remplacent les estimations de coût du document de travail.

### Phase 4 — Six esprits et négociation

- Esprits pour la mère, l'aîné, l'adolescent et l'enfant ; besoins du bébé lus par la mère.
- Protocole de messages (`protocol/messages.py`, `minds/negotiation.py`) et quatre règles institutionnelles (`world/institutions.py`).

**Critères de sortie.** Run complet sous chacune des quatre règles ; transferts intra-foyer cohérents avec le Ledger et les NTA ; journal des messages lisible.

### Phase 5 — Mémoire, réflexion, appraisal

- `minds/memory.py` (récence, importance, pertinence), réflexion tous les 6 ou 12 mois selon l'âge, `minds/appraisal.py`.

**Critères de sortie.** Les leçons de réflexion apparaissent dans les prompts suivants ; taux d'abandon d'intention sans déclencheur mesuré.

### Phase 6 — Fiche comportementale et gradation cognitive

- Banc de situations contrôlées (un facteur varié à la fois), 20 répétitions par situation, trois reformulations des prompts.
- Comparaison `LLMMind` / `RuleMind` sur le même banc.
- Test de la gradation : un esprit à K = 1 et horizon court est-il plus myope qu'un esprit à K = 5 ?

**Critères de sortie.** Fiche comportementale produite pour chaque rôle ; résultat du test de gradation rapporté tel quel (sous-question 1).

### Phase 7 — Foyers reliés et population de travail

- `world/kinship.py` : liens de parenté, `SOLLICITER` / `RÉPONDRE`, puis tontines.
- Population de 20 à 100 foyers, avec des personas synthétiques tant que les microdonnées EHCVM ne sont pas disponibles.

**Critères de sortie.** Invariants verts sur les transferts entre foyers ; run de la population terminé sur Kaggle ou sur GPU loué.

### Phase 8 — Données réelles et ajustement fin

*Dépend de l'accès aux microdonnées EHCVM 2021-2022.*

- Personas produites à partir des ménages réels.
- Paires situation → stratégies depuis le module chocs ; un tiers des ménages réservé à la validation.
- Ajustement fin LoRA de Qwen3-8B en 4 bits sur Kaggle ; service de l'adaptateur par vLLM.

**Critères de sortie.** Adaptateur entraîné ; score sur les ménages réservés comparé au LLM généraliste et à `RuleMind`.

### Phase 9 — Expériences et validation

- Gel daté des prompts, des hypothèses actives et de la répartition des patterns.
- Validation à trois échelles : P11 (micro), P5, P6, P8, P9, P10 (foyer), P1 à P4 (population).
- Tests propres au LLM : robustesse aux prompts, au modèle, aux personas ; cohérence temporelle ; fuite de connaissances.
- Scénarios contrefactuels : chômage, maladie, allocation familiale, gratuité des soins, règle du foyer, densité du réseau.

**Critères de sortie.** Rapport de résultats par expérience, résultats défavorables compris.

### Phase 10 — Rédaction

En continu à partir de la phase 1 : chapitres d'architecture (phases 1 à 5), méthode et validation (phases 6 et 9), résultats (phase 9). Annexes : ODD complet, annexe ODD+LLM avec prompts in extenso, fiche comportementale, registre des hypothèses.

### Hors périmètre jusqu'à la phase 9

API FastAPI et interface React (specs `60_` et `70_`) : reportées. Population de 1 000 foyers : perspective, sauf si un GPU loué est disponible.

---

## 6. Procédure Kaggle

1. Paramètres du notebook : accélérateur **GPU T4 × 2**, accès Internet activé.
2. Installer le paquet du dépôt et vLLM ; télécharger les poids dans un répertoire temporaire, pas dans le répertoire de sortie du notebook.
3. Lancer `kaggle/start_vllm.sh` (serveur compatible OpenAI sur `localhost:8000`, float16, mode réflexion désactivé par le gabarit de conversation).
4. Lancer la simulation avec `config/inference.yaml` pointant vers `localhost:8000`, mode `record`.
5. À la fin ou avant la limite de session : exporter le journal, l'état et les sorties Parquet comme jeu de données Kaggle.
6. Reprise : charger l'état et le journal, relancer en mode `record` à partir du dernier mois terminé.

À éviter sur T4 : les modèles Gemma (instables en float16) et gpt-oss (architecture SM80 requise).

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
| Débit insuffisant sur T4 | Plans compilés et déclencheurs ; AWQ 4 bits ; réduire la taille des prompts ; GPU loué en dernier recours |
| Coupures de session Kaggle | Sauvegarde mensuelle de l'état, reprise par le journal |
| Sorties non conformes | Sortie JSON contrainte, reprise unique, repli journalisé sur `RuleMind` ; seuil d'alerte au-delà de 1 % de replis |
| Dérive de version de vLLM ou du modèle | Versions figées dans `config/inference.yaml` et dans `run.json` ; journal archivé |
| Retrait du modèle par un fournisseur | Modèle à poids ouverts ; mode `replay` |
| Microdonnées EHCVM indisponibles | Personas synthétiques, simulations marquées « illustratives » ; phase 8 reportée |

---

## 9. Premiers tickets

| Ticket | Phase | Contenu |
|---|---|---|
| T-100 | 0 | Mettre à jour `CLAUDE.md` avec les règles révisées (après validation) |
| T-101 | 0 | Entrées J pour C1–C6 dans `docs/DECISIONS.md` |
| T-102 | 0 | `odd/ODD_v2_squelette.md` |
| T-103 | 0 | `config/hypotheses.yaml` initial et son schéma Pydantic |
| T-110 | 1 | Déplacer les modules économiques vers `world/` (aucun changement de comportement, tests verts) |
| T-111 | 1 | `protocol/actions.py` et schémas JSON |
| T-112 | 1 | `world/executor.py` et refus motivés |
| T-113 | 1 | `baseline/RuleMind` à partir du satisficing actuel |
| T-114 | 1 | `world/triggers.py` et `protocol/plans.py` |
| T-120 | 2 | `inference/mock.py` et `inference/journal.py` (modes `record`, `replay`) |
| T-121 | 2 | `minds/mind.py`, `scaffold.py`, `persona.py` |
| T-122 | 2 | `inference/client.py`, `prompts.py`, `validation.py` |
| T-123 | 2 | Ordonnancement par lots dans `model/` |
| T-130 | 3 | `kaggle/` : notebook, script vLLM, procédure de reprise |
