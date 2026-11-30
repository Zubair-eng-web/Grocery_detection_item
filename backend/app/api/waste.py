from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import InventoryItem, InventoryTransaction, PurchaseRecord, WasteRecord
from app.services.inventory import days_left

router = APIRouter(prefix="/api/waste", tags=["waste"])
Reason = Literal["Expired", "Spoiled", "Leftover discarded", "Other"]


class WasteIn(BaseModel):
    item_id: int
    quantity: float = Field(gt=0, le=100000)
    reason: Reason = "Expired"


def _pt(label, value):
    return {"label": label, "value": round(float(value), 2)}


@router.get("")
def waste(days: int = Query(90, ge=7, le=365), db: Session = Depends(get_db)):
    now, today = datetime.now(), date.today()
    start = now - timedelta(days=days)
    rows = db.query(WasteRecord).filter(WasteRecord.created_at >= start).order_by(desc(WasteRecord.created_at)).all()
    spending = db.query(func.coalesce(func.sum(PurchaseRecord.total), 0)).filter(
        PurchaseRecord.purchased_at >= start).scalar() or 0
    total = sum(r.estimated_cost for r in rows)
    cat, reason, mon, prod = defaultdict(float), defaultdict(float), defaultdict(float), {}
    for r in rows:
        p = r.product
        c = p.category.name if p.category else "Other"
        cat[c] += r.estimated_cost
        reason[r.reason] += r.estimated_cost
        mon[(r.created_at.year, r.created_at.month)] += r.estimated_cost
        e = prod.setdefault(p.id, {"name": p.name, "quantity": 0.0, "cost": 0.0, "count": 0})
        e["quantity"] += r.quantity
        e["cost"] += r.estimated_cost
        e["count"] += 1
    at_risk = []
    for i in db.query(InventoryItem).all():
        d = days_left(i, today)
        if d is not None and d < 0 and i.quantity > 0:
            at_risk.append({"id": i.id, "name": i.product.name, "quantity": i.quantity, "unit": i.product.unit,
                            "days_left": d, "est_cost": round(i.quantity * (i.product.est_market_price or 0), 2)})
    at_risk.sort(key=lambda x: x["days_left"])
    pct = round(total / float(spending) * 100, 1) if spending else 0.0
    tips = []
    if cat:
        tips.append(f"Most waste cost comes from {max(cat, key=cat.get)}. Buy smaller amounts and check dates weekly.")
    if at_risk:
        tips.append(f"{len(at_risk)} expired item(s) are still in your inventory. Log them as waste or remove them.")
    if pct > 10:
        tips.append("Waste is above 10% of spending. Plan meals around items that expire first.")
    tips.append("Use older items first: move them to the front of the fridge or pantry.")
    return {
        "period_days": days,
        "summary": {"total_cost": round(total), "total_records": len(rows), "spending": round(float(spending)),
                    "percentage": pct},
        "by_category": [_pt(k, v) for k, v in sorted(cat.items(), key=lambda x: -x[1])],
        "by_reason": [_pt(k, v) for k, v in sorted(reason.items(), key=lambda x: -x[1])],
        "monthly": [_pt(datetime(y, m, 1).strftime("%b %Y"), v) for (y, m), v in sorted(mon.items())],
        "top_products": sorted(({**v, "quantity": round(v["quantity"], 2), "cost": round(v["cost"])}
                                for v in prod.values()), key=lambda x: -x["cost"])[:8],
        "recent": [{"id": r.id, "product": r.product.name, "quantity": r.quantity, "unit": r.product.unit,
                    "cost": r.estimated_cost, "reason": r.reason, "created_at": r.created_at,
                    "is_demo": r.is_demo} for r in rows[:15]],
        "at_risk": at_risk[:20],
        "tips": tips,
    }


@router.post("", status_code=201)
def log_waste(body: WasteIn, db: Session = Depends(get_db)):
    item = db.get(InventoryItem, body.item_id)
    if not item:
        raise HTTPException(404, "Inventory item not found")
    if body.quantity > item.quantity + 1e-9:
        raise HTTPException(400, f"Only {item.quantity:g} {item.product.unit} in stock")
    item.quantity = round(max(0.0, item.quantity - body.quantity), 3)
    cost = round(body.quantity * (item.product.est_market_price or 0), 2)
    rec = WasteRecord(product_id=item.product_id, quantity=body.quantity, estimated_cost=cost,
                      reason=body.reason, is_demo=False)
    db.add(rec)
    db.add(InventoryTransaction(item_id=item.id, product_id=item.product_id, type="waste",
                                quantity=body.quantity, note=body.reason, is_demo=False))
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "estimated_cost": cost, "remaining_quantity": item.quantity}