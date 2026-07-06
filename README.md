# Video Frame Deduplication (+ optional object recognition)

Sample a video, discard near-duplicate frames that show the same scene, and keep
a small set of representative frames — plus a `summary.json` report. Optionally,
list the main objects in each kept frame.

The core idea is to distinguish a **true scene change** from **small
frame-to-frame movement**: during a slow pan every adjacent frame looks almost
identical, so each frame is compared to the **last *kept* keyframe (an anchor)**
rather than to its neighbour. Small differences then *accumulate* against a stable
reference until a genuinely new view crosses a threshold — emitting one
representative per scene instead of one per frame.

---

## Setup

Requires **Python 3.10+**. The default method needs only OpenCV + NumPy:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Optional extras (uncomment in `requirements.txt`) enable the two non-default
features — `--method clip` (semantic dedup) needs `torch` + `sentence-transformers`,
and `--detect` (object recognition) needs `ultralytics`. The core pipeline runs
without them.

> Note: the commands below use `python3` (this machine has no `python` alias).

## Run

```bash
# Default: perceptual-hash + histogram dedup
python3 -m src.main --video path/to/video.mp4 --output output/myclip

# Same idea via the reference imagehash library (cross-check)
python3 -m src.main --video path/to/video.mp4 --output output/myclip --method imagehash

# Recommended for best quality: semantic CLIP dedup
python3 -m src.main --video path/to/video.mp4 --output output/myclip --method clip

# With the object-recognition bonus and a markdown report
python3 -m src.main --video path/to/video.mp4 --output output/myclip --detect --markdown

# Convention used for the committed results: input clips live in test_videos/,
# outputs are grouped by video name
python3 -m src.main --video test_videos/house.mp4 --output output/house/phash --detect
```

Useful flags: `--sample-fps`, `--novelty-hamming` (override key thresholds),
`--verbose`. Full list: `python3 -m src.main --help`.

---

## Approach

The pipeline is a streaming, O(1)-memory pass (never loads the whole video):

1. **Sample** at a fixed target rate (`--sample-fps`, default 2 fps), derived from
   the source fps so density is identical across any frame rate. Frames are
   skipped cheaply with `grab()` and only sampled frames are decoded — far more
   reliable on H.264 than seeking.
2. **Downscale** each sampled frame to a 256 px proxy for all analysis (the full
   frame is kept only for output). This makes 4K fast and thresholds
   resolution/orientation-invariant.
3. **Compare to the anchor.** A frame becomes a new keyframe when it *drifts* far
   enough from the last kept keyframe **OR** *jumps* abruptly from the previous
   frame (a hard cut), debounced by a minimum scene gap.
4. **Quality-gate + sharpest-in-window.** Near-black/blown-out frames can't be
   chosen, and the sharpest frame in the recent window is written — so we never
   save a motion-blurred or dark transition frame.

### Four interchangeable similarity methods

| Method | How it compares | Pros | Cons |
| ------ | --------------- | ---- | ---- |
| **`phash`** (default) | 64-bit DCT perceptual hash (Hamming distance) **or** HSV Hue+Saturation histogram (correlation) | No heavy deps (OpenCV+NumPy), fast, deterministic; every decision is one interpretable number, so thresholds are easy to explain | A global fingerprint — it saturates on a busy continuous walkthrough, so it keeps more, evenly-spaced frames |
| **`imagehash`** | Same pHash idea via the reference `imagehash` library (`imagehash.phash(a) - b` = Hamming distance) + the same histogram | Independent, widely-used implementation — validates the hand-rolled hash (results agree closely) | Same limitations as `phash`; one extra dependency |
| **`orb`** | ORB keypoint descriptors, cross-checked Hamming matching; frames are duplicates when a large fraction of keypoints still match | Feature matching tracks *content overlap* under camera motion — keypoints move with the camera, so overlapping views keep matching where global hashes drift | Overlap ≠ scene identity: a fast pan inside one room sheds overlap quickly (keeps more frames); textureless walls give it nothing to match (handled conservatively) |
| **`clip`** | CLIP ViT-B/32 embedding cosine similarity | Semantic — judges "same scene/objects" by meaning, robust to exposure/blur/parallax, generalizes best | Heavier (torch + a model download), threshold band is narrower |

ORB thresholds were measured like the others: consecutive frames of continuous
footage keep a good-match ratio of ~0.5–0.8, a slow pan decays gradually toward
~0.1, a true edit cut collapses to ~0.02 in one step while the worst motion-blur
dip stays ≥0.07 — hence `orb_same_ratio=0.20` and `orb_hardcut_ratio=0.05`.

