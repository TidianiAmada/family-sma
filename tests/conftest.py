"""Fixtures partagées, et garde réseau de toute la suite (règles dures 15 et 16 ; J101 (9))."""

import asyncio.proactor_events
import asyncio.selector_events
import ipaddress
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from family_abm.config.loader import load_config
from family_abm.config.schemas import SimulationConfig
from family_abm.core.types import DecisionDomain, PersonId
from family_abm.minds.mind import (
    CareSituation,
    EnrollmentSituation,
    Mind,
    Situation,
    TimeUseSituation,
)
from family_abm.minds.traces import MindTrace
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.actions import (
    CareAction,
    CareOption,
    EnrollmentAction,
    EnrollmentOption,
    ProrataStructure,
    TieredStructure,
    TimeUseAction,
)
from family_abm.protocol.plans import Plan
from family_abm.world.presentation import Presentation

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
REFERENCE_STRUCTURES: dict[str, TieredStructure | ProrataStructure] = {
    option.id: option.structure
    for option in load_config(CONFIG_DIR).household.allocation.reference_options
}
"""Options de référence de l'allocation par identifiant (``G1/younger_first``, ``G3``, …)."""


def reference_structure(kind: str, priority: str) -> TieredStructure | ProrataStructure:
    """Structure d'un gabarit de la v1.0 pour une priorité scolaire ; G2 et G3, où elle est sans
    effet, n'en ont qu'une (J88)."""
    unique = REFERENCE_STRUCTURES.get(kind)
    return REFERENCE_STRUCTURES[f"{kind}/{priority}"] if unique is None else unique


def shown[T](*options: T, status_quo: tuple[T, ...] = ()) -> Presentation[T]:
    """Liste présentée écrite à la main, dans l'ordre donné."""
    return Presentation(options, status_quo)


def keep_time_use(situation: TimeUseSituation) -> TimeUseAction:
    """Usage du temps d'un esprit scripté : le statu quo, premier de la liste présentée, ou la
    première option présentée si l'occupation n'en réalise aucune."""
    return TimeUseAction(kind="time_use", option=situation.presented.options[0])


def seek_care(situation: CareSituation) -> CareAction:
    """Soins d'un esprit scripté : se soigner, ce qui laisse la demande du malade telle
    qu'avant le domaine des soins (J80)."""
    return CareAction(kind="care", member=situation.member, option=CareOption.SEEK)


def keep_enrollment(situation: EnrollmentSituation) -> EnrollmentAction:
    """Inscription d'un esprit scripté : l'inscription actuelle du membre, reconduite (J87)."""
    enrolled = situation.menu.entry.enrolled
    option = EnrollmentOption.ENROLL if enrolled else EnrollmentOption.NOT_ENROLL
    return EnrollmentAction(kind="enrollment", member=situation.member, option=option)


class Enrolling(Mind):
    """Décide les inscriptions par ``choose`` et délègue le reste à l'esprit d'origine ; garde
    les situations d'inscription reçues."""

    def __init__(
        self, inner: Mind, choose: Callable[[EnrollmentSituation], EnrollmentAction]
    ) -> None:
        self._inner = inner
        self.choose = choose  # peut être remplacé en cours de run
        self.enrollments: list[EnrollmentSituation] = []

    async def deliberate(self, situation: Situation) -> Plan:
        if isinstance(situation, EnrollmentSituation):
            self.enrollments.append(situation)
            return Plan(action=self.choose(situation))
        return await self._inner.deliberate(situation)


def observed_model(config: SimulationConfig) -> tuple[FamilyModel, list[MindTrace]]:
    """Un modèle dont les traces des esprits, rendues à chaque pas (J72 (2)), sont gardées
    dans la liste rendue avec lui, dans l'ordre des délibérations."""
    traces: list[MindTrace] = []
    model = FamilyModel(config, on_traces=lambda collected: traces.extend(collected.traces))
    return model, traces


