# Pipeline — every stage, explained

A video goes in; a handful of representative frames and a `summary.json` come
out. This document walks through **all nine stages** of that journey — what each
one does, why it exists, where it lives in the code, and the defaults that
drive it (every default is defined once, in [`src/config.py`](src/config.py)).

```
                     ┌─────────────────────────────┐
                     │          video.mp4          │
                     └──────────────┬──────────────┘
                                    ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 1 · CONFIGURE   CLI → frozen Config, seeded RNGs          │  main.py · config.py
  └──────────────────────────────┬────────────────────────────┘
                                 ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 2 · SAMPLE      every Nth frame  (≈ 2 fps)                │  video_io.py
  └──────────────────────────────┬────────────────────────────┘
                                 ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 3 · PROXY       downscale to 256 px for all analysis      │  video_io.py
  └──────────────────────────────┬────────────────────────────┘
                                 ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 4 · DESCRIBE    hash / embedding + sharpness + luma       │  similarity.py
  └──────────────────────────────┬────────────────────────────┘
                                 ▼
  ┌───────────────────────────────────────────────────────────┐
  │ 5 · SELECT      new scene?  (anchor + hard-cut rule)      │  dedup.py
  └────────┬─────────────────────────────────────┬────────────┘
           │ duplicate                           │ keep
           ▼                                     ▼
       (discard)              ┌─────────────────────────────────┐
                              │ 6 · PICK SHARPEST of last 3     │  dedup.py
                              └────────────────┬────────────────┘
                                               ▼
                              ┌─────────────────────────────────┐
                              │ 7 · WRITE full-res JPEG (q 95)  │  video_io.py
                              └───────┬────────┬───────┬────────┘
                          --detect    │        │       │    --furniture
                          ┌───────────┘        │       └───────────┐
                          ▼                    │                   ▼
                   ┌─────────────┐             │            ┌─────────────┐
                   │ 8a · YOLO   │             │            │ 8b · SAM 3  │
                   │ objects.py  │             │            │furniture.py │
                   └──────┬──────┘             │            └──────┬──────┘
                          └────────────────────┼───────────────────┘
                                               ▼
                              ┌─────────────────────────────────┐
                              │ 9 · REPORT  summary.json / .md  │  report.py · index.py
                              └─────────────────────────────────┘
```

Stages 1–7 form a **streaming pass** — one frame decoded at a time, constant
memory for analysis. Stages 8–9 run afterwards, only on the few frames that
survived.

---

## Stage 1 · Configure — `main.py` → `config.py`

The CLI ([`src/main.py`](src/main.py)) is deliberately thin: it parses
arguments, applies any overrides (`--sample-fps`, `--novelty-hamming`) to a
single **frozen dataclass** of ~30 parameters, seeds NumPy/torch for
determinism, and wires the other modules together. No algorithm logic lives
here.

Why it matters: every threshold has a name, a default, and a written rationale
in one file, and the *entire resolved config* is echoed into `summary.json` —
so any result can be traced back to the exact knobs that produced it.

## Stage 2 · Sample — `video_io.py`

The video is decoded as a stream and only every *N*th frame is kept for
analysis, where the stride is derived from the source frame rate:

```
stride = round(source_fps / sample_fps)          sample_fps = 2.0 (default)

source (30 fps):  ▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮ ...
                  ↑              ↑              ↑              ↑
sampled (2 fps):  0             15             30             45
```

Skipped frames are advanced with cheap `grab()` calls; only sampled frames get
a full `retrieve()` decode — much faster and more reliable on H.264 than
seeking. Because the stride comes from the *source* fps, a 24 fps and a 30 fps
clip get identical temporal density. A floor (`min_samples = 12`) shrinks the
stride for very short clips so they still produce enough samples.

## Stage 3 · Proxy — `video_io.py`

Each sampled frame is downscaled (aspect preserved, `INTER_AREA`) so its long
edge is **256 px**. Every measurement in stages 4–5 runs on this proxy:

```
   3840 × 2160 source                     455 × 256 proxy
  ┌────────────────────────┐             ┌──────┐
  │                        │             │      │   all hashing, matching,
  │     full-res frame     │   ──────►   │      │   sharpness and luma run
  │  (kept only for I/O)   │             └──────┘   on this small copy
  └────────────────────────┘
```

- 4K, 1080p, portrait and landscape inputs all become comparable — thresholds
  are resolution- and orientation-invariant;
- it is the single biggest speedup on 4K input.

The full-resolution frame is kept alongside, but only ever touched again at
stage 7 (writing) and stage 8 (detection).

