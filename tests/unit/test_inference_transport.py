"""Transport HTTP vers le serveur compatible OpenAI et réglages d'infrastructure (ODD v2 SM18,
*Transport*, *Réglages d'infrastructure* ; J101 (3) à (6) ; T-130).

Critères d'acceptation :
- l'appel ``POST /v1/chat/completions`` porte exactement les champs de la requête, schéma de
  sortie compris, envoyé tel quel en JSON compact (``guided_json``), et le mode réflexion
  (``chat_template_kwargs``) ;
- la réponse en reprend le texte (vide si le serveur n'en rend pas), la raison de fin et les
  jetons ;
- refus de connexion, délai dépassé, statut autre que 200 ou réponse illisible : une panne du
  serveur (``InferenceError``), sans nouvel essai ;
- avant le premier pas, la commande attend ``/health`` dans un délai borné, puis vérifie que
  le serveur sert le modèle de la configuration ;
- les réglages d'infrastructure sont validés, hors de l'empreinte de la configuration ; l'adresse
  se remplace par ``--server``.

Aucun test ne touche au réseau : ``httpx.MockTransport`` tient lieu de serveur.
"""

import asyncio
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from tests.conftest import CONFIG_DIR

from family_abm.config.infrastructure import InfrastructureSettings
from family_abm.config.loader import (
    INFRASTRUCTURE_FILE,
    config_hash,
    load_config,
    load_infrastructure,
)
from family_abm.core.errors import ConfigError, InferenceError
from family_abm.inference.client import (
    CHAT_PATH,
    HEALTH_PATH,
    MODELS_PATH,
    chat_body,
    http_backend,
    wait_for_server,
)
from family_abm.inference.journal import LLMRequest, LLMResponse, Message, compact_json

MODEL = "Qwen/Qwen3-8B"
SCHEMA = compact_json(
    {
        "type": "object",
        "properties": {"raison": {"type": "string"}, "choix": {"enum": ["b", "a"]}},
        "required": ["raison", "choix"],
        "additionalProperties": False,
    }
)
ANSWER = '{"raison":"Simulée.","choix":"a"}'


def _request(schema: str | None = SCHEMA) -> LLMRequest:
    return LLMRequest(
        model=MODEL,
        revision="b968826d",
        thinking=False,
        messages=(Message("system", "consigne"), Message("user", "situation")),
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=384,
        seed=2**63 - 1,
        response_schema=schema,
    )


def _completion(text: str | None = ANSWER, finish: str = "stop", **changes: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": MODEL,
        "choices": [
            {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}
        ],
        "usage": {"prompt_tokens": 1200, "completion_tokens": 40, "total_tokens": 1240},
    }
    return payload | changes


@pytest.fixture(scope="module")
def settings() -> InfrastructureSettings:
    return load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE)


def _call(
    settings: InfrastructureSettings,
    handler: Callable[[httpx.Request], httpx.Response],
    request: LLMRequest | None = None,
) -> LLMResponse:
    backend = http_backend(settings, transport=httpx.MockTransport(handler))
    return asyncio.run(backend(_request() if request is None else request))


# --- l'appel


def test_the_body_carries_exactly_the_fields_of_the_request() -> None:
    request = _request()
    assert chat_body(request) == {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "consigne"},
            {"role": "user", "content": "situation"},
        ],
        "temperature": 0.7,
        "top_p": 0.8,
        "top_k": 20,
        "max_completion_tokens": 384,
        "seed": 2**63 - 1,
        "n": 1,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "guided_json": SCHEMA,
    }


def test_the_output_schema_is_sent_as_is_and_only_when_there_is_one() -> None:
    """Le schéma part en texte, à l'octet près : l'ordre de ses clés est celui de la
    génération (SM18, bloc D), que ``guided_json`` garde (J101 (5))."""
    assert chat_body(_request())["guided_json"] == SCHEMA
    assert "guided_json" not in chat_body(_request(schema=None))


