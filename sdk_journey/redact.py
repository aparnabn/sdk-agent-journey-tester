"""Redaction helpers: nothing sensitive should reach a log, report or evidence file.

Order of operations: exact secrets first (values registered at runtime), then the target
host name, then resource identifiers, then generic pattern rules.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlparse

# Resource ids look like "type:service:opaque" on many platforms; override if yours differ.
_RESOURCE_ID = re.compile(
    os.environ.get("QA_RESOURCE_ID_REGEX", r"\b[a-z]{2,10}:[a-z0-9_-]{2,20}:[A-Za-z0-9_.:/-]{6,}")
)

_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{6,}"), "Bearer [redacted]"),
    (
        re.compile(
            r"(?i)\b(api[_-]?key|x-api-key|token|secret|password|passwd|authorization|cookie)"
            r"(['\"]?\s*[:=]\s*['\"]?)(?!\[redacted\])[^'\"\s,;}]{4,}"
        ),
        r"\1\2[redacted]",
    ),
    (re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "[email-redacted]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[ip-redacted]"),
    (
        re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
        "[uuid-redacted]",
    ),
    (re.compile(r"\b[A-Za-z0-9_-]{40,}\b"), "[token-redacted]"),
]


class Redactor:
    """Callable that scrubs text or JSON-serialisable values."""

    def __init__(self) -> None:
        self._secrets: set[str] = set()
        self._hosts: set[str] = set()

    def add_secret(self, value: str | None) -> None:
        if value and len(value) >= 4:
            self._secrets.add(value)

    def add_url(self, url: str | None) -> None:
        host = urlparse(url or "").hostname
        if host:
            self._hosts.add(host)

    def __call__(self, value: Any, limit: int | None = None) -> str:
        text = value if isinstance(value, str) else json.dumps(value, default=str)
        for secret in sorted(self._secrets, key=len, reverse=True):
            text = text.replace(secret, "[redacted]")
        for host in self._hosts:
            text = text.replace(host, "[target-host]")
        text = _RESOURCE_ID.sub("[resource-id]", text)
        for pattern, replacement in _RULES:
            text = pattern.sub(replacement, text)
        return text[:limit] if limit else text


REDACT = Redactor()


def redact(value: Any, limit: int | None = None) -> str:
    return REDACT(value, limit)
