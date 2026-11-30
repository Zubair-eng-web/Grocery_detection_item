import re
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import InventoryItem
from app.services.inventory import days_left

router = APIRouter(prefix="/api/nutrition", tags=["nutrition"])
BASIS = ("Approximate typical values per 100 g (or 100 ml) for the plain food, rounded. They are NOT read from your "
         "package label and brands differ. Check the label for exact numbers.")

# (keyword, display name, kcal, protein g, carbs g, fat g) per 100 g. Specific keywords come first.
NUT = [
    ("minced beef", "Minced beef (raw)", 215, 18, 0, 15), ("beef", "Beef (raw)", 150, 21, 0, 7),
    ("mutton", "Mutton (raw)", 234, 17, 0, 18), ("chicken nuggets", "Chicken nuggets", 296, 15, 18, 18),
    ("chicken", "Chicken (raw)", 120, 22, 0, 3), ("rohu", "Rohu fish (raw)", 97, 17, 0, 3),
    ("pomfret", "Pomfret (raw)", 96, 18, 0, 2.5), ("prawns", "Prawns (raw)", 85, 20, 0, 0.5),
    ("apple", "Apple", 52, 0.3, 14, 0.2), ("banana", "Banana", 89, 1.1, 23, 0.3), ("orange", "Orange", 47, 0.9, 12, 0.1),
    ("mango", "Mango", 60, 0.8, 15, 0.4), ("grapes", "Grapes", 69, 0.7, 18, 0.2),
    ("strawberry", "Strawberry", 32, 0.7, 7.7, 0.3), ("watermelon", "Watermelon", 30, 0.6, 7.6, 0.2),
    ("pineapple", "Pineapple", 50, 0.5, 13, 0.1), ("papaya", "Papaya", 43, 0.5, 11, 0.3),
    ("guava", "Guava", 68, 2.6, 14, 1), ("pomegranate", "Pomegranate", 83, 1.7, 19, 1.2),
    ("potato", "Potato", 77, 2, 17, 0.1), ("onion", "Onion", 40, 1.1, 9.3, 0.1),
    ("tomato paste", "Tomato paste", 82, 4, 19, 0.5), ("tomato", "Tomato", 18, 0.9, 3.9, 0.2),
    ("carrot", "Carrot", 41, 0.9, 10, 0.2), ("cucumber", "Cucumber", 15, 0.7, 3.6, 0.1),
    ("spinach", "Spinach", 23, 2.9, 3.6, 0.4), ("cabbage", "Cabbage", 25, 1.3, 5.8, 0.1),
    ("cauliflower", "Cauliflower", 25, 1.9, 5, 0.3), ("capsicum", "Capsicum", 31, 1, 6, 0.3),
    ("eggplant", "Eggplant", 25, 1, 6, 0.2), ("garlic", "Garlic", 149, 6.4, 33, 0.5), ("ginger", "Ginger", 80, 1.8, 18, 0.8),
    ("yogurt", "Yogurt", 61, 3.5, 4.7, 3.3), ("milk", "Milk", 61, 3.2, 4.8, 3.3), ("cheese", "Processed cheese", 330, 18, 5, 26),
    ("butter", "Butter", 717, 0.9, 0.1, 81), ("cream", "Cream", 340, 2.1, 2.8, 36), ("eggs", "Eggs", 143, 12.6, 0.7, 9.5),
    ("cake rusk", "Cake rusk", 400, 8, 72, 8), ("rusk", "Rusk", 407, 12, 72, 7), ("bread", "Bread", 265, 9, 49, 3.2),
    ("buns", "Buns", 270, 8, 48, 4), ("flour", "Wheat flour", 364, 10, 76, 1), ("oats", "Oats", 389, 17, 66, 7),
    ("semolina", "Semolina", 360, 13, 73, 1), ("cornflakes", "Cornflakes", 357, 7, 84, 0.4),
    ("rice", "Rice (raw)", 350, 8, 78, 0.7), ("masoor", "Daal masoor (dry)", 352, 24, 63, 1),
    ("moong", "Daal moong (dry)", 347, 24, 63, 1.2), ("chana", "Daal chana (dry)", 364, 19, 61, 6),
    ("canned chickpeas", "Canned chickpeas", 119, 7, 20, 2), ("chickpeas", "Chickpeas (dry)", 364, 19, 61, 6),
    ("kidney beans", "Red kidney beans (dry)", 337, 23, 61, 0.8), ("mash", "Daal mash (dry)", 341, 25, 59, 1.6),
    ("chili powder", "Red chili powder", 282, 13, 50, 14), ("turmeric", "Turmeric powder", 312, 10, 67, 3),
    ("masala", "Masala spice mix", 300, 10, 50, 10), ("cumin", "Cumin", 375, 18, 44, 22),
    ("biscuits", "Biscuits", 450, 6, 70, 17), ("chips", "Potato chips", 536, 7, 53, 35),
    ("chocolate", "Chocolate", 546, 5, 60, 31), ("nuts", "Mixed nuts", 607, 20, 21, 54), ("popcorn", "Popcorn", 387, 13, 78, 4.5),
    ("green tea", "Green tea (brewed)", 1, 0, 0.2, 0), ("black tea", "Black tea (brewed)", 1, 0, 0.3, 0),
    ("coffee", "Coffee (brewed)", 2, 0.1, 0, 0), ("cola", "Cola", 42, 0, 10.6, 0), ("juice", "Fruit juice", 46, 0.5, 11, 0.1),
    ("water", "Water", 0, 0, 0, 0), ("paratha", "Frozen paratha", 320, 7, 45, 12), ("peas", "Peas", 77, 5, 14, 0.4),
    ("kabab", "Seekh kabab", 250, 17, 4, 18), ("fries", "French fries", 312, 3.4, 41, 15),
    ("tuna", "Canned tuna", 116, 26, 0, 1), ("baked beans", "Baked beans", 94, 5, 18, 0.4),
    ("sweet corn", "Sweet corn", 81, 2.5, 18, 1), ("cooking oil", "Cooking oil", 884, 0, 0, 100),
    ("olive oil", "Olive oil", 884, 0, 0, 100), ("ghee", "Ghee", 900, 0, 0, 100),
    ("sugar", "Sugar", 387, 0, 100, 0), ("salt", "Salt", 0, 0, 0, 0), ("honey", "Honey", 304, 0.3, 82, 0),
    ("jam", "Jam", 250, 0.4, 65, 0.1),
]
COMPILED = [(re.compile(r"\b" + re.escape(k) + r"\b"), k, n, kc, p, c, f) for k, n, kc, p, c, f in NUT]


