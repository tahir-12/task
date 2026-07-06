"""Similarity backends and the per-frame descriptors they build on.

Two interchangeable strategies implement the :class:`~src.dedup.SimilarityBackend`
protocol:

* :class:`PHashHistBackend` (default, ``--method phash``) — a 64-bit DCT
  perceptual hash (structure) combined with an HSV Hue+Saturation histogram
  (colour). Dependency-light, fast, and every decision is a single interpretable
  number (a Hamming distance 0-64, a correlation -1..1), which makes its
  thresholds easy to explain.
* :class:`ClipBackend` (optional, ``--method clip``) — CLIP ViT-B/32 embedding
  cosine similarity. Semantically robust to exposure/blur/parallax and generalizes
  well, at the cost of a heavier dependency and a less intuitive threshold. Lazy
  imported so the core pipeline never depends on torch.
* :class:`ImageHashBackend` (optional, ``--method imagehash``) — the same pHash
  idea via the reference ``imagehash`` library (``imagehash.phash(a) - b`` =
  Hamming distance), paired with the same HSV histogram. Useful as a
  cross-check of the hand-rolled DCT hash; shares the pHash thresholds.
"""

from __future__ import annotations

import logging
from typing import Optional

import cv2
import numpy as np

from .config import Config
from .dedup import FrameFeatures

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Per-frame descriptors (pure functions on a small BGR proxy image)
# --------------------------------------------------------------------------- #
def phash(image_bgr: np.ndarray, dct_size: int = 32, low_freq: int = 8) -> int:
    """Return a 64-bit DCT perceptual hash of ``image_bgr``.

    The image is reduced to ``dct_size``x``dct_size`` grayscale, transformed with
    the DCT, and the low-frequency ``low_freq``x``low_freq`` block is thresholded
    against its median (the DC term is excluded so overall brightness doesn't skew
    it). Robust to global exposure changes and mild blur, resolution-independent.
    """
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (dct_size, dct_size), interpolation=cv2.INTER_AREA)
    dct = cv2.dct(np.float32(gray))
    block = dct[:low_freq, :low_freq].flatten()
    median = np.median(block[1:])  # exclude DC term (block[0])
    bits = block > median
    return int.from_bytes(np.packbits(bits.astype(np.uint8)).tobytes(), "big")


def hamming(a: int, b: int) -> int:
    """Number of differing bits between two hashes."""
    return (a ^ b).bit_count()


def hsv_hist(image_bgr: np.ndarray) -> np.ndarray:
    """Normalized 2-D Hue+Saturation histogram (V dropped for exposure robustness)."""
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
    cv2.normalize(hist, hist, 0.0, 1.0, cv2.NORM_MINMAX)
    return hist


def hist_corr(h1: np.ndarray, h2: np.ndarray) -> float:
    """Correlation of two histograms (cv2 HISTCMP_CORREL, range -1..1)."""
    return float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL))


def laplacian_variance(image_bgr: np.ndarray) -> float:
    """Variance of the Laplacian — a focus/sharpness measure (higher = sharper)."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def mean_luma(image_bgr: np.ndarray) -> float:
    """Mean luminance (0-255)."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    return float(gray.mean())


# --------------------------------------------------------------------------- #
# Backends
# --------------------------------------------------------------------------- #
class PHashHistBackend:
    """Default backend: pHash Hamming (structure) OR HSV histogram (colour)."""

    name = "phash"

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def encode(self, proxy_bgr: np.ndarray):
        return (
            phash(proxy_bgr, self.cfg.phash_dct_size, self.cfg.phash_low_freq),
            hsv_hist(proxy_bgr),
        )

    def novelty(self, rep, anchor_rep) -> tuple[bool, Optional[float]]:
        d = hamming(rep[0], anchor_rep[0])
        c = hist_corr(rep[1], anchor_rep[1])
        is_new = d > self.cfg.novelty_hamming or c < self.cfg.hist_corr_same
        return is_new, float(d)

    def hardcut(self, rep, prev_rep) -> bool:
        return hamming(rep[0], prev_rep[0]) > self.cfg.hardcut_hamming


class ImageHashBackend:
    """pHash via the reference ``imagehash`` library (lazy import).

    Semantics match :class:`PHashHistBackend` — a 64-bit perceptual hash where
    ``hash_a - hash_b`` is the Hamming distance — so it shares the same
    ``novelty_hamming`` / ``hardcut_hamming`` / ``hist_corr_same`` thresholds.
    Kept as a cross-check of the hand-rolled DCT implementation.
    """

    name = "imagehash"

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def encode(self, proxy_bgr: np.ndarray):
        import imagehash
        from PIL import Image

        rgb = cv2.cvtColor(proxy_bgr, cv2.COLOR_BGR2RGB)
        return (imagehash.phash(Image.fromarray(rgb)), hsv_hist(proxy_bgr))

    def novelty(self, rep, anchor_rep) -> tuple[bool, Optional[float]]:
        d = rep[0] - anchor_rep[0]  # imagehash defines '-' as Hamming distance
        c = hist_corr(rep[1], anchor_rep[1])
        is_new = d > self.cfg.novelty_hamming or c < self.cfg.hist_corr_same
        return is_new, float(d)

    def hardcut(self, rep, prev_rep) -> bool:
        return (rep[0] - prev_rep[0]) > self.cfg.hardcut_hamming


