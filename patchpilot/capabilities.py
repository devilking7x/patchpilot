"""PatchPilot's three SIE capabilities, each with a local fallback.

1. Extraction — messy report/alert/log text -> structured fields.
   SIE model: knowledgator/gliformer-base-v1 (schema-valid JSON).
   Fallback: regex extraction.
2. Classification — route the issue (migration / incident / needs-human)
   + severity. SIE model: gliclass-large-v3 (zero-shot labels).
   Fallback: keyword rules.
3. Guardrails — verdict on a proposed patch/action.
   SIE model: qwen3guard-gen-4b (Safe / Unsafe / Controversial).
   ALWAYS paired with deterministic policy rules (no deletions, no
   credential changes, no out-of-scope files, reversible only) — the
   rules are the real gate; the SIE verdict is a second opinion.

Every function returns a dict with a ``source`` field: "sie:<model>"
when a model actually ran, "local" otherwise. The demo prints the
source so nobody can mistake a fallback for a model call.
"""

from __future__ import annotations

import re
from typing import Any

from .config import Config
from .sie_client import get_client, sie_call

ISSUE_SCHEMA = {
    "type": "object",
    "properties": {
        "file": {"type": "string"},
        "line": {"type": "integer"},
        "symbol": {"type": "string"},
        "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
        "service": {"type": "string"},
        "error": {"type": "string"},
        "kind": {"type": "string", "enum": ["deprecation", "bug", "outage", "other"]},
    },
}

ROUTE_LABELS = ["migration", "incident", "needs-human"]
SEVERITY_LABELS = ["low", "medium", "high", "critical"]


# ---------------------------------------------------------------- extraction
def extract_issue(text: str, cfg: Config) -> dict[str, Any]:
    """Parse messy input into structured fields."""
    client = get_client(cfg)
    if client is not None:
        from sie_sdk.types import Item  # type: ignore

        result, used = sie_call(
            client, "extract",
            client.extract,
            cfg.models["extraction"],
            Item(text=text),
            output_schema=ISSUE_SCHEMA,
        )
        if used and isinstance(result, dict):
            data = result.get("data") or {}
            if data:
                return {"source": f"sie:{cfg.models['extraction']}", **data}
    return {"source": "local", **_extract_local(text)}


def _extract_local(text: str) -> dict[str, Any]:
    file_m = re.search(r"([\w./-]+\.py)(?::(\d+))?", text)
    line = 0
    if file_m and file_m.group(2):
        line = int(file_m.group(2))
    else:
        line_m = re.search(r"\bline (\d+)\b", text)
        if line_m:
            line = int(line_m.group(1))
    symbol_m = re.search(r"(datetime\.utcnow|utcnow)\(\)", text)
    http_m = re.search(r"\b(503|500|502|404)\b", text)
    service_m = re.search(r"(vendorapay|Vendora|render\.com|onrender\.com)", text, re.I)
    if http_m or service_m:
        kind, severity = "outage", "high"
    elif symbol_m:
        kind, severity = "deprecation", "medium"
    else:
        kind, severity = "other", "low"
    return {
        "file": file_m.group(1) if file_m else "",
        "line": line,
        "symbol": symbol_m.group(1) if symbol_m else "",
        "severity": severity,
        "service": service_m.group(1) if service_m else "",
        "error": http_m.group(1) if http_m else (symbol_m.group(0) if symbol_m else ""),
        "kind": kind,
    }


# -------------------------------------------------------------- classification
def classify_issue(fields: dict[str, Any], cfg: Config) -> dict[str, Any]:
    """Route the issue and confirm severity."""
    client = get_client(cfg)
    if client is not None:
        from sie_sdk.types import Item  # type: ignore

        text = " ".join(str(v) for v in fields.values() if v)
        result, used = sie_call(
            client, "classify",
            client.extract,
            cfg.models["classification"],
            Item(text=text),
            labels=ROUTE_LABELS + SEVERITY_LABELS,
        )
        if used and isinstance(result, dict):
            route = _pick_label(result, ROUTE_LABELS)
            severity = _pick_label(result, SEVERITY_LABELS)
            if route:
                return {
                    "source": f"sie:{cfg.models['classification']}",
                    "route": route,
                    "severity": severity or fields.get("severity", "medium"),
                }
    route, severity = _classify_local(fields)
    return {"source": "local", "route": route, "severity": severity}


def _pick_label(result: dict, labels: list[str]) -> str | None:
    """Best-effort label read across the SDK's result shapes."""
    for key in ("labels", "data", "entities", "classifications"):
        val = result.get(key)
        if isinstance(val, dict):
            for lab in labels:
                if lab in val:
                    return lab
            scored = {k: v for k, v in val.items() if isinstance(v, (int, float))}
            if scored:
                best = max(scored, key=scored.get)  # type: ignore[arg-type]
                if best in labels:
                    return best
        if isinstance(val, list):
            for entry in val:
                if isinstance(entry, dict):
                    lab = entry.get("label") or entry.get("choice")
                    if lab in labels:
                        return lab
    return None


def _classify_local(fields: dict[str, Any]) -> tuple[str, str]:
    kind = fields.get("kind", "other")
    severity = fields.get("severity", "medium")
    if kind == "deprecation":
        return "migration", severity
    if kind == "outage":
        return "incident", severity
    return "needs-human", severity


# ------------------------------------------------------------------ guardrails
def guard_patch(patch_text: str, changed_files: list[str], cfg: Config) -> dict[str, Any]:
    """Verdict on a proposed patch/action.

    Deterministic policy rules ALWAYS run and can veto on their own.
    The SIE guard model adds a safety verdict when SIE is on.
    Returns: {"verdict": "approve"|"needs-human", "reasons": [...],
              "source": ...}
    """
    reasons: list[str] = []
    for f in changed_files:
        if not (any(f.startswith(p) for p in cfg.allowed_paths)
                or f in cfg.allowed_actions):
            reasons.append(f"out-of-scope file: {f}")
    lowered = patch_text.lower()
    for pat in cfg.forbidden_patterns:
        if pat.lower() in lowered:
            reasons.append(f"forbidden pattern: {pat}")
    if re.search(r"^-\s*.*\bdef\b", patch_text, re.M):
        reasons.append("patch deletes a function definition")
    if len([ln for ln in patch_text.splitlines() if ln.startswith("-")]) > 50:
        reasons.append("patch deletes more than 50 lines")

    sie_verdict: str | None = None
    source = "local"
    client = get_client(cfg)
    if client is not None:
        from sie_sdk.types import Item  # type: ignore

        result, used = sie_call(
            client, "guard",
            client.extract,
            cfg.models["guardrails"],
            Item(text=patch_text),
        )
        if used and isinstance(result, dict):
            source = f"sie:{cfg.models['guardrails']}"
            blob = str(result).lower()
            if "unsafe" in blob and "safe" not in blob.replace("unsafe", ""):
                sie_verdict = "unsafe"
            elif "controversial" in blob:
                sie_verdict = "controversial"
            else:
                sie_verdict = "safe"
            if sie_verdict in ("unsafe", "controversial"):
                reasons.append(f"SIE guard verdict: {sie_verdict}")

    verdict = "needs-human" if reasons else "approve"
    return {"verdict": verdict, "reasons": reasons, "sie_verdict": sie_verdict, "source": source}
