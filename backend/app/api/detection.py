import csv
import io
import logging
import shutil
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import date
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.ai import gemini
from app.core.config import settings
from app.database.session import get_db
from app.detection import detector as det
from app.detection import world as wd
from app.detection import clip_refine
from app.models import (DetectionResult, InventoryItem, InventoryTransaction, Notification, Product,
                        ProductCategory, ScanImage, ScanSession, UserSetting)
from app.schemas.detection import ManualDetection, ResultPatch, SaveRequest

router = APIRouter(prefix="/api/detection", tags=["detection"])
log = logging.getLogger("freshscan.detection")
SOURCES = {"upload", "webcam", "mobile_camera"}
MODES = {"yolo", "world", "gemini", "combined"}
NO_STORE = {"Cache-Control": "no-store"}

_hits: dict = defaultdict(deque)
_hits_lock = threading.Lock()


def rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _hits_lock:
        q = _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= settings.rate_limit_per_min:
            raise HTTPException(429, "Too many detection requests. Please wait a moment.")
        q.append(now)


def _root() -> Path:
    return Path(settings.upload_dir).resolve()


def _safe_path(rel: str) -> Path:
    root = _root()
    p = (root / rel).resolve()
    if root not in p.parents:
        raise HTTPException(404, "File not found")
    return p


def _need_cv() -> None:
    try:
        det.require_cv()
    except det.DetectorUnavailable as e:
        raise HTTPException(503, str(e))


def _check_mode(mode: str) -> None:
    if mode not in MODES:
        raise HTTPException(400, f"Invalid mode. Use one of {sorted(MODES)}")
    if mode == "gemini" and not gemini.configured():
        raise HTTPException(400, "Gemini is not configured. Add GEMINI_API_KEY to backend\\.env and restart the "
                                 "backend, or use Local YOLO mode.")


def _read_image(f: UploadFile):
    limit = settings.max_upload_mb * 1024 * 1024
    data = f.file.read(limit + 1)
    name = f.filename or "file"
    if len(data) > limit:
        raise HTTPException(413, f"{name} is larger than the {settings.max_upload_mb} MB limit")
    if not data:
        raise HTTPException(400, f"{name} is empty")
    if not det.looks_like_image(data):
        raise HTTPException(415, f"{name}: unsupported file type. Use JPG, PNG or WEBP images.")
    img = det.decode_image(data)
    if img is None:
        raise HTTPException(400, f"{name} could not be decoded as an image")
    if img.shape[0] * img.shape[1] > 40_000_000:
        raise HTTPException(413, f"{name} has too many pixels (max 40 megapixels)")
    return img


def _threshold(db: Session, override: Optional[float]) -> float:
    if override is not None:
        return min(max(float(override), 0.1), 0.95)
    row = db.query(UserSetting).filter_by(key="detection_threshold").first()
    try:
        return float(row.value) if row else 0.5
    except ValueError:
        return 0.5


def _same_item(a: str, b: str) -> bool:
    a, b = a.lower().strip(), b.lower().strip()
    return a == b or a in b or b in a


def _merge(base: list, extra: list) -> list:
    """Combine YOLO (base) and Gemini (extra) detections.
    Same object and same name: keep YOLO (it has a confidence). Same object but a different name: YOLO knows only
    a few COCO classes and often confuses fruit, so Gemini's name wins. Objects only Gemini saw are added."""
    out = list(base)
    for g in extra:
        hit = next((b for b in out if det.iou(g.box, b.box) > 0.45), None)
        if hit is None:
            out.append(g)
        elif hit.raw_label != "gemini" and not _same_item(g.label, hit.label):
            out[out.index(hit)] = g
    return out

