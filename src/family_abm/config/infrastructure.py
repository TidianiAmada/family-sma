"""Réglages d'infrastructure du transport HTTP de ``LLMMind`` (``config/infrastructure.yaml`` ;
ODD v2 SM18, *Réglages d'infrastructure* ; J98 (2), J101 (4) ; T-130).

L'adresse du serveur, la borne de concurrence et les délais ne changent aucune réponse du modèle
de langage : ils restent hors de ``SimulationConfig``, de ``config.resolved.yaml`` et de
l'empreinte de la configuration, qu'ils changeraient d'une machine à l'autre. Seule la commande
``run --journal record`` les lit ; ``run.json`` les recopie.
"""

from typing import Any
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator

from family_abm.config.base import ConfigModel
from family_abm.core.errors import ConfigError


class InfrastructureSettings(ConfigModel):
    """Serveur compatible OpenAI d'un enregistrement et délais du transport (SM18, bloc C).

    Référence : ODD v2 SM18, *Transport*, *Réglages d'infrastructure* ; J101 (3), (4).
    """

    server_url: str = Field(pattern=r"^https?://[^\s/@]+(/[^\s]*)?$")  # sans chemin d'API
    max_concurrency: int = Field(ge=1)  # appels au serveur à la fois, au plus (``bounded``)
    request_timeout_s: float = Field(gt=0)  # délai d'un appel, en secondes
    ready_timeout_s: float = Field(gt=0)  # attente du serveur avant le premier pas, en secondes
    ready_poll_s: float = Field(gt=0)  # intervalle entre deux interrogations de /health

    @field_validator("server_url")
    @classmethod
    def _readable(cls, url: str) -> str:
        """Hôte et port lisibles, sans identifiants (exclus par le motif) : l'adresse est
        recopiée dans les messages et dans ``run.json``."""
        try:
            parts = urlsplit(url)
            parts.port  # noqa: B018 — lève ValueError pour un port illisible
        except ValueError as error:
            raise ValueError(f"adresse illisible ({error})") from error
        if not parts.hostname:
            raise ValueError("adresse sans hôte")
        return url

    def with_server(self, url: str) -> "InfrastructureSettings":
        """Les mêmes réglages, à l'adresse ``url`` (option ``--server``), validée à nouveau ;
        ``ConfigError`` pour une adresse invalide."""
        try:
            return InfrastructureSettings.model_validate(self.model_dump() | {"server_url": url})
        except ValidationError as error:
            message = f"adresse du serveur invalide : {url!r} (http://hôte:port)"
            raise ConfigError(message) from error

    def summary(self) -> dict[str, Any]:
        """Les réglages tels que ``run.json`` les recopie (``inference.infrastructure``)."""
        return self.model_dump(mode="json", exclude={"provenance", "source"})
