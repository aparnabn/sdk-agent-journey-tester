"""Template: wrap a vendor SDK. Copy this file, rename it, fill in the calls.

Nothing here is tied to a real product. Replace the placeholder import and the method bodies.
"""
from __future__ import annotations

import os

from ..adapter import Catalog, ExecResult, SandboxAdapter, Unsupported


class VendorSdkAdapter(SandboxAdapter):
    name = "vendor-sdk"

    def __init__(self) -> None:
        import your_sdk  # noqa: F401  (placeholder: install the SDK under test)

        self.client = your_sdk.Client(api_key=os.environ["TARGET_API_KEY"], base_url=os.environ.get("TARGET_BASE_URL"))

    def discover(self) -> Catalog:
        return Catalog([f.name for f in self.client.flavors.list()], [t.id for t in self.client.templates.list()])

    def create(self, name, flavor, template, ttl_seconds) -> str:
        return self.client.sandboxes.create(name=name, flavor=flavor, template=template, ttl_seconds=ttl_seconds).id

    def status(self, rid) -> str:
        return self.client.sandboxes.get(rid).status

    def exec(self, rid, cmd, timeout_seconds=60, stdin=None) -> ExecResult:
        r = self.client.sandboxes.exec(rid, cmd=cmd, timeout_seconds=timeout_seconds, stdin=stdin)
        return ExecResult(r.exit_code, r.stdout, r.stderr, getattr(r, "timed_out", False))

    def delete(self, rid) -> None:
        self.client.sandboxes.delete(rid)

    def exists(self, rid) -> bool:
        try:
            self.client.sandboxes.get(rid)
            return True
        except Exception:
            return False

    # Optional capabilities: implement what the SDK offers, leave the rest raising Unsupported.
    def upload(self, rid, path, content) -> None:
        raise Unsupported("upload")