def _detect(img, thr: float, mode: str = "yolo", fast: bool = False):
    """Returns (detections, ignored_objects, reason). reason lists engines that failed."""
    dets: list = []
    ignored = 0
    reasons: List[str] = []
    if mode == "yolo":
        st = det.detector.status()
        if st["available"]:
            try:
                dets, ignored = det.detector.detect(img, thr, tiled=(not fast and settings.yolo_tiling))
            except det.DetectorUnavailable as e:
                reasons.append(str(e))
        else:
            reasons.append(st["reason"])
    if mode in ("world", "combined"):
        st = wd.world.status()
        if st["available"]:
            try:
                wconf = wd.conf_for(thr)
                if clip_refine.available():
                    wconf = min(wconf, 0.12)  # find more boxes, CLIP removes the wrong ones
                dets = wd.world.detect(img, wconf, tiled=(not fast and settings.yolo_tiling))
                dets = clip_refine.refine(img, dets)
            except det.DetectorUnavailable as e:
                reasons.append(str(e))
        else:
            reasons.append(st["reason"])
    if mode in ("gemini", "combined"):
        try:
            h, w = img.shape[:2]
            extra = gemini.detect_items(det.encode_jpeg(det.resize_max(img, 1600)), w, h)
            dets = _merge(dets, extra)
        except gemini.GeminiError as e:
            reasons.append(f"Gemini: {e}")
    return dets, ignored, "; ".join(reasons) or None


def _model_label(mode: str) -> str:
    parts = []
    if mode == "yolo":
        st = det.detector.status()
        if st["available"]:
            parts.append(st["model_name"])
    if mode in ("world", "combined"):
        st = wd.world.status()
        if st["available"]:
            parts.append(st["model_name"])
    if mode in ("gemini", "combined") and gemini.configured():
        parts.append(settings.gemini_model)
    return "+".join(parts) or "none"


def _clean(s: str) -> str:
    return " ".join(s.split())


def _find_product(db: Session, label: str) -> Optional[Product]:
    return db.query(Product).filter(func.lower(Product.name) == label.strip().lower()).first()


def _category(db: Session, name: str) -> ProductCategory:
    c = db.query(ProductCategory).filter(func.lower(ProductCategory.name) == name.strip().lower()).first()
    if not c:
        raise HTTPException(422, f"Unknown category: {name}")
    return c


def _session(db: Session, sid: int) -> ScanSession:
    s = db.get(ScanSession, sid)
    if not s:
        raise HTTPException(404, "Scan not found")
    return s


def _result_out(r: DetectionResult) -> dict:
    return {"id": r.id, "image_id": r.image_id, "label": r.label, "raw_label": r.raw_label,
            "confidence": r.confidence, "box": None if r.x1 is None else [r.x1, r.y1, r.x2, r.y2],
            "category": r.category, "product_id": r.product_id, "status": r.status,
            "is_manual": r.raw_label == "manual"}


def _refresh_session(db: Session, s: ScanSession) -> None:
    rows = db.query(DetectionResult).filter(DetectionResult.session_id == s.id,
                                            DetectionResult.status != "rejected").all()
    s.detected_count = len(rows)
    confs = [r.confidence for r in rows if r.confidence is not None]
    s.avg_confidence = round(sum(confs) / len(confs), 3) if confs else 0.0


def _detail(db: Session, s: ScanSession) -> dict:
    images = db.query(ScanImage).filter(ScanImage.session_id == s.id).order_by(ScanImage.id).all()
    results = db.query(DetectionResult).filter(DetectionResult.session_id == s.id).order_by(DetectionResult.id).all()
    return {"id": s.id, "source": s.source, "status": s.status, "model_name": s.model_name,
            "image_count": s.image_count, "detected_count": s.detected_count,
            "avg_confidence": s.avg_confidence, "created_at": s.created_at, "is_demo": s.is_demo,
            "images": [{"id": i.id, "width": i.width, "height": i.height,
                        "original_url": f"/api/detection/images/{i.id}/original",
                        "annotated_url": f"/api/detection/images/{i.id}/annotated"} for i in images],
            "results": [_result_out(r) for r in results]}


