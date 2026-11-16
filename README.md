# family_abm

Simulation multi-agents d'un foyer sénégalais de six personnes (père, mère, jeune adulte,
adolescent, enfant, bébé), puis d'une population de foyers. Les conséquences
socio-économiques sont mesurées par les **National Transfer Accounts** (NTA) : déficit du
cycle de vie, transferts intra-ménage et publics, revenus d'actifs, épargne.

Ce dépôt sert de support à un mémoire de Master (Université Iba Der Thiam de Thiès, UIDT).
La rigueur scientifique y prime sur les fonctionnalités : chaque sous-modèle est décrit dans
un ODD avant d'être codé, chaque flux monétaire est une écriture comptable vérifiée, chaque
paramètre est externe et sourcé.

## État d'avancement

Le développement suit trois versions, séparées par des portes de validation
(`specs/90_TEST_STRATEGY_AND_GATES.md`).

| Version | Contenu | État |
|---|---|---|
| **V1 — économique** | flux du foyer, Ledger, NTA, décision satisficing, allocation par le chef | **réalignement en cours** sur l'ODD consolidé du 15 novembre 2026 (`docs/PLAN_ALIGNEMENT_ODD.md`, lots L0 à L6) |
| V2 — cognitive | croyances, mémoire, plans, aspiration adaptative | non commencée (après la porte V1) |
| V3 — affective, population | émotions, modulation, population de foyers | non commencée |

Le code livré (T-001 à T-014) implémente l'ancienne spécification V1. L'ODD consolidé
(`odd/ODD_modele_famille_SMA.md`) en redéfinit la plupart des sous-modèles ; l'infrastructure
(configuration, Ledger, invariants, mesure NTA, sorties Parquet) est conservée et réécrite lot par
lot. Ancien périmètre livré :

- configuration validée (YAML → Pydantic) ;
- Ledger en partie double ;
- agents et ordonnancement en trois temps ;
- revenus, emploi, impôts et mise en commun ;
- besoins, santé et scolarité ;
- moteur de décision satisficing ;
- allocation du foyer, crédit et épargne ;
- exécution des consommations (Temps 3) ;
- couche NTA (mesure comportementale, imputation ONU, profils par âge) ;
- invariants comptables en échec dur ;
- collecte Parquet, `run.json` et catalogue DuckDB.

Restent pour la V1 :
- scénarios ;
- interface en ligne de commande (CLI) ;
- expérience E1 et porte V1.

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
uv run lint-imports       # contrats de couches (C1–C4)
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

Le modèle est décrit, jusqu'à la formule et à l'ordre d'exécution, par
`odd/ODD_modele_famille_SMA.md`.

- **Un seul type d'agent**, `PersonAgent`. Le bébé et le père sont la même classe ; leurs
  capacités cognitives suivent l'âge par un calendrier de maturation continu
  (`config/profile_schedule.yaml`, ODD SM1) : aucune sous-classe ni aucun branchement par rôle.
- **Un seul point polymorphe**, le moteur de décision, dont le polymorphisme porte sur le
  niveau cognitif. L'allocation du foyer est décidée par le chef de ménage avec ce même
  moteur, appliqué à des gabarits d'allocation (ODD SM10).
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
| `src/family_abm/` | moteur : `core`, `config`, `agents`, `cognition`, `decision`, `economy`, `model`, `nta`, `io` |
| `config/` | paramètres YAML (calendrier de maturation, foyer, environnement économique, besoins ; allocation du chef au lot L4) |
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
