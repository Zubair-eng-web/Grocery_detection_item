from datetime import date
from typing import Optional

EXPIRING_DAYS = 7


def days_left(item, today: Optional[date] = None) -> Optional[int]:
    today = today or date.today()
    return (item.expiry_date - today).days if item.expiry_date else None


def stock_status(item, today: Optional[date] = None) -> str:
    today = today or date.today()
    d = days_left(item, today)
    if d is not None and d < 0:
        return "expired"
    if item.quantity <= 0:
        return "out_of_stock"
    if d is not None and d <= EXPIRING_DAYS:
        return "expiring_soon"
    if item.quantity <= item.min_quantity:
        return "low_stock"
    return "in_stock"


def freshness_bucket(item, today: Optional[date] = None) -> str:
    d = days_left(item, today)
    if d is None:
        return "no_expiry"
    if d < 0:
        return "expired"
    if d <= EXPIRING_DAYS:
        return "expiring_soon"
    return "fresh"


def item_out(i, today: Optional[date] = None) -> dict:
    today = today or date.today()
    p = i.product
    return {
        "id": i.id,
        "product_id": i.product_id,
        "name": p.name,
        "brand": p.brand,
        "sku": p.sku,
        "barcode": p.barcode,
        "category": p.category.name if p.category else None,
        "category_id": p.category_id,
        "unit": p.unit,
        "quantity": i.quantity,
        "min_quantity": i.min_quantity,
        "purchase_price": i.purchase_price,
        "estimated_price": p.est_market_price,
        "purchase_date": i.purchase_date,
        "expiry_date": i.expiry_date,
        "days_left": days_left(i, today),
        "location": i.location,
        "status": stock_status(i, today),
        "data_source": i.data_source,
        "is_demo": i.is_demo,
        "created_at": i.created_at,
    }