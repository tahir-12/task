"""Optional object-recognition bonus — fully decoupled from the dedup core.

Runs a pretrained YOLO detector on the handful of already-selected representative
frames (never the full stream), so its cost is trivial. Everything here is lazy:
``ultralytics``/torch are imported only when a detector is constructed, and any
failure (missing package, no weights, offline) degrades to an empty label list
with a warning rather than breaking the pipeline. The core deduplication has no
dependency on this module.

The detector is swappable: RT-DETR or Grounding DINO (open-vocabulary) can drop in
behind the same ``detect`` interface without touching dedup or reporting.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

from .config import Config

logger = logging.getLogger(__name__)

# Annotation style (cosmetic only; sizes scale with the frame so 4K and small
# frames render comparably).
BOX_COLOR_BGR = (80, 200, 60)
TEXT_COLOR_BGR = (0, 0, 0)
BASE_THICKNESS_DIVISOR = 400  # thickness = short_edge / this, min 2


@dataclass(frozen=True)
class Detection:
    """One detected object instance."""

    label: str
    confidence: float
    box_xyxy: tuple[int, int, int, int]


def unique_labels(detections: list[Detection]) -> list[str]:
    """Sorted, de-duplicated class names for the report."""
    return sorted({d.label for d in detections})


def annotate(image_bgr: np.ndarray, detections: list[Detection]) -> np.ndarray:
    """Return a copy of ``image_bgr`` with boxes + labels drawn on it."""
    out = image_bgr.copy()
    short_edge = min(out.shape[:2])
    thickness = max(2, round(short_edge / BASE_THICKNESS_DIVISOR))
    font_scale = thickness / 3.0
    for d in detections:
        x1, y1, x2, y2 = d.box_xyxy
        cv2.rectangle(out, (x1, y1), (x2, y2), BOX_COLOR_BGR, thickness)
        text = f"{d.label} {d.confidence:.2f}"
        (tw, th), baseline = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness
        )
        ty = max(y1, th + baseline)  # keep the label on-screen for boxes at the top
        cv2.rectangle(out, (x1, ty - th - baseline), (x1 + tw, ty), BOX_COLOR_BGR, -1)
        cv2.putText(
            out, text, (x1, ty - baseline // 2),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, TEXT_COLOR_BGR, thickness,
            lineType=cv2.LINE_AA,
        )
    return out


class ObjectDetector:
    """Lazy wrapper around an Ultralytics YOLO model (COCO classes)."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._model = None
        self._available = True

    def _ensure_model(self):
        if self._model is None and self._available:
            try:
                from ultralytics import YOLO

                logger.info("loading detector %s ...", self.cfg.detect_model)
                self._model = YOLO(self.cfg.detect_model)
            except Exception as exc:  # noqa: BLE001 - degrade gracefully
                logger.warning("object detection unavailable (%s); returning no labels", exc)
                self._available = False
        return self._model

    def detect(self, image_bgr: np.ndarray) -> list[Detection]:
        """Detect objects in one frame.

        Filters by :attr:`Config.detect_conf`. Returns ``[]`` on any failure so a
        single bad frame never aborts the run.
        """
        model = self._ensure_model()
        if model is None:
            return []
        try:
            results = model.predict(
                image_bgr,
                conf=self.cfg.detect_conf,
                imgsz=self.cfg.detect_imgsz,
                verbose=False,
            )
        except Exception as exc:  # noqa: BLE001 - one frame shouldn't kill the run
            logger.warning("detection failed on a frame (%s); skipping", exc)
            return []

        names = model.names
        detections: list[Detection] = []
        for res in results:
            for box in res.boxes:
                x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())
                detections.append(
                    Detection(
                        label=names[int(box.cls[0])],
                        confidence=float(box.conf[0]),
                        box_xyxy=(x1, y1, x2, y2),
                    )
                )
        return detections
