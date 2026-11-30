from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import InventoryItem, Product, ShoppingList, ShoppingListItem
from app.services.inventory import stock_status

router = APIRouter(prefix="/api/shopping-lists", tags=["shopping"])


class ListCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class ItemCreate(BaseModel):
    product_id: int
    quantity: float = Field(1.0, gt=0, le=100000)


class ItemPatch(BaseModel):
    quantity: Optional[float] = Field(None, gt=0, le=100000)
    purchased: Optional[bool] = None


def _est(product: Product, qty: float) -> float:
    return round(qty * (product.est_market_price or 0), 2)


def _item_out(i: ShoppingListItem) -> dict:
    p = i.product
    return {"id": i.id, "list_id": i.list_id, "product_id": i.product_id, "name": p.name, "unit": p.unit,
            "category": p.category.name if p.category else None, "quantity": i.quantity,
            "est_price": i.est_price, "purchased": i.purchased}


def _list_out(lst: ShoppingList) -> dict:
    items = sorted(lst.items, key=lambda x: x.id)
    return {"id": lst.id, "name": lst.name, "is_demo": lst.is_demo, "created_at": lst.created_at,
            "items": [_item_out(i) for i in items], "item_count": len(items),
            "done_count": sum(1 for i in items if i.purchased),
            "total_est": round(sum(i.est_price for i in items), 2),
            "remaining_est": round(sum(i.est_price for i in items if not i.purchased), 2)}


def _get_list(db: Session, lid: int) -> ShoppingList:
    lst = db.get(ShoppingList, lid)
    if not lst:
        raise HTTPException(404, "Shopping list not found")
    return lst


def _get_item(db: Session, iid: int) -> ShoppingListItem:
    it = db.get(ShoppingListItem, iid)
    if not it:
        raise HTTPException(404, "Shopping list item not found")
    return it


@router.get("")
def lists(db: Session = Depends(get_db)):
    rows = db.query(ShoppingList).order_by(desc(ShoppingList.created_at), desc(ShoppingList.id)).all()
    return [_list_out(r) for r in rows]


@router.post("", status_code=201)
def create_list(body: ListCreate, db: Session = Depends(get_db)):
    lst = ShoppingList(name=body.name.strip(), is_demo=False)
    db.add(lst)
    db.commit()
    db.refresh(lst)
    return _list_out(lst)


@router.get("/{lid}")
def get_list(lid: int, db: Session = Depends(get_db)):
    return _list_out(_get_list(db, lid))


@router.delete("/{lid}", status_code=204)
def delete_list(lid: int, db: Session = Depends(get_db)):
    db.delete(_get_list(db, lid))
    db.commit()
    return Response(status_code=204)


@router.post("/{lid}/items", status_code=201)
def add_item(lid: int, body: ItemCreate, db: Session = Depends(get_db)):
    lst = _get_list(db, lid)
    prod = db.get(Product, body.product_id)
    if not prod:
        raise HTTPException(404, "Product not found")
    same = next((i for i in lst.items if i.product_id == prod.id and not i.purchased), None)
    if same:
        same.quantity = round(same.quantity + body.quantity, 3)
        same.est_price = _est(prod, same.quantity)
        item = same
    else:
        item = ShoppingListItem(list_id=lst.id, product_id=prod.id, quantity=body.quantity,
                                est_price=_est(prod, body.quantity), purchased=False, is_demo=False)
        db.add(item)
    db.commit()
    db.refresh(item)
    return _item_out(item)


@router.patch("/items/{iid}")
def patch_item(iid: int, body: ItemPatch, db: Session = Depends(get_db)):
    it = _get_item(db, iid)
    ch = body.model_dump(exclude_unset=True)
    if ch.get("quantity") is not None:
        it.quantity = ch["quantity"]
        it.est_price = _est(it.product, it.quantity)
    if ch.get("purchased") is not None:
        it.purchased = ch["purchased"]
    db.commit()
    db.refresh(it)
    return _item_out(it)


@router.delete("/items/{iid}", status_code=204)
def delete_item(iid: int, db: Session = Depends(get_db)):
    db.delete(_get_item(db, iid))
    db.commit()
    return Response(status_code=204)


@router.post("/{lid}/suggest")
def suggest(lid: int, db: Session = Depends(get_db)):
    """Add low-stock and out-of-stock inventory products to the list (rule-based)."""
    lst = _get_list(db, lid)
    today = date.today()
    existing = {i.product_id for i in lst.items if not i.purchased}
    added = 0
    for it in db.query(InventoryItem).all():
        if stock_status(it, today) not in ("low_stock", "out_of_stock") or it.product_id in existing:
            continue
        need = max(1.0, round(it.min_quantity * 2 - it.quantity, 1))
        db.add(ShoppingListItem(list_id=lst.id, product_id=it.product_id, quantity=need,
                                est_price=_est(it.product, need), purchased=False, is_demo=False))
        existing.add(it.product_id)
        added += 1
    db.commit()
    return {"added": added}