## Stage 4 · Describe — `similarity.py`

Each proxy is reduced to a compact description with three ingredients:

| Ingredient | What it measures | Used for |
| ---------- | ---------------- | -------- |
| backend *rep* (hash / keypoints / embedding) | scene content | the keep decision (stage 5) |
| variance of Laplacian | sharpness | sharpest-in-window pick (stage 6) |
| mean luminance | exposure | quality gate (stage 5) |

The *rep* depends on the backend chosen with `--method` — four are
interchangeable behind one two-method protocol (`novelty()` / `hardcut()`):

```
                 KeyframeSelector  (never sees pixels)
                                │
                   SimilarityBackend protocol
                   novelty(rep, anchor) · hardcut(rep, prev)
                                │
      ┌───────────────┬─────────┴────────┬────────────────┐
      ▼               ▼                  ▼                ▼
 ┌──────────┐   ┌───────────┐      ┌──────────┐     ┌──────────┐
 │  phash   │   │ imagehash │      │   orb    │     │   clip   │
 │ default  │   │ reference │      │ keypoint │     │ semantic │
 │ DCT hash │   │  library  │      │ matching │     │ ViT-B/32 │
 │ + HSV    │   │ cross-    │      │ under    │     │ cosine   │
 │ histogram│   │ check     │      │ motion   │     │ similarity│
 └──────────┘   └───────────┘      └──────────┘     └──────────┘
```

| Backend | Keep thresholds | Character |
| ------- | --------------- | --------- |
| `phash` | Hamming > 22 (drift) / > 26 (cut) / HSV corr < 0.70 | fast, no heavy deps, interpretable |
| `imagehash` | same as `phash` | independent implementation, validates it |
| `orb` | match ratio < 0.20 / < 0.05 | tracks content overlap as the camera moves |
| `clip` | cosine < 0.94 / < 0.82 | semantic — "same room" by meaning; best quality |

## Stage 5 · Select — `dedup.py` (the core)

The selector never sees pixels — only descriptions. Its key idea: compare each
frame to the **last kept keyframe (the anchor)**, not to its neighbour. During
a slow pan, neighbouring frames are near-identical (a neighbour rule never
fires), but distance to a *fixed* anchor accumulates until a genuinely new
view crosses threshold:

```
              pan through a room  ───────────────────────►     new room
sample #:     0      1      2      3      4      5      6      7
vs neighbour: –      7      6      8      7      9      8      6    ← never crosses
vs ANCHOR:    –      7     12     16     19     23 ✔    ·      ·    ← accumulates → keep
                                             └─ 23 > 22 : sample 5 becomes the new
                                                anchor; distances now measured from it
```

A parallel **neighbour** term catches the opposite case — a hard cut (edit),
where the whole scene changes in one step, which a slowly drifting anchor
comparison could straddle. The full decision, in the exact branch order of
[`KeyframeSelector.consider`](src/dedup.py):

```
              sampled frame (description only)
                            │
                            ▼
                  ┌──────────────────┐    no — very first frame
                  │ anchor set yet?  ├──────────────────────────►  KEEP · first_frame
                  └────────┬─────────┘                             (seeds the anchor)
                           │ yes
                           ▼
       ┌────────────────────────────────────────┐
       │ NOVELTY   drifted from anchor?         │
       │           e.g. pHash Hamming > 22      │  neither
       │ HARD CUT  jumped vs previous frame?    ├──────────►  discard · near-duplicate
       │           e.g. pHash Hamming > 26      │
       └───────────────────┬────────────────────┘
                           │ either
                           ▼
            ┌────────────────────────────┐    no
            │ ≥ 0.5 s since last keep?   ├─────────────►  discard · debounce
            └─────────────┬──────────────┘               (one keep per transition)
                          │ yes
                          ▼
       ┌───────────────────────────────────────┐   none
       │ well-exposed frame in last-3 window?  ├─────────►  discard · window all
       │ 15 ≤ mean luma ≤ 245                  │            black / blown out
       └───────────────────┬───────────────────┘
                           │ ≥ 1
                           ▼
              KEEP · novelty / hard_cut
              (the sharpest candidate is written
               and becomes the new anchor ↺)
```

Note the quality gate excludes bad frames from being *selected* but never
rejects novel content outright — blur only influences the next stage.

## Stage 6 · Pick the sharpest — `dedup.py`

The frame that *triggers* a keep is often motion-blurred (it's mid-pan by
definition). So the representative actually written is the **sharpest of the
last 3 samples** (by variance of Laplacian):

