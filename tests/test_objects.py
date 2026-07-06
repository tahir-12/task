"""Tests for the pure parts of the detection module (no model / network)."""

import numpy as np

from src.objects import Detection, annotate, unique_labels


def test_unique_labels_sorted_and_deduped():
    dets = [
        Detection("couch", 0.9, (0, 0, 10, 10)),
        Detection("chair", 0.8, (5, 5, 15, 15)),
        Detection("couch", 0.7, (20, 20, 30, 30)),
    ]
    assert unique_labels(dets) == ["chair", "couch"]


def test_annotate_draws_without_mutating_input():
    img = np.zeros((100, 100, 3), np.uint8)
    dets = [Detection("chair", 0.88, (10, 10, 60, 60))]
    out = annotate(img, dets)
    assert out.shape == img.shape
    assert img.sum() == 0          # original untouched
    assert out.sum() > 0           # something was drawn


def test_annotate_empty_is_noop_copy():
    img = np.full((50, 50, 3), 7, np.uint8)
    out = annotate(img, [])
    assert np.array_equal(out, img)
    assert out is not img
