"""Second-stage classifier: crop every detected box and name it with CLIP (zero-shot).
YOLO-World finds the boxes, CLIP decides what is inside. Falls back to the input if CLIP is unavailable."""
from __future__ import annotations

import importlib.util
import logging
import threading
from pathlib import Path
from typing import List, Tuple

from app.detection.detector import Det, cv2
from app.detection.world import CLASSES, dedupe

log = logging.getLogger("freshscan.clip")
MIN_PROB = 0.30
HINT = {"Fruits": "fruit", "Vegetables": "vegetable"}
LOCAL = Path(__file__).resolve().parents[2] / "weights" / "clip" / "ViT-B-32.pt"
MEAN = (0.48145466, 0.4578275, 0.40821073)
STD = (0.26862954, 0.26130258, 0.27577711)


def available() -> bool:
    return importlib.util.find_spec("open_clip") is not None and cv2 is not None


def square_box(box, w: int, h: int, pad: float = 0.08) -> Tuple[int, int, int, int]:
    x1, y1, x2, y2 = box
    side = max(x2 - x1, y2 - y1) * (1 + pad * 2)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    half = side / 2
    a, b = int(max(0, cx - half)), int(max(0, cy - half))
    c, d = int(min(w, cx + half)), int(min(h, cy + half))
    return a, b, max(a + 1, c), max(b + 1, d)


class ClipRefiner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._tok = None
        self._text = None
        self._labels: List[Tuple[str, str, str]] = []

    def _load(self):
        import open_clip
        import torch
        with self._lock:
            if self._model is not None:
                return
            model = None
            if LOCAL.is_file():
                try:
                    model = open_clip.openai.load_openai_model(str(LOCAL), device="cpu")
                except Exception as e:  # noqa: BLE001
                    log.warning("local CLIP file not usable (%s), downloading", str(e)[:100])
            if model is None:
                model, _, _ = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai", device="cpu")
            model.eval()
            tok = open_clip.get_tokenizer("ViT-B-32")
            texts, labels = [], []
            for prompt, label, cat in CLASSES:
                hint = HINT.get(cat, "grocery product")
                texts.append(f"a photo of {prompt}, a {hint}.")
                labels.append((prompt, label, cat))
            with torch.no_grad():
                t = model.encode_text(tok(texts))
                t = t / t.norm(dim=-1, keepdim=True)
            self._model, self._tok, self._text, self._labels = model, tok, t, labels

    def _prep(self, crop):
        import numpy as np
        import torch
        rgb = cv2.cvtColor(cv2.resize(crop, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        x = torch.from_numpy(rgb.astype(np.float32) / 255.0).permute(2, 0, 1)
        return (x - torch.tensor(MEAN).view(3, 1, 1)) / torch.tensor(STD).view(3, 1, 1)

    def refine(self, img, dets: List[Det], min_prob: float = MIN_PROB) -> List[Det]:
        if not dets or not available():
            return dets
        try:
            import torch
            self._load()
            h, w = img.shape[:2]
            batch = []
            for d in dets:
                a, b, c, e = square_box(d.box, w, h)
                batch.append(self._prep(img[b:e, a:c]))
            out: List[Det] = []
            with torch.no_grad():
                for i in range(0, len(batch), 32):
                    f = self._model.encode_image(torch.stack(batch[i:i + 32]))
                    f = f / f.norm(dim=-1, keepdim=True)
                    probs = (100.0 * f @ self._text.T).softmax(dim=-1)
                    for j in range(probs.shape[0]):
                        p, k = probs[j].max(dim=0)
                        if float(p) < min_prob:
                            continue
                        prompt, label, cat = self._labels[int(k)]
                        src = dets[i + j]
                        out.append(Det(label, prompt, cat, round(float(p), 4), src.box))
            return dedupe(out)
        except Exception:  # noqa: BLE001
            log.exception("CLIP refine failed, keeping detector labels")
            return dets


refiner = ClipRefiner()


def refine(img, dets: List[Det]) -> List[Det]:
    return refiner.refine(img, dets)