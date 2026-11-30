"""Demo seed data for FreshScan AI. Every row created here has is_demo=True (DEMO DATA)."""
import random
from datetime import date, datetime, timedelta, time as dtime

from sqlalchemy.orm import Session

from app.models import (ExpiryRecord, InventoryItem, InventoryTransaction, Notification, Product,
                        ProductCategory, PurchaseRecord, ScanSession, ShoppingList, ShoppingListItem,
                        User, UserSetting, WasteRecord)

DEFAULT_SETTINGS = {"currency": "PKR", "units": "metric", "detection_threshold": "0.50"}

CATEGORIES = {
    "Fruits": ("#f97316", "apple"), "Vegetables": ("#22c55e", "carrot"),
    "Dairy Products": ("#3b82f6", "milk"), "Bakery": ("#eab308", "croissant"),
    "Meat": ("#ef4444", "beef"), "Seafood": ("#06b6d4", "fish"),
    "Grains": ("#a16207", "wheat"), "Rice": ("#84cc16", "wheat"),
    "Pulses": ("#d97706", "bean"), "Spices": ("#dc2626", "flame"),
    "Snacks": ("#8b5cf6", "cookie"), "Beverages": ("#0ea5e9", "cup-soda"),
    "Frozen Foods": ("#38bdf8", "snowflake"), "Canned Foods": ("#64748b", "package"),
    "Cooking Oils": ("#facc15", "droplet"), "Household Grocery": ("#14b8a6", "home"),
    "Other Products": ("#94a3b8", "package"),
}

# (name, unit, estimated PKR price per unit) - estimates, NOT live market prices
FRESH = {
    "Fruits": [("Apple", "kg", 320), ("Banana", "dozen", 180), ("Orange", "kg", 250), ("Mango", "kg", 300),
               ("Grapes", "kg", 450), ("Strawberry", "kg", 700), ("Watermelon", "kg", 90),
               ("Pineapple", "piece", 350), ("Papaya", "kg", 200), ("Guava", "kg", 180),
               ("Pomegranate", "kg", 500)],
    "Vegetables": [("Potato", "kg", 110), ("Onion", "kg", 130), ("Tomato", "kg", 160), ("Carrot", "kg", 120),
                   ("Cucumber", "kg", 100), ("Spinach", "bunch", 40), ("Cabbage", "kg", 90),
                   ("Cauliflower", "kg", 140), ("Capsicum", "kg", 260), ("Eggplant", "kg", 150),
                   ("Garlic", "kg", 600), ("Ginger", "kg", 700)],
    "Meat": [("Chicken", "kg", 650), ("Beef", "kg", 1300), ("Mutton", "kg", 2400), ("Minced Beef", "kg", 1400)],
    "Seafood": [("Rohu Fish", "kg", 800), ("Prawns", "kg", 1800), ("Pomfret", "kg", 1500)],
}

