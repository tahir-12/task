"""Report generation: assemble and write ``summary.json`` (and optional
``summary.md``). This is the only place that knows the report schema; it does no
frame I/O or algorithm work.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .config import Config
from .video_io import VideoMeta

METHOD_DESCRIPTIONS = {
    "phash": (
        "anchor-based scene dedup; 64-bit DCT pHash Hamming + HSV(H,S) histogram "
        "vs the last kept keyframe, with a hard-cut neighbour term, a luminance "
        "quality gate, and sharpest-in-window frame selection"
    ),
    "clip": (
        "anchor-based scene dedup; CLIP (ViT-B/32) embedding cosine similarity vs "
        "the last kept keyframe, with a cheap pHash gate, a luminance quality "
        "gate, and sharpest-in-window frame selection"
    ),
}

SELECTION_RULE = (
    "keep a frame when it differs enough from the last kept keyframe (drift) OR "
    "jumps abruptly from the previous frame (hard cut), debounced by a minimum "
    "scene gap; the sharpest well-exposed frame in the recent window is written"
)


@dataclass
class SelectedFrame:
    """One entry in the report's ``frames`` list."""

    filename: str
    source_index: int
    timestamp: str
    reason: str
    distance_to_anchor: Optional[float]  # Hamming (phash) or cosine (clip)
    sharpness: float
    detected_objects: Optional[list[str]] = None


def _explanation(method: str, meta: VideoMeta, cfg: Config, n_selected: int) -> str:
    return (
        f"Sampled the video at ~{cfg.sample_fps} fps and compared each frame to the "
        f"last kept keyframe using {METHOD_DESCRIPTIONS[method]}. Small camera "
        f"movement leaves the anchor comparison below threshold and is discarded as "
        f"a near-duplicate, while genuine scene changes accumulate (slow pan) or jump "
        f"(hard cut) past threshold and start a new keyframe. This reduced the "
        f"{meta.orientation} clip to {n_selected} representative frame(s)."
    )


def build_summary(
    meta: VideoMeta,
    cfg: Config,
    method: str,
    stride: int,
    frames_analyzed: int,
    selected: list[SelectedFrame],
    detect_enabled: bool,
) -> dict:
    """Build the full summary dict (the schema written to ``summary.json``)."""
    frames = []
    for s in selected:
        entry = {
            "frame": s.filename,
            "source_frame_index": s.source_index,
            "timestamp": s.timestamp,
            "reason": s.reason,
            "distance_to_anchor": (
                None if s.distance_to_anchor is None else round(s.distance_to_anchor, 4)
            ),
            "sharpness": round(s.sharpness, 2),
        }
        if detect_enabled:
            entry["detected_objects"] = s.detected_objects or []
            entry["annotated_frame"] = f"annotated_frames/{s.filename}"
        frames.append(entry)

    return {
        "video": {
            "path": meta.path,
            "resolution": meta.resolution,
            "orientation": meta.orientation,
            "fps": round(meta.fps, 3),
            "duration_sec": round(meta.duration_sec, 3),
            "total_frames": meta.total_frames,
        },
        "sampling": {
            "sample_fps": cfg.sample_fps,
            "stride": stride,
            "frames_analyzed": frames_analyzed,
            "proxy_long_edge": cfg.proxy_long_edge,
        },
        "dedup": {
            "method": METHOD_DESCRIPTIONS[method],
            "method_key": method,
            "selection_rule": SELECTION_RULE,
            "thresholds": cfg.to_report_dict(),
            "frames_analyzed": frames_analyzed,
            "frames_selected": len(selected),
            "explanation": _explanation(method, meta, cfg, len(selected)),
        },
        "detection": {
            "enabled": detect_enabled,
            "model": cfg.detect_model,
            "conf": cfg.detect_conf,
        },
        "frames": frames,
    }


def write_json(summary: dict, path: str | Path) -> None:
    """Write the summary as pretty-printed JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")


def write_markdown(summary: dict, path: str | Path) -> None:
    """Render a compact human-readable ``summary.md`` from the summary dict."""
    v, s, d = summary["video"], summary["sampling"], summary["dedup"]
    lines = [
        "# Deduplication summary",
        "",
        f"- **Video:** `{v['path']}` ({v['resolution']}, {v['orientation']}, "
        f"{v['fps']} fps, {v['duration_sec']} s, {v['total_frames']} frames)",
        f"- **Frames analyzed:** {d['frames_analyzed']} "
        f"(sampled at {s['sample_fps']} fps, stride {s['stride']})",
        f"- **Frames selected:** {d['frames_selected']}",
        f"- **Method:** {d['method']}",
        f"- **Selection rule:** {d['selection_rule']}",
        "",
        d["explanation"],
        "",
        "## Selected frames",
        "",
        "| # | file | timestamp | reason | objects |",
        "| - | ---- | --------- | ------ | ------- |",
    ]
    for i, fr in enumerate(summary["frames"], 1):
        objs = ", ".join(fr.get("detected_objects", []) or [])
        lines.append(
            f"| {i} | {fr['frame']} | {fr['timestamp']} | {fr['reason']} | {objs} |"
        )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
