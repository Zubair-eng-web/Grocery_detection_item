import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.products import _product_out
from app.database.session import get_db
from app.models import InventoryItem, Product

router = APIRouter(prefix="/api/barcode", tags=["barcode"])


def gtin_ok(code: str) -> bool:
    if len(code) not in (8, 12, 13, 14):
        return False
    body = code[:-1]
    total = sum(int(d) * (3 if (len(body) - 1 - i) % 2 == 0 else 1) for i, d in enumerate(body))
    return (10 - total % 10) % 10 == int(code[-1])


@router.get("/{code}")
def lookup(code: str, db: Session = Depends(get_db)):
    code = code.strip()
    if not re.fullmatch(r"\d{8,14}", code):
        raise HTTPException(400, "Barcode must be 8 to 14 digits (EAN-8, UPC-A, EAN-13 or GTIN-14)")
    variants = {code, "0" + code}
    if code.startswith("0"):
        variants.add(code[1:])
    prod = db.query(Product).filter(Product.barcode.in_(variants)).first()
    inv = []
    if prod:
        inv = [{"id": i.id, "quantity": i.quantity, "unit": prod.unit, "location": i.location,
                "expiry_date": i.expiry_date}
               for i in db.query(InventoryItem).filter(InventoryItem.product_id == prod.id).all()]
    return {"code": code, "valid_checksum": gtin_ok(code), "found": prod is not None,
            "product": _product_out(prod) if prod else None, "inventory": inv}