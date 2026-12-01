from app.api.detection import _merge
from app.detection.detector import Det


def d(label, raw, box, conf=None):
    return Det(label, raw, "Fruits", conf, box)


def test_gemini_name_wins_when_yolo_name_differs():
    yolo = [d("Apple", "apple", (0, 0, 100, 100), 0.6)]
    gem = [d("Pear", "gemini", (5, 5, 100, 100))]
    out = _merge(yolo, gem)
    assert [x.label for x in out] == ["Pear"]


def test_yolo_kept_when_same_name():
    yolo = [d("Apple", "apple", (0, 0, 100, 100), 0.8)]
    gem = [d("Green Apple", "gemini", (2, 2, 100, 100))]
    out = _merge(yolo, gem)
    assert len(out) == 1 and out[0].confidence == 0.8


def test_gemini_only_items_added_and_duplicates_skipped():
    yolo = [d("Apple", "apple", (0, 0, 100, 100), 0.8)]
    gem = [d("Milk", "gemini", (300, 0, 400, 100)), d("Milk", "gemini", (302, 2, 400, 100))]
    out = _merge(yolo, gem)
    assert sorted(x.label for x in out) == ["Apple", "Milk"]