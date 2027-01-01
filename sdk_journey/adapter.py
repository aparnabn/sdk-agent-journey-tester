"""The pluggable client interface. Implement SandboxAdapter for your platform's SDK or REST API.

The journey only ever talks to this interface, so the same test runs against any vendor's SDK,
a plain REST client, or the bundled local self-test adapter.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ExecResult:
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


@dataclass
class Catalog:
    flavors: list[str] = field(default_factory=list)
    templates: list[str] = field(default_factory=list)


class Unsupported(Exception):
    """Raise from an adapter method the platform does not offer; the journey records a capability gap."""


class SandboxAdapter(ABC):
    name = "abstract"

    # --- required --------------------------------------------------------------------------
    @abstractmethod
    def discover(self) -> Catalog: ...

    @abstractmethod
    def create(self, name: str, flavor: str | None, template: str | None, ttl_seconds: int) -> str:
        """Create and return the resource id. The journey registers it for cleanup."""

    @abstractmethod
    def status(self, rid: str) -> str: ...

    @abstractmethod
    def exec(self, rid: str, cmd: str, timeout_seconds: int = 60, stdin: str | None = None) -> ExecResult: ...

    @abstractmethod
    def delete(self, rid: str) -> None: ...

    @abstractmethod
    def exists(self, rid: str) -> bool: ...

    # --- optional (raise Unsupported) -----------------------------------------------------------
    def upload(self, rid: str, path: str, content: bytes) -> None:
        raise Unsupported("upload")

    def download(self, rid: str, path: str) -> bytes:
        raise Unsupported("download")

    def exec_stream(self, rid: str, cmd: str, timeout_seconds: int = 60) -> list[str]:
        raise Unsupported("exec_stream")

    def expose_port(self, rid: str, port: int) -> str:
        raise Unsupported("expose_port")

    def close_port(self, rid: str, port: int) -> None:
        raise Unsupported("close_port")

    def extend_ttl(self, rid: str, seconds: int) -> None:
        raise Unsupported("extend_ttl")

    def stop(self, rid: str) -> None:
        raise Unsupported("stop")

    def start(self, rid: str) -> None:
        raise Unsupported("start")
