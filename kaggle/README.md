# Noyau Kaggle — runs de `LLMMind` sur un vrai modèle (T-130)

Procédure de la feuille de route v3 (§6), avec les retours de l'essai T-129 et les choix de l'auteur de J101 : transport HTTP sans nouvel essai, reprise d'un run coupé par son journal, réglages d'infrastructure dans `config/infrastructure.yaml`, les membres sur `LLMMind` désignés par `household.stylized.llm_members` : le père seul en phase 3, les six depuis T-135. Description du modèle : ODD v2, SM13 et SM18.

| Fichier | Rôle |
|---|---|
| `bundle.py` | fait, en local, le jeu de données du code : archive git du commit courant, encodée en base64 (Kaggle décompresse les archives téléversées, J103), son identifiant, métadonnées (privé, licence `other`) |
| `run_simulation.py` | noyau Kaggle : installe vLLM et le moteur, télécharge Qwen3-8B, démarre le serveur, lance le run dans un sous-processus, l'interrompt avant la fin de la session |
| `start_vllm.sh` | démarre le serveur vLLM compatible OpenAI sur `127.0.0.1:8000`, avec les réglages de l'essai T-129 |
| `simulation.json` | paramètres du run : graine, régime, horizon (`null` : ceux de la configuration), durée d'une session et marge d'export |
| `kernel-metadata.template.json`, `dataset-metadata.template.json` | gabarits des métadonnées, `{username}` à remplacer |
| `spike/` | essai T-129, hors moteur (J91, J92) |

## Lancer un run

1. Commiter le code à lancer ; régler `simulation.json` (dans le même commit).
2. `python kaggle/bundle.py <répertoire> --username <compte>` : refuse un arbre modifié sous `src/`, `config/` ou `kaggle/`.
3. Téléverser le répertoire comme jeu de données privé `family-sma-code` (`kaggle datasets create -p <répertoire>`, puis `kaggle datasets version` aux fois suivantes).
4. Copier `run_simulation.py` et `kernel-metadata.template.json` (en `kernel-metadata.json`, `{username}` remplacé) dans un répertoire, puis `kaggle kernels push -p <répertoire>`. Le compte doit être vérifié par téléphone (accès à internet).
5. À la fin : `kaggle kernels output <compte>/family-sma-t-130-simulation -p <destination>` (adresse tirée du titre par Kaggle, J103) : le run (`runs/run_id=<ULID>/`), `environment.json` (versions, GPU, réglages du serveur, commit du code) et `session.json` (heures de début et de fin, durée de chaque étape : installation, poids, démarrage du serveur, run). Les sorties ne se régénèrent pas au bit près : copies hors dépôt, avec leurs empreintes (comme T-129), y compris celles des sessions coupées.

Le noyau lance la commande :

```bash
python -m family_abm run --mind llm --journal record --config <copie de config/ en bras A> --out /kaggle/working/out
```

La commande attend que le serveur soit prêt (`/health`), vérifie qu'il sert le modèle de `config/inference.yaml`, puis enregistre le run. En bras A seulement, tant que l'auteur n'a pas choisi le bras principal de M2 (⚑ J92 (b), J101 (b)).

## Reprendre un run coupé

Le noyau interrompt le run (SIGINT) avant la fin de la session, à la durée de `simulation.json`. Une panne du serveur arrête aussi le run, sans nouvel essai (J94 (3)). Dans les deux cas, chaque pas achevé a son fichier dans le journal du run (`runs/run_id=<ULID>/journal/step=NNNN.parquet`).

1. Téléverser la sortie de la session (au moins `config.resolved.yaml` et `journal/` du run coupé) comme jeu de données privé.
2. L'ajouter aux `dataset_sources` du noyau, à la place de la sortie d'une session précédente, et pousser le noyau de nouveau : le noyau s'arrête s'il trouve plusieurs runs coupés dans ses entrées.
3. Le noyau trouve le run coupé (le seul run des entrées qui a un journal et se reprend) et lance `--journal record --resume <run coupé>`. Se reprend un run sans `run.json` (arrêt brutal), ou arrêté par une panne du serveur (`InferenceError`) ou une interruption (`KeyboardInterrupt`) ; un run complet est ignoré ; un run arrêté par une autre erreur, violation d'invariant comprise, arrête le noyau avant toute installation : une autre réponse du serveur au pas en échec pourrait effacer l'échec (règle dure 5). Un nouveau run relit les pas achevés depuis le journal, sans appeler le serveur, puis continue sur le serveur. Ses tables sont celles d'un run d'une traite, hors la durée des appels faits après la reprise.

Une reprise exige le même modèle, à la même révision : une requête qui ne serait plus identique à l'octet près arrête le run au premier écart, avant tout appel au serveur.

## Mesurer le run (phase 3)

```bash
python scripts/check_phase3.py <run complet> <résultats> --sessions <sorties des sessions précédentes> ...
```

Le script lit le run complet et les runs coupés de sa chaîne de reprise, dans les sorties gardées de chaque session : il lui faut, pour chacune, `run.json`, `config.resolved.yaml`, `llm_calls.parquet` et le journal du run, avec `environment.json` et `session.json`. Il rejoue ensuite le run complet par la commande, sans serveur, et écrit `<résultats>/phase3_measures.json`. Définitions des mesures, critères, arrêts et alertes : ODD v2, SM18, bloc E ; J102. Code de sortie : 0 critères verts sans arrêt ; 3 arrêt demandé, question à l'auteur (taux de repli au-delà de 1 %, rejeu différent ou non fait) ; 1 critère en écart sans arrêt ; 2 entrée refusée. Un run que le noyau tue faute de s'être arrêté après l'interruption n'a pas de `run.json` : il se reprend, mais sa chaîne reste incomplète pour les mesures (⚑ J102 (d)).

## À vérifier au premier lancement

- La configuration de génération de Qwen3-8B à la révision fixée (`environment.json`, `generation_config`) : les réglages que la requête ne porte pas (`min_p`, pénalités) en prennent les valeurs (⚑ J101 (a)).
- La durée d'une session GPU de Kaggle et le quota hebdomadaire, qui fixent `session_hours`.
- `--disable-log-requests` : sans lui, vLLM 0.8 écrit chaque prompt dans son journal.