class OrbBackend:
    """Feature-matching backend: ORB keypoints + cross-checked Hamming matches.

    Two frames are the same scene when a large fraction of their ORB descriptors
    match ('good' matches, distance < ``orb_good_match_dist``). Because keypoints
    move *with* the camera, overlapping views keep matching under camera motion —
    which is exactly why feature matching suits moving-camera footage. The
    reported distance is ``1 - match_ratio`` (0 = identical, 1 = disjoint).

    Textureless frames (too few keypoints) can't be matched reliably and are
    conservatively treated as 'same scene' so blank walls don't spray keyframes.
    """

    name = "orb"

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._orb = cv2.ORB_create(nfeatures=cfg.orb_nfeatures)
        self._matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    def encode(self, proxy_bgr: np.ndarray):
        gray = cv2.cvtColor(proxy_bgr, cv2.COLOR_BGR2GRAY)
        keypoints, descriptors = self._orb.detectAndCompute(gray, None)
        return (len(keypoints), descriptors)

    def _match_ratio(self, rep_a, rep_b) -> Optional[float]:
        """Good-match fraction in [0,1], or None if either side lacks texture."""
        (n_a, desc_a), (n_b, desc_b) = rep_a, rep_b
        if (
            desc_a is None
            or desc_b is None
            or min(n_a, n_b) < self.cfg.orb_min_keypoints
        ):
            return None
        matches = self._matcher.match(desc_a, desc_b)
        good = sum(1 for m in matches if m.distance < self.cfg.orb_good_match_dist)
        return good / min(n_a, n_b)

    def novelty(self, rep, anchor_rep) -> tuple[bool, Optional[float]]:
        ratio = self._match_ratio(rep, anchor_rep)
        if ratio is None:
            return False, None  # not enough texture to claim a scene change
        return ratio < self.cfg.orb_same_ratio, round(1.0 - ratio, 4)

    def hardcut(self, rep, prev_rep) -> bool:
        ratio = self._match_ratio(rep, prev_rep)
        return ratio is not None and ratio < self.cfg.orb_hardcut_ratio


class ClipBackend:
    """Optional semantic backend: CLIP embedding cosine similarity.

    The embedding model is loaded lazily on first ``encode`` so importing this
    module never pulls in torch; reps are L2-normalized so cosine similarity is a
    plain dot product.
    """

    name = "clip"

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._model = None

    def _ensure_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("loading CLIP model %s ...", self.cfg.clip_model)
            self._model = SentenceTransformer(self.cfg.clip_model)
        return self._model

    def encode(self, proxy_bgr: np.ndarray) -> np.ndarray:
        from PIL import Image

        model = self._ensure_model()
        rgb = cv2.cvtColor(proxy_bgr, cv2.COLOR_BGR2RGB)
        vec = model.encode(
            [Image.fromarray(rgb)], convert_to_numpy=True, normalize_embeddings=True
        )[0]
        return vec.astype(np.float32)

    def novelty(self, rep, anchor_rep) -> tuple[bool, Optional[float]]:
        cos = float(np.dot(rep, anchor_rep))
        return cos < self.cfg.clip_keep_cosine, round(cos, 4)

    def hardcut(self, rep, prev_rep) -> bool:
        return float(np.dot(rep, prev_rep)) < self.cfg.clip_hardcut_cosine


def get_backend(name: str, cfg: Config):
    """Return the similarity backend for ``name``.

    Known names: 'phash' | 'imagehash' | 'orb' | 'clip'.
    """
    backends = {
        "phash": PHashHistBackend,
        "imagehash": ImageHashBackend,
        "orb": OrbBackend,
        "clip": ClipBackend,
    }
    if name not in backends:
        raise ValueError(
            f"Unknown similarity method: {name!r} (expected one of {sorted(backends)})"
        )
    return backends[name](cfg)


def build_features(
    backend,
    sample_no: int,
    source_index: int,
    timestamp_sec: float,
    proxy_bgr: np.ndarray,
) -> FrameFeatures:
    """Encode one sampled frame into backend rep + sharpness/luma for the gate."""
    return FrameFeatures(
        sample_no=sample_no,
        source_index=source_index,
        timestamp_sec=timestamp_sec,
        rep=backend.encode(proxy_bgr),
        sharpness=laplacian_variance(proxy_bgr),
        luma=mean_luma(proxy_bgr),
    )
