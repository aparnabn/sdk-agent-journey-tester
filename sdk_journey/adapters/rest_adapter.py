"""Generic JSON-over-HTTP adapter (standard library only). Endpoints are configurable by environment.

Defaults follow a common sandbox REST shape; override with TARGET_ENDPOINTS_JSON, TARGET_ID_PATH and
TARGET_STATE_PATH if your platform differs.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from ..adapter import Catalog, ExecResult, SandboxAdapter, Unsupported

DEFAULT = {
    "flavors": "/flavors", "templates": "/templates", "sandboxes": "/sandboxes", "sandbox": "/sandboxes/{id}",
    "exec": "/sandboxes/{id}/exec", "stop": "/sandboxes/{id}/stop", "start": "/sandboxes/{id}/start",
}


def _dig(obj, path):
    for part in path.split("."):
        obj = obj.get(part) if isinstance(obj, dict) else None
    return obj


class RestAdapter(SandboxAdapter):
    name = "rest"

    def __init__(self) -> None:
        self.base = os.environ["TARGET_BASE_URL"].rstrip("/") + os.environ.get("TARGET_API_PREFIX", "")
        self.key = os.environ["TARGET_API_KEY"]
        self.region = os.environ.get("TARGET_REGION", "")
        self.ep = {**DEFAULT, **json.loads(os.environ.get("TARGET_ENDPOINTS_JSON", "{}"))}
        self.id_path = os.environ.get("TARGET_ID_PATH", "details.id")
        self.state_path = os.environ.get("TARGET_STATE_PATH", "details.status")

    def _call(self, method, path, body=None, timeout=60):
        headers = {"Authorization": "Bearer " + self.key, "Accept": "application/json"}
        if self.region:
            headers[os.environ.get("TARGET_REGION_HEADER", "x-region")] = self.region
        data = json.dumps(body).encode() if body is not None else None
        if data:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode(errors="replace")
                return resp.status, (json.loads(text) if text else {})
        except urllib.error.HTTPError as exc:
            text = exc.read().decode(errors="replace")
            try:
                return exc.code, json.loads(text)
            except ValueError:
                return exc.code, {"raw": text[:300]}

    def discover(self) -> Catalog:
        _s, flavors = self._call("GET", self.ep["flavors"])
        _s, templates = self._call("GET", self.ep["templates"])
        names = lambda d, k: [x.get("name") or x.get("id") for x in (_dig(d, "details." + k) or d.get(k) or [])]
        return Catalog(names(flavors, "flavors"), names(templates, "templates"))

    def create(self, name, flavor, template, ttl_seconds) -> str:
        body = {"name": name, "ttl_seconds": ttl_seconds}
        if flavor:
            body["flavor"] = flavor
        if template:
            body["template"] = template
        status, data = self._call("POST", self.ep["sandboxes"], body)
        rid = _dig(data, self.id_path)
        if status >= 400 or not rid:
            raise RuntimeError(f"create failed: HTTP {status}")
        return rid

    def status(self, rid) -> str:
        _s, data = self._call("GET", self.ep["sandbox"].format(id=rid))
        return str(_dig(data, self.state_path))

    def exec(self, rid, cmd, timeout_seconds=60, stdin=None) -> ExecResult:
        body = {"cmd": cmd, "timeout_seconds": timeout_seconds}
        if stdin is not None:
            body["stdin"] = stdin
        _s, data = self._call("POST", self.ep["exec"].format(id=rid), body, timeout=timeout_seconds + 30)
        d = data.get("details", data)
        return ExecResult(int(d.get("exit_code", -1)), d.get("stdout", ""), d.get("stderr", ""), bool(d.get("timed_out")))

    def stop(self, rid) -> None:
        self._call("POST", self.ep["stop"].format(id=rid))

    def start(self, rid) -> None:
        self._call("POST", self.ep["start"].format(id=rid))

    def delete(self, rid) -> None:
        self._call("DELETE", self.ep["sandbox"].format(id=rid))

    def exists(self, rid) -> bool:
        status, _d = self._call("GET", self.ep["sandbox"].format(id=rid))
        return status == 200
