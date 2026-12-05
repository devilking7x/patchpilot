# PatchPilot — Build Status (Day 1, 5 Dec 2026)

Track 2, Option B. Project dir: `~/workspace/patchpilot/`.

## What works (verified 5 Dec, SIE OFF / local fallback)

- **Migration demo end-to-end — PASSED.** `python -m patchpilot.demo migration --auto-approve`
  - BEFORE: 1 `utcnow` hit, demo tests 2 failed. AFTER: 0 hits, 2 passed.
  - Diff is exactly 2 lines (import + `report_date` line). A regex bug
    that ate a blank line was found and fixed (line-count regression test added).
- **SRE demo end-to-end — PASSED.** `python -m patchpilot.demo sre --auto-approve`
  - Extract (outage/503/Vendora) → classify (incident/high) → top diagnosis
    "Render service suspended — resume the service" → guardrails approve →
    human gate → live health check **200 OK in 1.15s** (last full run).
  - One earlier run got "Remote end closed connection" from the sandbox
    network; the demo reports that honestly as `unverified`, never fakes a 200.
- **Tests: 11/11 green** (`tests/` 9 + `demo/tests/` 2) via
  `~/workspace/.dbh-venv/bin/python -m pytest tests/ demo/tests/ -q`.
- **SIE wiring is real, not mocked:** `sie_sdk` SIEClient surface taken from
  the official SIE repo README + Serverless quickstart (verified 5 Dec):
  `client.extract` with `knowledgator/gliformer-base-v1` (extraction),
  `gliclass-large-v3` (classification), `qwen3guard-gen-4b` (guardrails),
  `client.score` with `cross-encoder/ms-marco-MiniLM-L-6-v2` (reranking).
  All behind `sie.enabled` + `SIE_API_KEY`; local fallbacks run without
  credentials and every result is labelled `source: local` vs `sie:<model>`.

## What is stubbed / not yet live

- **SIE live calls — NOT yet run.** Needs the user's console signup + key.
  After the key exists: `export SIE_API_KEY=<key> PATCHPILOT_SIE=1` +
  `pip install sie-sdk`, re-run demos, confirm `source: sie:<model>`.
- **Demo video (2–3 min) — not recorded.** Planned 6 Dec.
- **Public repo — not pushed.** Parent to push `~/workspace/patchpilot/`
  to GitHub (suggested: `devilking7x/patchpilot`, public) before submission.
- **Submission form link — NOT FOUND.** Not in the PS doc, not in any mail.
  Watch Luma event page / WhatsApp group; if no link by 6 Dec, ask in the
  event channel (organiser contact: Ashmita Goyal, LinkedIn connected).

## User's clicks (tap-by-tap list in the parent's report)

1. **SIE signup — console.superlinked.com** (mandatory; $20 credits, US key,
   copy the key once — it is shown only once).
2. **Kiro RSVP form — LINK NOT FOUND in any email** (checked both Gmail
   accounts, all Geek Room mails, all-mail "RSVP OR Kiro" search). The PS doc
   says the form was "shared after 3 Dec, open till 5 Dec" but no link ever
   arrived by mail. Most likely shared in the WhatsApp group (linked on the
   Luma page) or Luma announcements — check there TODAY (last day).
   Fallback: the 3 Dec mail says "Details on claiming them will be shared
   soon" — the credits may simply not be claimable yet; do not chase a form
   that was never sent.
