from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai import text as gtext
from app.ai.gemini import GeminiError, configured
from app.api.prices import budget_info
from app.api.recipes import compute
from app.database.session import get_db
from app.models import ChatMessage, InventoryItem, WasteRecord
from app.services.inventory import stock_status

router = APIRouter(prefix="/api/assistant", tags=["assistant"])
HELP = ("I can answer from your real inventory data. Try asking: what is expiring soon, what is low in stock, "
        "how much did I spend this month, how much food did I waste, what can I cook, or how many items do I have.")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    use_ai: bool = False


def _lists(db: Session):
    today = date.today()
    items = db.query(InventoryItem).all()
    exp = [i for i in items if i.expiry_date and i.quantity > 0 and 0 <= (i.expiry_date - today).days <= 7]
    expired = [i for i in items if i.expiry_date and i.quantity > 0 and i.expiry_date < today]
    low = [i for i in items if stock_status(i, today) in ("low_stock", "out_of_stock")]
    exp.sort(key=lambda i: i.expiry_date)
    return items, exp, expired, low


def _names(rows, n=6):
    return ", ".join(i.product.name for i in rows[:n]) + (f" and {len(rows) - n} more" if len(rows) > n else "")


def _waste30(db: Session) -> float:
    return float(db.query(func.coalesce(func.sum(WasteRecord.estimated_cost), 0)).filter(
        WasteRecord.created_at >= datetime.now() - timedelta(days=30)).scalar() or 0)


def rule_answer(db: Session, msg: str) -> str:
    m = msg.lower()
    has = lambda *w: any(x in m for x in w)  # noqa: E731
    items, exp, expired, low = _lists(db)
    out = []
    if has("expir", "kharab", "spoil", "fresh", "use soon"):
        out.append((f"{len(exp)} item(s) expire within 7 days: {_names(exp)}." if exp else "Nothing expires in the next 7 days.")
                   + (f" {len(expired)} expired item(s) are still in stock: {_names(expired)}." if expired else ""))
    if has("low", "stock", "restock", "run out", "running out", "shopping", "buy", "khareed"):
        out.append(f"{len(low)} item(s) are low or out of stock: {_names(low)}. Use Shopping List > Add low-stock items."
                   if low else "No items are low on stock right now.")
    if has("spend", "spent", "budget", "price", "cost", "kharch", "money"):
        b = budget_info(db)
        s = f"You spent Rs {b['spent_this_month']:,} this month."
        s += (f" Your budget is Rs {b['monthly_budget']:,.0f} ({b['percent']}% used)." if b["monthly_budget"] > 0
              else " No monthly budget is set yet (Price Intelligence page).")
        out.append(s)
    if has("waste", "throw", "discard"):
        out.append(f"Estimated food waste in the last 30 days: Rs {_waste30(db):,.0f}. {len(expired)} expired item(s) are still in your inventory.")
    if has("how many", "total", "inventory", "value", "items"):
        val = sum(i.quantity * (i.product.est_market_price or 0) for i in items if i.quantity > 0)
        out.append(f"You have {len(items)} inventory items worth about Rs {val:,.0f} (estimated catalog prices).")
    if has("cook", "recipe", "dinner", "lunch", "breakfast", "eat", "pak"):
        rs, _n = compute(db)
        out.append("Recipe ideas from your inventory: " + "; ".join(f"{r['name']} ({r['match']}% of ingredients)" for r in rs[:3]) + "."
                   if rs else "I could not match any recipe to your current items.")
    return "\n\n".join(out) if out else HELP


def _context(db: Session) -> str:
    items, exp, expired, low = _lists(db)
    b = budget_info(db)
    return (f"Inventory items: {len(items)}. Expiring within 7 days: {_names(exp, 10) or 'none'}. "
            f"Expired but still in stock: {_names(expired, 10) or 'none'}. Low or out of stock: {_names(low, 10) or 'none'}. "
            f"Spent this month: Rs {b['spent_this_month']}. Monthly budget: Rs {b['monthly_budget']:.0f}. "
            f"Waste cost last 30 days: Rs {_waste30(db):.0f}. Currency is PKR.")


def _out(m: ChatMessage) -> dict:
    return {"id": m.id, "role": m.role, "text": m.text, "source": m.source, "created_at": m.created_at}


@router.get("/history")
def history(db: Session = Depends(get_db)):
    rows = db.query(ChatMessage).order_by(ChatMessage.id.desc()).limit(50).all()
    return {"gemini_configured": configured(), "items": [_out(m) for m in reversed(rows)]}


@router.delete("/history", status_code=204)
def clear_history(db: Session = Depends(get_db)):
    db.query(ChatMessage).delete()
    db.commit()
    return Response(status_code=204)


@router.post("/chat")
def chat(body: ChatIn, db: Session = Depends(get_db)):
    msg = body.message.strip()
    if not msg:
        raise HTTPException(422, "Message cannot be empty")
    source = "rules"
    if body.use_ai:
        if not configured():
            raise HTTPException(400, "Gemini is not configured. Add GEMINI_API_KEY to backend\\.env and restart the backend.")
        try:
            answer = gtext.generate(f"Data about the user's grocery inventory:\n{_context(db)}\n\nQuestion: {msg}",
                                    "You are a grocery assistant. Answer briefly using ONLY the data given. "
                                    "If the data does not contain the answer, say so.")
            source = "gemini"
        except GeminiError as e:
            raise HTTPException(502, f"Gemini: {e}")
    else:
        answer = rule_answer(db, msg)
    db.add(ChatMessage(role="user", text=msg, source=source))
    db.add(ChatMessage(role="assistant", text=answer, source=source))
    db.commit()
    return {"answer": answer, "source": source}