"""Descriptor + backend sanity tests on tiny synthetic images (no video)."""

import numpy as np
import pytest

from src.config import Config
from src.similarity import (
    PHashHistBackend,
    build_features,
    hamming,
    hist_corr,
    hsv_hist,
    phash,
)

CFG = Config()


def solid(color_bgr, size=64):
    img = np.zeros((size, size, 3), np.uint8)
    img[:] = color_bgr
    return img


def test_phash_identical_is_zero():
    rng = np.random.RandomState(0)
    img = rng.randint(0, 256, (128, 128, 3), np.uint8)
    assert hamming(phash(img), phash(img.copy())) == 0


def test_phash_different_is_far():
    rng = np.random.RandomState(1)
    a = rng.randint(0, 256, (128, 128, 3), np.uint8)
    b = rng.randint(0, 256, (128, 128, 3), np.uint8)
    assert hamming(phash(a), phash(b)) > 10


def test_hamming_known_values():
    assert hamming(0b0000, 0b0000) == 0
    assert hamming(0b1111, 0b0000) == 4


def test_hist_corr_identical_and_different():
    red, blue = solid((0, 0, 255)), solid((255, 0, 0))
    assert hist_corr(hsv_hist(red), hsv_hist(red)) > 0.99
    assert hist_corr(hsv_hist(red), hsv_hist(blue)) < 0.5


def test_phash_backend_novelty_and_hardcut():
    backend = PHashHistBackend(CFG)
    red, blue = solid((0, 0, 255)), solid((255, 0, 0))
    r_red, r_blue = backend.encode(red), backend.encode(blue)
    # identical -> not novel, zero distance
    is_new, dist = backend.novelty(r_red, r_red)
    assert not is_new and dist == 0.0
    # different colour -> novel via the histogram term
    is_new, _ = backend.novelty(r_blue, r_red)
    assert is_new


def test_imagehash_backend_matches_phash_semantics():
    pytest.importorskip("imagehash")
    from src.similarity import ImageHashBackend

    backend = ImageHashBackend(CFG)
    red, blue = solid((0, 0, 255)), solid((255, 0, 0))
    r_red, r_red2, r_blue = backend.encode(red), backend.encode(red), backend.encode(blue)
    is_new, dist = backend.novelty(r_red, r_red2)
    assert not is_new and dist == 0.0  # identical -> zero Hamming
    is_new, _ = backend.novelty(r_blue, r_red)
    assert is_new  # colour change -> novel via histogram term
    assert not backend.hardcut(r_red, r_red2)


def _textured(seed, size=256):
    rng = np.random.RandomState(seed)
    return rng.randint(0, 256, (size, size, 3), np.uint8)


def test_orb_backend_same_vs_different():
    from src.similarity import OrbBackend

    backend = OrbBackend(CFG)
    img = _textured(0)
    r1, r2 = backend.encode(img), backend.encode(img.copy())
    is_new, dist = backend.novelty(r1, r2)
    assert not is_new and dist is not None and dist < 0.2  # identical -> high match
    r3 = backend.encode(_textured(1))
    is_new, dist = backend.novelty(r3, r1)
    assert is_new and dist > 0.8  # unrelated noise -> almost no matches
    assert backend.hardcut(r3, r1)


def test_orb_backend_textureless_is_not_novel():
    from src.similarity import OrbBackend

    backend = OrbBackend(CFG)
    flat = solid((128, 128, 128), size=256)  # no keypoints
    textured = backend.encode(_textured(2))
    r_flat = backend.encode(flat)
    is_new, dist = backend.novelty(r_flat, textured)
    assert not is_new and dist is None  # conservative: can't claim a change
    assert not backend.hardcut(r_flat, textured)


def test_build_features_populates_all_fields():
    backend = PHashHistBackend(CFG)
    f = build_features(backend, 2, 30, 1.0, solid((10, 200, 50)))
    assert f.sample_no == 2 and f.source_index == 30 and f.timestamp_sec == 1.0
    assert isinstance(f.rep[0], int)  # phash
    assert f.rep[1].size == 50 * 60  # histogram
    assert f.sharpness >= 0.0 and 0.0 <= f.luma <= 255.0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-v"]))
