# Essai T-129 — Qwen3-8B hors moteur

Essai de faisabilité, hors du moteur : aucun code de `src/` n'est importé, aucun test du moteur ne l'appelle. Protocole, choix de l'auteur et résultats : [`docs/essais/essai_llm_T129.md`](../../docs/essais/essai_llm_T129.md) (J91, J92), relecture à l'aveugle en annexe. Les sorties du passage complet et du passage réduit, et le classement de la relecture, ne sont pas versionnés : copies locales dans `experiments/results/T-129/` (ignoré par git), empreintes au protocole (section 11). Ces sorties ne se régénèrent pas au bit près : leur conservation est à trancher par l'auteur (J92 ⚑ (e)).

| Fichier | Rôle |
|---|---|
| `prepare.py` | tire l'échantillon de situations d'un run lancé avec `output.collect.situations: true` (venv du dépôt) |
| `count.py` | compte, par domaine, les délibérations d'un run que l'essai retiendrait, pour la formule de coût (venv du dépôt) |
| `data/situations_T129.jsonl` | l'échantillon gelé : 150 situations, 30 par domaine, avec la décision du témoin |
| `data/deliberations_T129.json` | délibérations retenues de deux runs de graine 42 (`monthly`, `on_trigger`) |
| `prompts/` | gabarits provisoires, en français : trois reformulations du message système, consignes des domaines, sens des options (`domaines/*.options.md`), liste au cadre neutre, phrase du statu quo par domaine, consignes de sortie |
| `tokens.py` | compte les jetons des prompts avec le tokenizer du modèle, pour fixer `max_model_len` (`transformers` suffit) |
| `spike.py` | construit les prompts, appelle vLLM (ou un faux modèle, `--backend dry`) avec une sortie contrainte par schéma JSON, journalise chaque appel |
| `analyze.py` | calcule les mesures déclarées d'avance à partir du journal |
| `explore.py` | analyses exploratoires, écrites après les résultats et hors de toute règle de décision (J92) |
| `kernel/` | noyau Kaggle (`run_kernel.py`) et gabarits de métadonnées du jeu de données et du notebook, privés ; le jeu de données porte aussi une copie de `docs/schemas/actions.schema.json` (`data/actions.schema.json`) |

Les gabarits de `prompts/` ne sont pas ceux du moteur : ceux-ci iront dans `config/prompts/` (T-122).
