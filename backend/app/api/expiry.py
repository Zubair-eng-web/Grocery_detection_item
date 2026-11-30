from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import ExpiryRecord, InventoryItem
from app.services.inventory import days_left, item_out

router = APIRouter(prefix="/api/expiry", tags=["expiry"])


class ExpirySet(BaseModel):
    expiry_date: date


@router.get("")
def list_expiry(db: Session = Depends(get_db)):
    today = date.today()
    items = db.query(InventoryItem).all()
    items.sort(key=lambda i: (i.expiry_date is None, i.expiry_date or date.max))
    ds = [days_left(i, today) for i in items]
    summary = {
        "total": len(items),
        "expired": sum(1 for d in ds if d is not None and d < 0),
        "today": sum(1 for d in ds if d == 0),
        "week": sum(1 for d in ds if d is not None and 0 <= d <= 7),
        "month": sum(1 for d in ds if d is not None and 0 <= d <= 30),
        "missing": sum(1 for d in ds if d is None),
    }
    return {"summary": summary, "items": [item_out(i, today) for i in items]}


@router.post("/{item_id}")
def set_expiry(item_id: int, body: ExpirySet, db: Session = Depends(get_db)):
    item = db.get(InventoryItem, item_id)
    if not item:
        raise HTTPException(404, "Inventory item not found")
    if item.purchase_date and body.expiry_date < item.purchase_date:
        raise HTTPException(422, "expiry_date cannot be before purchase_date")
    item.expiry_date = body.expiry_date
    db.add(ExpiryRecord(item_id=item.id, expiry_date=body.expiry_date, source="manual", confidence=None,
                        verified=True, is_demo=False))
    db.commit()
    db.refresh(item)
    return item_out(item)