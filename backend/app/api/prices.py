from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Product, PurchaseRecord, UserSetting

router = APIRouter(prefix="/api/prices", tags=["prices"])
NOTE = ("Built from your own purchase records. Product catalog prices are estimates, not live market prices.")


class BudgetIn(BaseModel):
    monthly_budget: float = Field(ge=0, le=100000000)


def _pt(label, value):
    return {"label": label, "value": round(float(value), 2)}


def _budget_value(db: Session) -> float:
    row = db.query(UserSetting).filter_by(key="monthly_budget").first()
    try:
        return float(row.value) if row else 0.0
    except ValueError:
        return 0.0


def budget_info(db: Session) -> dict:
    now = datetime.now()
    start = datetime(now.year, now.month, 1)
    spent = sum(r.total for r in db.query(PurchaseRecord).filter(PurchaseRecord.purchased_at >= start).all())
    b = _budget_value(db)
    pct = round(spent / b * 100, 1) if b > 0 else 0.0
    status = "not_set" if b <= 0 else "over" if pct >= 100 else "warning" if pct >= 80 else "ok"
    return {"monthly_budget": b, "spent_this_month": round(spent), "remaining": round(b - spent) if b > 0 else 0,
            "percent": pct, "status": status}


@router.get("")
def prices(days: int = Query(90, ge=7, le=365), db: Session = Depends(get_db)):
    start = datetime.now() - timedelta(days=days)
    rows = db.query(PurchaseRecord).filter(PurchaseRecord.purchased_at >= start).all()
    cat, store, mon = defaultdict(float), defaultdict(float), defaultdict(float)
    prod = {}
    for r in rows:
        p = r.product
        cat[p.category.name if p.category else "Other"] += r.total
        store[r.store or "Unknown"] += r.total
        mon[(r.purchased_at.year, r.purchased_at.month)] += r.total
        e = prod.setdefault(p.id, {"name": p.name, "spent": 0.0, "quantity": 0.0, "purchases": 0})
        e["spent"] += r.total
        e["quantity"] += r.quantity
        e["purchases"] += 1
    hist = defaultdict(list)
    for r in db.query(PurchaseRecord).filter(PurchaseRecord.purchased_at >= datetime.now() - timedelta(days=180)
                                             ).order_by(PurchaseRecord.purchased_at).all():
        hist[r.product_id].append(r)
    changes = []
    for pid, rs in hist.items():
        if len(rs) >= 2 and rs[0].unit_price > 0:
            ch = (rs[-1].unit_price - rs[0].unit_price) / rs[0].unit_price * 100
            changes.append({"product_id": pid, "name": rs[0].product.name, "first": rs[0].unit_price,
                            "last": rs[-1].unit_price, "change_pct": round(ch, 1)})
    changes.sort(key=lambda x: -abs(x["change_pct"]))
    return {
        "period_days": days, "total_spent": round(sum(r.total for r in rows)),
        "by_category": [_pt(k, v) for k, v in sorted(cat.items(), key=lambda x: -x[1])],
        "by_store": [_pt(k, v) for k, v in sorted(store.items(), key=lambda x: -x[1])],
        "monthly": [_pt(datetime(y, m, 1).strftime("%b %Y"), v) for (y, m), v in sorted(mon.items())],
        "top_products": sorted(({**v, "spent": round(v["spent"]), "quantity": round(v["quantity"], 2)}
                                for v in prod.values()), key=lambda x: -x["spent"])[:8],
        "price_changes": changes[:8], "budget": budget_info(db), "note": NOTE,
    }


@router.put("/budget")
def set_budget(body: BudgetIn, db: Session = Depends(get_db)):
    row = db.query(UserSetting).filter_by(key="monthly_budget").first()
    if row:
        row.value = str(body.monthly_budget)
    else:
        db.add(UserSetting(key="monthly_budget", value=str(body.monthly_budget)))
    db.commit()
    return budget_info(db)


@router.get("/product/{pid}")
def product_history(pid: int, db: Session = Depends(get_db)):
    p = db.get(Product, pid)
    if not p:
        raise HTTPException(404, "Product not found")
    rs = db.query(PurchaseRecord).filter(PurchaseRecord.product_id == pid).order_by(PurchaseRecord.purchased_at).all()
    return {"product": {"id": p.id, "name": p.name, "unit": p.unit, "est_market_price": p.est_market_price},
            "history": [{"date": r.purchased_at.date().isoformat(), "unit_price": r.unit_price,
                         "quantity": r.quantity, "store": r.store} for r in rs[-40:]]}