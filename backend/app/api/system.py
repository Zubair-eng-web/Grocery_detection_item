from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.seed import DEFAULT_SETTINGS, seed_all
from app.database.session import get_db
from app.detection.detector import detector
from app.models import InventoryItem, Product, UserSetting
from app.schemas import SettingsUpdate

router = APIRouter(tags=["system"])


def _settings_dict(db: Session) -> dict:
    vals = dict(DEFAULT_SETTINGS)
    for s in db.query(UserSetting).all():
        vals[s.key] = s.value
    return {"currency": vals["currency"], "units": vals["units"],
            "detection_threshold": float(vals["detection_threshold"])}


@router.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    yolo = detector.status()
    return {
        "status": "ok",
        "database": "ok",
        "database_url_type": "sqlite" if settings.database_url.startswith("sqlite") else "other",
        "counts": {"products": db.query(func.count(Product.id)).scalar(),
                   "inventory_items": db.query(func.count(InventoryItem.id)).scalar()},
        "demo_items": db.query(func.count(InventoryItem.id)).filter(InventoryItem.is_demo.is_(True)).scalar(),
        "ai": {"yolo_detection": f"ready ({yolo['model_name']}, CPU)" if yolo["available"] else f"unavailable: {yolo['reason']}",
               "ocr": "not installed (expiry dates are entered manually)",
               "gemini_key_configured": bool(settings.gemini_api_key)},
    }


@router.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    return _settings_dict(db)


@router.put("/api/settings")
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        row = db.query(UserSetting).filter_by(key=k).first()
        if row:
            row.value = str(v)
        else:
            db.add(UserSetting(key=k, value=str(v)))
    db.commit()
    return _settings_dict(db)


@router.post("/api/demo/reset")
def reset_demo_data(db: Session = Depends(get_db)):
    return {"ok": True, **seed_all(db, reset=True)}