def traces_of(
    traces: list[MindTrace], person: PersonId, domain: DecisionDomain | None = None
) -> list[MindTrace]:
    """Traces d'une personne, dans un domaine ou dans tous, dans l'ordre des délibérations."""
    return [t for t in traces if t.person_id == person and domain in (None, t.domain)]


LOOPBACK_NAMES = frozenset({"localhost", "::1"})


class NetworkBlockedError(RuntimeError):
    """Un test a tenté de joindre une machine autre que la sienne (règle dure 16)."""


def _local(host: object) -> bool:
    """Vrai pour la boucle locale : ``localhost``, ``::1``, une adresse de ``127.0.0.0/8`` ;
    jamais pour un nom, même s'il commence par ``127.``."""
    if not isinstance(host, str):
        return False
    if host in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.partition("%")[0]).is_loopback
    except ValueError:
        return False


@pytest.fixture(autouse=True, scope="session")
def _no_network() -> Iterator[None]:
    """Garde réseau de toute la suite : aucune connexion ni résolution de nom hors de la machine
    (règles dures 15 et 16 ; J93 ⚑ (d), J101 (9)). La boucle locale et les sockets Unix restent
    admises : la boucle d'événements de Windows s'en sert (``socket.socketpair``). Les boucles
    d'événements sont gardées aussi : sous Windows, ``sock_connect`` ne passe pas par
    ``socket.connect``. Les transports réels de ``httpx`` sont refusés, boucle locale comprise,
    où écouterait un vrai serveur : un test passe par un transport simulé
    (``httpx.MockTransport``)."""
    connect, connect_ex, getaddrinfo = (
        socket.socket.connect,
        socket.socket.connect_ex,
        socket.getaddrinfo,
    )
    unix = getattr(socket, "AF_UNIX", None)

    def check(sock: socket.socket, address: Any) -> None:
        host = address[0] if isinstance(address, tuple) else address
        if sock.family != unix and not _local(host):
            raise NetworkBlockedError(f"connexion refusée par le garde des tests : {address!r}")

    def guarded_connect(self: socket.socket, address: Any) -> None:
        check(self, address)
        connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> int:
        check(self, address)
        return connect_ex(self, address)

    def guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host is not None and not _local(host if isinstance(host, str) else None):
            raise NetworkBlockedError(f"résolution refusée par le garde des tests : {host!r}")
        return getaddrinfo(host, *args, **kwargs)

    def guarded_loop(original: Callable[..., Any]) -> Callable[..., Any]:
        async def sock_connect(self: object, sock: socket.socket, address: Any) -> Any:
            check(sock, address)
            return await original(self, sock, address)

        return sock_connect

    loops = (
        asyncio.proactor_events.BaseProactorEventLoop,
        asyncio.selector_events.BaseSelectorEventLoop,
    )

    def refused(self: object, request: httpx.Request) -> httpx.Response:
        raise NetworkBlockedError(
            f"transport HTTP réel refusé par le garde des tests : {request.url}"
        )

    async def refused_async(self: object, request: httpx.Request) -> httpx.Response:
        refused(self, request)
        raise AssertionError  # pragma: no cover

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", guarded_connect)
        patch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
        patch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
        for loop in loops:
            patch.setattr(loop, "sock_connect", guarded_loop(loop.sock_connect))
        patch.setattr(httpx.HTTPTransport, "handle_request", refused)
        patch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refused_async)
        yield


@pytest.fixture(autouse=True)
def _close_models(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Ferme, à la fin de chaque test, les modèles construits pendant le test, et leur boucle
    d'événements (J96). Un modèle construit par une fixture de module se ferme lui-même, par
    ``run`` ou par un bloc ``with``."""
    built: list[FamilyModel] = []
    build = FamilyModel.__init__

    def tracked(self: FamilyModel, *args: Any, **kwargs: Any) -> None:
        build(self, *args, **kwargs)
        built.append(self)

    monkeypatch.setattr(FamilyModel, "__init__", tracked)
    yield
    for model in built:
        model.close()


@pytest.fixture(scope="session")
def baseline_config() -> SimulationConfig:
    return load_config(CONFIG_DIR)
