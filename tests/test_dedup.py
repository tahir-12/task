"""Unit tests for the method-agnostic keyframe selector.

These use a trivial ``LinearBackend`` where a frame's rep is a scalar position,
so the selection machinery (anchor accumulation, hard-cut term, min-gap debounce,
quality gate, sharpest-in-window) is tested in isolation from any image maths.
"""

from dataclasses import replace
from typing import Optional

import pytest

from src.config import Config
from src.dedup import FrameFeatures, KeyframeSelector, passes_quality_gate

CFG = Config()


class LinearBackend:
    """rep is a scalar; novelty/hardcut are absolute-difference thresholds."""

    name = "linear"

    def __init__(self, threshold: float = 10, cut: float = 18) -> None:
        self.threshold = threshold
        self.cut = cut

    def novelty(self, rep, anchor_rep) -> tuple[bool, Optional[float]]:
        d = abs(rep - anchor_rep)
        return d > self.threshold, float(d)

    def hardcut(self, rep, prev_rep) -> bool:
        return abs(rep - prev_rep) > self.cut


def feat(sample_no, rep, sharpness=100.0, luma=128.0, fps=1.0):
    return FrameFeatures(sample_no, sample_no, sample_no / fps, rep, sharpness, luma)


def run(cfg, frames, backend=None):
    sel = KeyframeSelector(cfg, backend or LinearBackend())
    return [k for k in (sel.consider(f) for f in frames) if k is not None]


# --- quality gate ----------------------------------------------------------
def test_quality_gate_bounds():
    assert not passes_quality_gate(feat(0, 0, luma=5.0), CFG)
    assert not passes_quality_gate(feat(0, 0, luma=250.0), CFG)
    assert passes_quality_gate(feat(0, 0, luma=128.0), CFG)


# --- selector --------------------------------------------------------------
def test_first_frame_is_always_kept():
    keeps = run(CFG, [feat(0, 0)])
    assert len(keeps) == 1
    assert keeps[0].reason == "first_frame"
    assert keeps[0].distance_to_anchor is None


def test_all_identical_collapse_to_one():
    assert len(run(CFG, [feat(i, 0) for i in range(6)])) == 1


def test_slow_drift_below_threshold_stays_one():
    # positions 0..5, all within novelty threshold (10) of the anchor at 0
    assert len(run(CFG, [feat(i, i) for i in range(6)])) == 1


def test_novelty_crossing_threshold_emits_second_keyframe():
    keeps = run(CFG, [feat(0, 0), feat(1, 3), feat(2, 12)])
    assert len(keeps) == 2
    assert keeps[1].reason == "novelty"
    assert keeps[1].distance_to_anchor == 12.0


def test_hard_cut_emits_immediately():
    keeps = run(CFG, [feat(0, 0), feat(1, 0), feat(2, 40)])
    assert keeps[-1].reason == "hard_cut"


def test_min_scene_gap_debounces():
    cfg = replace(CFG, min_scene_gap_sec=5.0)  # fps=1 -> frames 1 s apart
    keeps = run(cfg, [feat(0, 0), feat(1, 40), feat(2, 50)])
    assert len(keeps) == 1


def test_sharpest_in_window_is_chosen():
    frames = [
        feat(0, 0, sharpness=100.0),
        feat(1, 3, sharpness=50.0),
        feat(2, 5, sharpness=300.0),  # sharpest, still near anchor
        feat(3, 12, sharpness=50.0),  # triggers novelty
    ]
    keeps = run(CFG, frames)
    assert keeps[-1].representative.sample_no == 2


def test_low_quality_trigger_is_skipped():
    cfg = replace(CFG, sharpness_window=1)
    keeps = run(cfg, [feat(0, 0, luma=128.0), feat(1, 40, luma=3.0)])
    assert len(keeps) == 1  # black novel frame not emitted


def test_single_frame_video():
    assert len(run(CFG, [feat(0, 42)])) == 1


def test_frame_filename_readable():
    from src.report import frame_filename

    assert frame_filename(3, 3, 12.4) == "frame_003_0m12s.jpg"
    assert frame_filename(14, 3, 83.9) == "frame_014_1m23s.jpg"
    assert frame_filename(1, 3, 0.0) == "frame_001_0m00s.jpg"


def test_representatives_are_unique_and_increasing():
    # f0 is by far the sharpest and stays in the window, but must never be
    # re-selected after it is first kept.
    cfg = replace(CFG, sharpness_window=4)
    frames = [
        feat(0, 0, sharpness=1000.0),
        feat(1, 20, sharpness=10.0),
        feat(2, 40, sharpness=10.0),
        feat(3, 60, sharpness=10.0),
    ]
    keeps = run(cfg, frames)
    samples = [k.representative.sample_no for k in keeps]
    assert samples == sorted(samples)
    assert len(samples) == len(set(samples))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-v"]))
