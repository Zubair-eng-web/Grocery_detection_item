import csv
import io
from datetime import date, datetime, time as dtime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import InventoryItem, InventoryTransaction, Product, PurchaseRecord
from app.schemas import AdjustQuantity, InventoryCreate, InventoryUpdate
from app.services.inventory import item_out, stock_status

router = APIRouter(prefix="/api/inventory", tags=["inventory"])

STATUSES = {"in_stock", "low_stock", "out_of_stock", "expiring_soon", "expired"}
SORTS = {
    "name": lambda i: i.product.name.lower(),
    "quantity": lambda i: i.quantity,
    "created": lambda i: i.created_at,
    "expiry": lambda i: (i.expiry_date is None, i.expiry_date or date.max),
}


def _filtered(db, search, category_id, location, status, sort, order):
    if status and status not in STATUSES:
        raise HTTPException(400, f"Invalid status. Use one of {sorted(STATUSES)}")
    if sort not in SORTS:
        raise HTTPException(400, f"Invalid sort. Use one of {sorted(SORTS)}")
    q = db.query(InventoryItem).join(Product, InventoryItem.product_id == Product.id)
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(or_(Product.name.ilike(like), Product.brand.ilike(like),
                         Product.sku.ilike(like), Product.barcode.ilike(like)))
    if category_id:
        q = q.filter(Product.category_id == category_id)
    if location:
        q = q.filter(InventoryItem.location == location)
    items = q.all()
    today = date.today()
    if status:
        items = [i for i in items if stock_status(i, today) == status]
    items.sort(key=SORTS[sort], reverse=(order == "desc"))
    return items


@router.get("")
def list_items(search: Optional[str] = None, category_id: Optional[int] = None, location: Optional[str] = None,
               status: Optional[str] = None, sort: str = "expiry", order: str = "asc",
               page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               db: Session = Depends(get_db)):
    items = _filtered(db, search, category_id, location, status, sort, order)
    total = len(items)
    chunk = items[(page - 1) * page_size: page * page_size]
    today = date.today()
    return {"items": [item_out(i, today) for i in chunk], "total": total, "page": page,
            "page_size": page_size, "pages": max(1, -(-total // page_size))}


@router.get("/export/csv")
def export_csv(search: Optional[str] = None, category_id: Optional[int] = None, location: Optional[str] = None,
               status: Optional[str] = None, sort: str = "expiry", order: str = "asc",
               db: Session = Depends(get_db)):
    items = _filtered(db, search, category_id, location, status, sort, order)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "name", "brand", "category", "quantity", "unit", "min_quantity", "purchase_price_pkr",
                "purchase_date", "expiry_date", "location", "status", "data_source", "is_demo"])
    today = date.today()
    for i in items:
        o = item_out(i, today)
        w.writerow([o["id"], o["name"], o["brand"] or "", o["category"], o["quantity"], o["unit"],
                    o["min_quantity"], o["purchase_price"], o["purchase_date"] or "", o["expiry_date"] or "",
                    o["location"], o["status"], o["data_source"], o["is_demo"]])
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=inventory.csv"})


def _get(db: Session, item_id: int) -> InventoryItem:
    item = db.get(InventoryItem, item_id)
    if not item:
        raise HTTPException(404, "Inventory item not found")
    return item


@router.get("/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db)):
    return item_out(_get(db, item_id))


@router.post("", status_code=201)
def create_item(body: InventoryCreate, db: Session = Depends(get_db)):
    product = db.get(Product, body.product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    data = body.model_dump()
    data["purchase_date"] = data["purchase_date"] or date.today()
    item = InventoryItem(**data, is_demo=False)
    db.add(item)
    db.flush()
    db.add(InventoryTransaction(item_id=item.id, product_id=item.product_id, type="purchase",
                                quantity=item.quantity, note="Added to inventory", is_demo=False))
    if item.purchase_price > 0 and item.quantity > 0:
        db.add(PurchaseRecord(product_id=item.product_id, quantity=item.quantity, unit_price=item.purchase_price,
                              total=round(item.quantity * item.purchase_price, 2), store="Manual entry",
                              purchased_at=datetime.combine(item.purchase_date, dtime(12, 0)), is_demo=False))
    db.commit()
    db.refresh(item)
    return item_out(item)


@router.put("/{item_id}")
def update_item(item_id: int, body: InventoryUpdate, db: Session = Depends(get_db)):
    item = _get(db, item_id)
    changes = body.model_dump(exclude_unset=True)
    pd = changes.get("purchase_date", item.purchase_date)
    ed = changes.get("expiry_date", item.expiry_date)
    if pd and ed and ed < pd:
        raise HTTPException(422, "expiry_date cannot be before purchase_date")
    old_qty = item.quantity
    for k, v in changes.items():
        setattr(item, k, v)
    if "quantity" in changes and changes["quantity"] != old_qty:
        db.add(InventoryTransaction(item_id=item.id, product_id=item.product_id, type="adjust",
                                    quantity=changes["quantity"] - old_qty, note="Edited", is_demo=False))
    db.commit()
    db.refresh(item)
    return item_out(item)


@router.post("/{item_id}/adjust")
def adjust_item(item_id: int, body: AdjustQuantity, db: Session = Depends(get_db)):
    item = _get(db, item_id)
    new_qty = round(item.quantity + body.delta, 3)
    if new_qty < 0:
        raise HTTPException(400, "Quantity cannot go below zero")
    item.quantity = new_qty
    db.add(InventoryTransaction(item_id=item.id, product_id=item.product_id,
                                type="consume" if body.delta < 0 else "restock",
                                quantity=abs(body.delta), note=body.note, is_demo=False))
    db.commit()
    db.refresh(item)
    return item_out(item)


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = _get(db, item_id)
    db.delete(item)
    db.commit()
    return Response(status_code=204)