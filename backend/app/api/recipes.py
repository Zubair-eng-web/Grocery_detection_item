import re
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai import text as gtext
from app.ai.gemini import GeminiError, configured
from app.database.session import get_db
from app.models import InventoryItem
from app.services.inventory import days_left

router = APIRouter(prefix="/api/recipes", tags=["recipes"])
BASIS = ("Offline recipe ideas matched by product name against the items you have that are not expired. "
         "Basic oil, salt and water are assumed. Quantities are not checked.")


def R(id, name, cuisine, time_min, servings, ing, steps):
    return {"id": id, "name": name, "cuisine": cuisine, "time_min": time_min, "servings": servings, "ing": ing, "steps": steps}


RECIPES = [
    R("chicken-karahi", "Chicken Karahi", "Pakistani", 45, 4,
      [("Chicken", "chicken"), ("Tomato", "tomato"), ("Onion", "onion"), ("Garlic or ginger", "garlic|ginger"), ("Karahi masala or chili", "masala|chili powder")],
      ["Heat oil, fry garlic and ginger, add chicken and cook until it changes colour.", "Add chopped tomatoes, salt and spices; cover and cook until oil separates.", "Cook uncovered until the gravy thickens. Garnish and serve with roti."]),
    R("daal-tadka", "Daal Tadka", "Pakistani", 30, 4,
      [("Daal", "masoor|moong|chana|mash"), ("Onion", "onion"), ("Tomato", "tomato"), ("Garlic", "garlic"), ("Cumin or turmeric", "cumin|turmeric")],
      ["Boil washed daal with turmeric and salt until soft.", "Fry onion, garlic, tomato and cumin in oil to make the tadka.", "Pour the tadka over the daal, simmer 5 minutes and serve with rice or roti."]),
    R("chicken-biryani", "Chicken Biryani", "Pakistani", 90, 5,
      [("Rice", "rice"), ("Chicken", "chicken"), ("Onion", "onion"), ("Yogurt", "yogurt"), ("Biryani masala", "masala")],
      ["Marinate chicken in yogurt and biryani masala for 30 minutes.", "Cook the chicken with fried onion, then par-boil the rice separately.", "Layer rice over chicken, cover tightly and steam on low heat for 20 minutes."]),
    R("aloo-gobi", "Aloo Gobi", "Pakistani", 35, 4,
      [("Potato", "potato"), ("Cauliflower", "cauliflower"), ("Onion", "onion"), ("Tomato", "tomato"), ("Turmeric or chili", "turmeric|chili powder")],
      ["Fry onion, add tomato and spices and cook to a paste.", "Add potato and cauliflower pieces with a splash of water.", "Cover and cook on low heat until tender."]),
    R("aloo-palak", "Aloo Palak", "Pakistani", 30, 4,
      [("Potato", "potato"), ("Spinach", "spinach"), ("Onion", "onion"), ("Garlic", "garlic")],
      ["Boil or fry diced potatoes until half cooked.", "Fry onion and garlic, add chopped spinach and cook down.", "Add potatoes and spices, cook 10 minutes."]),
    R("chana-masala", "Chana Masala", "Pakistani", 40, 4,
      [("Chickpeas", "chickpeas|chana"), ("Onion", "onion"), ("Tomato", "tomato"), ("Masala", "masala|chili powder")],
      ["Boil soaked chickpeas until soft (or drain canned ones).", "Cook onion, tomato and masala into a thick gravy.", "Add chickpeas and simmer 15 minutes."]),
    R("veg-pulao", "Vegetable Pulao", "Pakistani", 35, 4,
      [("Rice", "rice"), ("Carrot", "carrot"), ("Potato or peas", "potato|peas"), ("Onion", "onion"), ("Cumin", "cumin")],
      ["Fry onion and cumin, add chopped vegetables.", "Add washed rice and water (1 : 1.5) with salt.", "Cover and cook on low heat until the water is absorbed."]),
    R("masala-omelette", "Masala Omelette", "Pakistani", 15, 2,
      [("Eggs", "eggs"), ("Onion", "onion"), ("Tomato", "tomato"), ("Chili", "chili powder|capsicum")],
      ["Beat eggs with chopped onion, tomato, chili and salt.", "Pour into a hot oiled pan.", "Cook both sides until set."]),
    R("fish-fry", "Spiced Fish Fry", "Pakistani", 30, 3,
      [("Fish", "rohu|pomfret"), ("Chili powder", "chili powder"), ("Flour, garlic or ginger", "flour|garlic|ginger")],
      ["Marinate fish with chili powder, garlic or ginger and salt for 20 minutes.", "Coat lightly with flour.", "Shallow fry on medium heat until golden on both sides."]),
    R("raita", "Cucumber Raita", "Pakistani", 5, 3,
      [("Yogurt", "yogurt"), ("Cucumber", "cucumber"), ("Cumin", "cumin")],
      ["Whisk yogurt with a little salt.", "Stir in grated cucumber.", "Top with roasted cumin and chill."]),
    R("fruit-chaat", "Fruit Chaat", "Pakistani", 10, 3,
      [("Apple or banana", "apple|banana"), ("Another fruit", "orange|grapes|mango|pomegranate|guava|papaya|pineapple|strawberry|watermelon")],
      ["Chop the fruit into bite-size pieces.", "Toss with chaat masala or a pinch of salt and sugar.", "Chill for 10 minutes and serve."]),
    R("french-toast", "French Toast", "International", 15, 2,
      [("Bread", "bread"), ("Eggs", "eggs"), ("Milk", "milk"), ("Sugar", "sugar")],
      ["Whisk eggs, milk and sugar.", "Dip bread slices on both sides.", "Fry in a little butter or oil until golden."]),
    R("banana-oatmeal", "Banana Oatmeal", "International", 10, 1,
      [("Oats", "oats"), ("Milk", "milk"), ("Banana", "banana"), ("Honey or sugar", "honey|sugar")],
      ["Simmer oats in milk for 5 minutes.", "Top with sliced banana.", "Sweeten with honey or sugar."]),
    R("rice-kheer", "Rice Kheer", "Pakistani", 50, 4,
      [("Rice", "rice"), ("Milk", "milk"), ("Sugar", "sugar")],
      ["Boil washed rice in a little water until soft.", "Add milk and simmer, stirring often, until thick.", "Add sugar and cook 5 more minutes. Serve warm or chilled."]),
    R("tuna-sandwich", "Tuna Sandwich", "International", 10, 2,
      [("Bread", "bread"), ("Tuna", "tuna"), ("Onion or cucumber", "onion|cucumber")],
      ["Drain the tuna and mix with chopped onion or cucumber, salt and pepper.", "Spread on bread.", "Close, toast if you like, and serve."]),
]


