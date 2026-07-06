"""Tests for the pure parts of the furniture module (no model / network)."""

import numpy as np

from src.furniture import (
    FurnitureInstance,
    aggregate_inventory,
    count_by_label,
    nms,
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


def _mask(x1, y1, x2, y2, size=100):
    m = np.zeros((size, size), bool)
    m[y1:y2, x1:x2] = True
    return m


def test_nms_suppresses_cross_label_duplicate():
    # Same physical object found as 'armchair' (0.9) and 'chair' (0.7).
    instances = [
        inst("armchair", conf=0.9, box=(10, 10, 50, 50)),
        inst("chair", conf=0.7, box=(12, 12, 52, 52)),
    ]
    masks = [_mask(10, 10, 50, 50), _mask(12, 12, 52, 52)]
    kept, kept_masks = nms(instances, masks, iou_threshold=0.5)
    assert [k.label for k in kept] == ["armchair"]  # higher confidence wins
    assert len(kept_masks) == 1


def test_nms_keeps_disjoint_instances():
    instances = [inst("chair", conf=0.9), inst("chair", conf=0.8)]
    masks = [_mask(0, 0, 30, 30), _mask(60, 60, 90, 90)]
    kept, _ = nms(instances, masks, iou_threshold=0.5)
    assert len(kept) == 2


def test_nms_disabled_and_stride():
    instances = [
        inst("a", conf=0.9, box=(0, 0, 40, 40)),
        inst("b", conf=0.8, box=(0, 0, 40, 40)),
    ]
    masks = [_mask(0, 0, 40, 40), _mask(0, 0, 40, 40)]
    kept, _ = nms(instances, masks, iou_threshold=0.0)  # disabled
    assert len(kept) == 2
    kept, _ = nms(instances, masks, iou_threshold=0.5, stride=4)  # stride still catches
    assert len(kept) == 1


def test_nms_preserves_original_order():
    instances = [
        inst("low-first", conf=0.5, box=(0, 0, 20, 20)),
        inst("high-second", conf=0.9, box=(50, 50, 90, 90)),
    ]
    masks = [_mask(0, 0, 20, 20), _mask(50, 50, 90, 90)]
    kept, _ = nms(instances, masks, iou_threshold=0.5)
    assert [k.label for k in kept] == ["low-first", "high-second"]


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
