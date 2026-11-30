from collections import defaultdict
from datetime import date, datetime, timedelta, time as dtime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import (InventoryItem, InventoryTransaction, Product, ProductCategory, PurchaseRecord,
                        ScanSession, WasteRecord)
from app.services.inventory import EXPIRING_DAYS, days_left, freshness_bucket, item_out, stock_status

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _pt(label, value):
    return {"label": label, "value": round(float(value), 2)}


def _buckets(start: date, end: date):
    span = (end - start).days + 1
    if span <= 14:
        return [start + timedelta(days=i) for i in range(span)], (lambda d: d)
    keys, d = [], start - timedelta(days=start.weekday())
    while d <= end:
        keys.append(d)
        d += timedelta(days=7)
    return keys, (lambda x: x - timedelta(days=x.weekday()))


@router.get("")
def dashboard(days: int = Query(30, ge=1, le=365), start: Optional[date] = None,
              end: Optional[date] = None, db: Session = Depends(get_db)):
    today = date.today()
    if start and end:
        if start > end:
            raise HTTPException(400, "start must be on or before end")
    else:
        end, start = today, today - timedelta(days=days - 1)
    s_dt, e_dt = datetime.combine(start, dtime.min), datetime.combine(end, dtime.max)

    items = db.query(InventoryItem).all()
    fb = [freshness_bucket(i, today) for i in items]
    low = [i for i in items if i.quantity <= i.min_quantity and stock_status(i, today) != "expired"]
    spending = db.query(func.coalesce(func.sum(PurchaseRecord.total), 0)).filter(
        PurchaseRecord.purchased_at.between(s_dt, e_dt)).scalar() or 0
    waste = db.query(func.coalesce(func.sum(WasteRecord.estimated_cost), 0)).filter(
        WasteRecord.created_at.between(s_dt, e_dt)).scalar() or 0
    scans = db.query(func.count(ScanSession.id)).filter(ScanSession.created_at.between(s_dt, e_dt)).scalar() or 0

    kpis = {
        "total_items": len(items),
        "total_categories": db.query(func.count(ProductCategory.id)).scalar() or 0,
        "fresh_items": fb.count("fresh") + fb.count("no_expiry"),
        "expiring_soon": fb.count("expiring_soon"),
        "expired_items": fb.count("expired"),
        "low_stock_items": len(low),
        "out_of_stock_items": len([i for i in items if i.quantity <= 0]),
        "total_scans": scans,
        "estimated_value": round(sum(i.quantity * (i.product.est_market_price or 0) for i in items if i.quantity > 0)),
        "spending": round(float(spending)),
        "waste_cost": round(float(waste)),
        "waste_percentage": round(float(waste) / float(spending) * 100, 1) if spending else 0.0,
    }

    # ---- charts ----
    loc, cat = defaultdict(int), defaultdict(int)
    for i in items:
        loc[i.location] += 1
        cat[i.product.category.name] += 1
    keys, fn = _buckets(start, end)
    cons, spend = {k: 0.0 for k in keys}, {k: 0.0 for k in keys}
    for c, q in db.query(InventoryTransaction.created_at, InventoryTransaction.quantity).filter(
            InventoryTransaction.type == "consume", InventoryTransaction.created_at.between(s_dt, e_dt)).all():
        k = fn(c.date())
        if k in cons:
            cons[k] += q
    for c, t in db.query(PurchaseRecord.purchased_at, PurchaseRecord.total).filter(
            PurchaseRecord.purchased_at.between(s_dt, e_dt)).all():
        k = fn(c.date())
        if k in spend:
            spend[k] += t
    monthly = defaultdict(float)
    for c, t in db.query(PurchaseRecord.purchased_at, PurchaseRecord.total).filter(
            PurchaseRecord.purchased_at >= datetime.combine(today - timedelta(days=89), dtime.min)).all():
        monthly[(c.year, c.month)] += t
    ranges = [("Expired", lambda d: d < 0), ("0-7 days", lambda d: 0 <= d <= 7), ("8-14 days", lambda d: 8 <= d <= 14),
              ("15-30 days", lambda d: 15 <= d <= 30), ("31-60 days", lambda d: 31 <= d <= 60),
              ("60+ days", lambda d: d > 60)]
    dl = [days_left(i, today) for i in items if i.expiry_date]
    top = (db.query(Product.name, func.sum(InventoryTransaction.quantity).label("qty"))
           .join(InventoryTransaction, InventoryTransaction.product_id == Product.id)
           .filter(InventoryTransaction.type == "consume", InventoryTransaction.created_at.between(s_dt, e_dt))
           .group_by(Product.id, Product.name).order_by(desc("qty")).limit(8).all())
    waste_rows = (db.query(ProductCategory.name, func.sum(WasteRecord.estimated_cost))
                  .join(Product, Product.category_id == ProductCategory.id)
                  .join(WasteRecord, WasteRecord.product_id == Product.id)
                  .filter(WasteRecord.created_at.between(s_dt, e_dt))
                  .group_by(ProductCategory.name).order_by(desc(func.sum(WasteRecord.estimated_cost))).all())
    charts = {
        "inventory_overview": [_pt(k, v) for k, v in sorted(loc.items(), key=lambda x: -x[1])],
        "category_distribution": [_pt(k, v) for k, v in sorted(cat.items(), key=lambda x: -x[1])],
        "freshness_distribution": [_pt("Fresh", fb.count("fresh")), _pt("Expiring soon", fb.count("expiring_soon")),
                                   _pt("Expired", fb.count("expired")), _pt("No expiry date", fb.count("no_expiry"))],
        "weekly_consumption": [_pt(k.strftime("%d %b"), v) for k, v in cons.items()],
        "spending_trend": [_pt(k.strftime("%d %b"), v) for k, v in spend.items()],
        "monthly_spending": [_pt(datetime(y, m, 1).strftime("%b %Y"), v) for (y, m), v in sorted(monthly.items())],
        "expiry_trends": [_pt(name, len([d for d in dl if f(d)])) for name, f in ranges],
        "top_products": [_pt(n, q) for n, q in top],
        "waste_analysis": [_pt(n, v) for n, v in waste_rows],
    }

    # ---- lists ----
    exp_soon = sorted([i for i in items if i.expiry_date and 0 <= (i.expiry_date - today).days <= EXPIRING_DAYS],
                      key=lambda i: i.expiry_date)
    low_sorted = sorted(low, key=lambda i: i.quantity / i.min_quantity if i.min_quantity else 0)
    activity = (db.query(InventoryTransaction).order_by(desc(InventoryTransaction.created_at)).limit(8).all())
    purchases = db.query(PurchaseRecord).order_by(desc(PurchaseRecord.purchased_at)).limit(8).all()
    scans_rows = db.query(ScanSession).order_by(desc(ScanSession.created_at)).limit(5).all()

    recs = []
    expired = [i for i in items if freshness_bucket(i, today) == "expired"]
    if expired:
        recs.append({"level": "critical", "title": f"{len(expired)} expired item(s) in inventory",
                     "detail": "Check and remove or log them as waste: " + ", ".join(i.product.name for i in expired[:3])})
    if exp_soon:
        recs.append({"level": "warning", "title": f"Use {len(exp_soon)} item(s) soon",
                     "detail": "Expiring within a week: " + ", ".join(i.product.name for i in exp_soon[:3])})
    if low_sorted:
        recs.append({"level": "info", "title": f"{len(low_sorted)} item(s) are low in stock",
                     "detail": "Consider restocking: " + ", ".join(i.product.name for i in low_sorted[:3])})
    if kpis["waste_percentage"] > 10:
        recs.append({"level": "warning", "title": "Food waste is above 10% of spending",
                     "detail": "Buy smaller quantities of fast-expiring items and store them properly."})
    for r in recs:
        r["source"] = "rule-based"

    return {
        "range": {"start": start, "end": end},
        "kpis": kpis,
        "charts": charts,
        "lists": {
            "recent_scans": [{"id": s.id, "source": s.source, "image_count": s.image_count,
                              "detected_count": s.detected_count, "avg_confidence": s.avg_confidence,
                              "model_name": s.model_name, "created_at": s.created_at, "is_demo": s.is_demo}
                             for s in scans_rows],
            "recent_items": [item_out(i, today) for i in sorted(items, key=lambda x: x.created_at, reverse=True)[:6]],
            "expiring_soon": [item_out(i, today) for i in exp_soon[:6]],
            "low_stock": [item_out(i, today) for i in low_sorted[:6]],
            "purchase_history": [{"id": p.id, "product": p.product.name, "quantity": p.quantity,
                                  "unit_price": p.unit_price, "total": p.total, "store": p.store,
                                  "purchased_at": p.purchased_at} for p in purchases],
            "recent_activity": [{"id": t.id, "type": t.type, "product": t.product.name, "quantity": t.quantity,
                                 "note": t.note, "created_at": t.created_at} for t in activity],
            "recommendations": recs,
        },
        "meta": {"has_demo_data": any(i.is_demo for i in items), "generated_at": datetime.now()},
    }