**Why perceptual-hash instead of raw pixel distance** (a natural first idea): raw
MSE/SAD is dominated by brightness and a 1-pixel shift, so a lighting flicker
reads as a huge change. The DCT hash (low-frequency + median threshold) is
exposure- and blur-tolerant, and the V-dropped HSV histogram adds colour
sensitivity while ignoring brightness — both far more robust for ~10 lines of code.

---

## Thresholds — and how they were chosen

Every parameter lives in one place ([`src/config.py`](src/config.py)) with a
written rationale, is overridable from the CLI, and is echoed into `summary.json`
so the choices are auditable. The key ones were **calibrated by measuring the
actual distance distributions on the sample clips**, not guessed:

| Parameter | Default | Basis |
| --------- | ------- | ----- |
| `sample_fps` | 2.0 | Dense enough for a slow room-to-room walk, ~15× cheaper than full 30 fps |
| `proxy_long_edge` | 256 | Uniform analysis scale for any resolution/orientation |
| `novelty_hamming` (phash drift) | 22 / 64 | Measured: consecutive proxy frames differ ~6–12 bits and drift *within one room* saturates ~20–28, so 22 treats a pan as one scene. (A textbook value like 10 re-anchors on nearly every frame and barely deduplicates.) |
| `hardcut_hamming` (phash cut) | 26 / 64 | Consecutive samples stay ≤18 in continuous footage, so 26 fires only on a true cut |
| `hist_corr_same` | 0.70 | Correlation above this ⇒ same colour palette ⇒ same scene |
| `clip_keep_cosine` (clip drift) | 0.94 | Measured: same-scene frames stay >0.95; the multi-room clip dips to 0.87–0.94 at real transitions |
| `min_scene_gap_sec` | 0.5 | Debounces threshold flicker |
| `luma_min` / `luma_max` | 15 / 245 | Exclude near-black / blown-out frames from selection |
| `sharpness_window` | 3 | Pick the sharpest of the last 3 samples as the representative |
| `detect_conf` | 0.35 | Drop low-confidence YOLO boxes |

---

## Output

Outputs are grouped **by video, then by method**, and every frame filename says
where it came from — `frame_<n>_<minutes>m<seconds>s.jpg` (e.g.
`frame_003_0m12s.jpg` = 3rd kept frame, 12 s into the video):

```
output/
├── INDEX.md                     # generated map of every run (python3 -m src.index output)
└── <video name>/
    └── <method>/                # phash | imagehash | orb | clip
        ├── selected_frames/
        │   ├── frame_001_0m00s.jpg   # full-resolution, JPEG q=95, temporal order
        │   └── ...
        ├── annotated_frames/         # with --detect: same frames with bounding
        │   └── frame_001_0m00s.jpg   #   boxes + class names + confidences drawn
        ├── furniture_frames/         # with --furniture: SAM 3 instance masks + labels
        │   └── frame_001_0m00s.jpg
        ├── summary.json              # required report (see below)
        └── summary.md                # optional (--markdown)
```

`summary.json` contains everything the task asks for: total frames analyzed,
number selected, the method and selection rule, **all** thresholds, a plain-English
explanation, and a per-frame list with `timestamp`, `reason`
(`first_frame`/`novelty`/`hard_cut`), `distance_to_anchor`, `sharpness`, and —
with `--detect` — `detected_objects`.

## Bonus: object recognition

`--detect` runs a pretrained **YOLOv8n** (COCO) on the handful of selected frames
only (never the full stream), adding a `detected_objects` list per frame. It is
fully decoupled — lazy-imported, and if `ultralytics`/weights are unavailable it
logs a warning and returns `[]` rather than breaking dedup. The detector is
swappable (RT-DETR / Grounding DINO for open-vocabulary) behind the same interface.
Note: at `conf=0.35` the nano model produces occasional COCO confusions (e.g. a
fireplace as `tv`, a white vase as `toilet`) — the annotated frames make these
easy to audit.

## Bonus: furniture inventory (SAM 3)

`--furniture` runs **Meta SAM 3** (`facebook/sam3`) promptable *concept
segmentation* on each selected frame: every concept in a furniture vocabulary
("sofa", "chair", "lamp", …) is segmented so **all instances** are found with
masks and scores. The report gains:

- per frame: `furniture` (label → instance count) and a `furniture_frames/…`
  render with translucent instance masks + labels;
- house level: `furniture_inventory` — per label, the **max** count seen in any
  single frame (a conservative lower bound that avoids double-counting the same
  sofa across frames).

