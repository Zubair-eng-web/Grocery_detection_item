from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import InventoryItem
from app.services.inventory import EXPIRING_DAYS, days_left

router = APIRouter(prefix="/api/freshness", tags=["freshness"])

PERISHABLE = {"Fruits", "Vegetables", "Meat", "Seafood", "Dairy Products", "Bakery"}
BASIS = ("Estimated from purchase and expiry dates and typical storage advice. "
         "This is NOT an image-based freshness analysis. Always check smell, texture and appearance.")
TIPS = {
    "Fruits": "Keep ripe fruit in the fridge. Store bananas and mangoes at room temperature until ripe.",
    "Vegetables": "Store in the crisper drawer. Keep onions and potatoes in a cool, dry, dark place.",
    "Meat": "Keep in the coldest part of the fridge or freeze. Cook within 1 to 2 days of thawing.",
    "Seafood": "Use within 1 day or freeze. Keep on ice or in the coldest part of the fridge.",
    "Dairy Products": "Keep refrigerated and sealed. Do not leave out for more than 2 hours.",
    "Bakery": "Keep sealed at room temperature, or freeze slices to extend shelf life.",
}
DEFAULT_TIP = "Store as described on the packaging and check the date before use."


@router.get("")
def freshness(scope: str = "perishable", db: Session = Depends(get_db)):
    today = date.today()
    out = []
    for i in db.query(InventoryItem).all():
        cat = i.product.category.name if i.product.category else None
        if i.quantity <= 0 or not i.expiry_date:
            continue
        if scope != "all" and cat not in PERISHABLE:
            continue
        d = days_left(i, today)
        start = i.purchase_date or i.created_at.date()
        shelf = max(1, (i.expiry_date - start).days)
        score = round(min(1.0, max(0.0, d / shelf)) * 100)
        level = "expired" if d < 0 else "use_now" if d <= 2 else "use_soon" if d <= EXPIRING_DAYS else "fresh"
        out.append({"id": i.id, "name": i.product.name, "category": cat, "location": i.location,
                    "score": score, "level": level, "days_left": d, "shelf_days": shelf,
                    "expiry_date": i.expiry_date, "tip": TIPS.get(cat or "", DEFAULT_TIP)})
    out.sort(key=lambda x: x["days_left"])
    summary = {k: sum(1 for x in out if x["level"] == k) for k in ("fresh", "use_soon", "use_now", "expired")}
    return {"basis": BASIS, "summary": summary, "items": out}