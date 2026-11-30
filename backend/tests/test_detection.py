import pytest

cv2 = pytest.importorskip("cv2")
import numpy as np  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.detection.detector import GROCERY_MAP, iou  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _png():
    img = np.full((240, 320, 3), 180, np.uint8)
    cv2.circle(img, (160, 120), 50, (0, 0, 255), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _scan(client, data=None, name="a.png", mime="image/png", source="upload"):
    return client.post("/api/detection/scan", files=[("files", (name, data or _png(), mime))], data={"source": source})


def test_iou_and_mapping():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert "apple" in GROCERY_MAP


def test_status(client):
    r = client.get("/api/detection/status")
    assert r.status_code == 200
    assert "available" in r.json() and len(r.json()["supported_classes"]) > 0


def test_scan_and_images(client):
    r = _scan(client)
    assert r.status_code == 201
    d = r.json()
    assert d["image_count"] == 1 and len(d["images"]) == 1 and d["status"] in ("completed", "no_model")
    for kind in ("original", "annotated"):
        img = client.get(d["images"][0][f"{kind}_url"])
        assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"


def test_rejects_bad_files(client, monkeypatch):
    assert _scan(client, data=b"not an image", name="a.txt", mime="text/plain").status_code == 415
    assert client.post("/api/detection/scan", files=[("files", ("a.png", _png(), "image/png"))],
                       data={"source": "bogus"}).status_code == 400
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    assert _scan(client).status_code == 413


def test_manual_correct_save_flow(client):
    sid = _scan(client).json()["id"]
    assert client.post(f"/api/detection/sessions/{sid}/results",
                       json={"label": "Apple", "category": "Fruits", "count": 2}).status_code == 201
    res = [x for x in client.get(f"/api/detection/sessions/{sid}").json()["results"] if x["is_manual"]]
    assert len(res) == 2
    assert client.patch(f"/api/detection/results/{res[1]['id']}", json={"status": "rejected"}).json()["status"] == "rejected"
    body = {"location": "Refrigerator", "items": [{"label": "Apple", "category": "Fruits", "quantity": 1, "result_ids": [res[0]["id"]]}]}
    assert client.post(f"/api/detection/sessions/{sid}/save-to-inventory", json=body).status_code == 200
    inv = client.get("/api/inventory?search=Apple&sort=created&order=desc").json()["items"]
    assert inv[0]["data_source"] == "detected"
    assert client.post(f"/api/detection/sessions/{sid}/save-to-inventory", json=body).status_code == 409
    bad = {"location": "Pantry", "items": [{"label": "Thing", "category": "Nope", "quantity": 1}]}
    assert client.post(f"/api/detection/sessions/{sid}/save-to-inventory", json=bad).status_code == 422
    assert "label" in client.get(f"/api/detection/sessions/{sid}/export.csv").text


def test_sessions_list_and_delete(client):
    sid = _scan(client).json()["id"]
    assert client.get("/api/detection/sessions").json()["total"] >= 1
    assert client.delete(f"/api/detection/sessions/{sid}").status_code == 204
    assert client.get(f"/api/detection/sessions/{sid}").status_code == 404