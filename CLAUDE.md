# CLAUDE.md — family_abm

> À copier à la racine du dépôt `family_abm/`. Claude Code lit ce fichier à chaque session.
> Révisé le 2026-12-05 (T-100) : passage à l'architecture à agents LLM (rapport de pré-soutenance n° 2, feuille de route v3).
> Révisé le 2027-01-01 (J110) : fin de la période de transition (ODD v2 en place), phases 2 et 3 faites, commandes `record` / `replay` et noyau Kaggle, propositions `specs/55` et `specs/75`, fiches 15 à 18.

## Le projet en une phrase

Simulation multi-agents (Python 3.12, Mesa 3) d'un foyer sénégalais de six personnes — père, mère, jeune adulte, adolescent, enfant, bébé — puis d'une population de foyers reliés par la parenté, dont les conséquences socio-économiques sont mesurées par les **National Transfer Accounts** (NTA). **Les décisions des membres sont produites par un modèle de langage (LLM)** dans un monde déterministe et comptable ; un esprit à règles (le satisficing de la version précédente) sert de témoin. C'est le support d'un mémoire de Master (UIDT Thiès) : **la rigueur scientifique prime sur les fonctionnalités**.

## Où sont les spécifications

État au 2027-01-01 : portes des phases 1 (J90), 2 (J100) et 3 (J106) franchies ; phase 4 ouverte, tickets T-134 à T-139 proposés (J109). Le code de l'architecture explicite (lots L0–L4a, commit `f0da139`) reste sur la branche `backup/architecture-explicite` (J56).

1. `roadmap-memoire-implementation-validation.md` (v3) — **phases, critères de passage, tickets** (section 9), risques, procédure Kaggle.
2. `odd/ODD_v2_squelette.md` — **référence du modèle** : monde en ODD, esprits et inférence en ODD+D et ODD+LLM, décisions ouvertes en Annexe D. Pour un sous-modèle marqué « Repris v1.0 », le texte de `odd/ODD_modele_famille_SMA.md` (v1.0) fait foi ; les sous-modèles de décision et de cognition de la v1.0 ne régissent plus que le témoin `RuleMind`.
3. `docs/DECISIONS.md` (J1–J…) — détails tranchés et propositions en attente (⚑).
4. `docs/FICHES_CONCEPTION.md` — justification des choix (fiches 1 à 18). Les fiches 15 à 18 sont des **propositions** : n'en code rien avant la décision de l'auteur (J97 A1, J110).
5. `specs/` — en lecture seule, sauf bandeaux d'amendement. Régissent encore : `04` (tables de sortie), `90` (stratégie de test). Remplacés par la feuille de route v3 : `20`, `30`, `95`. **Propositions non adoptées**, qui ne régissent rien tant que l'auteur ne les a pas validées : `55_SPEC_SCENARIOS_POLITIQUES.md` (scénarios de politique, effets isolés et combinés ; numéros T-140 à T-147 réservés) et `75_SPEC_INTERFACE_DECIDEURS.md` (mode décideur, interprète, données et calage ; T-150 à T-160 réservés). `50`, `60`, `70` : valables seulement pour ce que `55` et `75` ne couvrent pas, une fois celles-ci adoptées. API et interface : après la phase 9.

Ordre de priorité : **feuille de route v3** > **ODD v2** (et v1.0 pour les sous-modèles repris) > `docs/DECISIONS.md` > fiches de conception > `specs/`. Signale toute contradiction à l'utilisateur au lieu de choisir silencieusement.

## Règles dures (un écart = arrêt et question à l'utilisateur)

