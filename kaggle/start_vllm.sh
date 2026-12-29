#!/usr/bin/env bash
# Serveur vLLM compatible OpenAI du noyau Kaggle (feuille de route v3, §6, étape 3 ; T-130, J101).
# Lancé en arrière-plan par run_simulation.py ; rend le numéro du processus du serveur.
#
# usage : start_vllm.sh <python de l'environnement vLLM> <poids> <nom servi> <journal du serveur>
#                       <hôte> <port>
#
# Réglages de l'essai T-129 sur deux T4 (docs/essais/essai_llm_T129.md ; feuille de route, §6) :
# moteur V0 (architecture Turing), float16, parallélisme de tenseurs sur les deux GPU,
# max_model_len 20 480 (la plus longue situation d'allocation de l'essai : 18 981 jetons, réponse
# comprise), graine du moteur 0. Le décodage guidé garde son moteur par défaut, comme dans
# l'essai. Le mode réflexion est désactivé requête par requête (chat_template_kwargs, SM18).
# Hôte et port : ceux de config/infrastructure.yaml (127.0.0.1:8000), où la commande appelle le
# serveur ; il n'écoute que la machine.
set -euo pipefail

python=$1
weights=$2
served=$3
log=$4
host=$5
port=$6

export VLLM_USE_V1=0
nohup "$python" -m vllm.entrypoints.openai.api_server \
  --model "$weights" \
  --served-model-name "$served" \
  --host "$host" \
  --port "$port" \
  --dtype float16 \
  --tensor-parallel-size 2 \
  --max-model-len 20480 \
  --seed 0 \
  --disable-log-requests \
  >"$log" 2>&1 &
echo $!
