"""Self-test adapter: 'sandboxes' are temporary directories on THIS machine.

WARNING: exec runs the journey's own fixed commands with subprocess on your computer. It exists only
to let you try the journey without a platform. It refuses to run unless QA_ALLOW_LOCAL_EXEC=true.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import uuid

from ..adapter import Catalog, ExecResult, SandboxAdapter


class LocalSelfTestAdapter(SandboxAdapter):
    name = "local-selftest"

    def __init__(self) -> None:
        if os.environ.get("QA_ALLOW_LOCAL_EXEC", "").lower() != "true":
            raise SystemExit("local self-test adapter runs commands on this machine; set QA_ALLOW_LOCAL_EXEC=true to allow")
        self.root = tempfile.mkdtemp(prefix="qa-selftest-")
        self.state: dict[str, str] = {}

    def discover(self) -> Catalog:
        return Catalog(["small", "large"], ["base"])

    def create(self, name, flavor, template, ttl_seconds) -> str:
        rid = "local-" + uuid.uuid4().hex[:8]
        os.makedirs(os.path.join(self.root, rid))
        self.state[rid] = "ACTIVE"
        return rid

    def status(self, rid) -> str:
        return self.state.get(rid, "GONE")

    def _dir(self, rid: str) -> str:
        return os.path.join(self.root, rid)

    def exec(self, rid, cmd, timeout_seconds=60, stdin=None) -> ExecResult:
        if self.state.get(rid) != "ACTIVE":
            return ExecResult(1, "", "sandbox not active")
        if "pip install" in cmd:  # never modify the host Python environment during a self-test
            return ExecResult(0, "installed\n")
        try:
            p = subprocess.run(["bash", "-c", cmd], cwd=self._dir(rid), input=stdin, capture_output=True, text=True, timeout=timeout_seconds)
            return ExecResult(p.returncode, p.stdout, p.stderr)
        except subprocess.TimeoutExpired:
            return ExecResult(124, "", "timeout", timed_out=True)

    def exec_stream(self, rid, cmd, timeout_seconds=60) -> list[str]:
        return self.exec(rid, cmd, timeout_seconds).stdout.splitlines()

    def upload(self, rid, path, content) -> None:
        with open(os.path.join(self._dir(rid), path.lstrip("/")), "wb") as handle:
            handle.write(content)

    def download(self, rid, path) -> bytes:
        with open(os.path.join(self._dir(rid), path.lstrip("/")), "rb") as handle:
            return handle.read()

    def expose_port(self, rid, port) -> str:
        return f"local-only://{rid}:{port}"

    def close_port(self, rid, port) -> None:
        return None

    def extend_ttl(self, rid, seconds) -> None:
        return None

    def stop(self, rid) -> None:
        self.state[rid] = "DOWN"

    def start(self, rid) -> None:
        self.state[rid] = "ACTIVE"

    def delete(self, rid) -> None:
        shutil.rmtree(self._dir(rid), ignore_errors=True)
        self.state.pop(rid, None)

    def exists(self, rid) -> bool:
        return rid in self.state
