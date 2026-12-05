"""Code migration demo: datetime.utcnow() -> datetime.now(timezone.utc).

Demo target (vendored fixture, Apache-2.0, see demo/fixtures/NOTICE):
a copy of the SSVC triage skill's agent.py from the
mukul975/Anthropic-Cybersecurity-Skills library — 812 utcnow() calls
across the library, 1 in this file (line 192). The demo migrates this
one file, end to end, with proof:

  BEFORE: the deprecation scan fails (utcnow present) and the
          timezone-awareness test fails (report_date is naive).
  PATCH:  SIE extraction + classification route it as a migration,
          guardrails approve, human reviews, then the patch applies.
  AFTER:  same tests pass; diff shown.

The patch is a pure, reversible text change:
    from datetime import datetime
      -> from datetime import datetime, timezone
    datetime.utcnow().isoformat()
      -> datetime.now(timezone.utc).isoformat()
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from .capabilities import classify_issue, extract_issue, guard_patch
from .config import Config

UTC_NOW = re.compile(r"datetime\.utcnow\(\)")
IMPORT_DATETIME = re.compile(r"^from datetime import datetime$", re.M)


def scan_deprecations(path: Path) -> list[dict]:
    """Find utcnow() calls (file, line) — the BEFORE evidence."""
    hits = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if "utcnow" in line:
            hits.append({"file": str(path), "line": i, "text": line.strip()})
    return hits


def make_patch(source: str) -> str:
    """Return the migrated source (does not touch the file)."""
    patched = UTC_NOW.sub("datetime.now(timezone.utc)", source)
    if "timezone" not in source.split("from datetime import")[1].split("\n")[0]:
        patched = IMPORT_DATETIME.sub("from datetime import datetime, timezone", patched, count=1)
    return patched


def run_tests(test_path: Path, cwd: Path, agent_path: Path | None = None) -> dict:
    """Run the demo pytest suite, return a small structured result."""
    import os

    env = dict(os.environ)
    if agent_path is not None:
        env["PATCHPILOT_AGENT_PATH"] = str(agent_path)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_path), "-q"],
        cwd=str(cwd), capture_output=True, text=True, timeout=300, env=env,
    )
    tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
    return {"returncode": proc.returncode, "passed": proc.returncode == 0,
            "summary": " | ".join(tail)}


def run_migration_demo(project_root: Path, cfg: Config, auto_approve: bool = False) -> dict:
    """Run the full migration demo. Returns a report dict."""
    fixture = project_root / "demo" / "fixtures" / "ssvc-before" / "scripts" / "agent.py"
    workdir = project_root / "demo" / "fixtures" / "ssvc-after"
    target = workdir / "scripts" / "agent.py"
    test_path = project_root / "demo" / "tests" / "test_ssvc_report_date.py"
    steps: list[dict] = []

    # 1. Intake — messy report in, structured fields out (SIE extraction).
    report_text = (
        "DeprecationWarning: datetime.utcnow() is deprecated in "
        f"{fixture} line 192: \"report_date\": datetime.utcnow().isoformat() — "
        "use timezone-aware datetime.now(timezone.utc) instead."
    )
    fields = extract_issue(report_text, cfg)
    steps.append({"step": "extract", "result": fields})

    # 2. Triage — route it (SIE classification).
    route = classify_issue(fields, cfg)
    steps.append({"step": "classify", "result": route})
    if route["route"] != "migration":
        return {"demo": "migration", "status": "routed-elsewhere",
                "route": route, "steps": steps}

    # 3. BEFORE — proof that it is broken now.
    shutil.rmtree(workdir, ignore_errors=True)
    (workdir / "scripts").mkdir(parents=True)
    shutil.copy(fixture, target)
    before_hits = scan_deprecations(target)
    before_tests = run_tests(test_path, project_root, agent_path=target)
    steps.append({"step": "before", "utcnow_hits": before_hits,
                  "tests": before_tests})

    # 4. Propose the patch, guardrails check it, human reviews.
    patch = make_patch(target.read_text())
    diff = "\n".join(
        f"- {a}\n+ {b}" for a, b in
        [("from datetime import datetime", "from datetime import datetime, timezone"),
         ('"report_date": datetime.utcnow().isoformat(),',
          '"report_date": datetime.now(timezone.utc).isoformat(),')]
    )
    verdict = guard_patch(diff, [f"demo/fixtures/ssvc-after/scripts/agent.py"], cfg)
    steps.append({"step": "guardrails", "result": verdict})
    if verdict["verdict"] != "approve":
        return {"demo": "migration", "status": "held-by-guardrails",
                "verdict": verdict, "steps": steps}
    if not auto_approve:
        print("\n[HUMAN GATE] Proposed patch:\n" + diff)
        answer = input("Apply this patch? [y/N] ").strip().lower()
        if answer != "y":
            return {"demo": "migration", "status": "held-by-human",
                    "steps": steps}
    steps.append({"step": "human-gate", "result": "approved"})

    # 5. Apply + AFTER — same tests, now passing.
    target.write_text(patch)
    after_hits = scan_deprecations(target)
    after_tests = run_tests(test_path, project_root, agent_path=target)
    steps.append({"step": "after", "utcnow_hits": after_hits,
                  "tests": after_tests})

    status = "passed" if after_tests["passed"] and not after_hits else "failed"
    return {"demo": "migration", "status": status,
            "before": {"utcnow_hits": len(before_hits), "tests_passed": before_tests["passed"]},
            "after": {"utcnow_hits": len(after_hits), "tests_passed": after_tests["passed"]},
            "steps": steps}
