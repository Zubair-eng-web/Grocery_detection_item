"""Real-data tools: CSV import, CSV template, demo-data summary and demo-data clearing."""
import csv
import io
import uuid
from datetime import date, datetime, time as dtime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.seed import reset_demo
from app.database.session import get_db
from app.models import InventoryItem, InventoryTransaction, Product, ProductCategory, PurchaseRecord

router = APIRouter(prefix="/api/data", tags=["data"])

MAX_BYTES = 2_000_000
MAX_ROWS = 2000

ALIASES = {
    "name": "name", "item": "name", "product": "name", "product_name": "name",
    "category": "category",
    "quantity": "quantity", "qty": "quantity",
    "unit": "unit",
    "brand": "brand",
    "barcode": "barcode",
    "price": "price", "purchase_price": "price", "unit_price": "price",
    "market_price": "market_price", "est_market_price": "market_price",
    "purchase_date": "purchase_date", "bought": "purchase_date",
    "expiry_date": "expiry_date", "expiry": "expiry_date",
    "location": "location",
    "min_quantity": "min_quantity", "min_qty": "min_quantity",
    "notes": "notes", "note": "notes",
}

TEMPLATE = (
    "name,category,quantity,unit,brand,barcode,price,purchase_date,expiry_date,location,min_quantity,notes\n"
    "Basmati Rice,Grains,5,kg,Guard,,420,2026-12-01,2027-12-01,Pantry,2,SAMPLE ROW - delete me\n"
    "Milk,Dairy,2,litre,Olpers,,290,2026-12-01,2026-12-10,Fridge,1,SAMPLE ROW - delete me\n"
)


def _clean(value) -> str:
    """Trim text and strip leading spreadsheet-formula characters."""
    s = (value or "").strip()
    while s and s[0] in "=+-@\t\r":
        s = s[1:].strip()
    return s


def _num(s: str, label: str, default: Optional[float] = None) -> float:
    if s == "":
        if default is None:
            raise ValueError(f"{label} is required")
        return default
    try:
        v = float(s.replace(",", ""))
    except ValueError:
        raise ValueError(f"{label} must be a number")
    if v != v or v < 0 or v > 1_000_000:
        raise ValueError(f"{label} must be between 0 and 1,000,000")
    return v


def _date(s: str, label: str) -> Optional[date]:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{label} must look like 2026-12-31 or 31/12/2026")


def parse_csv(text: str):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV is empty")
    mapping = {}
    for h in reader.fieldnames:
        key = ALIASES.get((h or "").strip().lower().replace(" ", "_"))
        if key:
            mapping[h] = key
    if "name" not in mapping.values() or "quantity" not in mapping.values():
        raise ValueError("CSV needs at least the columns: name, quantity")
    rows, errors, total = [], [], 0
    for n, raw in enumerate(reader, start=2):
        rec = {k: (raw.get(h) or "").strip() for h, k in mapping.items()}
        if not any(rec.values()):
            continue
        total += 1
        if total > MAX_ROWS:
            raise ValueError(f"Too many rows (max {MAX_ROWS})")
        try:
            name = _clean(rec.get("name", ""))
            if not name:
                raise ValueError("name is required")
            qty = _num(rec.get("quantity", ""), "quantity")
            if qty <= 0:
                raise ValueError("quantity must be more than 0")
            price = _num(rec.get("price", ""), "price", 0.0)
            market = _num(rec.get("market_price", ""), "market_price", price)
            min_q = _num(rec.get("min_quantity", ""), "min_quantity", 1.0)
            pdate = _date(rec.get("purchase_date", ""), "purchase_date")
            edate = _date(rec.get("expiry_date", ""), "expiry_date")
            if pdate and edate and edate < pdate:
                raise ValueError("expiry_date is before purchase_date")
            rows.append({
                "name": name[:160],
                "category": (_clean(rec.get("category", "")) or "Other")[:80],
                "quantity": qty,
                "unit": (_clean(rec.get("unit", "")) or "pack")[:20],
                "brand": _clean(rec.get("brand", ""))[:80] or None,
                "barcode": _clean(rec.get("barcode", ""))[:20] or None,
                "price": price, "market_price": market, "min_quantity": min_q,
                "purchase_date": pdate, "expiry_date": edate,
                "location": (_clean(rec.get("location", "")) or "Pantry")[:40],
                "notes": _clean(rec.get("notes", "")) or None,
            })
        except ValueError as exc:
            errors.append({"row": n, "error": str(exc)})
    return rows, errors, total


