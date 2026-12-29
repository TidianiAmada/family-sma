"""Inférence (ODD v2 SM18) : journal des appels au modèle de langage et LLM simulé (T-120) ;
client, prompts, lecture des sorties et reprise unique (T-122) ; transport HTTP vers le serveur,
reprise d'un run coupé par son journal (T-130, J101).

Le paquet ne dépend ni du monde, ni des agents, ni du modèle, ni des sorties, ni du témoin
(contrat C23) : le modèle construit le journal et l'injecte, et ``model/llm_calls.py`` écrit et
relit la table ``llm_calls`` par ``io/``.
"""
