"""
gemini_client.py — Thin wrapper around the Gemini API.

If a valid GEMINI_API_KEY is present, the multi-agent system uses real
Gemini reasoning.  Otherwise, the system falls back to deterministic
rule-based logic so the simulation always runs (offline / demo mode).

Set your key in `.env`:
    GEMINI_API_KEY=AIza...
"""

import os
import json
import re
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

_client = None
_available = None


def gemini_available() -> bool:
    """True if a plausible API key is configured and the SDK imported."""
    global _available
    if _available is not None:
        return _available
    if not GEMINI_API_KEY or "your_gemini_api_key_here" in GEMINI_API_KEY:
        _available = False
        return False
    try:
        import google.generativeai as genai  # type: ignore
        genai.configure(api_key=GEMINI_API_KEY)
        global _client
        _client = genai.GenerativeModel(MODEL_NAME)
        _available = True
    except Exception:
        _available = False
    return _available


def ask_gemini(prompt: str, system_instruction: str = "") -> str:
    """Send a prompt to Gemini, returning its plain-text answer.

    Returns empty string on any failure so callers can fall back to rules.
    """
    if not gemini_available():
        return ""
    try:
        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
        response = _client.generate_content(full_prompt)
        return (response.text or "").strip()
    except Exception as e:
        print(f"    [gemini error: {e}]")
        return ""


def ask_gemini_json(prompt: str, system_instruction: str = "") -> dict:
    """Ask Gemini and parse a JSON object out of the reply.

    Returns {} on failure so callers can fall back to rules.
    """
    text = ask_gemini(prompt, system_instruction)
    if not text:
        return {}
    # strip markdown code fences if present
    text = re.sub(r"```(?:json)?", "", text).strip()
    # grab the first {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
