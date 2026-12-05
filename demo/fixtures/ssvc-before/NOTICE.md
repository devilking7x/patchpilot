# Fixture provenance

`scripts/agent.py` is a verbatim copy of one file from the
mukul975/Anthropic-Cybersecurity-Skills library:

- Source: https://github.com/mukul975/Anthropic-Cybersecurity-Skills
- File: `skills/triaging-vulnerabilities-with-ssvc-framework/scripts/agent.py`
- License: Apache-2.0 (copy in `LICENSE` next to this file)
- Why this file: it is the demo target for the PatchPilot migration
  demo — it contains one `datetime.utcnow()` call (line 192) out of
  the 812 `utcnow()` calls across that library's Python files.

The copy is used ONLY as demo input. PatchPilot never modifies the
upstream library; the migration runs on this vendored copy inside
`demo/fixtures/ssvc-after/`, and the before/after diff is shown in
the demo.
