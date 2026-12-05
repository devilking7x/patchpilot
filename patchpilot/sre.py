"""SRE incident demo: the real Vendora Render 503 (30 Nov 2026).

What actually happened: the Vendora Pay AI service on Render
(vendorapay.onrender.com) returned 503 — the Render service had been
suspended. The fix was a resume of the service (reversible, scoped),
after which the site answered 200 OK in 1.9s (verified 1 Dec).

The demo replays that incident from the alert + log fixture:
  alert -> SIE extraction (service, symptom) -> classification
  (incident, high) -> candidate diagnoses ranked (SIE reranking
  when on, keyword ranking off) -> proposed fix -> guardrails ->
  HUMAN GATE -> verify post-recovery health (live 200 OK check).

The demo never touches a live service: the "fix" step is a
verification that the service is healthy now (the real resume was
already done by the maintainer on 30 Nov). If the network check
fails, the demo says so instead of faking a 200.
"""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path

from .capabilities import classify_issue, extract_issue, guard_patch
from .config import Config
from .sie_client import get_client, sie_call

SERVICE_URL = "https://vendorapay.onrender.com"

CANDIDATE_DIAGNOSES = [
    "Render service suspended — resume the service",
    "Application crash on startup — check deploy logs and redeploy",
    "Upstream database down — check database status",
    "DNS misconfiguration — check DNS records",
]


def rank_diagnoses(alert_text: str, cfg: Config) -> list[dict]:
    """Rank candidate diagnoses. SIE reranking when on, keywords off."""
    client = get_client(cfg)
    if client is not None:
        from sie_sdk.types import Item  # type: ignore

        result, used = sie_call(
            client, "rerank",
            client.score,
            cfg.models["reranking"],
            Item(text=alert_text),
            [Item(text=d) for d in CANDIDATE_DIAGNOSES],
        )
        if used and isinstance(result, dict) and result.get("scores"):
            ranked = sorted(result["scores"], key=lambda s: s.get("rank", 99))
            out = []
            for entry in ranked:
                idx = int(str(entry.get("item_id", "")).replace("item-", "") or 0)
                out.append({"diagnosis": CANDIDATE_DIAGNOSES[idx],
                            "score": entry.get("score"),
                            "source": f"sie:{cfg.models['reranking']}"})
            return out
    # Local fallback: keyword overlap with the alert text.
    words = set(alert_text.lower().split())
    scored = []
    for diag in CANDIDATE_DIAGNOSES:
        overlap = len(words & set(diag.lower().split()))
        scored.append((overlap, diag))
    scored.sort(key=lambda t: -t[0])
    return [{"diagnosis": d, "score": overlap, "source": "local"}
            for overlap, d in scored]


def check_health(url: str = SERVICE_URL, timeout: int = 30) -> dict:
    """Live health check: GET the service, report status + latency."""
    started = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            latency = round(time.monotonic() - started, 2)
            return {"url": url, "status": resp.status,
                    "latency_s": latency, "healthy": resp.status == 200}
    except Exception as exc:  # noqa: BLE001 — report, don't crash
        return {"url": url, "status": None,
                "latency_s": round(time.monotonic() - started, 2),
                "healthy": False, "error": str(exc)}


def run_sre_demo(project_root: Path, cfg: Config, auto_approve: bool = False) -> dict:
    """Run the full SRE demo. Returns a report dict."""
    fixture_dir = project_root / "demo" / "fixtures" / "vendora-503"
    alert = (fixture_dir / "alert.txt").read_text()
    logs = (fixture_dir / "logs.txt").read_text()
    steps: list[dict] = []

    fields = extract_issue(alert + "\n" + logs, cfg)
    steps.append({"step": "extract", "result": fields})

    route = classify_issue(fields, cfg)
    steps.append({"step": "classify", "result": route})
    if route["route"] != "incident":
        return {"demo": "sre", "status": "routed-elsewhere",
                "route": route, "steps": steps}

    ranked = rank_diagnoses(alert + "\n" + logs, cfg)
    steps.append({"step": "diagnose", "ranked": ranked})
    top = ranked[0]["diagnosis"]

    action = (
        "Resume the Render service 'vendorapay' (reversible, scoped to "
        "one service, no code or data change)."
    )
    verdict = guard_patch(action, ["render:vendorapay:resume"], cfg)
    steps.append({"step": "guardrails", "action": action, "result": verdict})
    if verdict["verdict"] != "approve":
        return {"demo": "sre", "status": "held-by-guardrails",
                "verdict": verdict, "steps": steps}
    if not auto_approve:
        print(f"\n[HUMAN GATE] Proposed action: {action}\nTop diagnosis: {top}")
        answer = input("Approve this action? [y/N] ").strip().lower()
        if answer != "y":
            return {"demo": "sre", "status": "held-by-human", "steps": steps}
    steps.append({"step": "human-gate", "result": "approved"})

    # The real resume already happened on 30 Nov; verify health now.
    health = check_health()
    steps.append({"step": "post-recovery-check", "result": health})

    status = "passed" if health["healthy"] else "unverified"
    return {"demo": "sre", "status": status, "diagnosis": top,
            "health": health, "steps": steps}
