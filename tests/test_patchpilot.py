"""PatchPilot's own tests — SIE off by default, so everything here
runs with no credentials and no network (except the SRE health check,
which is tested with a stubbed URL fetch)."""

from pathlib import Path

import pytest

from patchpilot.capabilities import classify_issue, extract_issue, guard_patch
from patchpilot.config import Config, load_config
from patchpilot.migrate import make_patch, scan_deprecations


@pytest.fixture()
def cfg():
    return Config(sie_enabled=False)


def test_config_defaults_to_sie_off():
    assert load_config().sie_enabled is False
    assert load_config().sie_ready is False


def test_extract_deprecation_local(cfg):
    fields = extract_issue(
        "DeprecationWarning in skills/agent.py:192 — datetime.utcnow() is deprecated", cfg)
    assert fields["source"] == "local"
    assert fields["kind"] == "deprecation"
    assert fields["symbol"] == "datetime.utcnow"
    assert fields["line"] == 192


def test_extract_outage_local(cfg):
    fields = extract_issue(
        "ALERT: vendorapay onrender.com returns HTTP 503 Service Unavailable", cfg)
    assert fields["kind"] == "outage"
    assert fields["severity"] == "high"
    assert fields["error"] == "503"


def test_classify_routes_migration_and_incident(cfg):
    assert classify_issue({"kind": "deprecation", "severity": "medium"}, cfg)["route"] == "migration"
    assert classify_issue({"kind": "outage", "severity": "high"}, cfg)["route"] == "incident"
    assert classify_issue({"kind": "other", "severity": "low"}, cfg)["route"] == "needs-human"


def test_guardrail_blocks_deletion_and_out_of_scope(cfg):
    bad = guard_patch("rm -rf /tmp/x", ["etc/passwd"], cfg)
    assert bad["verdict"] == "needs-human"
    assert any("out-of-scope" in r for r in bad["reasons"])
    assert any("rm -rf" in r for r in bad["reasons"])


def test_guardrail_blocks_credential_change(cfg):
    bad = guard_patch("rotate the api_key in config", ["demo/fixtures/ssvc-after/scripts/agent.py"], cfg)
    assert bad["verdict"] == "needs-human"


def test_guardrail_approves_the_migration_patch(cfg):
    diff = (
        "- from datetime import datetime\n"
        "+ from datetime import datetime, timezone\n"
        '- "report_date": datetime.utcnow().isoformat(),\n'
        '+ "report_date": datetime.now(timezone.utc).isoformat(),'
    )
    good = guard_patch(diff, ["demo/fixtures/ssvc-after/scripts/agent.py"], cfg)
    assert good["verdict"] == "approve", good["reasons"]


def test_make_patch_replaces_utcnow_and_import():
    src = (
        "from datetime import datetime\n\n"
        'x = {"report_date": datetime.utcnow().isoformat()}\n'
    )
    patched = make_patch(src)
    assert "utcnow" not in patched
    assert "from datetime import datetime, timezone" in patched
    assert "datetime.now(timezone.utc).isoformat()" in patched
    # Minimal patch: same line count, blank lines preserved.
    assert patched.count("\n") == src.count("\n")


def test_scan_deprecations_finds_line_192():
    fixture = (Path(__file__).resolve().parent.parent
               / "demo" / "fixtures" / "ssvc-before" / "scripts" / "agent.py")
    hits = scan_deprecations(fixture)
    assert len(hits) == 1
    assert hits[0]["line"] == 192