def _store(db: Session, sid: int, image_id: int, dets) -> None:
    for d in dets:
        prod = _find_product(db, d.label)
        db.add(DetectionResult(
            session_id=sid, image_id=image_id, label=d.label, raw_label=d.raw_label,
            confidence=None if d.confidence is None else round(d.confidence, 4),
            x1=d.box[0], y1=d.box[1], x2=d.box[2], y2=d.box[3],
            category=prod.category.name if prod else d.category, product_id=prod.id if prod else None,
            status="detected"))


@router.get("/status")
def status(db: Session = Depends(get_db)):
    return {**det.detector.status(), "threshold": _threshold(db, None),
            "max_upload_mb": settings.max_upload_mb, "max_files": settings.max_files_per_scan,
            "gemini": {"configured": gemini.configured(), "model": settings.gemini_model},
            "tiling": settings.yolo_tiling, "world": wd.world.status()}


@router.post("/frame")
def frame(file: UploadFile = File(...), threshold: Optional[float] = Form(None),
          db: Session = Depends(get_db), _rl: None = Depends(rate_limit)):
    _need_cv()
    img = det.resize_max(_read_image(file), 960)
    dets, ignored, reason = _detect(img, _threshold(db, threshold), "yolo", fast=True)
    h, w = img.shape[:2]
    return {"available": reason is None, "message": reason, "width": w, "height": h, "ignored_objects": ignored,
            "detections": [{"label": d.label, "category": d.category, "confidence": round(d.confidence or 0, 3),
                            "box": [d.box[0] / w, d.box[1] / h, d.box[2] / w, d.box[3] / h]} for d in dets]}


