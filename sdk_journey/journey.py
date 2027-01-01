"""The SDK-level agent journey. Each step is timed; capability gaps become SKIP + friction."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from .adapter import SandboxAdapter, Unsupported
from .config import Settings
from .guest_tasks import GUEST_SCRIPT, STREAM_SCRIPT
from .redact import redact


@dataclass
class Step:
    name: str
    status: str  # PASS | FAIL | SKIP
    seconds: float
    notes: str = ""


@dataclass
class Journey:
    steps: list[Step] = field(default_factory=list)
    friction: list[dict[str, str]] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    cleanup: dict[str, Any] = field(default_factory=dict)


class StepFailed(Exception):
    pass


class Runner:
    def __init__(self, adapter: SandboxAdapter, settings: Settings) -> None:
        self.a, self.s = adapter, settings
        self.j = Journey()
        self.created: list[str] = []
        self.tag = uuid.uuid4().hex[:6]
        self.rid: str | None = None

    def step(self, name: str, fn: Callable[[], str]) -> bool:
        t0 = time.perf_counter()
        try:
            notes, status = fn(), "PASS"
        except Unsupported as exc:
            notes, status = f"capability not offered: {exc}", "SKIP"
            self.friction(f"{name}: capability missing", str(exc), "P2")
        except Exception as exc:  # a failing step must not stop the journey report
            notes, status = f"{type(exc).__name__}: {exc}", "FAIL"
        elapsed = round(time.perf_counter() - t0, 3)
        self.j.steps.append(Step(name, status, elapsed, redact(notes, 300)))
        print(f"[{status}] {name} ({elapsed}s) {redact(notes, 100)}", flush=True)
        return status == "PASS"

    def friction(self, title: str, detail: str, priority: str) -> None:
        self.j.friction.append({"title": title, "detail": redact(detail, 300), "priority": priority})

    def wait_for(self, wanted: set[str], limit: float = 120) -> str:
        deadline, st = time.time() + limit, ""
        while time.time() < deadline:
            st = self.a.status(self.rid or "")
            if st.upper() in wanted:
                return st
            time.sleep(2)
        raise StepFailed(f"timeout waiting for {wanted}, last={st}")

    def run(self) -> Journey:
        started = time.perf_counter()
        self.step("discover_flavors_templates", self.s_discover)
        if self.step("create_and_wait_active", self.s_create):
            self.step("first_exec_ttfu", self.s_first_exec)
            self.j.metrics["time_to_first_use_s"] = round(time.perf_counter() - started, 3)
            self.step("upload_python_file", self.s_upload)
            self.step("pip_install_package", self.s_pip)
            self.step("exec_guest_script", self.s_exec_guest)
            self.step("exec_stream", self.s_stream)
            self.step("download_and_verify_output", self.s_download)
            self.step("ports_expose_and_close", self.s_ports)
            self.step("extend_then_stop_start", self.s_lifecycle)
            self.step("delete_and_confirm_gone", self.s_delete)
        return self.j

    # -- steps ---------------------------------------------------------------------------------
    def s_discover(self) -> str:
        cat = self.a.discover()
        if not cat.flavors:
            self.friction("catalog returned no sizes", "An agent cannot pick a size without guessing.", "P1")
        return f"flavors={cat.flavors} templates={cat.templates}"

    def s_create(self) -> str:
        cat = self.a.discover()
        flavor = self.s.flavor or (cat.flavors[0] if cat.flavors else None)
        template = self.s.template or (cat.templates[0] if cat.templates else None)
        self.rid = self.a.create(f"{self.s.name_prefix}-{self.tag}", flavor, template, self.s.ttl_seconds)
        self.created.append(self.rid)
        return "status=" + self.wait_for({"ACTIVE", "RUNNING", "READY"})

    def s_first_exec(self) -> str:
        r = self.a.exec(self.rid, "echo ready")
        if "ready" not in r.stdout:
            raise StepFailed(f"unexpected output: {r.stdout[:60]!r} {r.stderr[:60]!r}")
        return "ok"

    def s_upload(self) -> str:
        self.a.upload(self.rid, "guest.py", GUEST_SCRIPT.encode())
        self.a.upload(self.rid, "stream.py", STREAM_SCRIPT.encode())
        return "2 files"

    def s_pip(self) -> str:
        r = self.a.exec(self.rid, f"python3 -m pip install --quiet --disable-pip-version-check {self.s.pip_package} && echo installed", timeout_seconds=120)
        if "installed" not in r.stdout:
            self.friction("package install failed in the sandbox", r.stderr[:200], "P1")
            raise StepFailed(r.stderr[:100] or "no output")
        return "installed"

    def s_exec_guest(self) -> str:
        r = self.a.exec(self.rid, "python3 guest.py")
        if r.exit_code != 0:
            raise StepFailed(r.stderr[:120])
        got = json.loads(r.stdout.strip().splitlines()[-1])["sha256"]
        want = hashlib.sha256("".join(str(i) for i in range(1000)).encode()).hexdigest()
        if got != want:
            raise StepFailed("sha256 mismatch: the sandbox returned a different result than a local computation")
        return "sha256 verified locally"

    def s_stream(self) -> str:
        lines = self.a.exec_stream(self.rid, "python3 stream.py")
        if len(lines) < 3:
            raise StepFailed(f"expected 3 streamed lines, got {len(lines)}")
        return f"{len(lines)} lines"

    def s_download(self) -> str:
        data = json.loads(self.a.download(self.rid, "result.json"))
        if "sha256" not in data:
            raise StepFailed("output file malformed")
        return "output file round-trips"

    def s_ports(self) -> str:
        url = self.a.expose_port(self.rid, 8080)
        self.a.close_port(self.rid, 8080)
        return "url returned" if url else "no url"

    def s_lifecycle(self) -> str:
        self.a.extend_ttl(self.rid, 600)
        self.a.stop(self.rid)
        self.wait_for({"DOWN", "STOPPED"}, 60)
        self.a.start(self.rid)
        self.wait_for({"ACTIVE", "RUNNING", "READY"}, 90)
        return "extend, stop, start ok"

    def s_delete(self) -> str:
        self.a.delete(self.rid)
        self.created.remove(self.rid)
        for _ in range(20):
            if not self.a.exists(self.rid):
                return "gone"
            time.sleep(1)
        raise StepFailed("still retrievable after delete")

    def cleanup(self) -> dict[str, Any]:
        removed = 0
        for rid in list(self.created):  # only ids this run created
            try:
                self.a.delete(rid)
                removed += 1
            except Exception:
                pass
        self.j.cleanup = {"tracked": len(self.created), "removed": removed}
        return self.j.cleanup
