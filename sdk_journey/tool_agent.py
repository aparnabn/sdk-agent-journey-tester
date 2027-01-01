"""A deterministic stand-in for an LLM agent that uses the platform through four tools.

It validates the *tool contract* an agent framework would expose (create_sandbox, run_code, read_file,
destroy_sandbox) without needing a model. Swap ToolAgent.plan() for a real model loop if you want one.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .adapter import SandboxAdapter
from .journey import Runner

CODE = "import hashlib;print(hashlib.sha256(b'agent-task').hexdigest())"


class ToolAgent:
    def __init__(self, runner: Runner) -> None:
        self.r, self.a = runner, runner.a

    # tools exposed to the "agent"
    def create_sandbox(self) -> dict[str, Any]:
        cat = self.a.discover()
        self.r.rid = self.a.create(f"{self.r.s.name_prefix}-tool-{self.r.tag}", self.r.s.flavor or (cat.flavors or [None])[0], self.r.s.template or (cat.templates or [None])[0], self.r.s.ttl_seconds)
        self.r.created.append(self.r.rid)
        self.r.wait_for({"ACTIVE", "RUNNING", "READY"})
        return {"sandbox_id": self.r.rid}

    def run_code(self, code: str) -> dict[str, Any]:
        self.a.upload(self.r.rid, "task.py", code.encode())
        res = self.a.exec(self.r.rid, "python3 task.py > out.txt; echo $?; cat out.txt")
        return {"stdout": res.stdout, "exit_code": res.exit_code}

    def read_file(self, path: str) -> dict[str, Any]:
        return {"content": self.a.download(self.r.rid, path).decode()}

    def destroy_sandbox(self) -> dict[str, Any]:
        self.a.delete(self.r.rid)
        self.r.created.remove(self.r.rid)
        return {"destroyed": True}

    def plan(self) -> None:
        self.r.step("tool_create_sandbox", lambda: str(self.create_sandbox() and "ok"))
        want = hashlib.sha256(b"agent-task").hexdigest()
        self.r.step("tool_run_code_sha256", lambda: _check(want in self.run_code(CODE)["stdout"], "sha256 not in stdout"))
        self.r.step("tool_read_file", lambda: _check(want in self.read_file("out.txt")["content"], "file content wrong"))
        self.r.step("tool_destroy_sandbox", lambda: str(self.destroy_sandbox()))


def _check(ok: bool, message: str) -> str:
    if not ok:
        raise AssertionError(message)
    return "ok"
