"""Versioned prompts. Bump the version when the text changes (see steering: ai-pipeline)."""

from importlib.resources import files

CRITERIA_VERSION = "criteria_v1"
PARSE_SCORE_VERSION = "parse_score_v1"


def load(name: str) -> str:
    return (files(__package__) / f"{name}.md").read_text(encoding="utf-8")
