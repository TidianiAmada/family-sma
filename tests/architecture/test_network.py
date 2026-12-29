"""Seul le client d'inférence touche au réseau ; les tests ne le touchent pas (règles dures 15
et 16 ; ODD v2 SM18, *Transport* ; J93 ⚑ (d), J101 (9) ; T-130).

Critères d'acceptation :
- aucun module de ``src/family_abm`` autre que ``inference/client.py`` n'importe une bibliothèque
  réseau (complète le contrat d'import C25, qui ne voit que ``httpx``) ;
- le garde des tests (``tests/conftest.py``) refuse toute connexion et toute résolution de nom
  hors de la machine, et laisse passer la boucle locale, dont la boucle d'événements se sert ;
- il refuse aussi les transports réels de ``httpx``, boucle locale comprise, où écouterait un
  vrai serveur ; le transport simulé passe.
"""

import ast
import asyncio
import socket
from pathlib import Path

import httpx
import pytest
from tests.conftest import NetworkBlockedError

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "family_abm"
NETWORK = (
    "httpx",
    "httpcore",
    "requests",
    "urllib3",
    "aiohttp",
    "openai",
    "socket",
    "ssl",
    "http.client",
    "urllib.request",
)
TRANSPORT = "inference/client.py"


def _imports(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found |= {node.module} | {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def _network(name: str) -> bool:
    return any(name == lib or name.startswith(lib + ".") for lib in NETWORK)


def test_only_the_inference_client_imports_a_network_library() -> None:
    reaching = {
        path.relative_to(PACKAGE).as_posix(): sorted(filter(_network, names))
        for path in sorted(PACKAGE.rglob("*.py"))
        if any(map(_network, names := _imports(ast.parse(path.read_text(encoding="utf-8")))))
    }
    assert reaching == {TRANSPORT: ["httpx"]}


@pytest.mark.parametrize("address", [("192.0.2.1", 80), ("2001:db8::1", 443, 0, 0)], ids=str)
def test_the_guard_refuses_a_connection_outside_the_machine(address: tuple[object, ...]) -> None:
    family = socket.AF_INET if len(address) == 2 else socket.AF_INET6
    with socket.socket(family) as sock, pytest.raises(NetworkBlockedError, match="connexion"):
        sock.connect(address)
    with socket.socket(family) as sock, pytest.raises(NetworkBlockedError, match="connexion"):
        sock.connect_ex(address)


def test_the_guard_refuses_a_connection_from_an_event_loop() -> None:
    """Sous Windows, la boucle Proactor connecte par ``ConnectEx``, sans ``socket.connect``."""
    with pytest.raises(NetworkBlockedError, match="connexion"):
        asyncio.run(asyncio.open_connection("192.0.2.1", 9))


def test_the_guard_refuses_name_resolution() -> None:
    with pytest.raises(NetworkBlockedError, match="résolution"):
        socket.getaddrinfo("huggingface.co", 443)
    with pytest.raises(NetworkBlockedError, match="résolution"):
        socket.getaddrinfo("127.exemple.invalid", 80)  # un nom, pas une adresse locale
    with pytest.raises(NetworkBlockedError):
        socket.create_connection(("pypi.org", 443), timeout=1)


def test_the_guard_lets_the_loopback_and_the_event_loop_through() -> None:
    assert socket.getaddrinfo("localhost", 80)
    first, second = socket.socketpair()
    with first, second:
        first.sendall(b"ok")
        assert second.recv(2) == b"ok"
    assert asyncio.run(asyncio.sleep(0, result="boucle")) == "boucle"


def test_the_guard_refuses_a_real_http_transport_even_on_the_loopback() -> None:
    server = "http://127.0.0.1:8000"
    blocked = pytest.raises(NetworkBlockedError, match="transport HTTP réel")
    with httpx.Client(base_url=server, trust_env=False) as client, blocked:
        client.get("/health")

    async def call() -> None:
        async with httpx.AsyncClient(base_url=server, trust_env=False) as client:
            await client.get("/health")

    with pytest.raises(NetworkBlockedError, match="transport HTTP réel"):
        asyncio.run(call())
    mock = httpx.MockTransport(lambda request: httpx.Response(200))
    with httpx.Client(base_url=server, transport=mock) as client:
        assert client.get("/health").status_code == 200