def test_a_call_posts_the_body_and_reads_the_answer(settings: InfrastructureSettings) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_completion())

    response = _call(settings, handler)
    assert response == LLMResponse(ANSWER, "stop", 1200, 40)
    (sent,) = seen
    assert (sent.method, sent.url.path) == ("POST", CHAT_PATH)
    assert str(sent.url).startswith(settings.server_url)
    assert json.loads(sent.content) == chat_body(_request())


def test_an_answer_without_text_is_empty_and_the_finish_reason_is_kept(
    settings: InfrastructureSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_completion(text=None, finish="length"))

    assert _call(settings, handler) == LLMResponse("", "length", 1200, 40)


# --- pannes : aucune n'est réessayée


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(500, text="erreur interne"),
        httpx.Response(503, text="surchargé"),
        httpx.Response(404, json={"message": "The model `x` does not exist."}),
        httpx.Response(200, text="pas du JSON"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json=_completion(choices=[])),
        httpx.Response(200, json=_completion(choices=[{}, {}])),
        httpx.Response(200, json={"choices": _completion()["choices"]}),
        httpx.Response(200, json=_completion(usage={"prompt_tokens": 1})),
        httpx.Response(
            200, json=_completion(usage={"prompt_tokens": True, "completion_tokens": 1})
        ),
        httpx.Response(200, json=_completion(usage={"prompt_tokens": 1.5, "completion_tokens": 1})),
        httpx.Response(200, json=_completion(text=7)),
        httpx.Response(200, json=_completion(finish=None)),  # type: ignore[arg-type]
    ],
    ids=lambda reply: f"{reply.status_code}:{reply.content[:40]!r}",
)
def test_an_error_or_an_unreadable_answer_is_a_server_failure_without_retry(
    settings: InfrastructureSettings, reply: httpx.Response
) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return reply

    with pytest.raises(InferenceError, match="serveur"):
        _call(settings, handler)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("refusée"), httpx.ReadTimeout("délai dépassé")], ids=repr
)
def test_a_transport_error_is_a_server_failure(
    settings: InfrastructureSettings, error: httpx.HTTPError
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    with pytest.raises(InferenceError, match=type(error).__name__):
        _call(settings, handler)


# --- attente du serveur


class _Clock:
    """Horloge simulée : ``sleep`` avance le temps, sans attendre."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _server(
    health: list[int | Exception], models: Any = None, models_status: int = 200
) -> tuple[httpx.MockTransport, list[str]]:
    """Serveur simulé : ``/health`` rend les statuts de ``health`` dans l'ordre (le dernier
    ensuite), ``/v1/models`` rend ``models`` avec le statut ``models_status``."""
    paths: list[str] = []
    served = {"object": "list", "data": [{"id": MODEL, "object": "model"}]}

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == HEALTH_PATH:
            status = health.pop(0) if len(health) > 1 else health[0]
            if isinstance(status, Exception):
                raise status
            return httpx.Response(status)
        if request.url.path == MODELS_PATH:
            return httpx.Response(models_status, json=served if models is None else models)
        return httpx.Response(404)

    return httpx.MockTransport(handler), paths


def test_the_command_waits_for_the_server_then_checks_the_model(
    settings: InfrastructureSettings,
) -> None:
    clock = _Clock()
    transport, paths = _server([httpx.ConnectError("au démarrage"), 503, 200])
    wait_for_server(settings, MODEL, transport=transport, clock=clock, sleep=clock.sleep)
    assert paths == [HEALTH_PATH, HEALTH_PATH, HEALTH_PATH, MODELS_PATH]
    assert clock.sleeps == [settings.ready_poll_s] * 2


def test_a_server_not_ready_in_time_refuses_the_run(settings: InfrastructureSettings) -> None:
    clock = _Clock()
    transport, paths = _server([503])
    with pytest.raises(InferenceError, match="pas prêt"):
        wait_for_server(settings, MODEL, transport=transport, clock=clock, sleep=clock.sleep)
    assert clock.now >= settings.ready_timeout_s
    assert MODELS_PATH not in paths


@pytest.mark.parametrize(
    ("models", "message"),
    [
        ({"object": "list", "data": [{"id": "autre/modèle"}]}, "pas Qwen"),
        ({"object": "list"}, "illisible"),
        ({"data": [{"id": 7}]}, "illisible"),
        ([], "illisible"),
    ],
)
def test_a_server_that_does_not_serve_the_model_refuses_the_run(
    settings: InfrastructureSettings, models: Any, message: str
) -> None:
    clock = _Clock()
    transport, _ = _server([200], models)
    with pytest.raises(InferenceError, match=message):
        wait_for_server(settings, MODEL, transport=transport, clock=clock, sleep=clock.sleep)


def test_a_model_list_in_error_refuses_the_run(settings: InfrastructureSettings) -> None:
    clock = _Clock()
    transport, _ = _server([200], models_status=500)
    with pytest.raises(InferenceError, match="statut 500"):
        wait_for_server(settings, MODEL, transport=transport, clock=clock, sleep=clock.sleep)


def test_an_address_the_transport_cannot_read_fails_before_any_connection(
    settings: InfrastructureSettings,
) -> None:
    """Défense de second rang : ``model_copy`` ne valide pas l'adresse."""
    unreadable = settings.model_copy(update={"server_url": "http://[::1"})
    transport, paths = _server([200])
    with pytest.raises(InferenceError, match="illisible"):
        wait_for_server(unreadable, MODEL, transport=transport)
    with pytest.raises(InferenceError, match="illisible"):
        http_backend(unreadable, transport=transport)
    assert paths == []


