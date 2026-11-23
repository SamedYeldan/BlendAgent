"""Self-correcting Coder only (no Planner, no Critic).

Kept as a thin wrapper around the full pipeline graph so there is one implementation.
"""

from __future__ import annotations

from blendagent.agents.pipeline import run_pipeline
from blendagent.llm import DEV_MODEL


def run_coder(prompt: str, model: str = DEV_MODEL, max_attempts: int = 3,
              initial_code: str | None = None) -> dict:
    """Write -> execute -> validate loop, up to max_attempts code generations.

    initial_code: optional script to use as attempt 1 instead of asking the LLM
    (used to test the repair loop on a known-broken script).
    """
    return run_pipeline(prompt, model, use_planner=False, use_critic=False, use_rag=False,
                        max_code_attempts=max_attempts, initial_code=initial_code, method="coder")
