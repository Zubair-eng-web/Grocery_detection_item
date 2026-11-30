import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _pid(client):
    return client.get("/api/products?page_size=1").json()["items"][0]["id"]


def test_barcode_lookup(client):
    prods = client.get("/api/products?page_size=100").json()["items"]
    p = next(x for x in prods if x["barcode"])
    r = client.get(f"/api/barcode/{p['barcode']}").json()
    assert r["found"] and r["valid_checksum"] and r["product"]["id"] == p["id"]
    assert client.get("/api/barcode/00000000").json()["found"] is False
    assert client.get("/api/barcode/abc").status_code == 400


def test_expiry_and_freshness(client):
    iid = client.post("/api/inventory", json={"product_id": _pid(client), "quantity": 2}).json()["id"]
    r = client.post(f"/api/expiry/{iid}", json={"expiry_date": "2099-01-01"})
    assert r.status_code == 200 and r.json()["expiry_date"] == "2099-01-01"
    assert client.post(f"/api/expiry/{iid}", json={"expiry_date": "2000-01-01"}).status_code == 422
    assert client.post("/api/expiry/99999999", json={"expiry_date": "2099-01-01"}).status_code == 404
    d = client.get("/api/expiry").json()
    assert d["summary"]["total"] >= 100 and any(i["id"] == iid for i in d["items"])
    f = client.get("/api/freshness?scope=all").json()
    row = next(x for x in f["items"] if x["id"] == iid)
    assert row["level"] == "fresh" and row["score"] >= 90
    assert "NOT an image-based" in f["basis"]
    client.delete(f"/api/inventory/{iid}")


def test_shopping_flow(client):
    lst = client.post("/api/shopping-lists", json={"name": "Test list"}).json()
    lid = lst["id"]
    r = client.post(f"/api/shopping-lists/{lid}/items", json={"product_id": _pid(client), "quantity": 2})
    assert r.status_code == 201
    iid = r.json()["id"]
    assert client.patch(f"/api/shopping-lists/items/{iid}", json={"purchased": True}).json()["purchased"] is True
    assert client.patch(f"/api/shopping-lists/items/{iid}", json={"quantity": -1}).status_code == 422
    d = client.get(f"/api/shopping-lists/{lid}").json()
    assert d["item_count"] == 1 and d["done_count"] == 1
    assert client.post(f"/api/shopping-lists/{lid}/suggest").json()["added"] >= 0
    assert client.post("/api/shopping-lists", json={"name": "x"}).status_code == 422
    assert client.delete(f"/api/shopping-lists/{lid}").status_code == 204
    assert client.get(f"/api/shopping-lists/{lid}").status_code == 404