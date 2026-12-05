"""PatchPilot — SIE agentic engineering agent (Infer-a-Thon, Track 2).

An agent that does real engineering work end-to-end on a real codebase,
proves it with tests before/after, and stops for a human before any
risky change.

SIE (Superlinked Inference Engine) is used for three capabilities:
extraction, classification, and guardrails. All SIE calls go through
``patchpilot.sie_client`` and are behind the ``sie.enabled`` config flag:
with SIE off (the default) the agent runs on local fallbacks so the
demos work with no credentials at all.
"""

__version__ = "0.1.0"
