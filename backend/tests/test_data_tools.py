from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.data_tools import clear_demo_data, parse_csv, run_import
from app.database.seed import seed_all
from app.main import app
from app.models import InventoryItem, Product

client = TestClient(app)


@pytest.fixture()
def mem_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Product.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def test_parse_valid_and_invalid():
    text = ("name,category,quantity,unit,price,expiry_date\n"
            "Rice,Grains,5,kg,420,2027-01-01\n"
            ",Grains,1,kg,10,\n"
            "Milk,Dairy,abc,litre,290,\n"
            "Tea,Beverages,2,pack,500,31/12/2027\n"
            "=HYPERLINK(x),Other,1,pack,0,\n")
    rows, errors, total = parse_csv(text)
    assert total == 5
    assert [r["name"] for r in rows] == ["Rice", "Tea", "HYPERLINK(x)"]
    assert [e["row"] for e in errors] == [3, 4]
    assert rows[1]["expiry_date"] == date(2027, 12, 31)


def test_parse_requires_columns():
    with pytest.raises(ValueError):
        parse_csv("foo,bar\n1,2\n")


def test_import_creates_real_data(mem_db):
    csv_text = "name,category,quantity,price\nRice,Grains,5,420\nRice,Grains,2,430\nMilk,Dairy,1,290\n"
    dry = run_import(mem_db, csv_text, dry_run=True)
    assert dry["rows_ok"] == 3 and dry["items_created"] == 0
    assert mem_db.query(InventoryItem).count() == 0
    res = run_import(mem_db, csv_text)
    assert res["items_created"] == 3
    assert res["products_created"] == 2
    assert res["categories_created"] == 2
    items = mem_db.query(InventoryItem).all()
    assert len(items) == 3 and all(not i.is_demo for i in items)


def test_clear_demo_keeps_real_data(mem_db):
    seed_all(mem_db)
    assert mem_db.query(InventoryItem).filter(InventoryItem.is_demo.is_(True)).count() > 0
    run_import(mem_db, "name,category,quantity\nMy Rice,Grains,3\n")
    demo_prod = mem_db.query(Product).filter(Product.is_demo.is_(True)).first()
    mem_db.add(InventoryItem(product_id=demo_prod.id, quantity=1, is_demo=False))
    mem_db.commit()
    res = clear_demo_data(mem_db)
    assert res["ok"]
    assert mem_db.query(InventoryItem).filter(InventoryItem.is_demo.is_(True)).count() == 0
    assert mem_db.query(InventoryItem).count() == 2
    assert mem_db.query(Product).filter(Product.is_demo.is_(True)).count() == 1
    assert mem_db.query(Product).filter(Product.name == "My Rice").count() == 1


def test_endpoints_registered():
    r = client.get("/api/data/csv-template")
    assert r.status_code == 200 and r.text.startswith("name,category")
    s = client.get("/api/data/summary")
    assert s.status_code == 200 and "demo_total" in s.json()
    assert client.post("/api/data/clear-demo").status_code == 400
    ok = client.post("/api/data/import-csv?dry_run=true",
                     files={"file": ("t.csv", b"name,quantity\nRice,2\n", "text/csv")})
    assert ok.status_code == 200 and ok.json()["rows_ok"] == 1 and ok.json()["items_created"] == 0
    bad = client.post("/api/data/import-csv?dry_run=true",
                      files={"file": ("t.csv", b"foo,bar\n1,2\n", "text/csv")})
    assert bad.status_code == 400