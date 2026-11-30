from datetime import date

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.ocr_expiry import apply_expiry, parse_dates
from app.main import app
from app.models import ExpiryRecord, InventoryItem, Product, ProductCategory

client = TestClient(app)
TODAY = date(2026, 12, 1)


@pytest.fixture()
def mem_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Product.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def test_expiry_beats_manufacture():
    c = parse_dates("MFG 01/12/2025  EXP 01/12/2026", TODAY)
    assert c[0]["date"] == "2026-12-01" and c[0]["kind"] == "expiry"
    assert any(x["kind"] == "manufacture" for x in c)


def test_month_name_formats():
    assert parse_dates("BEST BEFORE 15 DEC 2026", TODAY)[0]["date"] == "2026-12-15"
    assert parse_dates("Exp 15-Jan-27", TODAY)[0]["date"] == "2027-01-15"


def test_month_year_is_month_end():
    assert parse_dates("EXP: 12/2027", TODAY)[0]["date"] == "2027-12-31"
    assert parse_dates("Best before DEC 2027", TODAY)[0]["date"] == "2027-12-31"


def test_short_year_and_day_first():
    assert parse_dates("Use by 3-1-27", TODAY)[0]["date"] == "2027-01-03"


def test_no_date_and_garbage():
    assert parse_dates("Basmati rice 5 kg premium quality", TODAY) == []
    assert parse_dates("EXP 45/45/2026", TODAY) == []


def test_apply_saves_expiry_and_history(mem_db):
    cat = ProductCategory(name="Dairy")
    mem_db.add(cat)
    mem_db.flush()
    p = Product(name="Milk", sku="T1", category_id=cat.id)
    mem_db.add(p)
    mem_db.flush()
    item = InventoryItem(product_id=p.id, quantity=1)
    mem_db.add(item)
    mem_db.commit()
    res = apply_expiry(mem_db, item.id, date(2027, 1, 1), 0.8)
    assert res["ok"]
    assert mem_db.get(InventoryItem, item.id).expiry_date == date(2027, 1, 1)
    recs = mem_db.query(ExpiryRecord).all()
    assert len(recs) == 1 and recs[0].source == "ocr" and recs[0].verified


def test_apply_missing_item(mem_db):
    with pytest.raises(HTTPException) as e:
        apply_expiry(mem_db, 999, date(2027, 1, 1), None)
    assert e.value.status_code == 404


def test_endpoints():
    s = client.get("/api/ocr/status")
    assert s.status_code == 200 and "available" in s.json()
    r = client.post("/api/ocr/expiry-date", files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert r.status_code in (400, 503)