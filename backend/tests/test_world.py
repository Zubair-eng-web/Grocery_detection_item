from fastapi.testclient import TestClient

from app.detection.detector import Det
from app.detection.world import BY_PROMPT, CLASSES, conf_for, dedupe, world
from app.main import app

client = TestClient(app)


def test_vegetables_fruits_and_packaged_are_covered():
    labels = {c[1] for c in CLASSES}
    for v in ["Tomato", "Potato", "Onion", "Okra", "Bitter Gourd", "Bottle Gourd", "Cauliflower",
              "Spinach", "Green Chili", "Eggplant", "Mango", "Pomegranate", "Milk", "Rice Bag"]:
        assert v in labels
    assert len(CLASSES) >= 60


def test_prompts_are_unique_and_mapped():
    prompts = [c[0] for c in CLASSES]
    assert len(prompts) == len(set(prompts)) == len(BY_PROMPT)


def test_dedupe_one_label_per_object():
    a = Det("Apple", "apple", "Fruits", 0.4, (0, 0, 100, 100))
    b = Det("Orange", "orange", "Fruits", 0.7, (3, 3, 100, 100))
    c = Det("Milk", "milk carton", "Dairy", 0.3, (300, 0, 400, 100))
    out = dedupe([a, b, c])
    assert sorted(x.label for x in out) == ["Milk", "Orange"]


def test_conf_scaling_stays_in_range():
    assert conf_for(0.5) == 0.2
    assert conf_for(0.1) == 0.1
    assert conf_for(0.95) == 0.38


def test_status_shapes():
    st = world.status()
    assert "available" in st and st["classes"] == len(CLASSES)
    j = client.get("/api/detection/status").json()
    assert "world" in j and "available" in j["world"]


def test_world_mode_accepted_by_scan_validation():
    r = client.post("/api/detection/scan", data={"mode": "bogus"},
                    files=[("files", ("t.jpg", b"x", "image/jpeg"))])
    assert r.status_code == 400