import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Product, ProductCategory
from app.schemas import ProductCreate

router = APIRouter(tags=["products"])


def _product_out(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "sku": p.sku, "barcode": p.barcode, "brand": p.brand, "unit": p.unit,
            "category": p.category.name if p.category else None, "category_id": p.category_id,
            "est_market_price": p.est_market_price, "is_demo": p.is_demo}


@router.get("/api/categories")
def list_categories(db: Session = Depends(get_db)):
    rows = (db.query(ProductCategory, func.count(Product.id))
            .outerjoin(Product, Product.category_id == ProductCategory.id)
            .group_by(ProductCategory.id).order_by(ProductCategory.name).all())
    return [{"id": c.id, "name": c.name, "color": c.color, "icon": c.icon, "product_count": n} for c, n in rows]


@router.get("/api/products")
def list_products(search: Optional[str] = None, category_id: Optional[int] = None,
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db)):
    q = db.query(Product)
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(or_(Product.name.ilike(like), Product.brand.ilike(like),
                         Product.sku.ilike(like), Product.barcode.ilike(like)))
    if category_id:
        q = q.filter(Product.category_id == category_id)
    total = q.count()
    rows = q.order_by(Product.name).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_product_out(p) for p in rows], "total": total, "page": page,
            "page_size": page_size, "pages": max(1, -(-total // page_size))}


@router.post("/api/products", status_code=201)
def create_product(body: ProductCreate, db: Session = Depends(get_db)):
    if not db.get(ProductCategory, body.category_id):
        raise HTTPException(404, "Category not found")
    if body.barcode and db.query(Product).filter(Product.barcode == body.barcode).first():
        raise HTTPException(409, "A product with this barcode already exists")
    p = Product(name=body.name.strip(), category_id=body.category_id, brand=body.brand, unit=body.unit,
                barcode=body.barcode, est_market_price=body.est_market_price,
                sku="FS-U" + uuid.uuid4().hex[:8].upper(), is_demo=False)
    db.add(p)
    db.commit()
    db.refresh(p)
    return _product_out(p)