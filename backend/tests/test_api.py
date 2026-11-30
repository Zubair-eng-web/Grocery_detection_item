import os

DB_FILE = "test_freshscan.db"
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)
os.environ["DATABASE_URL"] = f"sqlite:///./{DB_FILE}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"


def test_seed_counts(client):
    assert client.get("/api/products?page_size=1").json()["total"] >= 150
    assert client.get("/api/inventory?page_size=1").json()["total"] >= 100
    assert len(client.get("/api/categories").json()) == 17


def test_dashboard(client):
    d = client.get("/api/dashboard?days=30").json()
    assert d["kpis"]["total_items"] >= 100
    assert d["meta"]["has_demo_data"] is True
    assert len(d["charts"]["category_distribution"]) > 0


def test_dashboard_bad_range(client):
    assert client.get("/api/dashboard?start=2026-02-01&end=2026-01-01").status_code == 400


def test_inventory_crud(client):
    pid = client.get("/api/products?page_size=1").json()["items"][0]["id"]
    r = client.post("/api/inventory", json={"product_id": pid, "quantity": 3, "purchase_price": 100})
    assert r.status_code == 201
    iid = r.json()["id"]
    assert client.post(f"/api/inventory/{iid}/adjust", json={"delta": -1}).json()["quantity"] == 2
    assert client.post(f"/api/inventory/{iid}/adjust", json={"delta": -10}).status_code == 400
    assert client.put(f"/api/inventory/{iid}", json={"location": "Freezer"}).json()["location"] == "Freezer"
    assert client.delete(f"/api/inventory/{iid}").status_code == 204
    assert client.get(f"/api/inventory/{iid}").status_code == 404


def test_inventory_validation(client):
    assert client.post("/api/inventory", json={"product_id": 1, "quantity": -5}).status_code == 422
    assert client.get("/api/inventory?status=bogus").status_code == 400