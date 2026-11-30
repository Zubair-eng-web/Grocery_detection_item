import csv
import io
from collections import defaultdict
from datetime import date, datetime, time as dtime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import (InventoryItem, InventoryTransaction, Product, ProductCategory, PurchaseRecord,
                        ScanSession, WasteRecord)
from app.services.inventory import item_out

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
MAX_DAYS = 366
KINDS = {"spending", "waste", "consumption", "inventory"}


def _span(start: Optional[date], end: Optional[date], days: int):
    if start or end:
        if not (start and end):
            raise HTTPException(400, "Provide both start and end dates")
        if start > end:
            raise HTTPException(400, "start must be on or before end")
    else:
        end = date.today()
        start = end - timedelta(days=days - 1)
    n = (end - start).days + 1
    if n > MAX_DAYS:
        raise HTTPException(400, f"Range is too long. Maximum is {MAX_DAYS} days")
    return start, end, n


def _dt(s: date, e: date):
    return datetime.combine(s, dtime.min), datetime.combine(e, dtime.max)


def _pct(cur: float, prev: float):
    return None if not prev else round((cur - prev) / prev * 100, 1)


def _metrics(db: Session, s: date, e: date) -> dict:
    a, b = _dt(s, e)
    sp, pc = db.query(func.coalesce(func.sum(PurchaseRecord.total), 0), func.count(PurchaseRecord.id)).filter(
        PurchaseRecord.purchased_at.between(a, b)).one()
    wc, wn = db.query(func.coalesce(func.sum(WasteRecord.estimated_cost), 0), func.count(WasteRecord.id)).filter(
        WasteRecord.created_at.between(a, b)).one()
    cons = db.query(func.coalesce(func.sum(InventoryTransaction.quantity), 0)).filter(
        InventoryTransaction.type == "consume", InventoryTransaction.created_at.between(a, b)).scalar() or 0
    scans = db.query(func.count(ScanSession.id)).filter(ScanSession.created_at.between(a, b)).scalar() or 0
    return {"spending": float(sp), "purchases": float(pc), "waste_cost": float(wc), "waste_records": float(wn),
            "consumed_units": float(cons), "scans": float(scans)}


def _cat_spend(db: Session, s: date, e: date) -> dict:
    a, b = _dt(s, e)
    rows = (db.query(ProductCategory.name, func.sum(PurchaseRecord.total))
            .join(Product, Product.category_id == ProductCategory.id)
            .join(PurchaseRecord, PurchaseRecord.product_id == Product.id)
            .filter(PurchaseRecord.purchased_at.between(a, b)).group_by(ProductCategory.name).all())
    return {n: float(v or 0) for n, v in rows}


def _buckets(start: date, end: date):
    n = (end - start).days + 1
    if n <= 31:
        return [start + timedelta(days=i) for i in range(n)], (lambda d: d)
    keys, d = [], start - timedelta(days=start.weekday())
    while d <= end:
        keys.append(d)
        d += timedelta(days=7)
    return keys, (lambda x: x - timedelta(days=x.weekday()))


