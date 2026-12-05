# PatchPilot — SIE agentic engineering agent

**Workflow:** A maintainer gets a bug report, a deprecation warning, or a
service alert — and today fixes it by hand: reading logs, editing code,
re-running tests, verifying by hand.
**Input:** Vulnerability or deprecation reports, pytest output, service
alerts + logs (text + JSON).
**Action:** The agent classifies the issue, proposes a scoped patch or
recovery action, runs the same tests before and after, and only applies
it after guardrails + human review.
**Proof:** Before/after test results, guardrail verdicts, and
post-recovery health checks — all shown in the demo.

Built for **Infer-a-Thon (Geek Room × Superlinked), Track 2: Agentic
Engineering**. Submission deadline 7 Dec 2026.

## Demos

1. **Code migration** — a real file from the
   mukul975/Anthropic-Cybersecurity-Skills library (812 `datetime.utcnow()`
   calls across the library; 1 in the demo file) migrated to timezone-aware
   `datetime.now(timezone.utc)`, with the same pytest suite run before
   (fails) and after (passes).
2. **SRE incident** — the real Vendora Render 503 of 30 Nov 2026: alert →
   diagnosis → proposed fix (resume service) → safety hold (guardrail +
   human gate) → post-recovery check (200 OK).

## SIE models used

SIE (Superlinked Inference Engine) does the real work behind three
capabilities. All calls go through `patchpilot/sie_client.py` and are
behind the `sie.enabled` flag — with SIE off, local fallbacks run so
the demos work with no credentials.

| Capability | SIE model | Where | Fallback when SIE is off |
|---|---|---|---|
| Extraction | `knowledgator/gliformer-base-v1` | `capabilities.extract_issue` | regex field extraction |
| Classification | `gliclass-large-v3` | `capabilities.classify_issue` | keyword routing rules |
| Guardrails | `qwen3guard-gen-4b` | `capabilities.guard_patch` | deterministic policy rules (always run) |
| Reranking | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `sre.rank_diagnoses` | keyword overlap ranking |

## Run it

```bash
pip install -r requirements.txt        # pytest only; sie-sdk optional
python -m pytest tests/ demo/tests/ -q # PatchPilot's own tests + demo tests
python -m patchpilot.demo migration --auto-approve
python -m patchpilot.demo sre --auto-approve
python -m patchpilot.demo all --auto-approve
```

Without `--auto-approve` the run stops at the human gate and asks
before any change — that pause is the point of the demo.

## Turn SIE on (after the console signup)

1. Sign up at https://console.superlinked.com (free, $20 credits).
   Copy the API key it shows after sign-up — the console shows a
   key's secret only once. **Use a US-region key** (EU keys cannot
   run inference yet).
2. `export SIE_API_KEY=<your key>` and `export PATCHPILOT_SIE=1`
   (or set `sie.enabled: true` in `config.yaml`).
3. `pip install sie-sdk` (needs Python 3.12+), then re-run the demos —
   the transcript now shows `source: sie:<model>` on each capability.

Self-hosted alternative (no console account):
`pip install "sie-server[local]" && sie-server serve`, then
`SIE_BASE_URL=http://localhost:8080`.

## What already exists

- **GitHub Copilot Autofix / Dependabot:** propose fixes, but don't run
  your tests before AND after in one run, and don't show a guardrail
  verdict + human gate in the same transcript.
- **PagerDuty runbooks:** scripted incident steps, but no extraction of
  messy alerts and no proof the fix worked beyond "alert cleared".
- **PatchPilot handles what they don't:** end-to-end proof (tests before
  and after + guardrail verdict + human gate in one run, on your repo,
  with SIE extraction of messy input).
- **What remains manual:** the final approve click, and any change the
  guardrail flags.

## Layout

- `patchpilot/` — the agent (config, SIE client, capabilities, demos)
- `demo/fixtures/ssvc-before/` — vendored SSVC agent.py (Apache-2.0,
  see NOTICE.md) + Vendora 503 alert/logs
- `demo/tests/` — the before/after pytest suite for the migration
- `tests/` — PatchPilot's own tests
