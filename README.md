# family_abm

Simulation multi-agents d'un foyer sénégalais de six personnes (père, mère, jeune adulte,
adolescent, enfant, bébé), puis d'une population de foyers reliés par la parenté. Les
conséquences socio-économiques sont mesurées par les **National Transfer Accounts** (NTA) :
déficit du cycle de vie, transferts intra-ménage et publics, revenus d'actifs, épargne.

**Changement d'architecture (5 décembre 2026).** Les décisions des membres sont désormais
produites par un modèle de langage (LLM) placé dans un monde déterministe et comptable ; le
moteur de satisficing de la version précédente devient l'esprit témoin (`RuleMind`). Le code
de l'architecture explicite (lots L0 à L4a) est conservé sur la branche
`backup/architecture-explicite` (commit `f0da139`). Référence de l'architecture :
`roadmap-memoire-implementation-validation.md` (feuille de route v3).

Ce dépôt sert de support à un mémoire de Master (Université Iba Der Thiam de Thiès, UIDT).
La rigueur scientifique y prime sur les fonctionnalités : chaque sous-modèle est décrit dans
un ODD avant d'être codé, chaque flux monétaire est une écriture comptable vérifiée, chaque
paramètre est externe et sourcé.

## État d'avancement

Le développement suit les phases de la feuille de route v3, séparées par des critères de
passage (section 5) :

| Phase | Contenu | État |
|---|---|---|
| 0 — Cadrer et documenter | règles dures révisées, décisions C1–C6 (journal J56–J61), squelette de l'ODD v2, matrice, registre des hypothèses | en cours |
| 1 — Monde sans esprits | modules du monde dans `world/`, langage d'actions, exécuteur, témoin `RuleMind`, déclencheurs et plans ; 240 mois, 100 graines | à venir |
| 2 — Esprit générique et inférence, sans GPU | `minds/`, `inference/` (client, prompts, validation, journal, LLM simulé), rejeu au bit près | à venir |
| 3 à 10 | premier esprit réel sur Kaggle, six esprits et négociation, mémoire et appraisal, fiche comportementale, foyers reliés, données réelles, validation, rédaction | à venir |

Repris de l'architecture explicite : configuration validée (YAML → Pydantic), flux aléatoires
nommés, Ledger en partie double et invariants en échec dur, environnement, santé, besoins,
perception par âge, finance, mesure NTA (en lecture seule), sorties Parquet. Le moteur de
satisficing et les gabarits d'allocation du chef deviennent le témoin.

**Aucun résultat n'est encore produit.** Tant que des paramètres sont marqués
`PLACEHOLDER`, tout run est étiqueté « illustratif » (`config_hash`, `is_illustrative`).

## Installation

Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Vérifications

```bash
uv run pytest -q          # tests (unitaires, intégration, propriétés hypothesis)
uv run mypy src/          # typage strict
uv run lint-imports       # contrats de couches (C1–C4, C6–C8 ; C5 : test d'architecture à venir)
uv run ruff check src tests
make check                # lint + typage + contrats + tests rapides
```

## Lancer une simulation

La commande de référence `uv run python -m family_abm run --scenario baseline --seed 42`
arrive avec la CLI (lot L6). Pendant le réalignement, le squelette se lance depuis Python.
Après le lot L4a, un pas fait vieillir les membres et recalcule leur profil cognitif, tire
les chocs d'emploi et de santé, encaisse les revenus, verse pensions et transferts reçus,
met à jour perception et santé ; chaque membre choisit sa demande avec le moteur de décision,
le chef choisit un gabarit d'allocation, les membres travaillent et consomment, le foyer
sert sa dette et épargne. L'usage du temps et les soins viennent au lot L4b, la mesure NTA
et la collecte au lot L5 :

```python
from family_abm.config.loader import load_config
from family_abm.model.family_model import FamilyModel

config = load_config("config")                          # seed et horizon : config/simulation.yaml
model = FamilyModel(config)
model.run()                                             # 240 pas mensuels (20 ans)
```

Une surcharge de paramètre passe par un chemin pointé :
`load_config("config", {"household.stylized.members.1.pooling": 0.6, "seed": 7})`.

## Principes de modélisation