@router.get("")
def analytics(days: int = Query(30, ge=1, le=MAX_DAYS), start: Optional[date] = None, end: Optional[date] = None,
              db: Session = Depends(get_db)):
    s, e, n = _span(start, end, days)
    pe = s - timedelta(days=1)
    ps = pe - timedelta(days=n - 1)
    cur, prev = _metrics(db, s, e), _metrics(db, ps, pe)
    metrics = {k: {"current": round(cur[k], 2), "previous": round(prev[k], 2), "change_pct": _pct(cur[k], prev[k])}
               for k in cur}
    a, b = _dt(s, e)

    keys, fn = _buckets(s, e)
    trend = {k: 0.0 for k in keys}
    for when, total in db.query(PurchaseRecord.purchased_at, PurchaseRecord.total).filter(
            PurchaseRecord.purchased_at.between(a, b)).all():
        k = fn(when.date())
        if k in trend:
            trend[k] += total

    cc, pc = _cat_spend(db, s, e), _cat_spend(db, ps, pe)
    compare = [{"label": k, "current": round(cc.get(k, 0)), "previous": round(pc.get(k, 0)),
                "change_pct": _pct(cc.get(k, 0), pc.get(k, 0))}
               for k in sorted(set(cc) | set(pc), key=lambda x: -cc.get(x, 0))]

    top = (db.query(Product.name, func.sum(PurchaseRecord.total).label("spent"), func.sum(PurchaseRecord.quantity))
           .join(PurchaseRecord, PurchaseRecord.product_id == Product.id)
           .filter(PurchaseRecord.purchased_at.between(a, b))
           .group_by(Product.id, Product.name).order_by(desc("spent")).limit(8).all())

    waste_rows = (db.query(ProductCategory.name, func.sum(WasteRecord.estimated_cost))
                  .join(Product, Product.category_id == ProductCategory.id)
                  .join(WasteRecord, WasteRecord.product_id == Product.id)
                  .filter(WasteRecord.created_at.between(a, b)).group_by(ProductCategory.name)
                  .order_by(desc(func.sum(WasteRecord.estimated_cost))).all())
    return {
        "range": {"start": s, "end": e, "days": n}, "previous": {"start": ps, "end": pe},
        "metrics": metrics,
        "spending_trend": [{"label": k.strftime("%d %b"), "value": round(v, 2)} for k, v in trend.items()],
        "category_compare": compare,
        "top_products": [{"name": nm, "spent": round(float(sp or 0)), "quantity": round(float(q or 0), 2)}
                         for nm, sp, q in top],
        "waste_by_category": [{"label": nm, "value": round(float(v or 0), 2)} for nm, v in waste_rows],
        "basis": "Spending comes from purchase records, waste cost uses estimated catalog prices. "
                 "Each period is compared with the previous period of the same length.",
        "generated_at": datetime.now(),
    }


def _safe(v):
    """Stop spreadsheet formula injection from user-controlled text."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


@router.get("/export/csv")
def export_csv(kind: str = "spending", days: int = Query(30, ge=1, le=MAX_DAYS), start: Optional[date] = None,
               end: Optional[date] = None, db: Session = Depends(get_db)):
    if kind not in KINDS:
        raise HTTPException(400, f"Invalid kind. Use one of {sorted(KINDS)}")
    s, e, _n = _span(start, end, days)
    a, b = _dt(s, e)
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "spending":
        w.writerow(["date", "product", "category", "quantity", "unit_price_pkr", "total_pkr", "store", "is_demo"])
        for r in db.query(PurchaseRecord).filter(PurchaseRecord.purchased_at.between(a, b)).order_by(
                PurchaseRecord.purchased_at):
            w.writerow([r.purchased_at.date().isoformat(), _safe(r.product.name),
                        r.product.category.name if r.product.category else "", r.quantity, r.unit_price,
                        r.total, _safe(r.store or ""), r.is_demo])
    elif kind == "waste":
        w.writerow(["date", "product", "category", "quantity", "estimated_cost_pkr", "reason", "is_demo"])
        for r in db.query(WasteRecord).filter(WasteRecord.created_at.between(a, b)).order_by(WasteRecord.created_at):
            w.writerow([r.created_at.date().isoformat(), _safe(r.product.name),
                        r.product.category.name if r.product.category else "", r.quantity, r.estimated_cost,
                        _safe(r.reason), r.is_demo])
    elif kind == "consumption":
        w.writerow(["date", "product", "quantity", "note", "is_demo"])
        for r in db.query(InventoryTransaction).filter(
                InventoryTransaction.type == "consume", InventoryTransaction.created_at.between(a, b)
        ).order_by(InventoryTransaction.created_at):
            w.writerow([r.created_at.date().isoformat(), _safe(r.product.name), r.quantity, _safe(r.note or ""),
                        r.is_demo])
    else:
        w.writerow(["name", "category", "quantity", "unit", "expiry_date", "location", "status", "data_source"])
        today = date.today()
        for i in db.query(InventoryItem).all():
            o = item_out(i, today)
            w.writerow([_safe(o["name"]), o["category"] or "", o["quantity"], o["unit"], o["expiry_date"] or "",
                        o["location"], o["status"], o["data_source"]])
    name = f"{kind}_snapshot" if kind == "inventory" else f"{kind}_{s.isoformat()}_{e.isoformat()}"
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={name}.csv"})