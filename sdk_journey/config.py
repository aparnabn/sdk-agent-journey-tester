from __future__ import annotations

import os
from dataclasses import dataclass

from .redact import REDACT

def load_dotenv(path: str = ".env") -> None:
    """Tiny .env loader (no third-party dependency). Existing environment variables win."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


@dataclass
class Settings:
    adapter: str
    name_prefix: str
    flavor: str | None
    template: str | None
    ttl_seconds: int
    pip_package: str
    results_dir: str = "results"


def load_settings() -> Settings:
    load_dotenv()
    REDACT.add_secret(os.environ.get("TARGET_API_KEY"))
    REDACT.add_url(os.environ.get("TARGET_BASE_URL"))
    return Settings(
        adapter=os.environ.get("QA_ADAPTER", "rest"),
        name_prefix=os.environ.get("QA_NAME_PREFIX", "sdkagt"),
        flavor=os.environ.get("QA_FLAVOR") or None,
        template=os.environ.get("QA_TEMPLATE") or None,
        ttl_seconds=int(os.environ.get("QA_TTL_SECONDS", "900")),
        pip_package=os.environ.get("QA_PIP_PACKAGE", "requests"),
    )


def make_adapter(kind: str):
    if kind == "local":
        from .adapters.local_selftest import LocalSelfTestAdapter
        return LocalSelfTestAdapter()
    if kind == "rest":
        from .adapters.rest_adapter import RestAdapter
        return RestAdapter()
    if kind == "vendor":
        from .adapters.vendor_sdk_template import VendorSdkAdapter
        return VendorSdkAdapter()
    raise SystemExit(f"unknown QA_ADAPTER {kind!r}: use rest, local or vendor")
