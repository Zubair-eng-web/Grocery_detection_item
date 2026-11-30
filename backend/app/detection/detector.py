"""YOLO grocery detector. CPU only, lazy loaded. Never downloads weights automatically."""
from __future__ import annotations

import importlib.util
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings

try:
    import cv2
    import numpy as np
except ImportError:  # AI extras not installed yet
    cv2 = None
    np = None

log = logging.getLogger("freshscan.detector")

# The pretrained COCO model knows only these grocery-relevant classes: raw name -> (label, category)
GROCERY_MAP: Dict[str, Tuple[str, str]] = {
    "apple": ("Apple", "Fruits"), "banana": ("Banana", "Fruits"), "orange": ("Orange", "Fruits"),
    "broccoli": ("Broccoli", "Vegetables"), "carrot": ("Carrot", "Vegetables"),
    "sandwich": ("Sandwich", "Bakery"), "donut": ("Donut", "Bakery"), "cake": ("Cake", "Bakery"),
    "pizza": ("Pizza", "Other Products"), "hot dog": ("Hot Dog", "Other Products"),
}
CATEGORY_COLORS = {"Fruits": (22, 115, 249), "Vegetables": (94, 197, 34), "Bakery": (8, 179, 234)}
DEFAULT_COLOR = (136, 148, 13)


class DetectorUnavailable(RuntimeError):
    pass


@dataclass
class Det:
    label: str
    raw_label: str
    category: str
    confidence: Optional[float]  # None for Gemini estimates
    box: Tuple[float, float, float, float]


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    ix1, iy1, ix2, iy2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def nms(dets: List[Det], thr: float = 0.5) -> List[Det]:
    kept: List[Det] = []
    for d in sorted(dets, key=lambda x: -(x.confidence or 0.0)):
        if not any(k.label == d.label and iou(k.box, d.box) > thr for k in kept):
            kept.append(d)
    return kept


def tiles(w: int, h: int, n: int = 2, overlap: float = 0.25) -> List[Tuple[int, int, int, int]]:
    tw, th = min(w, int(w / n * (1 + overlap))), min(h, int(h / n * (1 + overlap)))
    xs = [round(i * (w - tw) / (n - 1)) for i in range(n)]
    ys = [round(i * (h - th) / (n - 1)) for i in range(n)]
    return [(x, y, tw, th) for y in ys for x in xs]


def looks_like_image(data: bytes) -> bool:
    return (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"
            or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"))


def require_cv() -> None:
    if cv2 is None:
        raise DetectorUnavailable("OpenCV is not installed. Run scripts\\install_ai.ps1")


def decode_image(data: bytes):
    require_cv()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    return img if img is not None and img.size else None


def resize_max(img, side: int):
    h, w = img.shape[:2]
    scale = side / max(h, w)
    if scale >= 1:
        return img
    return cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)


def encode_jpeg(img, quality: int = 88) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Could not encode image")
    return buf.tobytes()


def annotate(img, items: List[dict]):
    out = img.copy()
    h, w = out.shape[:2]
    th = max(2, round(max(h, w) / 500))
    fs = max(0.5, max(h, w) / 1400)
    for it in items:
        x1, y1, x2, y2 = [int(v) for v in it["box"]]
        color = CATEGORY_COLORS.get(it.get("category") or "", DEFAULT_COLOR)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, th)
        text = it["label"] + (f" {int(it['confidence'] * 100)}%" if it.get("confidence") is not None else "")
        (tw, tht), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, 1)
        ytop = max(0, y1 - tht - base - 4)
        cv2.rectangle(out, (x1, ytop), (x1 + tw + 6, ytop + tht + base + 4), color, -1)
        cv2.putText(out, text, (x1 + 3, ytop + tht + 1), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), 1, cv2.LINE_AA)
    return out


class Detector:
    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self._error: Optional[str] = None

    def weights_path(self) -> Path:
        if settings.yolo_model_path:
            return Path(settings.yolo_model_path).expanduser()
        d = Path(__file__).resolve().parents[3] / "models"
        for name in ("yolov8m.pt", "yolov8s.pt", "yolov8n.pt"):  # prefer the largest downloaded model
            if (d / name).is_file():
                return d / name
        return d / "yolov8n.pt"

    def status(self) -> dict:
        path = self.weights_path()
        reason = None
        if cv2 is None:
            reason = "OpenCV is not installed. Run scripts\\install_ai.ps1"
        elif importlib.util.find_spec("ultralytics") is None:
            reason = "Ultralytics (YOLO) is not installed. Run scripts\\install_ai.ps1"
        elif not path.is_file():
            reason = f"Model weights not found at {path}. Run scripts\\download_model.ps1"
        return {
            "available": reason is None, "reason": reason,
            "model_name": path.stem if reason is None else "none",
            "weights_path": str(path), "device": "cpu", "load_error": self._error,
            "supported_classes": [{"raw": k, "label": v[0], "category": v[1]} for k, v in GROCERY_MAP.items()],
        }

    def _load(self):
        with self._lock:
            if self._model is None:
                try:
                    from ultralytics import YOLO
                    self._model = YOLO(str(self.weights_path()))
                    self._error = None
                except Exception as e:  # noqa: BLE001
                    self._error = str(e)[:200]
                    log.exception("YOLO model failed to load")
                    raise DetectorUnavailable(f"Model failed to load: {self._error}") from e
            return self._model

    def _run(self, img, conf: float, imgsz: int):
        model = self._load()
        with self._lock:
            return model.predict(img, conf=conf, imgsz=imgsz, iou=0.6, max_det=300, device="cpu", verbose=False)[0]

    @staticmethod
    def _collect(res, dx: int, dy: int, clip=None) -> Tuple[List[Det], int]:
        out: List[Det] = []
        ignored = 0
        for b in res.boxes:
            raw = str(res.names[int(b.cls[0])])
            mapped = GROCERY_MAP.get(raw)
            if not mapped:
                ignored += 1
                continue
            x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
            if clip:  # drop boxes cut by an inner tile edge, the neighbouring tile sees them whole
                tw, th, left, top, right, bottom = clip
                if (left and x1 <= 2) or (top and y1 <= 2) or (right and x2 >= tw - 2) or (bottom and y2 >= th - 2):
                    continue
            out.append(Det(mapped[0], raw, mapped[1], float(b.conf[0]), (x1 + dx, y1 + dy, x2 + dx, y2 + dy)))
        return out, ignored

    def detect(self, img, conf: float, tiled: bool = False) -> Tuple[List[Det], int]:
        st = self.status()
        if not st["available"]:
            raise DetectorUnavailable(st["reason"])
        h, w = img.shape[:2]
        big = tiled and max(h, w) >= 900
        found, ignored = self._collect(self._run(img, conf, 960 if big else 640), 0, 0)
        if big:
            for x, y, tw, th in tiles(w, h, 3 if max(h, w) >= 2000 else 2):
                part, _ = self._collect(self._run(img[y:y + th, x:x + tw], conf, 640), x, y,
                                        (tw, th, x > 0, y > 0, x + tw < w, y + th < h))
                found += part
        return nms(found, 0.5), ignored


detector = Detector()