def _category(db: Session, name: str, cache: dict, result: dict):
    low = name.lower()
    if low not in cache:
        cat = db.query(ProductCategory).filter(func.lower(ProductCategory.name) == low).first()
        if cat is None:
            cat = ProductCategory(name=name)
            db.add(cat)
            db.flush()
            result["categories_created"] += 1
        cache[low] = cat
    return cache[low]


def run_import(db: Session, text: str, dry_run: bool = False) -> dict:
    rows, errors, total = parse_csv(text)
    result = {"dry_run": dry_run, "rows_total": total, "rows_ok": len(rows), "rows_failed": len(errors),
              "items_created": 0, "products_created": 0, "categories_created": 0, "errors": errors[:50]}
    if dry_run or not rows:
        return result
    today = date.today()
    cache: dict = {}
    try:
        for r in rows:
            cat = _category(db, r["category"], cache, result)
            prod = None
            if r["barcode"]:
                prod = db.query(Product).filter(Product.barcode == r["barcode"]).first()
            if prod is None:
                prod = (db.query(Product)
                        .filter(func.lower(Product.name) == r["name"].lower(), Product.is_demo.is_(False))
                        .first())
            if prod is None:
                prod = Product(name=r["name"], sku="FS-I" + uuid.uuid4().hex[:8].upper(),
                               barcode=r["barcode"], brand=r["brand"], unit=r["unit"],
                               category_id=cat.id, est_market_price=r["market_price"], is_demo=False)
                db.add(prod)
                db.flush()
                result["products_created"] += 1
            item = InventoryItem(product_id=prod.id, quantity=r["quantity"], min_quantity=r["min_quantity"],
                                 purchase_price=r["price"], purchase_date=r["purchase_date"],
                                 expiry_date=r["expiry_date"], location=r["location"],
                                 data_source="manual", notes=r["notes"], is_demo=False)
            db.add(item)
            db.flush()
            db.add(InventoryTransaction(item_id=item.id, product_id=prod.id, type="purchase",
                                        quantity=r["quantity"], note="CSV import", is_demo=False))
            if r["price"] > 0:
                db.add(PurchaseRecord(product_id=prod.id, quantity=r["quantity"], unit_price=r["price"],
                                      total=round(r["price"] * r["quantity"], 2), store=None,
                                      purchased_at=datetime.combine(r["purchase_date"] or today, dtime(12, 0)),
                                      is_demo=False))
            result["items_created"] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


def demo_counts(db: Session) -> dict:
    out = {}
    for name, t in Product.metadata.tables.items():
        if "is_demo" in t.c:
            n = db.execute(select(func.count()).select_from(t).where(t.c.is_demo.is_(True))).scalar() or 0
            if n:
                out[name] = n
    return out


def referenced_product_ids(db: Session) -> set:
    ids = set()
    for t in Product.metadata.tables.values():
        for fk in t.foreign_keys:
            if fk.column.table.name == "products":
                col = fk.parent
                for (v,) in db.execute(select(col).where(col.isnot(None)).distinct()):
                    ids.add(v)
    return ids


def clear_demo_data(db: Session) -> dict:
    before = demo_counts(db)
    reset_demo(db)
    for name, t in Product.metadata.tables.items():
        if name != "products" and "is_demo" in t.c:
            db.execute(t.delete().where(t.c.is_demo.is_(True)))
    used = list(referenced_product_ids(db))
    pt = Product.__table__
    db.execute(pt.delete().where(pt.c.is_demo.is_(True), ~pt.c.id.in_(used)))
    db.commit()
    after = demo_counts(db)
    removed = {k: v - after.get(k, 0) for k, v in before.items() if v - after.get(k, 0) > 0}
    return {"ok": True, "removed": removed, "demo_products_kept": after.get("products", 0)}


@router.get("/csv-template")
def csv_template():
    return Response(content=TEMPLATE, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="freshscan_import_template.csv"'})


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    counts = demo_counts(db)
    return {
        "demo_records": counts,
        "demo_total": sum(counts.values()),
        "real_items": db.query(InventoryItem).filter(InventoryItem.is_demo.is_(False)).count(),
        "real_products": db.query(Product).filter(Product.is_demo.is_(False)).count(),
    }


@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...), dry_run: bool = False, db: Session = Depends(get_db)):
    raw = await file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "File too large (max 2 MB)")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        return run_import(db, text, dry_run)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/clear-demo")
def clear_demo(confirm: bool = False, db: Session = Depends(get_db)):
    if not confirm:
        raise HTTPException(400, "Pass confirm=true to remove demo data")
    return clear_demo_data(db)