The vocabulary spans 44 concepts (furniture, soft furnishings like pillows and
cushions, appliances, bathroom fixtures, decor). Because related concepts
overlap (an armchair also matches "chair"), instances go through **cross-label
non-maximum suppression** (`sam3_nms_iou=0.5`, greedy by confidence on mask IoU)
so each physical object is reported once, under its most confident label.

Requirements (both one-time):
1. Accept the license at https://huggingface.co/facebook/sam3 and log in
   (`hf auth login`) — the weights are gated (~3.4 GB, cached after first run).
2. SAM 3 needs `transformers ≥ 4.58` while the system has 4.57, so a newer copy
   is installed locally: `pip install --target .sam3-libs "transformers>=4.58"`
   and runs are prefixed with `PYTHONPATH=.sam3-libs`:

```bash
PYTHONPATH=.sam3-libs python3 -m src.main --video test_videos/house.mp4 \
    --output output/house --method clip --furniture
```

---

## Results on the sample clips

Committed under [`output/`](output/), grouped by video name —
`output/<video>/<method>/` — all with detection; the `clip/` directories also
carry the SAM 3 furniture inventory. See [`output/INDEX.md`](output/INDEX.md)
for the generated map of every run.

| Video | Source | Sampled | `phash` | `imagehash` | `orb` | `clip` |
| ----- | ------ | ------- | ------- | ----------- | ----- | ------ |
| `12766275_2160_3840_30fps` — portrait suite (one room) | 2160×3840 @30, 4.1 s | 13 | **3** | **3** | **3** | **1** |
| `7578547-uhd_3840_2160_30fps` — walkthrough (kitchen→hall→entry) | 3840×2160 @30, 21.2 s | 43 | **14** | **13** | **8** | **5** |
| `7578552-uhd_3840_2160_30fps` — open-plan living/dining | 3840×2160 @30, 12.2 s | 25 | **11** | **11** | **16** | **6** |
| `127112-737747526` — bedroom/bathroom tour (has real edit cuts) | 1920×1080 @24, 23.0 s | 46 | **17** | **17** | **10** | **16** |

CLIP correctly collapses the single-room clip to one representative and reduces
the multi-room walkthrough to a handful of distinct viewpoints; the hash methods
keep more, evenly spaced frames. The two hash variants agree closely (a good
cross-check), and the 1080p @ 24 fps clip runs through the identical code path —
no per-video tuning. Example house inventory extracted by SAM 3 from the
walkthrough clip: 10 chairs, 8 cabinets, 5 lamps, 4 armchairs, 4 stools,
4 mirrors, 3 tables, 1 sofa, 1 kitchen island, 1 refrigerator.

Reproducibility note: runs are deterministic within an environment; the
`--furniture` runs use the locally shadowed `transformers` 5.13 (`.sam3-libs`),
under which CLIP embeddings can differ marginally from the default environment —
each `summary.json` self-describes the run that produced it.

---

## Limitations & assumptions

- **Global descriptors are not true scene understanding.** pHash is colour-blind
  and the histogram is layout-blind (the OR rule covers each other's gaps); two
  same-palette *and* same-layout rooms could still merge. `--method clip` mitigates
  this.
- **Thresholds are heuristics** calibrated on indoor stock footage; a very
  different domain may need re-tuning (every value is centralized and CLI-exposed).
- A long continuous pan yields **content-interval keyframes**, not strictly
  one-per-room — without semantics the true room boundary is unknowable.
- **Static overlays** (letterbox bars, watermarks, on-screen text) can dominate
  global descriptors; not specially handled (CLIP is more robust to them).
- **Loop closure** (revisiting a room) may keep a second near-identical frame,
  since we compare to the last anchor, not all past keyframes.
- Timestamps are accurate to the sample spacing (~0.5 s), not sub-frame.

## Tests

```bash
python3 -m pytest -q      # 17 tests: pure selector logic, descriptors, edge cases
```

The selection engine is tested with a trivial stub backend (no video/network), and
descriptors on tiny synthetic images. The pipeline is deterministic — re-running
produces byte-identical output.

## Layout

```
src/config.py      all thresholds (single source of truth)
src/video_io.py    decoding, sampling, proxy, timestamps, writing (all I/O)
src/dedup.py       method-agnostic KeyframeSelector + quality gate (pure)
src/similarity.py  descriptors + pluggable pHash / CLIP backends
src/objects.py     optional YOLO detector (decoupled, lazy)
src/furniture.py   optional SAM 3 furniture inventory (decoupled, lazy)
src/report.py      summary.json / summary.md
src/main.py        thin CLI / orchestration
```
