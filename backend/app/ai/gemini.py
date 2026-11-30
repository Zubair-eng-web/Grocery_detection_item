"""Optional Gemini vision detector (REST, no extra dependency). The image is sent to Google, so it is opt-in per scan."""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import List

import httpx

from app.core.config import settings
from app.database.seed import CATEGORIES
from app.detection.detector import Det

log = logging.getLogger("freshscan.gemini")
CATS = {c.lower(): c for c in CATEGORIES}


class GeminiError(RuntimeError):
    pass


def configured() -> bool:
    return bool(settings.gemini_api_key)


def _prompt() -> str:
    return (
        "You are a grocery inventory assistant. Look at the image and list EVERY individual food or grocery item "
        "you can see, one entry per physical object (for example 12 apples means 12 entries). Use simple singular "
        "common English names such as Apple, Tomato, Milk Carton, Rice Bag. Do not guess brands you cannot read. "
        "Ignore people, hands, furniture and non-grocery objects. 'category' must be exactly one of: "
        + ", ".join(CATEGORIES) + ". Return JSON only in this form: "
        '{"items":[{"name":"Apple","category":"Fruits","box_2d":[ymin,xmin,ymax,xmax]}]} '
        "with box_2d coordinates normalised to 0-1000."
    )


def _extract(text: str) -> list:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(t)
        items = data.get("items") if isinstance(data, dict) else data
        if isinstance(items, list):
            return [i for i in items if isinstance(i, dict)]
    except ValueError:
        pass
    out = []  # truncated or messy output: salvage complete objects
    for m in re.finditer(r"\{[^{}]*\}", t):
        try:
            o = json.loads(m.group(0))
        except ValueError:
            continue
        if isinstance(o, dict) and "box_2d" in o:
            out.append(o)
    return out


def parse_items(text: str, width: int, height: int) -> List[Det]:
    out: List[Det] = []
    for it in _extract(text)[:300]:
        name = " ".join(str(it.get("name", "")).split())[:60]
        box = it.get("box_2d")
        if len(name) < 2 or not isinstance(box, list) or len(box) != 4:
            continue
        try:
            ymin, xmin, ymax, xmax = [min(1000.0, max(0.0, float(v))) for v in box]
        except (TypeError, ValueError):
            continue
        if ymax <= ymin or xmax <= xmin:
            continue
        cat = CATS.get(str(it.get("category", "")).strip().lower(), "Other Products")
        out.append(Det(name[:1].upper() + name[1:], "gemini", cat, None,
                       (xmin / 1000 * width, ymin / 1000 * height, xmax / 1000 * width, ymax / 1000 * height)))
    return out


def detect_items(jpeg: bytes, width: int, height: int) -> List[Det]:
    if not configured():
        raise GeminiError("GEMINI_API_KEY is not set in backend\\.env")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": _prompt()},
                                {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 16384},
    }
    try:
        r = httpx.post(url, json=body, headers={"x-goog-api-key": settings.gemini_api_key}, timeout=90)
    except httpx.HTTPError:
        raise GeminiError("could not reach the Gemini API (check your internet connection)")
    if r.status_code != 200:
        log.warning("Gemini HTTP %s", r.status_code)
        msg = {400: "request rejected (check GEMINI_API_KEY and GEMINI_MODEL)",
               401: "API key rejected", 403: "API key rejected or not allowed",
               404: "model not found (set GEMINI_MODEL in backend\\.env to a current vision model)",
               429: "rate limit or quota reached, try again later"}.get(r.status_code, f"API error {r.status_code}")
        raise GeminiError(msg)
    try:
        cands = r.json().get("candidates") or []
    except ValueError:
        raise GeminiError("unreadable response")
    if not cands:
        raise GeminiError("no result returned (the image may have been blocked)")
    parts = (cands[0].get("content") or {}).get("parts") or []
    return parse_items("".join(p.get("text", "") for p in parts), width, height)