PACKAGED = {
    "Dairy Products": [("Milk 1L", "L", 290), ("Yogurt 1kg", "kg", 300), ("Cheese Slices", "pack", 450),
                       ("Butter 200g", "pack", 420), ("Cream 200ml", "pack", 190), ("Eggs", "dozen", 360)],
    "Bakery": [("Bread", "pack", 180), ("Rusk", "pack", 150), ("Buns", "pack", 160), ("Cake Rusk", "pack", 220)],
    "Grains": [("Wheat Flour 5kg", "pack", 950), ("Oats 500g", "pack", 520), ("Semolina 1kg", "pack", 230),
               ("Cornflakes 475g", "pack", 780)],
    "Rice": [("Basmati Rice 5kg", "pack", 2100), ("Sella Rice 5kg", "pack", 1900), ("Super Kernel Rice 5kg", "pack", 2300)],
    "Pulses": [("Daal Masoor 1kg", "kg", 320), ("Daal Moong 1kg", "kg", 360), ("Daal Chana 1kg", "kg", 280),
               ("Chickpeas 1kg", "kg", 340), ("Red Kidney Beans 1kg", "kg", 420), ("Daal Mash 1kg", "kg", 480)],
    "Spices": [("Red Chili Powder 200g", "pack", 240), ("Turmeric Powder 200g", "pack", 200),
               ("Garam Masala 100g", "pack", 180), ("Biryani Masala 50g", "pack", 130),
               ("Karahi Masala 50g", "pack", 120), ("Cumin 100g", "pack", 190)],
    "Snacks": [("Biscuits", "pack", 60), ("Chips", "pack", 100), ("Chocolate", "pack", 150),
               ("Mixed Nuts 250g", "pack", 950), ("Popcorn", "pack", 120)],
    "Beverages": [("Black Tea 430g", "pack", 780), ("Green Tea 25 bags", "pack", 350), ("Cola 1.5L", "bottle", 200),
                  ("Juice 1L", "pack", 260), ("Mineral Water 1.5L", "bottle", 100), ("Coffee 100g", "pack", 900)],
    "Frozen Foods": [("Frozen Paratha", "pack", 450), ("Chicken Nuggets", "pack", 850), ("Frozen Peas", "pack", 280),
                     ("Seekh Kabab", "pack", 950), ("French Fries", "pack", 520)],
    "Canned Foods": [("Canned Chickpeas", "pack", 240), ("Tomato Paste", "pack", 150), ("Canned Tuna", "pack", 480),
                     ("Baked Beans", "pack", 320), ("Sweet Corn", "pack", 290)],
    "Cooking Oils": [("Cooking Oil 5L", "pack", 3300), ("Banaspati Ghee 1kg", "pack", 650), ("Olive Oil 500ml", "pack", 1700)],
    "Household Grocery": [("Dish Soap", "pack", 220), ("Detergent 1kg", "pack", 520), ("Tissue Rolls", "pack", 380),
                          ("Garbage Bags", "pack", 260)],
    "Other Products": [("Sugar 1kg", "kg", 170), ("Salt 800g", "pack", 60), ("Honey 500g", "pack", 1200), ("Jam 440g", "pack", 420)],
}

BRANDS = {
    "Dairy Products": ["Olpers", "Nestle Milkpak", "Dayfresh", "Haleeb"], "Bakery": ["Dawn", "Bakeman's", "Gourmet"],
    "Grains": ["Chakki Fresh", "Quaker", "Kellogg's"], "Rice": ["Guard", "Kernel", "Falak"],
    "Pulses": ["Guard", "Kisan", "Local Farm"], "Spices": ["National", "Shan", "Mehran"],
    "Snacks": ["Lays", "Kurkure", "LU", "Peek Freans", "Candyland"],
    "Beverages": ["Tapal", "Lipton", "Pepsi", "Nestle Pure Life", "Shezan"],
    "Frozen Foods": ["K&N's", "Mon Salwa", "Dawn"], "Canned Foods": ["Shezan", "National", "Libby's"],
    "Cooking Oils": ["Dalda", "Eva", "Habib", "Sufi"], "Household Grocery": ["Daily Home", "Fresh Home"],
    "Other Products": ["Local", "National", "Mitchell's"],
}

SHELF = {"Fruits": (3, 10), "Vegetables": (4, 14), "Dairy Products": (5, 30), "Bakery": (3, 10),
         "Meat": (2, 7), "Seafood": (1, 4), "Grains": (120, 365), "Rice": (300, 540), "Pulses": (240, 540),
         "Spices": (180, 540), "Snacks": (60, 200), "Beverages": (120, 365), "Frozen Foods": (60, 180),
         "Canned Foods": (300, 700), "Cooking Oils": (240, 540), "Household Grocery": None,
         "Other Products": (200, 700)}

LOCATION = {"Fruits": "Refrigerator", "Vegetables": "Refrigerator", "Dairy Products": "Refrigerator",
            "Bakery": "Kitchen Cabinet", "Meat": "Freezer", "Seafood": "Freezer", "Grains": "Pantry",
            "Rice": "Pantry", "Pulses": "Pantry", "Spices": "Kitchen Cabinet", "Snacks": "Pantry",
            "Beverages": "Pantry", "Frozen Foods": "Freezer", "Canned Foods": "Pantry",
            "Cooking Oils": "Kitchen Cabinet", "Household Grocery": "Other", "Other Products": "Pantry"}


def ean13(n: int) -> str:
    base = f"896{n:09d}"
    s = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(base))
    return base + str((10 - s % 10) % 10)


def build_catalog() -> list:
    specs, n = [], 0
    for cat, items in FRESH.items():
        for name, unit, price in items:
            n += 1
            specs.append(dict(name=name, cat=cat, brand=None, unit=unit, price=price,
                              sku=f"FS-{n:04d}", barcode=None))
    for cat, items in PACKAGED.items():
        brands = BRANDS[cat]
        for idx, (name, unit, price) in enumerate(items):
            for v in range(2):
                n += 1
                brand = brands[(idx + v) % len(brands)]
                specs.append(dict(name=f"{brand} {name}", cat=cat, brand=brand, unit=unit,
                                  price=round(price * (1 + 0.07 * v)), sku=f"FS-{n:04d}", barcode=ean13(n)))
    return specs


