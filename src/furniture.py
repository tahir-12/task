"""Furniture inventory via SAM 3 promptable concept segmentation (optional).

Runs Meta's SAM 3 (``facebook/sam3``) over each selected frame once per
furniture concept prompt ("sofa", "chair", ...). SAM 3 returns *every instance*
of the concept with a mask, box and score, which makes it well suited to
"list all the furniture in the house": per frame we count instances per label,
and across frames we aggregate a house-level inventory.

Fully decoupled from the dedup core, like the YOLO bonus:

* imported only when ``--furniture`` is passed;
* requires the project venv (``.venv-sam3``) because SAM 3 needs
  ``transformers >= 4.58``, newer than the system install;
* the model weights are gated on Hugging Face — the user must have accepted the
  license and be logged in (``hf auth login``). Failures degrade to a warning,
  never break the pipeline.

Aggregation note: the same sofa appears in several frames, so summing counts
across frames would double-count. The house inventory instead takes, per label,
the *maximum* instance count seen in any single frame — a conservative
lower bound on how many of that item the house contains.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

from .config import Config

logger = logging.getLogger(__name__)

# Style for rendered masks (cosmetic).
MASK_ALPHA = 0.45
OUTLINE_THICKNESS_DIVISOR = 400  # thickness = short_edge / this, min 2


@dataclass(frozen=True)
class FurnitureInstance:
    """One segmented furniture instance in a frame."""

    label: str
    confidence: float
    box_xyxy: tuple[int, int, int, int]
    area_px: int


def count_by_label(instances: list[FurnitureInstance]) -> dict[str, int]:
    """Per-label instance counts for one frame, sorted by label."""
    counts: dict[str, int] = {}
    for inst in instances:
        counts[inst.label] = counts.get(inst.label, 0) + 1
    return dict(sorted(counts.items()))


def aggregate_inventory(per_frame_counts: list[dict[str, int]]) -> dict[str, int]:
    """House-level inventory: per label, the max count seen in any one frame.

    Max (not sum) because the same physical item is visible in multiple frames;
    this yields a conservative lower bound on the item count.
    """
    inventory: dict[str, int] = {}
    for counts in per_frame_counts:
        for label, n in counts.items():
            inventory[label] = max(inventory.get(label, 0), n)
    return dict(sorted(inventory.items()))


def _mask_iou(a: np.ndarray, b: np.ndarray) -> float:
    """IoU of two boolean masks (same shape)."""
    intersection = np.logical_and(a, b).sum()
    if intersection == 0:
        return 0.0
    union = np.logical_or(a, b).sum()
    return float(intersection / union)


def nms(
    instances: list[FurnitureInstance],
    masks: list[np.ndarray],
    iou_threshold: float,
    stride: int = 1,
) -> tuple[list[FurnitureInstance], list[np.ndarray]]:
    """Greedy cross-label non-maximum suppression on instance masks.

    The concept vocabulary overlaps (an armchair also matches 'chair'), so the
    same physical object can be returned once per prompt. Instances are visited
    in descending confidence; any instance whose mask overlaps an already-kept
    mask above ``iou_threshold`` is suppressed — regardless of label — keeping
    the description SAM 3 was most confident about. ``iou_threshold <= 0``
    disables suppression. Masks are compared at ``stride`` subsampling for speed.

    Returns the survivors in their original order.
    """
    if iou_threshold <= 0 or len(instances) <= 1:
        return instances, masks
    small = [m[::stride, ::stride] for m in masks]
    by_confidence = sorted(
        range(len(instances)), key=lambda i: instances[i].confidence, reverse=True
    )
    kept: list[int] = []
    for i in by_confidence:
        if all(_mask_iou(small[i], small[j]) < iou_threshold for j in kept):
            kept.append(i)
    kept.sort()
    return [instances[i] for i in kept], [masks[i] for i in kept]


def _label_color(label: str) -> tuple[int, int, int]:
    """Deterministic, distinct-ish BGR color per label (no RNG)."""
    hue = int(sum(label.encode()) * 37 % 180)
    hsv = np.uint8([[[hue, 200, 255]]])
    b, g, r = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0]
    return int(b), int(g), int(r)


def render(
    image_bgr: np.ndarray,
    instances: list[FurnitureInstance],
    masks: list[np.ndarray],
) -> np.ndarray:
    """Return a copy of the frame with translucent masks, outlines and labels."""
    out = image_bgr.copy()
    short_edge = min(out.shape[:2])
    thickness = max(2, round(short_edge / OUTLINE_THICKNESS_DIVISOR))
    font_scale = thickness / 3.0

    overlay = out.copy()
    for inst, mask in zip(instances, masks):
        color = _label_color(inst.label)
        overlay[mask] = color
    cv2.addWeighted(overlay, MASK_ALPHA, out, 1.0 - MASK_ALPHA, 0.0, dst=out)

    for inst, mask in zip(instances, masks):
        color = _label_color(inst.label)
        contours, _ = cv2.findContours(
            mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        cv2.drawContours(out, contours, -1, color, thickness)
        x1, y1, _, _ = inst.box_xyxy
        text = f"{inst.label} {inst.confidence:.2f}"
        (tw, th), baseline = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness
        )
        ty = max(y1, th + baseline)
        cv2.rectangle(out, (x1, ty - th - baseline), (x1 + tw, ty), color, -1)
        cv2.putText(
            out, text, (x1, ty - baseline // 2),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), thickness,
            lineType=cv2.LINE_AA,
        )
    return out


class FurnitureSegmenter:
    """Lazy wrapper around SAM 3 concept segmentation."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._model = None
        self._processor = None
        self._available = True

    def _ensure_model(self):
        if self._model is None and self._available:
            try:
                import torch
                from transformers import Sam3Model, Sam3Processor

                device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info("loading SAM 3 (%s) on %s ...", self.cfg.sam3_model, device)
                self._model = Sam3Model.from_pretrained(self.cfg.sam3_model).to(device)
                self._model.eval()
                self._processor = Sam3Processor.from_pretrained(self.cfg.sam3_model)
            except ImportError as exc:
                logger.warning(
                    "SAM 3 needs transformers>=4.58 — run with .venv-sam3/bin/python (%s)",
                    exc,
                )
                self._available = False
            except Exception as exc:  # noqa: BLE001 - gated repo / no HF login etc.
                logger.warning(
                    "SAM 3 unavailable (%s). Accept the license at "
                    "https://huggingface.co/facebook/sam3 and run `hf auth login`.",
                    exc,
                )
                self._available = False
        return self._model

    def segment(
        self, image_bgr: np.ndarray
    ) -> tuple[list[FurnitureInstance], list[np.ndarray]]:
        """Segment all furniture-vocabulary concepts in one frame.

        Returns (instances, boolean masks at full frame resolution). Empty on
        any failure so one bad frame never aborts the run.
        """
        model = self._ensure_model()
        if model is None:
            return [], []
        import torch
        from PIL import Image

        rgb = Image.fromarray(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB))
        instances: list[FurnitureInstance] = []
        masks: list[np.ndarray] = []
        for prompt in self.cfg.furniture_vocab:
            try:
                inputs = self._processor(
                    images=rgb, text=prompt, return_tensors="pt"
                ).to(model.device)
                with torch.inference_mode():
                    outputs = model(**inputs)
                sizes = inputs.get("original_sizes")
                if hasattr(sizes, "tolist"):
                    sizes = sizes.tolist()
                results = self._processor.post_process_instance_segmentation(
                    outputs,
                    threshold=self.cfg.sam3_conf,
                    mask_threshold=0.5,
                    target_sizes=sizes,
                )[0]
            except Exception as exc:  # noqa: BLE001
                logger.warning("SAM 3 failed on prompt %r (%s); skipping", prompt, exc)
                continue

            for mask_t, box_t, score_t in zip(
                results["masks"], results["boxes"], results["scores"]
            ):
                mask = mask_t.cpu().numpy().astype(bool)
                x1, y1, x2, y2 = (int(v) for v in box_t.tolist())
                instances.append(
                    FurnitureInstance(
                        label=prompt,
                        confidence=float(score_t),
                        box_xyxy=(x1, y1, x2, y2),
                        area_px=int(mask.sum()),
                    )
                )
                masks.append(mask)
        # Cross-label NMS: related prompts (chair/armchair, pillow/cushion) can
        # return the same object once per concept — keep the most confident.
        before = len(instances)
        instances, masks = nms(
            instances, masks, self.cfg.sam3_nms_iou, self.cfg.sam3_nms_stride
        )
        if len(instances) < before:
            logger.debug("NMS suppressed %d duplicate instances", before - len(instances))
        return instances, masks
