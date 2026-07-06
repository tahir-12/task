# Pipeline — every stage, explained

A video goes in; a handful of representative frames and a `summary.json` come
out. This document walks through **all nine stages** of that journey — what each
one does, why it exists, where it lives in the code, and the defaults that
drive it (every default is defined once, in [`src/config.py`](src/config.py)).

```mermaid
flowchart TD
    A(["video.mp4"]):::io --> S1["<b>1 · Configure</b><br/>CLI → frozen Config<br/><i>main.py · config.py</i>"]:::proc
    S1 --> S2["<b>2 · Sample</b><br/>every Nth frame ≈ 2 fps<br/><i>video_io.py</i>"]:::proc
    S2 --> S3["<b>3 · Proxy</b><br/>downscale to 256 px<br/><i>video_io.py</i>"]:::proc
    S3 --> S4["<b>4 · Describe</b><br/>hash / embedding + sharpness + luma<br/><i>similarity.py</i>"]:::proc
    S4 --> S5{"<b>5 · Select</b><br/>new scene?<br/><i>dedup.py</i>"}:::decision
    S5 -->|"duplicate"| X["discard"]:::drop
    S5 -->|"keep"| S6["<b>6 · Pick sharpest</b><br/>best of last 3 samples<br/><i>dedup.py</i>"]:::proc
    S6 --> S7["<b>7 · Write frame</b><br/>full-res JPEG q95<br/><i>video_io.py</i>"]:::io
    S7 --> S8A["<b>8a · Detect</b> (--detect)<br/>YOLOv8n boxes<br/><i>objects.py</i>"]:::proc
    S7 --> S8B["<b>8b · Furniture</b> (--furniture)<br/>SAM 3 masks + inventory<br/><i>furniture.py</i>"]:::proc
    S7 --> S9
    S8A --> S9["<b>9 · Report</b><br/>summary.json / .md / INDEX.md<br/><i>report.py · index.py</i>"]:::io
    S8B --> S9

    classDef io fill:#F5E6C5,stroke:#B67A1F,stroke-width:1.5px,color:#3a2a08;
    classDef proc fill:#DCE6F5,stroke:#3D6FAE,stroke-width:1.5px,color:#12233c;
    classDef decision fill:#EDE7DB,stroke:#8A7B5C,stroke-width:1.5px,color:#33291a;
    classDef drop fill:#EFDAD7,stroke:#A0524A,stroke-width:1.5px,color:#3d1512;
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

```mermaid
flowchart TD
    P{{"SimilarityBackend<br/>novelty() · hardcut()"}}:::decision
    P --> H["<b>phash</b> · default<br/>64-bit DCT hash + HSV histogram<br/>distance = Hamming bits (0–64)"]:::proc
    P --> I["<b>imagehash</b><br/>reference-library pHash<br/>cross-checks the hand-rolled hash"]:::proc
    P --> O["<b>orb</b><br/>keypoint matching under motion<br/>distance = 1 − good-match ratio"]:::proc
    P --> C["<b>clip</b><br/>ViT-B/32 embedding<br/>distance = cosine similarity"]:::proc
    classDef proc fill:#DCE6F5,stroke:#3D6FAE,stroke-width:1.5px,color:#12233c;
    classDef decision fill:#EDE7DB,stroke:#8A7B5C,stroke-width:1.5px,color:#33291a;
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

```mermaid
flowchart TD
    IN(["sampled frame<br/>(description only)"]):::io --> Q0{"anchor set yet?"}:::decision
    Q0 -->|"no — first frame"| K1["KEEP · first_frame<br/>seeds the anchor; output never empty"]:::keep
    Q0 -->|"yes"| Q1{"<b>novelty</b> — drifted from anchor?<br/>OR <b>hard cut</b> — jumped vs previous?"}:::decision
    Q1 -->|"neither"| D1["discard — near-duplicate"]:::drop
    Q1 -->|"either"| Q2{"≥ 0.5 s since last keep?<br/>(min_scene_gap debounce)"}:::decision
    Q2 -->|"no"| D2["discard — one keep per transition"]:::drop
    Q2 -->|"yes"| Q3{"well-exposed candidate in window?<br/>15 ≤ mean luma ≤ 245"}:::decision
    Q3 -->|"none"| D3["discard — all black / blown out"]:::drop
    Q3 -->|"≥ 1"| K2["KEEP · novelty / hard_cut"]:::keep
    K1 --> AN[["the kept frame becomes<br/>the new anchor ↺"]]:::keep
    K2 --> AN
    classDef io fill:#F5E6C5,stroke:#B67A1F,stroke-width:1.5px,color:#3a2a08;
    classDef decision fill:#EDE7DB,stroke:#8A7B5C,stroke-width:1.5px,color:#33291a;
    classDef keep fill:#D9EAD3,stroke:#4E7A3A,stroke-width:1.5px,color:#1e3313;
    classDef drop fill:#EFDAD7,stroke:#A0524A,stroke-width:1.5px,color:#3d1512;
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

```mermaid
flowchart TD
    K(["kept frame (full-res)"]):::keep --> D{"--detect?"}:::decision
    D -->|"yes"| Y["YOLOv8n · COCO classes · conf ≥ 0.35"]:::proc
    Y --> YA["annotated_frames/…jpg (boxes drawn)<br/>+ detected_objects[] in the report"]:::io
    K --> F{"--furniture?"}:::decision
    F -->|"yes"| S["SAM 3 concept segmentation<br/>44 prompts: 'sofa', 'chair', 'lamp', …"]:::proc
    S --> N["cross-label NMS · mask IoU 0.5<br/>an armchair also matches 'chair' —<br/>keep the most confident mask per object"]:::proc
    N --> NF["furniture_frames/…jpg (masks drawn)<br/>+ per-frame counts {chair: 4, …}"]:::io
    N --> NI[["house inventory = per label,<br/>MAX count in any single frame<br/>(avoids double-counting across frames)"]]:::keep
    classDef io fill:#F5E6C5,stroke:#B67A1F,stroke-width:1.5px,color:#3a2a08;
    classDef proc fill:#DCE6F5,stroke:#3D6FAE,stroke-width:1.5px,color:#12233c;
    classDef decision fill:#EDE7DB,stroke:#8A7B5C,stroke-width:1.5px,color:#33291a;
    classDef keep fill:#D9EAD3,stroke:#4E7A3A,stroke-width:1.5px,color:#1e3313;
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