def match(name: str):
    n = name.lower()
    for rx, k, disp, kc, p, c, f in COMPILED:
        if rx.search(n):
            return {"key": k, "name": disp, "kcal": kc, "protein": p, "carbs": c, "fat": f}
    return None


def grams(name: str, unit: str, qty: float) -> Optional[float]:
    if unit in ("kg", "L"):
        return qty * 1000
    if unit in ("pack", "bottle"):
        m = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b", name.lower())
        if m:
            v = float(m.group(1))
            return qty * (v * 1000 if m.group(2) in ("kg", "l") else v)
    if unit == "dozen" and re.search(r"\beggs\b", name.lower()):
        return qty * 600
    return None


@router.get("/foods")
def foods():
    return {"basis": BASIS, "items": [{"key": k, "name": n, "kcal": kc, "protein": p, "carbs": c, "fat": f}
                                      for _rx, k, n, kc, p, c, f in COMPILED]}


@router.get("/inventory")
def inventory_nutrition(db: Session = Depends(get_db)):
    today = date.today()
    rows, unknown, total_items = [], [], 0
    for i in db.query(InventoryItem).all():
        d = days_left(i, today)
        if i.quantity <= 0 or (d is not None and d < 0):
            continue
        total_items += 1
        p = i.product
        n, g = match(p.name), grams(p.name, p.unit, i.quantity)
        if not n or g is None:
            if p.category and p.category.name != "Household Grocery":
                unknown.append(p.name)
            continue
        f = g / 100
        rows.append({"id": i.id, "name": p.name, "grams": round(g), "kcal": round(n["kcal"] * f),
                     "protein_g": round(n["protein"] * f), "carbs_g": round(n["carbs"] * f), "fat_g": round(n["fat"] * f)})
    kcal = sum(r["kcal"] for r in rows)
    rows.sort(key=lambda r: -r["kcal"])
    return {"basis": BASIS + " Totals cover only items whose weight can be worked out; they are rough.",
            "summary": {"estimated_items": len(rows), "total_items": total_items, "kcal": kcal,
                        "protein_g": sum(r["protein_g"] for r in rows), "carbs_g": sum(r["carbs_g"] for r in rows),
                        "fat_g": sum(r["fat_g"] for r in rows), "days_of_energy": round(kcal / 2000, 1)},
            "items": rows[:15], "unknown": unknown[:15]}