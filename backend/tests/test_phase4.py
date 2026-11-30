import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _pid(client):
    return client.get("/api/products?page_size=1").json()["items"][0]["id"]


def test_waste_flow(client):
    iid = client.post("/api/inventory", json={"product_id": _pid(client), "quantity": 3, "purchase_price": 100}).json()["id"]
    r = client.post("/api/waste", json={"item_id": iid, "quantity": 1, "reason": "Spoiled"})
    assert r.status_code == 201 and r.json()["remaining_quantity"] == 2
    assert client.post("/api/waste", json={"item_id": iid, "quantity": 50}).status_code == 400
    assert client.post("/api/waste", json={"item_id": iid, "quantity": 1, "reason": "Bogus"}).status_code == 422
    assert client.post("/api/waste", json={"item_id": 99999999, "quantity": 1}).status_code == 404
    d = client.get("/api/waste?days=30").json()
    assert d["summary"]["total_records"] >= 1 and "tips" in d and "at_risk" in d
    client.delete(f"/api/inventory/{iid}")


def test_prices_and_budget(client):
    d = client.get("/api/prices").json()
    assert "total_spent" in d and "budget" in d and len(d["by_category"]) > 0
    b = client.put("/api/prices/budget", json={"monthly_budget": 5000}).json()
    assert b["monthly_budget"] == 5000 and b["status"] in ("ok", "warning", "over")
    assert client.put("/api/prices/budget", json={"monthly_budget": -1}).status_code == 422
    assert client.get(f"/api/prices/product/{_pid(client)}").status_code == 200
    assert client.get("/api/prices/product/99999999").status_code == 404
    client.put("/api/prices/budget", json={"monthly_budget": 0})


def test_nutrition(client):
    f = client.get("/api/nutrition/foods").json()
    assert any(x["name"] == "Apple" and x["kcal"] == 52 for x in f["items"]) and "NOT read" in f["basis"]
    inv = client.get("/api/nutrition/inventory").json()
    assert inv["summary"]["total_items"] >= 50 and "kcal" in inv["summary"]


def test_recipes(client, monkeypatch):
    d = client.get("/api/recipes").json()
    assert "gemini_configured" in d and len(d["items"]) > 0
    assert all(0 < r["match"] <= 100 and r["steps"] for r in d["items"])
    monkeypatch.setattr(settings, "gemini_api_key", "")
    assert client.post("/api/recipes/ai", json={}).status_code == 400


def test_assistant(client, monkeypatch):
    client.delete("/api/assistant/history")
    r = client.post("/api/assistant/chat", json={"message": "what is expiring soon?"})
    assert r.status_code == 200 and r.json()["source"] == "rules" and r.json()["answer"]
    assert "recipe" in client.post("/api/assistant/chat", json={"message": "what can I cook?"}).json()["answer"].lower()
    assert len(client.get("/api/assistant/history").json()["items"]) == 4
    assert client.post("/api/assistant/chat", json={"message": ""}).status_code == 422
    monkeypatch.setattr(settings, "gemini_api_key", "")
    assert client.post("/api/assistant/chat", json={"message": "hi", "use_ai": True}).status_code == 400
    assert client.delete("/api/assistant/history").status_code == 204
    assert client.get("/api/assistant/history").json()["items"] == []