```
window:      [ sample 4        sample 5        sample 6 ⚡ ]     ⚡ = triggered the keep
sharpness:      88              156              61
                                 ↑
                       written as the representative
                       (and becomes the new anchor)
```

Only frames newer than the previous keep are eligible, so the same physical
frame is never written twice and time never steps backwards.

## Stage 7 · Write — `video_io.py` + `report.py`

Each representative is written at **full source resolution** (JPEG quality 95)
with a self-describing name:

```
frame_003_0m12s.jpg   →   3rd kept frame, taken 12 s into the video
```

The zero-padded index keeps files in temporal order; the timestamp locates the
frame without opening the report. At the start of a run, stale frame
directories from previous runs are cleared so re-runs can't mix results.

## Stage 8 · Bonuses — `objects.py` / `furniture.py` (optional)

Both bonuses run only on the handful of kept frames — never the video stream —
and both **degrade gracefully**: a missing package, missing weights, or a
failed license check logs a warning and yields empty results instead of
breaking the pipeline.

```
                        kept frame (full-res)
                                 │
         ┌───────────────────────┼───────────────────────┐
         ▼                       ▼                       ▼
  selected_frames/        --detect: YOLOv8n       --furniture: SAM 3
  frame_003_0m12s.jpg     COCO · conf ≥ 0.35      44 concept prompts
  (always)                       │                ("sofa", "chair", …)
                                 ▼                       │
                          annotated_frames/              ▼
                          (boxes drawn) +         cross-label NMS · IoU 0.5
                          detected_objects[]      an armchair also matches
                                 │                "chair" — keep the most
                                 │                confident mask per object
                                 │                ┌──────┴───────┐
                                 │                ▼              ▼
                                 │      furniture_frames/   house inventory =
                                 │      (masks drawn) +     per label, MAX count
                                 │      per-frame counts    in any single frame
                                 │      {chair: 4, …}       (no double-counting)
                                 │                │              │
                                 └────────────────┴──────┬───────┘
                                                         ▼
                                                  summary.json
```

Practical notes: YOLO weights (`yolov8n.pt`) auto-download if missing; SAM 3
weights (~3.4 GB) auto-download on first use but the Hugging Face repo is
gated — accept the license and `hf auth login` first — and runs need
`PYTHONPATH=.sam3-libs` for `transformers ≥ 4.58` (see README).

## Stage 9 · Report — `report.py` / `index.py`

Everything ends up in `summary.json`: video metadata, sampling parameters, the
**full resolved config**, a plain-English explanation of the method, and one
record per kept frame — `timestamp`, `reason` (`first_frame` / `novelty` /
`hard_cut`), `distance_to_anchor`, `sharpness`, plus optional
`detected_objects` and `furniture`. `--markdown` adds a human-readable
`summary.md`, and `python3 -m src.index output` regenerates `output/INDEX.md`,
a one-page map of every committed run.

```
output/<video>/<method>/
├── selected_frames/     the deduplicated keyframes            (always)
├── annotated_frames/    same frames + YOLO boxes              (--detect)
├── furniture_frames/    same frames + SAM 3 masks             (--furniture)
├── summary.json         the report                            (always)
└── summary.md           human-readable version                (--markdown)
```

---

## Quick reference — stage → module → key defaults

| # | Stage | Module | Key defaults |
| - | ----- | ------ | ------------ |
| 1 | configure | [`main.py`](src/main.py) · [`config.py`](src/config.py) | `seed 0` |
| 2 | sample | [`video_io.py`](src/video_io.py) | `sample_fps 2.0`, `min_samples 12` |
| 3 | proxy | [`video_io.py`](src/video_io.py) | `proxy_long_edge 256` |
| 4 | describe | [`similarity.py`](src/similarity.py) | `novelty_hamming 22`, `hardcut_hamming 26`, `hist_corr_same 0.70`, `clip_keep_cosine 0.94` |
| 5 | select | [`dedup.py`](src/dedup.py) | `min_scene_gap_sec 0.5`, `luma_min/max 15/245` |
| 6 | pick sharpest | [`dedup.py`](src/dedup.py) | `sharpness_window 3` |
| 7 | write | [`video_io.py`](src/video_io.py) | `jpeg_quality 95` |
| 8 | bonuses | [`objects.py`](src/objects.py) · [`furniture.py`](src/furniture.py) | `detect_conf 0.35`, `sam3_conf 0.5`, `sam3_nms_iou 0.5` |
| 9 | report | [`report.py`](src/report.py) · [`index.py`](src/index.py) | — |
