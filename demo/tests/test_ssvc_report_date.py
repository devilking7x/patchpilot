"""Demo tests for the SSVC migration: same tests run BEFORE and AFTER.

The agent path under test comes from PATCHPILOT_AGENT_PATH (set by
the migration runner to the before-copy, then the after-copy).
Default: the after-copy, so `pytest demo/tests/` alone checks the
migrated file.

BEFORE the patch these fail:
  - test_report_date_is_timezone_aware: report_date is naive
    (datetime.utcnow() has no tzinfo) — and the source still
    contains datetime.utcnow().
AFTER the patch they pass: report_date ends with +00:00 and no
utcnow() remains in the source.
"""

import importlib.util
import json
import os
import sys
from pathlib import Path


def load_agent():
    path = Path(os.environ.get(
        "PATCHPILOT_AGENT_PATH",
        Path(__file__).resolve().parent.parent
        / "fixtures" / "ssvc-after" / "scripts" / "agent.py",
    ))
    assert path.exists(), f"agent file missing: {path}"
    spec = importlib.util.spec_from_file_location("ssvc_agent_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, path


def test_no_utcnow_in_source():
    _, path = load_agent()
    assert "utcnow" not in path.read_text(), "datetime.utcnow() still present"


def test_report_date_is_timezone_aware(tmp_path):
    agent, _ = load_agent()
    triage = agent.SSVCTriageAgent(output_dir=str(tmp_path))
    triage.results = [{
        "cve_id": "CVE-2021-44228", "decision": "Act",
        "exploitation": "active", "impact": "total",
        "automatability": "yes", "mission_prevalence": "essential",
    }]
    report = triage.generate_report()
    date_str = report["report_date"]
    # Timezone-aware ISO-8601 ends with an explicit offset (+00:00).
    assert date_str.endswith("+00:00"), f"report_date is naive: {date_str}"
    # The JSON file on disk carries the same value.
    saved = json.loads((tmp_path / "ssvc_triage_report.json").read_text())
    assert saved["report_date"] == date_str