Pendant la transition, l'architecture est décrite par la feuille de route v3 et le monde par
l'ODD v1.0 (`odd/ODD_modele_famille_SMA.md`) ; l'ODD v2 (`odd/ODD_v2_squelette.md`) décrira
le monde en ODD, les esprits en ODD+D et l'inférence en ODD+LLM.

- **Un seul type d'agent**, `PersonAgent`. Le bébé et le père sont la même classe ; leurs
  capacités cognitives suivent l'âge par un calendrier de maturation continu
  (`config/profile_schedule.yaml`, ODD SM1) : aucune sous-classe ni aucun branchement par rôle.
- **Un seul point polymorphe**, `Mind.deliberate()`, avec deux implémentations : `LLMMind`
  et le témoin `RuleMind` (satisficing). Les esprits n'émettent que des actions typées ; seul
  l'exécuteur du monde les traduit en écritures comptables, et aucune sortie de LLM n'écrit
  de montant.
- **Un pas mensuel en quatre temps** : environnement et horloge (vieillissement, chocs,
  encaissement des revenus du mois précédent) ; perception et demandes ; décision du chef ;
  actions, clôture des comptes, puis mesure NTA.
- **Le Ledger est la seule source de vérité monétaire** (montants `Decimal` au centime).
  Les NTA sont calculés ex post, en lecture seule ; un invariant violé arrête le run.
- **Aucun paramètre dans le code** : tout est dans `config/*.yaml`, avec sa provenance ; une
  valeur attendue des microdonnées et non renseignée (`TODO_EHCVM`) empêche le démarrage.
- **Reproductibilité** : tout aléa passe par des sous-flux nommés (`RngStreams`) ; même
  configuration et même seed ⇒ trajectoire identique.

## Organisation du dépôt

| Chemin | Contenu |
|---|---|
| `src/family_abm/` | moteur : `core`, `config`, `world` (monde déterministe ; l'exécuteur, seul écrivain du Ledger ; les déclencheurs de délibération), `protocol` (langage d'actions, plans compilés), `agents`, `minds` (interface `Mind`), `baseline` (témoin `RuleMind` : satisficing, gabarits du chef), `cognition` (maturation, futur profil d'échafaudage), `model`, `nta`, `io` ; à venir : `inference` |
| `config/` | paramètres YAML (calendrier de maturation, foyer, environnement économique, besoins), registre des hypothèses comportementales (`hypotheses.yaml`) ; à venir : `inference.yaml`, `prompts/` |
| `tests/` | `unit`, `integration`, `invariants` (propriétés), puis `architecture`, `regression`, `performance` |
| `odd/` | ODD consolidé, seule référence du modèle ; `odd/archive/` : les quatre ODD par version |
| `specs/` | spécifications complémentaires de l'ODD, en lecture seule, amendées par bandeau (ordre de lecture : `CLAUDE.md`) |
| `docs/` | décisions (`DECISIONS.md`), matrice question → modèle, règles de validation, attestations, inventaires des sources |
| `data/` | repères agrégés dérivés des sources (`data/processed/`) ; microdonnées jamais versionnées |

## Données

Aucune donnée externe n'est lue à l'exécution en V1. Quelques paramètres reprennent des
agrégats publiés, avec leur source page par page (`economic_params.provenance_by_path`) :

- **ANSD (2021)**, *Rapport final de l'EHCVM, Sénégal* — données 2018/2019 : salaires de
  référence, frais d'éducation, coût du logement, seuil de pauvreté ;
- **CREFAT (2016)**, *Profils NTA du Sénégal* — données 2011 : âges de bascule du déficit
  du cycle de vie, utilisés comme contrôle qualitatif.

Leurs limites (années différentes, montants non déflatés, agrégats seulement) sont
détaillées dans `data/README.md` et `docs/sources/`.

## Documentation

- `odd/ODD_modele_famille_SMA.md` — ODD consolidé V1 → V3, seule référence du modèle ; `odd/archive/` garde les quatre ODD par version
- `docs/DECISIONS.md` — décisions fermées et journal des choix de l'auteur
- `docs/MATRICE_QUESTION_MODELE.md` — chaque composant rattaché à une question et à une expérience
- `specs/95_IMPLEMENTATION_PLAN.md` — tickets ordonnés et critères d'acceptation

## Auteur

Cheikh Ahmadou Tidiani TOP — mémoire de Master, UIDT Thiès.
