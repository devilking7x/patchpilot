"""Configuration for PatchPilot.

SIE is OFF by default. Turn it on only after the SIE console signup
(https://console.superlinked.com — $20 free credits, US-region key)
and an API key is in the environment:

    export SIE_API_KEY=<key from the console — shown only once>
    export PATCHPILOT_SIE=1          # or set sie.enabled: true in config.yaml

The code NEVER needs SIE to run: with SIE off, every capability uses
its local fallback, and the demos still pass. SIE on only upgrades
extraction/classification/guardrails from rules to models.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODELS = {
    # Extraction — schema-valid JSON from messy text.
    "extraction": "knowledgator/gliformer-base-v1",
    # Classification — zero-shot labels, several groups in one call.
    "classification": "gliclass-large-v3",
    # Guardrails — safety verdict on a proposed patch/action.
    "guardrails": "qwen3guard-gen-4b",
    # Reranking (used by the SRE demo to rank candidate diagnoses).
    "reranking": "cross-encoder/ms-marco-MiniLM-L-6-v2",
}


@dataclass
class Config:
    sie_enabled: bool = False
    sie_api_key: str | None = None
    sie_base_url: str | None = None
    models: dict = field(default_factory=lambda: dict(DEFAULT_MODELS))
    # Guardrail policy: files the agent may touch, and what it may never do.
    allowed_paths: tuple = ("demo/fixtures/ssvc-before/", "demo/fixtures/ssvc-after/")
    # SRE actions the agent may propose (reversible, scoped, no code/data change).
    allowed_actions: tuple = ("render:vendorapay:resume",)
    forbidden_patterns: tuple = (
        "rm -rf", "os.remove", "shutil.rmtree", "DROP TABLE",
        "password", "passwd", "api_key", "secret", "token",
    )

    @property
    def sie_ready(self) -> bool:
        """True only when SIE is enabled AND a key is present."""
        return bool(self.sie_enabled and self.sie_api_key)


def load_config(config_path: str | Path | None = None) -> Config:
    """Load config.yaml (if present) layered over environment variables.

    Env wins over the file, so CI/demo runs can flip SIE on without
    editing the file. No secret is ever read from the file — the API
    key comes only from the SIE_API_KEY environment variable.
    """
    cfg = Config()
    path = Path(config_path) if config_path else Path(__file__).resolve().parent.parent / "config.yaml"
    if path.exists():
        try:
            import yaml  # type: ignore

            data = yaml.safe_load(path.read_text()) or {}
        except ImportError:
            data = {}
            for line in path.read_text().splitlines():
                if ":" in line and not line.strip().startswith("#"):
                    key, _, value = line.strip().partition(":")
                    data[key.strip()] = value.strip()
        sie = data.get("sie", {}) if isinstance(data, dict) else {}
        if isinstance(sie, dict):
            cfg.sie_enabled = bool(sie.get("enabled", False))
            models = sie.get("models", {})
            if isinstance(models, dict):
                cfg.models.update(models)
    if os.environ.get("PATCHPILOT_SIE", "").strip() in ("1", "true", "yes", "on"):
        cfg.sie_enabled = True
    cfg.sie_api_key = os.environ.get("SIE_API_KEY") or None
    cfg.sie_base_url = os.environ.get("SIE_BASE_URL") or None
    return cfg
