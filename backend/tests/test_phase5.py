import pytest
from fastapi.testclient import TestClient

from app.api.analytics import _safe
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_analytics_default_and_compare(client):
    d = client.get("/api/analytics?days=30").json()
    assert d["range"]["days"] == 30 and d["previous"]["end"] < d["range"]["start"]
    for k in ("spending", "purchases", "waste_cost", "waste_records", "consumed_units", "scans"):
        assert {"current", "previous", "change_pct"} <= set(d["metrics"][k])
    assert len(d["spending_trend"]) >= 4 and "basis" in d
    assert isinstance(d["category_compare"], list) and isinstance(d["top_products"], list)


def test_analytics_custom_and_validation(client):
    ok = client.get("/api/analytics?start=2026-01-01&end=2026-01-31")
    assert ok.status_code == 200 and ok.json()["range"]["days"] == 31
    assert client.get("/api/analytics?start=2026-02-01&end=2026-01-01").status_code == 400
    assert client.get("/api/analytics?start=2026-02-01").status_code == 400
    assert client.get("/api/analytics?start=2020-01-01&end=2026-01-01").status_code == 400


def test_exports(client):
    for kind in ("spending", "waste", "consumption", "inventory"):
        r = client.get(f"/api/analytics/export/csv?kind={kind}&days=90")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
        assert "attachment" in r.headers["content-disposition"] and len(r.text.splitlines()) >= 1
    assert "total_pkr" in client.get("/api/analytics/export/csv?kind=spending&days=90").text
    assert client.get("/api/analytics/export/csv?kind=bogus").status_code == 400


def test_csv_injection_guard():
    assert _safe("=1+1") == "'=1+1" and _safe("@x") == "'@x" and _safe("Apple") == "Apple" and _safe(5) == 5