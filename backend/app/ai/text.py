"""Optional Gemini text generation (REST). Data sent to Google only when the user opts in."""
from __future__ import annotations

import logging

import httpx

from app.ai.gemini import GeminiError, configured
from app.core.config import settings

log = logging.getLogger("freshscan.gemini.text")


def generate(prompt: str, system: str = "", max_tokens: int = 2048) -> str:
    if not configured():
        raise GeminiError("GEMINI_API_KEY is not set in backend\\.env")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": max_tokens}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        r = httpx.post(url, json=body, headers={"x-goog-api-key": settings.gemini_api_key}, timeout=60)
    except httpx.HTTPError:
        raise GeminiError("could not reach the Gemini API (check your internet connection)")
    if r.status_code != 200:
        log.warning("Gemini HTTP %s", r.status_code)
        msg = {400: "request rejected (check GEMINI_API_KEY and GEMINI_MODEL)", 401: "API key rejected",
               403: "API key rejected or not allowed", 404: "model not found (set GEMINI_MODEL in backend\\.env)",
               429: "rate limit or quota reached, try again later"}.get(r.status_code, f"API error {r.status_code}")
        raise GeminiError(msg)
    try:
        cands = r.json().get("candidates") or []
    except ValueError:
        raise GeminiError("unreadable response")
    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise GeminiError("no answer returned (the request may have been blocked)")
    return text