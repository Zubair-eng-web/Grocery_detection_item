"""Local open-vocabulary detector (YOLO-World, CPU). Private: no internet needed at scan time.
It detects only the classes listed in CLASSES. To add a vegetable or product, add one line there."""
from __future__ import annotations

import importlib.util
import logging
import threading
from pathlib import Path
from typing import List, Optional, Tuple

from app.database.seed import CATEGORIES
from app.detection.detector import Det, DetectorUnavailable, cv2, iou, tiles

log = logging.getLogger("freshscan.world")
CATS = {c.lower(): c for c in CATEGORIES}
WEIGHTS_NAME = "yolov8s-worldv2.pt"

# (prompt given to the model, label shown to the user, category). Unknown categories fall back to "Other Products".
CLASSES: List[Tuple[str, str, str]] = [
    # vegetables
    ("tomato", "Tomato", "Vegetables"), ("potato", "Potato", "Vegetables"), ("onion", "Onion", "Vegetables"),
    ("garlic", "Garlic", "Vegetables"), ("ginger", "Ginger", "Vegetables"), ("carrot", "Carrot", "Vegetables"),
    ("cucumber", "Cucumber", "Vegetables"), ("cauliflower", "Cauliflower", "Vegetables"),
    ("cabbage", "Cabbage", "Vegetables"), ("spinach leaves", "Spinach", "Vegetables"),
    ("okra", "Okra", "Vegetables"), ("eggplant", "Eggplant", "Vegetables"),
    ("green chili", "Green Chili", "Vegetables"), ("bell pepper", "Bell Pepper", "Vegetables"),
    ("pumpkin", "Pumpkin", "Vegetables"), ("radish", "Radish", "Vegetables"), ("turnip", "Turnip", "Vegetables"),
    ("bottle gourd", "Bottle Gourd", "Vegetables"), ("bitter gourd", "Bitter Gourd", "Vegetables"),
    ("ridge gourd", "Ridge Gourd", "Vegetables"), ("green peas", "Peas", "Vegetables"),
    ("corn cob", "Corn", "Vegetables"), ("coriander bunch", "Coriander", "Vegetables"),
    ("mint leaves", "Mint", "Vegetables"), ("lettuce", "Lettuce", "Vegetables"),
    ("broccoli", "Broccoli", "Vegetables"), ("sweet potato", "Sweet Potato", "Vegetables"),
    ("beetroot", "Beetroot", "Vegetables"), ("zucchini", "Zucchini", "Vegetables"),
    ("mushroom", "Mushroom", "Vegetables"), ("spring onion", "Spring Onion", "Vegetables"),
    ("celery", "Celery", "Vegetables"), ("green beans", "Green Beans", "Vegetables"),
    ("fenugreek leaves", "Fenugreek", "Vegetables"),
    # fruits
    ("apple", "Apple", "Fruits"), ("banana", "Banana", "Fruits"), ("orange", "Orange", "Fruits"),
    ("pear", "Pear", "Fruits"), ("grapes", "Grapes", "Fruits"), ("pomegranate", "Pomegranate", "Fruits"),
    ("mango", "Mango", "Fruits"), ("guava", "Guava", "Fruits"), ("lemon", "Lemon", "Fruits"),
    ("watermelon", "Watermelon", "Fruits"), ("melon", "Melon", "Fruits"), ("strawberry", "Strawberry", "Fruits"),
    ("pineapple", "Pineapple", "Fruits"), ("avocado", "Avocado", "Fruits"), ("kiwi fruit", "Kiwi", "Fruits"),
    ("papaya", "Papaya", "Fruits"), ("peach", "Peach", "Fruits"), ("plum", "Plum", "Fruits"),
    ("cherry", "Cherry", "Fruits"), ("dates fruit", "Dates", "Fruits"), ("coconut", "Coconut", "Fruits"),
    ("apricot", "Apricot", "Fruits"), ("fig", "Fig", "Fruits"), ("lychee", "Lychee", "Fruits"),
    # packaged and other groceries
    ("milk carton", "Milk", "Dairy"), ("cheese", "Cheese", "Dairy"), ("yogurt cup", "Yogurt", "Dairy"),
    ("egg", "Egg", "Dairy"), ("bread", "Bread", "Bakery"), ("rice bag", "Rice Bag", "Grains"),
    ("flour bag", "Flour Bag", "Grains"), ("sugar bag", "Sugar", "Grains"), ("noodles pack", "Noodles", "Grains"),
    ("cooking oil bottle", "Cooking Oil", "Oils"), ("juice bottle", "Juice", "Beverages"),
    ("soda can", "Soda Can", "Beverages"), ("water bottle", "Water Bottle", "Beverages"),
    ("tea box", "Tea", "Beverages"), ("canned food", "Canned Food", "Canned Food"),
    ("biscuit pack", "Biscuits", "Snacks"), ("chips bag", "Chips", "Snacks"),
    ("chocolate bar", "Chocolate", "Snacks"),
]
BY_PROMPT = {p: (label, CATS.get(cat.lower(), "Other Products")) for p, label, cat in CLASSES}
PROMPTS = [p for p, _l, _c in CLASSES]


