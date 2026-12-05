"""SIE client wrapper — one place where SIE is ever called.

Serverless (console.superlinked.com, $20 free credits):
    SIEClient() with no args reads SIE_API_KEY and connects to
    https://api.superlinked.com (or SIE_BASE_URL if the console shows
    a different endpoint). Use a US-region key — EU keys cannot run
    inference yet.

Self-hosted fallback (no console account):
    sie-server serve   (http://localhost:8080)
    then SIE_BASE_URL=http://localhost:8080

With SIE disabled or no key, ``get_client()`` returns None and every
capability falls back to its local implementation. A failed SIE call
also falls back instead of crashing the demo — the fallback is
labelled in the output so the demo never pretends a model ran.
"""

from __future__ import annotations

import logging
from typing import Any

from .config import Config

log = logging.getLogger("patchpilot.sie")


def get_client(cfg: Config):
    """Return a live SIEClient, or None when SIE is off / unconfigured."""
    if not cfg.sie_ready:
        return None
    try:
        from sie_sdk import SIEClient  # type: ignore
    except ImportError:
        log.warning("sie-sdk not installed — SIE calls disabled (pip install sie-sdk)")
        return None
    try:
        kwargs: dict[str, Any] = {}
        if cfg.sie_base_url:
            kwargs["base_url"] = cfg.sie_base_url
        return SIEClient(**kwargs)
    except Exception as exc:  # noqa: BLE001 — SIE must never break a demo
        log.warning("SIEClient init failed (%s) — falling back to local", exc)
        return None


def sie_call(client, label: str, fn, *args, **kwargs):
    """Run one SIE call, returning (result, used_sie).

    ``used_sie`` is False when there is no client or the call raised —
    the caller then runs its local fallback and reports it as such.
    """
    if client is None:
        return None, False
    try:
        return fn(*args, **kwargs), True
    except Exception as exc:  # noqa: BLE001
        log.warning("SIE %s call failed (%s) — falling back to local", label, exc)
        return None, False
