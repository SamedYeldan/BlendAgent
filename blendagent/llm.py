"""Thin wrapper around the Groq chat API.

Model names:
  dev   -> openai/gpt-oss-20b   (fast, cheap, used while developing)
  final -> openai/gpt-oss-120b  (used for the final benchmark)
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DEV_MODEL = "openai/gpt-oss-20b"
FINAL_MODEL = "openai/gpt-oss-120b"

_client: Groq | None = None


def get_client() -> Groq:
    global _client
    if _client is None:
        key = os.environ.get("GROQ_API_KEY")
        if not key or key.startswith("your_"):
            raise RuntimeError("GROQ_API_KEY missing. Put it in the .env file (see .env.example).")
        _client = Groq(api_key=key)
    return _client


def chat(messages: list[dict], model: str = DEV_MODEL, temperature: float = 0.2,
         max_tokens: int = 4096) -> str:
    """Send chat messages, return the assistant's text."""
    resp = get_client().chat.completions.create(
        model=model, messages=messages, temperature=temperature, max_tokens=max_tokens,
    )
    return resp.choices[0].message.content or ""