1. **Un seul `PersonAgent` et un seul esprit générique.** Jamais de sous-classe par rôle, jamais `if role == ...` dans la logique. L'hétérogénéité vient du profil d'échafaudage par âge (`config/profile_schedule.yaml` : perception, mémoire, actions, profondeur de délibération), des dotations et du statut.
2. **Un seul point polymorphe : `Mind.deliberate()`**, avec deux implémentations : `LLMMind` et `RuleMind` (témoin satisficing). Toute expérience doit pouvoir se lancer avec l'une ou l'autre, à conditions initiales et chocs identiques.
3. **Aucun nombre du modèle ni aucun texte de prompt dans `src/`.** Paramètres dans `config/*.yaml` validés par Pydantic ; gabarits dans `config/prompts/` ; hypothèses comportementales dans `config/hypotheses.yaml` (identifiant, source, portée, statut, texte exact).
4. **Le `Ledger` est la seule source de vérité monétaire.** Toute variation de valeur = une écriture double entrée. **Aucune sortie de LLM n'écrit un montant** : les esprits émettent des actions typées, et seul `world/executor.py` les traduit en écritures.
5. **Les invariants échouent durement** (`InvariantViolation`), jamais d'avertissement. Ne jamais affaiblir un ε ni désactiver un invariant pour faire passer un test.
6. **`nta/` est en lecture seule.** Aucun module de `world/`, `minds/`, `inference/`, `baseline/`, `protocol/` n'importe `nta/` ou `analysis/`. `nta/accounts.py` et `nta/imputation.py` ne s'importent pas mutuellement.
7. **Le monde ne lit jamais l'état mental d'un esprit.** L'appraisal, les croyances, désirs et intentions sont produits et stockés par l'esprit ; le monde ne reçoit que des plans, des actions typées et des messages de négociation. Les traces des esprits passent par un collecteur injecté à leur construction (`minds/traces.py`), que seuls `model/` et `io/` lisent (J72). ⚑ Décision ouverte A1 (J97, fiche 15) : l'option recommandée ferait émettre l'appraisal comme une sortie typée que le monde lit (dynamique des émotions, modulation de H et K). Elle exigerait de réviser cette règle ; tant que l'auteur n'a pas tranché, la règle s'applique telle quelle.
8. **Tout aléa passe par `RngStreams`** (sous-flux nommés). Chaque requête LLM reçoit une graine tirée du flux `inference`. **En mode `replay`, même seed → trajectoire identique au bit près.**
9. **ODD d'abord.** Aucun sous-modèle n'est codé avant d'être décrit dans l'ODD (v1.0 pour le monde, v2 pour les esprits et l'inférence, avec ODD+D et ODD+LLM). Quand le code diverge de l'ODD, on corrige l'ODD **dans le même commit** (en le signalant à l'auteur, qui en est le seul arbitre).
10. **Portes.** Ne commence pas une phase tant que les critères de passage de la précédente (feuille de route v3, section 5) ne sont pas verts. Pas de code API/frontend avant la phase 9, ni du mode décideur, ni de l'interprète des résultats (`specs/75`).
11. **Calibration/validation séparées.** La répartition des patterns P1–P11 n'est révisée que par l'auteur, chaque révision datée dans `docs/DECISIONS.md`. Ne jamais mettre un pattern de rôle `validation` dans une fonction de perte ni dans le choix des personas, des hypothèses ou des prompts. **Prompts et hypothèses actives sont gelés et datés avant tout run de validation.**
12. **Ne pas prédire les résultats.** N'écris jamais dans la doc, les commentaires ou les messages un résultat attendu pour une expérience non exécutée, y compris la comparaison `LLMMind` / `RuleMind`. Rapporte les résultats négatifs tels quels.
13. **Le moteur reste exécutable seul**, sans API, frontend ni base : `run --mind rule` et `run --mind llm --journal replay` tournent sans réseau ni GPU.
14. **Pas d'affirmation d'originalité** dans la doc générée (« à notre connaissance », jamais « personne n'a fait »).
15. **Tout appel LLM passe par `inference/client.py` et est journalisé** (prompt, paramètres, graine, réponse, empreinte). Aucun appel direct ailleurs.
16. **Les tests n'appellent jamais un vrai LLM.** Ils utilisent `inference/mock.py` ou un journal enregistré.

## Conventions

- Python 3.12, `uv`, `ruff` (format + lint), `mypy --strict` sur `src/`, `pytest` + `hypothesis`.
- Code et identifiants en anglais ; docstrings, ODD et docs en français ; prompts en français.
- États : `@dataclass(slots=True)` passifs. Objets-valeurs : `frozen=True`. Actions, messages et plans : modèles Pydantic avec schéma JSON exporté.
- Montants : `Decimal` (quantum 0,01) dans le `Ledger`, `float64` dans les tables.
- Sorties : Parquet via `io/parquet.py` uniquement, y compris `llm_calls`, `messages`, `plans`, `memories` ; jamais de CSV pour les résultats.
- Inférence : client compatible OpenAI unique ; fournisseur, modèle, version, température et graines dans `config/inference.yaml`, recopiés dans `run.json`. Modèle principal à poids ouverts.
- Pas de logique dans `notebooks/` ; le notebook Kaggle (`kaggle/`) ne fait qu'installer, lancer et exporter.
- Commits : un ticket = un commit (ou une petite série), message `T-xxx: <résumé>` ; ODD et `docs/MATRICE_QUESTION_MODELE.md` mis à jour dans le même commit quand concernés.

## Commandes

```bash
uv sync                                   # installer
uv run pytest -q                          # tous les tests
uv run pytest tests/invariants -q         # invariants
uv run lint-imports                       # contrats de couches
uv run mypy src/
uv run python -m family_abm run --scenario baseline --seed 42 --mind rule   # un run du témoin (T-118, J83)
uv run python -m family_abm run --seeds 1000-1099 --regime on_trigger      # un run par graine
uv run python -m family_abm run --seed 42 --mind llm --journal record --server <URL>   # enregistrer (serveur vLLM, T-130)
uv run python -m family_abm run --mind llm --journal record --resume <run coupé>       # reprendre un run coupé
uv run python -m family_abm run --mind llm --journal replay --source <run enregistré>  # rejouer sans réseau ni GPU
uv run python scripts/check_phase3.py <run>   # mesures de sortie d'une phase (check_phase2, check_phase3 ; check_phase4 : T-138)
uv run python scripts/check_lcd.py            # signe du LCD par âge (écart de la porte 1, J90)
# Kaggle : kaggle/README.md (noyau run_simulation.py, start_vllm.sh, archive du code par bundle.py)
# À venir : --scenario autre que baseline (specs/55, si adoptée) ; figures (phase 6)
```

Sorties d'un run : `<output.dir>/runs/run_id=<ULID>/` avec `run.json` (métadonnées, compte des délibérations par domaine), `config.resolved.yaml` et les tables Parquet (`ledger`, `events`, `mind_traces`, `plans`, `llm_calls`, `nta_*`).

## Personas (`.claude/agents/`) — quand les appeler

| Persona | Rôle | Appeler |
|---|---|---|
| `architecte-gardien` | couches, point polymorphe unique, config externe, règles 1 à 4, 6, 7, 15, matrice (lecture seule) | avant de clore tout ticket qui crée/déplace un module, une classe, un paramètre ou un gabarit de prompt |
| `comptable-nta` | Ledger, exécuteur d'actions, identités NTA, transferts entre foyers, imputation ONU, invariants | tout ticket `world/` qui touche aux montants, `nta/` ; toute `InvariantViolation` |
| `modelisateur-cognitif` | esprits, échafaudage, prompts, hypothèses, mémoire, réflexion, appraisal, négociation ; esprit témoin satisficing | tout ticket `minds/`, `baseline/`, `config/prompts/`, `config/hypotheses.yaml` ; expliquer une décision d'agent |
| `ingenieur-tests` | tests d'abord, propriétés, injection, LLM simulé, rejeu, portes | au début de chaque ticket ; avant une porte |
| `methodologiste-validation` | POM, fiche comportementale, robustesse LLM, gel des prompts, honnêteté des conclusions | toute expérience, choix de personas ou d'hypothèses, rapport de résultats |
| `redacteur-odd` | ODD, ODD+D, ODD+LLM, docstrings, fiches, chapitres | après tout changement de sous-modèle ou de prompt ; toute rédaction pour le mémoire |
| `bibliothecaire` | références, citations exactes, sources du registre d'hypothèses | toute citation ou hypothèse ajoutée ; positionnement |
| `relecteur-code` | qualité du code (lisibilité, typage, erreurs, performance, asynchrone) | fin de ticket, avant commit significatif |
| `ingenieur-interface` | API FastAPI et interface React (piste B) | reporté après la phase 9 |

Les fichiers de `.claude/agents/` décrivent l'architecture à agents LLM depuis le 2026-12-19 (T-104). Les skills de `.claude/skills/` citent encore en partie l'architecture précédente (specs `02`, `03`, portes V1/V2/V3 ; ticket T-162 proposé) : la feuille de route v3 et l'ODD v2 priment.

## Skills (`.claude/skills/`)

`implementer-sous-modele` (procédure de bout en bout d'un ticket moteur) · `ecrire-invariant-nta` · `rediger-odd` · `concevoir-experience` · `revue-qualite` · `figure-memoire` · `fiche-conception` · `fiche-lecture`.

**Boucle de qualité d'un ticket :** `ingenieur-tests` (tests) → implémentation avec `implementer-sous-modele` → `comptable-nta` / `modelisateur-cognitif` selon le domaine → `redacteur-odd` (ODD + docstrings) → `architecte-gardien` + `relecteur-code` (revues) → commit.

Règles de qualité de référence : `docs/REGLES_VALIDATION.md` (RV-01 à RV-20).

## Commandes de session Claude Code

- `/implement-ticket T-xxx` — implémente un ticket (T-100 et suivants : feuille de route v3, section 9)
- `/gate-check` — vérifie les critères de passage de la phase courante et rapporte case par case
- `/odd-sync` — compare le code et l'ODD, liste les écarts
- `/controle-regles [tout|code|doc]` — contrôle le dépôt contre RV-01 à RV-20
- `/bilan-session` — journal de fin de session dans `docs/JOURNAL.md`

## Quand t'arrêter et demander

- Une spec, la feuille de route ou l'ODD est ambigu ou contradictoire sur un comportement du modèle.
- Un invariant échoue et la cause n'est pas un bug évident.
- Un budget de performance est dépassé de plus de 2×.
- Le taux de repli sur `RuleMind` dépasse 1 % des décisions, ou un run rejoué ne redonne pas la même trajectoire.
- Tu es tenté de modifier un prompt ou une hypothèse après leur gel, ou d'ajouter du texte de prompt dans `src/`.
- Tu es tenté d'ajouter un composant absent de la matrice `docs/MATRICE_QUESTION_MODELE.md` (« tout composant sans expérience associée sort »).
- Un ticket s'appuie sur `specs/55`, `specs/75` ou sur les fiches 15 à 18 alors que l'auteur ne les a pas adoptés.
- Le budget de GPU de Kaggle (quota hebdomadaire) ne suffit pas pour les runs prévus d'une phase : demande avant de réduire le plan.