# --- réglages d'infrastructure


def test_the_infrastructure_settings_are_read_and_summarised(
    settings: InfrastructureSettings,
) -> None:
    assert settings.max_concurrency >= 1
    summary = settings.summary()
    assert set(summary) == {
        "server_url",
        "max_concurrency",
        "request_timeout_s",
        "ready_timeout_s",
        "ready_poll_s",
    }
    assert json.loads(json.dumps(summary)) == summary


def test_the_server_option_replaces_the_address_only(settings: InfrastructureSettings) -> None:
    moved = settings.with_server("http://10.0.0.5:9000")
    assert moved.server_url == "http://10.0.0.5:9000"
    assert moved.summary() | {"server_url": settings.server_url} == settings.summary()
    with pytest.raises(ConfigError, match="adresse du serveur invalide"):
        settings.with_server("localhost:8000")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("server_url", "ftp://serveur"),
        ("server_url", "http://hôte avec espace"),
        ("server_url", "http://127.0.0.1:abc"),
        ("server_url", "http://[::1"),
        ("server_url", "http://utilisateur:secret@hote:8000"),
        ("server_url", "http://:8000"),
        ("max_concurrency", 0),
        ("request_timeout_s", 0.0),
        ("ready_poll_s", -1.0),
        ("max_concurrency", "8"),
        ("inconnue", 1),
    ],
)
def test_invalid_infrastructure_settings_are_refused(tmp_path: Path, key: str, value: Any) -> None:
    raw = load_infrastructure(CONFIG_DIR / INFRASTRUCTURE_FILE).model_dump(mode="json")
    path = tmp_path / INFRASTRUCTURE_FILE
    path.write_text(json.dumps(raw | {key: value}), encoding="utf-8")
    with pytest.raises(ConfigError, match=INFRASTRUCTURE_FILE):
        load_infrastructure(path)


def test_the_infrastructure_stays_out_of_the_configuration_fingerprint(tmp_path: Path) -> None:
    """J98 (2), J101 (4) : un autre serveur ne change pas l'empreinte du modèle."""
    config_dir = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config_dir)
    before = config_hash(load_config(config_dir))
    path = config_dir / INFRASTRUCTURE_FILE
    text = path.read_text(encoding="utf-8").replace("127.0.0.1:8000", "10.1.2.3:9999")
    path.write_text(text, encoding="utf-8")
    assert load_infrastructure(path).server_url == "http://10.1.2.3:9999"
    assert config_hash(load_config(config_dir)) == before
    assert "server_url" not in json.dumps(load_config(config_dir).model_dump(mode="json"))