@router.post("/scan", status_code=201)
def scan(files: List[UploadFile] = File(...), source: str = Form("upload"), mode: str = Form("yolo"),
         threshold: Optional[float] = Form(None), db: Session = Depends(get_db),
         _rl: None = Depends(rate_limit)):
    if source not in SOURCES:
        raise HTTPException(400, f"Invalid source. Use one of {sorted(SOURCES)}")
    _check_mode(mode)
    if not files or len(files) > settings.max_files_per_scan:
        raise HTTPException(400, f"Upload between 1 and {settings.max_files_per_scan} images")
    _need_cv()
    thr = _threshold(db, threshold)
    images = [det.resize_max(_read_image(f), 1600) for f in files]  # validate everything before saving
    sid: Optional[int] = None
    try:
        sess = ScanSession(source=source, image_count=len(images), model_name="none", status="completed")
        db.add(sess)
        db.flush()
        sid = sess.id
        reason = None
        for img in images:
            h, w = img.shape[:2]
            si = ScanImage(session_id=sid, path="", width=w, height=h)
            db.add(si)
            db.flush()
            si.path = f"scans/{sid}/{si.id}.jpg"
            target = _safe_path(si.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(det.encode_jpeg(img))
            dets, _ignored, why = _detect(img, thr, mode)
            if why:
                reason = why
            _store(db, sid, si.id, dets)
        db.flush()
        _refresh_session(db, sess)
        sess.model_name = _model_label(mode)
        sess.status = "no_model" if (reason and sess.detected_count == 0) else "completed"
        db.add(Notification(type="scan", title="Scan completed", is_demo=False,
                            message=f"Scan #{sid}: {sess.detected_count} item(s) detected in {len(images)} image(s)."))
        db.commit()
        db.refresh(sess)
        out = _detail(db, sess)
        out["message"] = reason
        return out
    except HTTPException:
        db.rollback()
        if sid:
            shutil.rmtree(_root() / "scans" / str(sid), ignore_errors=True)
        raise
    except Exception:  # noqa: BLE001
        db.rollback()
        if sid:
            shutil.rmtree(_root() / "scans" / str(sid), ignore_errors=True)
        log.exception("Scan failed")
        raise HTTPException(500, "Scan failed. Check the server log.")


@router.get("/sessions")
def sessions(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    q = db.query(ScanSession)
    total = q.count()
    rows = q.order_by(desc(ScanSession.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    with_img = {r[0] for r in db.query(ScanImage.session_id).filter(
        ScanImage.session_id.in_([s.id for s in rows] or [0])).distinct().all()}
    return {"items": [{"id": s.id, "source": s.source, "status": s.status, "model_name": s.model_name,
                       "image_count": s.image_count, "detected_count": s.detected_count,
                       "avg_confidence": s.avg_confidence, "created_at": s.created_at,
                       "is_demo": s.is_demo, "has_images": s.id in with_img} for s in rows],
            "total": total, "page": page, "page_size": page_size, "pages": max(1, -(-total // page_size))}


@router.get("/sessions/{sid}")
def session_detail(sid: int, db: Session = Depends(get_db)):
    return _detail(db, _session(db, sid))


@router.delete("/sessions/{sid}", status_code=204)
def delete_session(sid: int, db: Session = Depends(get_db)):
    s = _session(db, sid)
    db.delete(s)
    db.commit()
    shutil.rmtree(_root() / "scans" / str(sid), ignore_errors=True)
    return Response(status_code=204)


@router.get("/sessions/{sid}/export.csv")
def export_session(sid: int, db: Session = Depends(get_db)):
    s = _session(db, sid)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "image_id", "label", "category", "confidence", "status", "origin", "x1", "y1", "x2", "y2"])
    for r in db.query(DetectionResult).filter(DetectionResult.session_id == s.id).order_by(DetectionResult.id):
        origin = "manual" if r.raw_label == "manual" else "gemini_estimate" if r.raw_label == "gemini" else f"yolo:{s.model_name}"
        w.writerow([r.id, r.image_id or "", r.label, r.category or "", r.confidence if r.confidence is not None else "",
                    r.status, origin, *(round(v, 1) if v is not None else "" for v in (r.x1, r.y1, r.x2, r.y2))])
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=scan_{sid}.csv"})


@router.post("/sessions/{sid}/rescan")
def rescan(sid: int, threshold: Optional[float] = Query(None, ge=0.1, le=0.95), mode: str = Query("yolo"),
           db: Session = Depends(get_db), _rl: None = Depends(rate_limit)):
    s = _session(db, sid)
    _check_mode(mode)
    _need_cv()
    images = db.query(ScanImage).filter(ScanImage.session_id == sid).all()
    if not images:
        raise HTTPException(400, "This scan has no stored images (demo data cannot be re-scanned)")
    if db.query(DetectionResult).filter(DetectionResult.session_id == sid, DetectionResult.status == "confirmed").first():
        raise HTTPException(409, "Some detections were already saved to inventory. Start a new scan instead.")
    thr = _threshold(db, threshold)
    fresh, reasons = [], []
    for si in images:
        p = _safe_path(si.path)
        img = det.cv2.imread(str(p)) if p.is_file() else None
        if img is None:
            continue
        dets, _i, why = _detect(img, thr, mode)
        if why:
            reasons.append(why)
        fresh.append((si.id, dets))
    if not fresh:
        raise HTTPException(404, "Stored image files are missing")
    if reasons and not any(d for _, d in fresh):
        raise HTTPException(503, reasons[0])
    db.query(DetectionResult).filter(DetectionResult.session_id == sid,
                                     DetectionResult.raw_label != "manual").delete(synchronize_session=False)
    for image_id, dets in fresh:
        _store(db, sid, image_id, dets)
    db.flush()
    _refresh_session(db, s)
    s.model_name = _model_label(mode)
    s.status = "no_model" if (reasons and s.detected_count == 0) else "completed"
    db.commit()
    out = _detail(db, s)
    out["message"] = reasons[0] if reasons else None
    return out


@router.post("/sessions/{sid}/results", status_code=201)
def add_manual(sid: int, body: ManualDetection, db: Session = Depends(get_db)):
    s = _session(db, sid)
    label = _clean(body.label)
    prod = _find_product(db, label)
    cat = _category(db, body.category).name if body.category else (prod.category.name if prod else None)
    for _ in range(body.count):
        db.add(DetectionResult(session_id=sid, image_id=None, label=label, raw_label="manual", confidence=None,
                               category=cat, product_id=prod.id if prod else None, status="detected"))
    db.flush()
    _refresh_session(db, s)
    db.commit()
    return {"created": body.count}


@router.patch("/results/{rid}")
def patch_result(rid: int, body: ResultPatch, db: Session = Depends(get_db)):
    r = db.get(DetectionResult, rid)
    if not r:
        raise HTTPException(404, "Detection result not found")
    if r.status == "confirmed":
        raise HTTPException(409, "Already saved to inventory")
    ch = body.model_dump(exclude_unset=True)
    if ch.get("label"):
        r.label = _clean(ch["label"])
        prod = _find_product(db, r.label)
        r.product_id = prod.id if prod else None
        if prod:
            r.category = prod.category.name
    if ch.get("category"):
        r.category = _category(db, ch["category"]).name
    if ch.get("status"):
        r.status = ch["status"]
    db.flush()
    _refresh_session(db, db.get(ScanSession, r.session_id))
    db.commit()
    return _result_out(r)


@router.post("/sessions/{sid}/save-to-inventory")
def save_to_inventory(sid: int, body: SaveRequest, db: Session = Depends(get_db)):
    _session(db, sid)
    ids = {rid for it in body.items for rid in it.result_ids}
    rows = {}
    if ids:
        rows = {r.id: r for r in db.query(DetectionResult).filter(
            DetectionResult.session_id == sid, DetectionResult.id.in_(ids)).all()}
        missing = ids - set(rows)
        if missing:
            raise HTTPException(404, f"Detection result(s) not found in this scan: {sorted(missing)}")
        if any(r.status == "confirmed" for r in rows.values()):
            raise HTTPException(409, "Some detections were already saved to inventory")
    saved = []
    today = date.today()
    for it in body.items:
        cat = _category(db, it.category)
        label = _clean(it.label)
        prod = _find_product(db, label)
        if not prod:
            prod = Product(name=label, category_id=cat.id, unit="piece", est_market_price=0.0,
                           sku="FS-D" + uuid.uuid4().hex[:8].upper(), is_demo=False)
            db.add(prod)
            db.flush()
        item = InventoryItem(product_id=prod.id, quantity=it.quantity, min_quantity=1.0, purchase_price=0.0,
                             purchase_date=today, expiry_date=it.expiry_date, location=body.location,
                             data_source="detected", is_demo=False,
                             notes=f"Added from AI scan #{sid} (detected count; adjust quantity/unit if needed)")
        db.add(item)
        db.flush()
        db.add(InventoryTransaction(item_id=item.id, product_id=prod.id, type="purchase", quantity=it.quantity,
                                    note=f"AI scan #{sid}", is_demo=False))
        for rid in it.result_ids:
            rows[rid].status = "confirmed"
        saved.append({"inventory_id": item.id, "name": prod.name, "quantity": it.quantity})
    db.add(Notification(type="inventory", title="Scan saved to inventory", is_demo=False,
                        message=f"{len(saved)} item(s) added from scan #{sid}."))
    db.commit()
    return {"saved": saved}


@router.get("/images/{image_id}/{kind}")
def image(image_id: int, kind: str, db: Session = Depends(get_db)):
    if kind not in ("original", "annotated"):
        raise HTTPException(404, "Not found")
    si = db.get(ScanImage, image_id)
    if not si:
        raise HTTPException(404, "Image not found")
    p = _safe_path(si.path)
    if not p.is_file():
        raise HTTPException(404, "Image file missing")
    if kind == "original":
        return FileResponse(p, media_type="image/jpeg", headers=NO_STORE)
    _need_cv()
    img = det.cv2.imread(str(p))
    if img is None:
        raise HTTPException(404, "Image file unreadable")
    rows = db.query(DetectionResult).filter(DetectionResult.image_id == image_id,
                                            DetectionResult.status != "rejected",
                                            DetectionResult.x1.isnot(None)).all()
    items = [{"label": r.label, "confidence": r.confidence, "category": r.category,
              "box": (r.x1, r.y1, r.x2, r.y2)} for r in rows]
    return Response(content=det.encode_jpeg(det.annotate(img, items)), media_type="image/jpeg", headers=NO_STORE)