def conf_for(threshold: float) -> float:
    """YOLO-World scores are lower than COCO YOLO scores, so the user's threshold is scaled down."""
    return round(min(0.5, max(0.1, float(threshold) * 0.4)), 3)


def dedupe(dets: List[Det], thr: float = 0.55) -> List[Det]:
    """Class-agnostic NMS: one physical object gets one label (the most confident one)."""
    kept: List[Det] = []
    for d in sorted(dets, key=lambda x: -(x.confidence or 0.0)):
        if not any(iou(k.box, d.box) > thr for k in kept):
            kept.append(d)
    return kept


class WorldDetector:
    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self._error: Optional[str] = None

    def weights_path(self) -> Path:
        return Path(__file__).resolve().parents[3] / "models" / WEIGHTS_NAME

    def status(self) -> dict:
        path = self.weights_path()
        reason = None
        if cv2 is None:
            reason = "OpenCV is not installed. Run scripts\\install_ai.ps1"
        elif importlib.util.find_spec("ultralytics") is None:
            reason = "Ultralytics is not installed. Run scripts\\install_ai.ps1"
        elif not path.is_file():
            reason = f"YOLO-World weights not found at {path}. Run scripts\\download_world.ps1"
        return {"available": reason is None, "reason": reason, "model_name": path.stem if reason is None else "none",
                "classes": len(CLASSES), "load_error": self._error, "loaded": self._model is not None}

    def _load(self):
        with self._lock:
            if self._model is None:
                try:
                    from ultralytics import YOLOWorld
                    m = YOLOWorld(str(self.weights_path()))
                    m.set_classes(PROMPTS)
                    self._model = m
                    self._error = None
                except Exception as e:  # noqa: BLE001
                    self._error = str(e)[:200]
                    log.exception("YOLO-World failed to load")
                    raise DetectorUnavailable(f"YOLO-World failed to load: {self._error}") from e
            return self._model

    def _run(self, img, conf: float, imgsz: int):
        model = self._load()
        with self._lock:
            return model.predict(img, conf=conf, imgsz=imgsz, iou=0.6, max_det=300, device="cpu", verbose=False)[0]

    @staticmethod
    def _collect(res, dx: int, dy: int, full_area: float, clip=None) -> List[Det]:
        out: List[Det] = []
        for b in res.boxes:
            prompt = str(res.names[int(b.cls[0])])
            mapped = BY_PROMPT.get(prompt)
            if not mapped:
                continue
            x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
            area = (x2 - x1) * (y2 - y1)
            if area < full_area * 0.0004 or area > full_area * 0.9:
                continue
            if clip:
                tw, th, left, top, right, bottom = clip
                if (left and x1 <= 2) or (top and y1 <= 2) or (right and x2 >= tw - 2) or (bottom and y2 >= th - 2):
                    continue
            out.append(Det(mapped[0], prompt, mapped[1], float(b.conf[0]), (x1 + dx, y1 + dy, x2 + dx, y2 + dy)))
        return out

    def detect(self, img, conf: float, tiled: bool = False) -> List[Det]:
        st = self.status()
        if not st["available"]:
            raise DetectorUnavailable(st["reason"])
        h, w = img.shape[:2]
        full = float(w * h)
        big = tiled and max(h, w) >= 900
        found = self._collect(self._run(img, conf, 960 if big else 640), 0, 0, full)
        if big:
            for x, y, tw, th in tiles(w, h, 3 if max(h, w) >= 2000 else 2):
                found += self._collect(self._run(img[y:y + th, x:x + tw], conf, 640), x, y, full,
                                       (tw, th, x > 0, y > 0, x + tw < w, y + th < h))
        return dedupe(found)


world = WorldDetector()