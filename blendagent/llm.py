"""Thin wrapper around the Groq chat API.

Model names:
  dev   -> openai/gpt-oss-20b   (fast, cheap, used while developing)
  final -> openai/gpt-oss-120b  (used for the final benchmark)

Free-tier notes (learned the hard way):
  - Groq counts input + max_tokens against the tokens-per-minute limit
    (8000 TPM for gpt-oss-20b), so max_tokens must stay well below that.
  - gpt-oss is a reasoning model: hidden reasoning tokens share max_tokens with
    the answer. With high effort the answer can come back empty or cut off, so we
    use reasoning_effort="low".
"""

from __future__ import annotations

import os
import time

from dotenv import load_dotenv
from groq import APIConnectionError, Groq, InternalServerError, RateLimitError

load_dotenv()

DEV_MODEL = "openai/gpt-oss-20b"
FINAL_MODEL = "openai/gpt-oss-120b"

TPM_LIMIT = int(os.environ.get("GROQ_TPM_LIMIT", 7800))

_client: Groq | None = None

# Running token count of all Groq calls in this process (reported per test).
USAGE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def _count(resp) -> None:
    u = getattr(resp, "usage", None)
    USAGE["calls"] += 1
    for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
        USAGE[k] += getattr(u, k, 0) or 0


def reset_usage() -> None:
    for k in USAGE:
        USAGE[k] = 0


def get_client() -> Groq:
    global _client
    if _client is None:
        key = os.environ.get("GROQ_API_KEY")
        if not key or key.startswith("your_"):
            raise RuntimeError("GROQ_API_KEY missing. Put it in the .env file (see .env.example).")
        _client = Groq(api_key=key, max_retries=0)
    return _client


def chat(messages: list[dict], model: str = DEV_MODEL, temperature: float = 0.2,
         max_tokens: int = 5000, reasoning_effort: str = "low", retries: int = 4) -> str:
    """Send chat messages, return the assistant's text. Waits and retries on rate limits."""
    # Free tier counts input + max_tokens against 8000 TPM: shrink the answer budget for long prompts
    # (rough estimate: 4 characters per token).
    est_input = sum(len(m["content"]) for m in messages) // 4 + 50
    max_tokens = max(1500, min(max_tokens, TPM_LIMIT - est_input))
    for attempt in range(retries + 1):
        try:
            resp = get_client().chat.completions.create(
                model=model, messages=messages, temperature=temperature,
                max_tokens=max_tokens, reasoning_effort=reasoning_effort,
            )
            _count(resp)
            return resp.choices[0].message.content or ""
        except RateLimitError as e:
            if attempt == retries:
                raise
            wait = float(e.response.headers.get("retry-after", 20)) + 1
            print(f"  (Groq rate limit, waiting {wait:.0f}s)", flush=True)
            time.sleep(wait)
        except (APIConnectionError, InternalServerError):   # dropped connection / 5xx: retry, do not lose the run
            if attempt == retries:
                raise
            print("  (Groq connection problem, retrying in 15s)", flush=True)
            time.sleep(15)
    return ""


def chat_tools(messages: list[dict], tools: list[dict], model: str = DEV_MODEL, temperature: float = 0.2,
               max_tokens: int = 4000, reasoning_effort: str = "low", retries: int = 4):
    """One native tool-calling turn. Returns the assistant message (with .tool_calls / .content)."""
    est_input = (sum(len(m["content"]) for m in messages) + len(str(tools))) // 4 + 50
    max_tokens = max(1500, min(max_tokens, TPM_LIMIT - est_input))
    for attempt in range(retries + 1):
        try:
            resp = get_client().chat.completions.create(
                model=model, messages=messages, tools=tools, tool_choice="required",
                temperature=temperature, max_tokens=max_tokens, reasoning_effort=reasoning_effort,
            )
            _count(resp)
            return resp.choices[0].message
        except RateLimitError as e:
            if attempt == retries:
                raise
            wait = float(e.response.headers.get("retry-after", 20)) + 1
            print(f"  (Groq rate limit, waiting {wait:.0f}s)", flush=True)
            time.sleep(wait)
        except (APIConnectionError, InternalServerError):   # dropped connection / 5xx: retry, do not lose the run
            if attempt == retries:
                raise
            print("  (Groq connection problem, retrying in 15s)", flush=True)
            time.sleep(15)
    return None
