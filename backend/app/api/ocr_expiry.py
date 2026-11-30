"""OCR for expiry dates: read a label photo, suggest dates, let the user confirm before saving."""
import calendar
import io
import logging
import os
import re
import shutil
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import ExpiryRecord, InventoryItem

log = logging.getLogger("freshscan")
router = APIRouter(prefix="/api/ocr", tags=["ocr"])

MAX_BYTES = 8_000_000
MAX_PIXELS = 40_000_000

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

P_D_MON_Y = re.compile(r"(?<!\d)(\d{1,2})[\s\-./]*([A-Za-z]{3,9})[\s\-./,]*(\d{4}|\d{2})(?!\d)")
P_D_M_Y = re.compile(r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{4}|\d{2})(?!\d)")
P_Y_M_D = re.compile(r"(?<!\d)(\d{4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})(?!\d)")
P_MON_Y = re.compile(r"(?<![A-Za-z\d])([A-Za-z]{3,9})[\s\-./,]*(\d{4}|\d{2})(?!\d)")
P_M_Y = re.compile(r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{4})(?!\d)")

EXPIRY_WORDS = re.compile(r"\bexp|best\s*before|use\s*by|use\s*before|\bbb\b|\bbbe\b|expiry|expires", re.I)
MFG_WORDS = re.compile(r"mfg|mfd|manufactur|\bprod|packed|\bpkd|\bmade\b", re.I)


def _year(s: str) -> Optional[int]:
    y = int(s)
    if len(s) == 2:
        y += 2000
    return y if 2000 <= y <= 2100 else None


def _month_end(y: int, m: int) -> Optional[date]:
    if not 1 <= m <= 12:
        return None
    return date(y, m, calendar.monthrange(y, m)[1])


def _safe_date(y: int, m: int, d: int) -> Optional[date]:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse_dates(text: str, today: Optional[date] = None) -> list:
    """Return candidate dates found in OCR text, best guess first."""
    today = today or date.today()
    found = []
    used = []

    def free(span):
        return all(span[1] <= u[0] or span[0] >= u[1] for u in used)

    def add(m, d):
        if d is None or not free(m.span()):
            return
        used.append(m.span())
        before = text[max(0, m.start() - 25):m.start()]
        score = 0
        kind = "unknown"
        last_exp = max((x.end() for x in EXPIRY_WORDS.finditer(before)), default=-1)
        last_mfg = max((x.end() for x in MFG_WORDS.finditer(before)), default=-1)
        if last_exp > last_mfg:
            score += 3
            kind = "expiry"
        elif last_mfg > last_exp:
            score -= 3
            kind = "manufacture"
        if d >= today:
            score += 1
        else:
            score -= 1
        if (d - today).days > 3650:
            score -= 2
        conf = round(min(0.95, max(0.2, 0.45 + 0.1 * score)), 2)
        found.append({"date": d.isoformat(), "raw": m.group(0).strip(), "score": score,
                      "kind": kind, "confidence": conf})

    for m in P_D_MON_Y.finditer(text):
        mon = MONTHS.get(m.group(2).lower())
        y = _year(m.group(3))
        if mon and y:
            add(m, _safe_date(y, mon, int(m.group(1))))
    for m in P_Y_M_D.finditer(text):
        add(m, _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in P_D_M_Y.finditer(text):
        a, b, y = int(m.group(1)), int(m.group(2)), _year(m.group(3))
        if y:
            if b > 12 and a <= 12:
                a, b = b, a
            add(m, _safe_date(y, b, a))
    for m in P_MON_Y.finditer(text):
        mon = MONTHS.get(m.group(1).lower())
        y = _year(m.group(2))
        if mon and y:
            add(m, _month_end(y, mon))
    for m in P_M_Y.finditer(text):
        y = _year(m.group(2))
        if y:
            add(m, _month_end(y, int(m.group(1))))

    found.sort(key=lambda c: (c["score"], c["date"]), reverse=True)
    out, seen = [], set()
    for c in found:
        if c["date"] not in seen:
            seen.add(c["date"])
            out.append(c)
    return out[:6]


def find_tesseract() -> Optional[str]:
    env = os.environ.get("TESSERACT_CMD")
    if env and os.path.exists(env):
        return env
    w = shutil.which("tesseract")
    if w:
        return w
    for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
              r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
        if os.path.exists(p):
            return p
    return None


def _variants(img):
    from PIL import Image, ImageOps
    resample = getattr(Image, "Resampling", Image).LANCZOS
    g = ImageOps.grayscale(ImageOps.exif_transpose(img))
    w, h = g.size
    if w < 1600:
        k = 1600 / w
        g = g.resize((int(w * k), int(h * k)), resample)
    elif w > 2400:
        k = 2400 / w
        g = g.resize((int(w * k), int(h * k)), resample)
    a = ImageOps.autocontrast(g)
    return [a, a.point(lambda p: 255 if p > 140 else 0), ImageOps.invert(a)]


def read_text(raw: bytes, tess_path: str) -> str:
    from PIL import Image
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = tess_path
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        probe = Image.open(io.BytesIO(raw))
        probe.verify()
        img = Image.open(io.BytesIO(raw))
        if img.format not in ("JPEG", "PNG", "WEBP", "BMP"):
            raise ValueError("Use a JPG, PNG or WEBP photo")
        img.load()
    except ValueError:
        raise
    except Exception:
        raise ValueError("This file is not a readable image")
    parts = []
    for n, v in enumerate(_variants(img)):
        parts.append(pytesseract.image_to_string(v, config="--psm 6", timeout=20))
        if n == 0:
            parts.append(pytesseract.image_to_string(v, config="--psm 11", timeout=20))
    return "\n".join(parts)


class ApplyBody(BaseModel):
    item_id: int
    expiry_date: date
    confidence: Optional[float] = None


def apply_expiry(db: Session, item_id: int, expiry: date, confidence: Optional[float]) -> dict:
    item = db.get(InventoryItem, item_id)
    if item is None:
        raise HTTPException(404, "Inventory item not found")
    item.expiry_date = expiry
    db.add(ExpiryRecord(item_id=item.id, expiry_date=expiry, source="ocr", confidence=confidence,
                        verified=True, is_demo=False))
    db.commit()
    return {"ok": True, "item_id": item.id, "expiry_date": expiry.isoformat()}


@router.get("/status")
def status():
    path = find_tesseract()
    try:
        import pytesseract  # noqa: F401
        lib = True
    except ImportError:
        lib = False
    ok = bool(path) and lib
    hint = "Ready" if ok else (
        "Install Tesseract (winget install -e --id UB-Mannheim.TesseractOCR)" if not path
        else "Run: pip install pytesseract")
    return {"available": ok, "path": path, "hint": hint}


@router.post("/expiry-date")
async def expiry_from_photo(file: UploadFile = File(...)):
    path = find_tesseract()
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        raise HTTPException(503, "pytesseract is not installed")
    if not path:
        raise HTTPException(503, "Tesseract OCR is not installed")
    raw = await file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Photo too large (max 8 MB)")
    try:
        text = read_text(raw, path)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        log.exception("OCR failed: %s", exc)
        raise HTTPException(500, "OCR failed. Try a clearer, closer photo.")
    cands = parse_dates(text)
    return {"text": text.strip()[:600], "candidates": cands, "best": cands[0] if cands else None}


@router.post("/apply")
def apply(body: ApplyBody, db: Session = Depends(get_db)):
    return apply_expiry(db, body.item_id, body.expiry_date, body.confidence)