"""Tests for the pure parts of the furniture module (no model / network)."""

import numpy as np

from src.furniture import (
    FurnitureInstance,
    aggregate_inventory,
    count_by_label,
    render,
)


def inst(label, conf=0.9, box=(0, 0, 10, 10), area=50):
    return FurnitureInstance(label, conf, box, area)


def test_count_by_label():
    counts = count_by_label([inst("chair"), inst("chair"), inst("sofa")])
    assert counts == {"chair": 2, "sofa": 1}


def test_count_by_label_empty():
    assert count_by_label([]) == {}


def test_aggregate_inventory_takes_max_not_sum():
    # The same two chairs seen in three frames must count as 2, not 6.
    per_frame = [
        {"chair": 2, "sofa": 1},
        {"chair": 2},
        {"chair": 1, "lamp": 3},
    ]
    assert aggregate_inventory(per_frame) == {"chair": 2, "lamp": 3, "sofa": 1}


def test_aggregate_inventory_empty():
    assert aggregate_inventory([]) == {}
    assert aggregate_inventory([{}, {}]) == {}


def test_render_draws_and_does_not_mutate():
    img = np.zeros((80, 80, 3), np.uint8)
    mask = np.zeros((80, 80), bool)
    mask[20:60, 20:60] = True
    out = render(img, [inst("sofa", box=(20, 20, 60, 60))], [mask])
    assert out.shape == img.shape
    assert img.sum() == 0  # original untouched
    assert out.sum() > 0   # mask + label drawn


def test_render_empty_is_copy():
    img = np.full((40, 40, 3), 9, np.uint8)
    out = render(img, [], [])
    assert np.array_equal(out, img)
    assert out is not img
