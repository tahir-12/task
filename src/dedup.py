"""Deduplication engine: the method-agnostic keyframe selector.

This module holds the *selection machinery* — first-frame seeding, the
anchor/hard-cut keep rule, the minimum-scene-gap debounce, the luminance quality
gate, and sharpest-in-window representative picking. It knows nothing about *how*
two frames are compared; that is delegated to a similarity backend (see
:mod:`src.similarity`) exposing ``novelty`` and ``hardcut``. Keeping the two
apart means the same selector drives the pHash+histogram default and the CLIP
backend unchanged, and its logic is unit-testable with a trivial stub backend
(no image decoding).

Why compare to the last *kept* keyframe (the anchor) rather than the previous
frame: during a slow pan every adjacent pair is near-identical, so a neighbour
comparison never fires and a whole multi-room walk collapses to one frame.
Comparing to a fixed anchor lets small differences accumulate until a screenful
of new content crosses threshold — one representative per scene. A separate
neighbour term catches abrupt hard cuts a slow-drifting anchor could straddle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Protocol

import numpy as np

from .config import Config


class SimilarityBackend(Protocol):
    """Strategy that decides whether two frames represent a scene change."""

    name: str

    def novelty(self, rep: Any, anchor_rep: Any) -> tuple[bool, Optional[float]]:
        """Return (is a new scene vs the anchor?, distance-to-anchor for reporting)."""

    def hardcut(self, rep: Any, prev_rep: Any) -> bool:
        """Return whether this frame is an abrupt cut from the previous frame."""


@dataclass
class FrameFeatures:
    """Everything the selector needs about one sampled frame (no pixels).

    ``rep`` is the backend-specific representation (a (pHash, histogram) pair, a
    CLIP embedding, ...); the selector treats it opaquely.
    """

    sample_no: int
    source_index: int
    timestamp_sec: float
    rep: Any
    sharpness: float
    luma: float


@dataclass
class Keep:
    """A selected representative frame and why it was kept."""

    representative: FrameFeatures
    reason: str  # "first_frame" | "novelty" | "hard_cut"
    distance_to_anchor: Optional[float]


def passes_quality_gate(f: FrameFeatures, cfg: Config) -> bool:
    """True if the frame is well-exposed enough to be a representative.

    Excludes near-black (fades, dark corners) and blown-out frames. Blur is
    *not* a hard gate — it only influences the sharpest-in-window pick — so we
    never drop genuinely novel content just for being soft.
    """
    return cfg.luma_min <= f.luma <= cfg.luma_max


class KeyframeSelector:
    """Streaming, O(window)-memory selector implementing the keep rule.

    Feed it one :class:`FrameFeatures` per sampled frame via :meth:`consider`;
    it returns a :class:`Keep` when a new representative is selected, else ``None``.
    """

    def __init__(self, cfg: Config, backend: SimilarityBackend) -> None:
        self.cfg = cfg
        self.backend = backend
        self._anchor: Optional[FrameFeatures] = None
        self._prev: Optional[FrameFeatures] = None
        self._last_kept_time: float = -np.inf
        self._last_kept_sample: int = -1
        self._window: list[FrameFeatures] = []

    def consider(self, f: FrameFeatures) -> Optional[Keep]:
        """Process one sampled frame; return a Keep if it starts a new scene."""
        cfg = self.cfg
        self._window.append(f)
        if len(self._window) > cfg.sharpness_window:
            self._window.pop(0)

        # First frame always seeds the anchor so output is never empty.
        if self._anchor is None:
            self._prev = f
            return self._commit(f, reason="first_frame", distance=None)

        is_novel, distance = self.backend.novelty(f.rep, self._anchor.rep)
        is_hardcut = self.backend.hardcut(f.rep, self._prev.rep)
        self._prev = f  # advance neighbour reference before any early return

        if not (is_novel or is_hardcut):
            return None

        # Debounce: don't emit two keeps within the minimum scene gap.
        if f.timestamp_sec - self._last_kept_time < cfg.min_scene_gap_sec:
            return None

        # Pick the sharpest well-exposed frame in the recent window so we never
        # write a motion-blurred transition frame. Only frames *after* the last
        # kept representative are eligible, so we never emit the same physical
        # frame twice or step backwards.
        candidates = [
            w
            for w in self._window
            if passes_quality_gate(w, cfg) and w.sample_no > self._last_kept_sample
        ]
        if not candidates:
            return None  # whole window is black/blown-out — skip, don't emit junk
        rep = max(candidates, key=lambda w: w.sharpness)
        reason = "hard_cut" if is_hardcut else "novelty"
        return self._commit(rep, reason=reason, distance=distance)

    def _commit(
        self, rep: FrameFeatures, reason: str, distance: Optional[float]
    ) -> Keep:
        self._anchor = rep
        self._last_kept_time = rep.timestamp_sec
        self._last_kept_sample = rep.sample_no
        return Keep(representative=rep, reason=reason, distance_to_anchor=distance)
