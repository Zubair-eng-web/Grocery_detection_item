import pytest

cv2 = pytest.importorskip("cv2")
import numpy as np  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.ai import gemini  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.detection.detector import Det, nms, tiles  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _png():
    img = np.full((240, 320, 3), 180, np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _scan(client, mode):
    return client.post("/api/detection/scan", files=[("files", ("a.png", _png(), "image/png"))],
                       data={"source": "upload", "mode": mode})


def test_tiles_cover_image():
    t = tiles(1000, 800, 2)
    assert len(t) == 4
    assert max(x + w for x, _y, w, _h in t) == 1000 and max(y + h for _x, y, _w, h in t) == 800


def test_nms_keeps_best_duplicate():
    a = Det("Apple", "apple", "Fruits", 0.9, (0, 0, 10, 10))
    b = Det("Apple", "apple", "Fruits", 0.6, (1, 1, 10, 10))
    c = Det("Apple", "apple", "Fruits", 0.7, (50, 50, 60, 60))
    assert [d.confidence for d in nms([a, b, c])] == [0.9, 0.7]


def test_parse_gemini_output():
    text = '{"items":[{"name":"apple","category":"fruits","box_2d":[100,100,300,300]},{"name":"x","box_2d":[0,0,0,0]}]}'
    items = gemini.parse_items(text, 1000, 500)
    assert len(items) == 1 and items[0].label == "Apple" and items[0].category == "Fruits"
    assert items[0].box == (100.0, 50.0, 300.0, 150.0) and items[0].confidence is None
    cut = '{"items":[{"name":"Tomato","category":"Vegetables","box_2d":[0,0,500,500]},{"name":"Ban'
    assert [d.label for d in gemini.parse_items(cut, 100, 100)] == ["Tomato"]


def test_mode_validation(client, monkeypatch):
    assert _scan(client, "bogus").status_code == 400
    monkeypatch.setattr(settings, "gemini_api_key", "")
    assert _scan(client, "gemini").status_code == 400


def test_gemini_mode_scan(client, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini, "detect_items", lambda jpeg, w, h: [Det("Mango", "gemini", "Fruits", None, (10, 10, 100, 100))])
    d = _scan(client, "gemini").json()
    assert d["status"] == "completed" and d["results"][0]["label"] == "Mango" and d["results"][0]["confidence"] is None
    assert "gemini_estimate" in client.get(f"/api/detection/sessions/{d['id']}/export.csv").text
    c = _scan(client, "combined").json()
    assert any(r["label"] == "Mango" for r in c["results"])