def reset_demo(db: Session) -> None:
    """Delete demo transactional data (products/categories stay as catalog)."""
    for model in (InventoryTransaction, ExpiryRecord, ShoppingListItem, ShoppingList, WasteRecord,
                  PurchaseRecord, ScanSession, Notification, InventoryItem):
        db.query(model).filter(model.is_demo.is_(True)).delete(synchronize_session=False)
    db.commit()


def seed_if_empty(db: Session) -> None:
    if db.query(Product).count() == 0:
        seed_all(db)


def seed_all(db: Session, reset: bool = False) -> dict:
    if reset:
        reset_demo(db)
    rnd = random.Random(42)
    today, now = date.today(), datetime.now()

    if not db.query(User).first():
        db.add(User(name="Demo User", email="demo@freshscan.local"))
    for k, v in DEFAULT_SETTINGS.items():
        if not db.query(UserSetting).filter_by(key=k).first():
            db.add(UserSetting(key=k, value=v))

    cats = {}
    for name, (color, icon) in CATEGORIES.items():
        c = db.query(ProductCategory).filter_by(name=name).first()
        if not c:
            c = ProductCategory(name=name, color=color, icon=icon)
            db.add(c)
            db.flush()
        cats[name] = c

    products = []
    for s in build_catalog():
        p = db.query(Product).filter_by(sku=s["sku"]).first()
        if not p:
            p = Product(name=s["name"], sku=s["sku"], barcode=s["barcode"], brand=s["brand"], unit=s["unit"],
                        category_id=cats[s["cat"]].id, est_market_price=float(s["price"]), is_demo=True)
            db.add(p)
            db.flush()
        products.append(p)

    # ---- inventory (112 demo records) ----
    items = []
    for p in rnd.sample(products, 112):
        cat = p.category.name
        shelf = SHELF[cat]
        qty = round(rnd.uniform(0.5, 6), 1) if p.unit in ("kg", "L") else float(rnd.randint(1, 6))
        minq = 1.0 if p.unit in ("kg", "L", "dozen", "bunch") else 2.0
        if shelf:
            lo, hi = shelf
            pdays = rnd.randint(0, max(1, hi // 2)) if hi <= 30 else rnd.randint(0, 85)
            pdate = today - timedelta(days=pdays)
            edate = pdate + timedelta(days=rnd.randint(lo, hi))
        else:
            pdate, edate = today - timedelta(days=rnd.randint(0, 85)), None
        it = InventoryItem(product_id=p.id, quantity=qty, min_quantity=minq,
                           purchase_price=round(p.est_market_price * rnd.uniform(0.92, 1.05)),
                           purchase_date=pdate, expiry_date=edate, location=LOCATION[cat],
                           data_source="demo", notes="DEMO DATA", is_demo=True,
                           created_at=datetime.combine(pdate, dtime(10, 0)))
        db.add(it)
        items.append(it)

    with_expiry = [i for i in items if i.expiry_date]
    rnd.shuffle(with_expiry)
    for i in with_expiry[:8]:
        i.expiry_date = today + timedelta(days=rnd.randint(0, 6))
    for i in with_expiry[8:14]:
        i.expiry_date = today - timedelta(days=rnd.randint(1, 12))
    rest = [i for i in items if i not in with_expiry[:14]]
    rnd.shuffle(rest)
    for i in rest[:12]:
        i.quantity = round(i.min_quantity * rnd.uniform(0.2, 1.0), 1)
    for i in rest[12:17]:
        i.quantity = 0.0
    db.flush()

    # ---- transactions (purchase + 230 consume events across 90 days) ----
    for i in items:
        db.add(InventoryTransaction(item_id=i.id, product_id=i.product_id, type="purchase",
                                    quantity=max(i.quantity, 1.0), note="DEMO purchase", is_demo=True,
                                    created_at=i.created_at))
    for _ in range(230):
        i = rnd.choice(items)
        ago = rnd.randint(0, max(0, (today - i.purchase_date).days))
        when = datetime.combine(today - timedelta(days=ago), dtime(rnd.randint(8, 21), rnd.randint(0, 59)))
        db.add(InventoryTransaction(item_id=i.id, product_id=i.product_id, type="consume",
                                    quantity=round(rnd.uniform(0.2, 1.5), 1), note="DEMO usage",
                                    is_demo=True, created_at=when))

    # ---- purchases, waste, scans (90 days) ----
    stores = ["Imtiaz Super Market", "Naheed", "Carrefour", "Al-Fatah", "Local Market"]
    for _ in range(95):
        p = rnd.choice(products)
        q = round(rnd.uniform(0.5, 4), 1) if p.unit in ("kg", "L") else float(rnd.randint(1, 4))
        up = round(p.est_market_price * rnd.uniform(0.9, 1.08))
        db.add(PurchaseRecord(product_id=p.id, quantity=q, unit_price=up, total=round(q * up, 2),
                              store=rnd.choice(stores), is_demo=True,
                              purchased_at=now - timedelta(days=rnd.randint(0, 89), hours=rnd.randint(0, 12))))
    for _ in range(28):
        p = rnd.choice(products)
        q = round(rnd.uniform(0.3, 2), 1) if p.unit in ("kg", "L") else 1.0
        db.add(WasteRecord(product_id=p.id, quantity=q, estimated_cost=round(q * p.est_market_price, 2),
                           reason=rnd.choice(["Expired", "Spoiled", "Leftover discarded"]), is_demo=True,
                           created_at=now - timedelta(days=rnd.randint(0, 89))))
    for _ in range(24):
        db.add(ScanSession(source=rnd.choice(["upload", "webcam", "mobile_camera"]),
                           image_count=rnd.randint(1, 3), detected_count=rnd.randint(2, 14),
                           avg_confidence=round(rnd.uniform(0.55, 0.93), 2),
                           model_name="DEMO seed - not a real model run", status="completed", is_demo=True,
                           created_at=now - timedelta(days=rnd.randint(0, 60), hours=rnd.randint(0, 23))))

    # ---- expiry records ----
    for i in [x for x in items if x.expiry_date][:24]:
        src = rnd.choice(["manual", "ocr"])
        db.add(ExpiryRecord(item_id=i.id, expiry_date=i.expiry_date, source=src,
                            confidence=round(rnd.uniform(0.7, 0.97), 2) if src == "ocr" else None,
                            verified=True, is_demo=True, created_at=i.created_at))

    # ---- shopping list ----
    sl = ShoppingList(name="Weekly Groceries (DEMO)", is_demo=True)
    db.add(sl)
    db.flush()
    picks = [i.product for i in items if i.quantity <= i.min_quantity]
    picks += rnd.sample(products, 10)
    seen, n = set(), 0
    for p in picks:
        if p.id in seen or n >= 16:
            continue
        seen.add(p.id)
        q = 1.0 if p.unit not in ("kg", "L") else 2.0
        db.add(ShoppingListItem(list_id=sl.id, product_id=p.id, quantity=q, est_price=round(p.est_market_price * q),
                                purchased=(n % 5 == 0), is_demo=True))
        n += 1

    # ---- notifications ----
    for i in [x for x in items if x.expiry_date and x.expiry_date < today][:4]:
        db.add(Notification(type="expiry", title="Item expired", is_demo=True,
                            message=f"{i.product.name} expired on {i.expiry_date:%d %b %Y}.",
                            is_read=rnd.random() < 0.3, created_at=now - timedelta(hours=rnd.randint(1, 72))))
    for i in [x for x in items if x.expiry_date and 0 <= (x.expiry_date - today).days <= 3][:4]:
        db.add(Notification(type="expiry", title="Expiring soon", is_demo=True,
                            message=f"{i.product.name} expires on {i.expiry_date:%d %b %Y}.",
                            is_read=False, created_at=now - timedelta(hours=rnd.randint(1, 48))))
    for i in [x for x in items if x.quantity <= x.min_quantity][:4]:
        db.add(Notification(type="low_stock", title="Low stock", is_demo=True,
                            message=f"{i.product.name} is running low ({i.quantity:g} {i.product.unit} left).",
                            is_read=rnd.random() < 0.5, created_at=now - timedelta(hours=rnd.randint(1, 96))))
    db.add(Notification(type="scan", title="Scan completed (demo)", is_demo=True, is_read=True,
                        message="Demo scan record - no real detection model has run yet.",
                        created_at=now - timedelta(days=2)))
    db.commit()
    return {"products": len(products), "inventory_items": len(items)}