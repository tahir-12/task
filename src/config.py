"""Central configuration for the deduplication pipeline.

Every tunable threshold lives here as a single frozen dataclass — there are no
magic numbers anywhere else in the codebase. Each field carries a rationale in
its comment, and :meth:`Config.to_report_dict` echoes the full resolved config
into ``summary.json`` so every choice is auditable and reproducible.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Config:
    """Immutable set of pipeline parameters.

    Defaults are tuned for indoor room-to-room footage but are expressed in
    scale-invariant units (target fps, normalized Hamming bits, histogram
    correlation) so they transfer to unseen videos of any resolution,
    orientation, length, or frame rate. Every field is overridable from the CLI.
    """

    # --- Sampling -----------------------------------------------------------
    sample_fps: float = 2.0
    """Target analysis rate in frames/second, decoupled from the source fps
    (stride = round(source_fps / sample_fps)). 2 fps is dense enough to catch a
    slow walk between rooms yet ~15x cheaper than decoding all 30 fps. Expressed
    in fps so temporal density is identical across any source fps or length."""

    min_samples: int = 12
    """Floor on the number of sampled frames. For very short clips the stride is
    shrunk so we still analyze at least this many frames (e.g. the 4.1 s portrait
    clip yields ~8 frames at 2 fps without this floor)."""

    # --- Working resolution -------------------------------------------------
    proxy_long_edge: int = 256
    """All similarity/quality math runs on an aspect-preserving downscale whose
    long edge is this many pixels (INTER_AREA). This makes portrait, landscape,
    and 4K inputs uniform and scale-invariant, and is the single biggest speedup
    on 4K. Output frames are still written at full source resolution."""

    # --- Perceptual hash geometry ------------------------------------------
    phash_dct_size: int = 32
    """The frame is reduced to this NxN grayscale image before the DCT."""

    phash_low_freq: int = 8
    """Size of the top-left low-frequency DCT block kept for the hash. An 8x8
    block (minus the DC term) yields a 63-64 bit fingerprint — the standard pHash
    geometry, invariant to global brightness and mild blur."""

    # --- Selection thresholds ----------------------------------------------
    novelty_hamming: int = 22
    """Primary keep threshold: a sampled frame becomes a new keyframe when its
    pHash differs from the LAST KEPT keyframe (the anchor) by more than this many
    bits (of 64). Calibrated on the sample clips: consecutive 4K proxy frames of a
    slowly moving camera differ ~6-12 bits and cumulative drift *within one room*
    saturates around 20-28, so 22 treats a slow pan as the same scene yet emits a
    new representative once a genuinely different view has accumulated. (A lower
    value such as 10 re-anchors almost every sample and barely deduplicates.)"""

    hardcut_hamming: int = 26
    """Hard-cut threshold vs the PREVIOUS sampled frame. A genuine cut between
    scenes jumps this far in a single sample step; consecutive samples in the
    continuous sample footage stay <=18, so 26 fires only on a true cut and never
    on a pan. Kept >= novelty_hamming since a cut is a larger jump than drift."""

    hist_corr_same: float = 0.70
    """HSV (Hue+Saturation) histogram correlation (cv2 HISTCMP_CORREL, range
    -1..1) above which two frames are considered the same scene. Dropping below
    it flags a color/palette change the grayscale pHash cannot see. The V
    (brightness) channel is excluded so auto-exposure flicker is not mistaken for
    a scene change."""

    min_scene_gap_sec: float = 0.5
    """Minimum wall-clock time between two kept keyframes. Debounces threshold
    oscillation so a noisy transition emits one representative, not a burst. In
    seconds so it is independent of fps and clip length."""

    # --- Quality gate -------------------------------------------------------
    blur_min_laplacian_var: float = 100.0
    """Variance-of-Laplacian (measured on the 256 px proxy) below which a frame
    is treated as blurry. Typical in-focus indoor proxy frames score >150, motion
    blur <60. Drives the sharpest-in-window representative pick — it does not
    reject frames outright (we never drop real content for being soft)."""

    luma_min: float = 15.0
    """Mean luminance (0-255) below which a frame is near-black (fade-in/out, dark
    corner) and is excluded from being *selected* as a representative."""

    luma_max: float = 245.0
    """Mean luminance above which a frame is blown-out/near-white and is excluded
    from being selected as a representative."""

    sharpness_window: int = 3
    """When a keep is triggered, the sharpest of the last N sampled frames (by
    Laplacian variance) is emitted as the representative, so a motion-blurred
    frame captured mid-pan is never written."""

    # --- ORB backend (only used with --method orb) --------------------------
    orb_nfeatures: int = 500
    """Max ORB keypoints extracted per proxy frame. 500 on a 256 px proxy is
    plenty for indoor scenes while staying fast."""

    orb_good_match_dist: int = 50
    """Hamming distance (of 256) below which a cross-checked ORB descriptor
    match counts as a 'good' match — the standard quality cutoff for ORB."""

    orb_same_ratio: float = 0.20
    """Fraction of good matches (relative to the smaller keypoint set) at or
    above which two frames are the same scene. Measured on the sample clips:
    consecutive frames of continuous footage match at ~0.5-0.8, a slow pan decays
    gradually toward ~0.1 as the view leaves the anchor, and disjoint rooms sit
    <0.05 — so 0.20 emits a keyframe once most of the anchor's view is gone."""

    orb_hardcut_ratio: float = 0.05
    """Good-match ratio vs the PREVIOUS frame below which an abrupt cut is
    declared. Measured: a real edit cut drops to ~0.02 in one step while the
    worst fast-motion blur dip stays >=0.07, so 0.05 separates the two."""

    orb_min_keypoints: int = 20
    """Below this many keypoints a frame is too textureless for reliable
    matching; such comparisons conservatively count as 'same scene' so blank
    walls don't spray keyframes."""

    # --- CLIP backend (only used with --method clip) -----------------------
    clip_keep_cosine: float = 0.94
    """Cosine similarity to the anchor embedding below which a new keyframe is
    emitted (the drift term). Calibrated on the sample clips: same-scene frames
    stay >0.95 (the one-room clip never drops below 0.95 -> collapses to a single
    representative), while the multi-room walkthrough dips to ~0.87-0.94 at real
    transitions -> ~5 representatives. 0.94 sits at that boundary."""

    clip_hardcut_cosine: float = 0.82
    """Cosine similarity to the PREVIOUS frame below which an abrupt semantic cut
    is declared (the hard-cut term). Lower than the drift threshold because a
    genuine one-step scene change drops cosine sharply."""

    clip_model: str = "clip-ViT-B-32"
    """sentence-transformers model id for the CLIP backend."""

    # --- Object recognition bonus (only used with --detect) ----------------
    detect_model: str = "yolov8n.pt"
    """Ultralytics YOLO weights for the optional bonus. The nano COCO model is
    fast and its classes cover indoor furniture (couch, chair, tv, dining table,
    bed, potted plant, ...). Runs only on the handful of selected frames."""

    detect_conf: float = 0.35
    """Confidence floor for reported detections — drops spurious low-confidence
    boxes while retaining real indoor objects."""

    detect_imgsz: int = 640
    """Inference image size for YOLO."""

    # --- Furniture inventory via SAM 3 (only used with --furniture) --------
    sam3_model: str = "facebook/sam3"
    """SAM 3 checkpoint (gated on Hugging Face — requires accepted license +
    `hf auth login`). Needs transformers>=4.58; run via PYTHONPATH=.sam3-libs."""

    sam3_conf: float = 0.5
    """Score threshold for SAM 3 concept instances; 0.5 keeps confident furniture
    hits while dropping speculative masks."""

    sam3_nms_iou: float = 0.5
    """Cross-label mask-IoU threshold for non-maximum suppression of SAM 3
    instances. The vocabulary contains related concepts (an armchair also matches
    'chair', a cushion also matches 'pillow'), so the same physical object can be
    segmented once per concept; NMS keeps only the highest-confidence instance
    among masks overlapping above this IoU. 0 disables NMS."""

    sam3_nms_stride: int = 4
    """Masks are downsampled by this stride before IoU computation — pairwise
    mask IoU on full 4K masks is needlessly expensive and the stride does not
    change which overlaps exceed the threshold in practice."""

    furniture_vocab: tuple[str, ...] = (
        # seating
        "sofa",
        "armchair",
        "chair",
        "stool",
        "bench",
        "ottoman",
        # bed & soft furnishings
        "bed",
        "pillow",
        "cushion",
        "blanket",
        # tables & storage
        "table",
        "desk",
        "nightstand",
        "dresser",
        "wardrobe",
        "cabinet",
        "bookshelf",
        "shelf",
        "kitchen island",
        # lighting
        "lamp",
        "chandelier",
        # decor
        "mirror",
        "rug",
        "curtain",
        "painting",
        "vase",
        "clock",
        "candle",
        "potted plant",
        # appliances & fixtures
        "television",
        "refrigerator",
        "oven",
        "stove",
        "microwave",
        "dishwasher",
        "washing machine",
        "fireplace",
        "fan",
        "air conditioner",
        # bathroom
        "sink",
        "toilet",
        "bathtub",
        "shower",
        "towel",
    )
    """Concept prompts segmented per frame. SAM 3 finds *all instances* of each
    simple noun phrase; the list covers furniture, soft furnishings, appliances,
    fixtures and decor, and is deliberately explicit rather than the umbrella
    word 'furniture' (concrete concepts segment far more reliably). Two caveats:
    cost scales linearly (one forward pass per prompt per selected frame), and
    related concepts can overlap (an armchair may also count under 'chair'), so
    inventory counts are per-concept, not mutually exclusive."""

    # --- Output -------------------------------------------------------------
    jpeg_quality: int = 95
    """JPEG quality for written representative frames — near-lossless for review."""

    # --- Reproducibility ----------------------------------------------------
    seed: int = 0
    """Seed applied to numpy/torch so identical input + config yields identical
    output across runs."""

    def stride_for(self, source_fps: float, total_frames: int) -> int:
        """Return the frame stride for a given source video.

        Derived from :attr:`sample_fps` and clamped so short clips still yield at
        least :attr:`min_samples` frames. Always >= 1.
        """
        if source_fps <= 0:
            source_fps = 30.0  # guarded fallback; caller logs the warning
        stride = max(1, round(source_fps / self.sample_fps))
        if total_frames > 0:
            # Shrink the stride if it would under-sample a short clip.
            max_stride = max(1, total_frames // max(1, self.min_samples))
            stride = min(stride, max_stride)
        return stride

    def to_report_dict(self) -> dict:
        """Return all parameters as a plain dict for embedding in the summary."""
        return asdict(self)
