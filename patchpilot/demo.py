"""PatchPilot demo runner — prints a step-by-step transcript.

Usage (from the repo root):
    python -m patchpilot.demo migration [--auto-approve]
    python -m patchpilot.demo sre [--auto-approve]
    python -m patchpilot.demo all [--auto-approve]

--auto-approve skips the human-gate prompt (for the recorded demo
video, where the gate is shown on screen and approved there). Without
it, the run stops and asks a human before any change — that pause IS
the point of the demo.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .migrate import run_migration_demo
from .sre import run_sre_demo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="patchpilot.demo")
    parser.add_argument("demo", choices=["migration", "sre", "all"])
    parser.add_argument("--auto-approve", action="store_true",
                        help="approve the human gate without prompting")
    parser.add_argument("--config", default=None)
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parent.parent
    cfg = load_config(args.config)
    print(f"PatchPilot demo — SIE {'ON' if cfg.sie_ready else 'OFF (local fallback)'}")
    if cfg.sie_ready:
        print(f"  models: {cfg.models}")

    reports = []
    if args.demo in ("migration", "all"):
        print("\n=== Demo 1: code migration (utcnow -> timezone-aware) ===")
        reports.append(run_migration_demo(root, cfg, args.auto_approve))
    if args.demo in ("sre", "all"):
        print("\n=== Demo 2: SRE incident (Vendora 503) ===")
        reports.append(run_sre_demo(root, cfg, args.auto_approve))

    print("\n=== Reports ===")
    for rep in reports:
        print(json.dumps({k: v for k, v in rep.items() if k != "steps"}, indent=2))
        for step in rep.get("steps", []):
            print(f"  [{step['step']}] {json.dumps(step.get('result', step.get('tests', step.get('ranked', ''))))[:300]}")
    ok = all(r.get("status") in ("passed",) for r in reports)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