def compute(db: Session, cuisine: Optional[str] = None):
    today = date.today()
    pool = []
    for i in db.query(InventoryItem).all():
        d = days_left(i, today)
        if i.quantity <= 0 or (d is not None and d < 0):
            continue
        pool.append((i.product.name.lower(), d))
    out = []
    for r in RECIPES:
        if cuisine and r["cuisine"].lower() != cuisine.lower():
            continue
        have, missing, exp = [], [], []
        for label, pat in r["ing"]:
            rx = re.compile(r"\b(?:" + pat + r")\b")
            hits = [d for n, d in pool if rx.search(n)]
            if hits:
                have.append(label)
                if any(d is not None and d <= 7 for d in hits):
                    exp.append(label)
            else:
                missing.append(label)
        if not have:
            continue
        out.append({"id": r["id"], "name": r["name"], "cuisine": r["cuisine"], "time_min": r["time_min"],
                    "servings": r["servings"], "match": round(len(have) / len(r["ing"]) * 100), "have": have,
                    "missing": missing, "uses_expiring": exp, "steps": r["steps"]})
    out.sort(key=lambda x: (-x["match"], -len(x["uses_expiring"]), x["time_min"]))
    return out, len(pool)


class RecipeAI(BaseModel):
    notes: Optional[str] = Field(None, max_length=200)


@router.get("")
def recipes(cuisine: Optional[str] = Query(None, max_length=20), db: Session = Depends(get_db)):
    items, n = compute(db, cuisine)
    return {"gemini_configured": configured(), "basis": BASIS, "pantry_count": n, "items": items}


@router.post("/ai")
def recipe_ai(body: RecipeAI, db: Session = Depends(get_db)):
    if not configured():
        raise HTTPException(400, "Gemini is not configured. Add GEMINI_API_KEY to backend\\.env and restart the backend.")
    today = date.today()
    names = []
    for i in sorted(db.query(InventoryItem).all(), key=lambda x: (x.expiry_date is None, x.expiry_date or date.max)):
        d = days_left(i, today)
        if i.quantity > 0 and not (d is not None and d < 0):
            names.append(i.product.name)
    names = names[:40]
    if not names:
        raise HTTPException(400, "Your inventory has no usable items to cook with.")
    prompt = ("Suggest 2 simple recipes (one Pakistani, one international) using mostly these ingredients, which are "
              "ordered with the soonest-to-expire first: " + ", ".join(names) + ". "
              + (f"Extra wishes: {body.notes}. " if body.notes else "")
              + "For each recipe give a title, ingredients list and short numbered steps. Be concise.")
    try:
        return {"text": gtext.generate(prompt, "You are a helpful home cooking assistant. Keep answers short and practical.")}
    except GeminiError as e:
        raise HTTPException(502, f"Gemini: {e}")