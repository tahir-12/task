"""Command-line entry point for the video frame deduplication pipeline.

Thin orchestration only: parse arguments, configure logging + determinism, then
wire ``video_io`` -> ``similarity`` -> ``dedup`` -> (optional) ``objects`` ->
``report``. No algorithm logic lives here.

Example::

    python3 -m src.main --video house.mp4 --output output/house --detect
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import deque
from dataclasses import replace
from pathlib import Path

import numpy as np

from .config import Config
from .dedup import KeyframeSelector
from .objects import ObjectDetector, annotate, unique_labels
from .report import SelectedFrame, build_summary, write_json, write_markdown
from .similarity import build_features, get_backend
from .video_io import VideoError, VideoReader, format_timestamp, write_frame

logger = logging.getLogger("dedup")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="video-dedup",
        description="Sample a video, remove near-duplicate frames, keep representatives.",
    )
    p.add_argument("--video", required=True, help="path to the input video")
    p.add_argument("--output", default="output", help="output directory (default: output)")
    p.add_argument(
        "--method",
        choices=["phash", "clip"],
        default="phash",
        help="similarity backend: phash+histogram (default) or CLIP embeddings",
    )
    p.add_argument("--detect", action="store_true", help="run YOLO object detection (bonus)")
    p.add_argument("--sample-fps", type=float, help="override target sampling rate (fps)")
    p.add_argument("--novelty-hamming", type=int, help="override anchor drift threshold (bits)")
    p.add_argument("--markdown", action="store_true", help="also write summary.md")
    p.add_argument("--verbose", action="store_true", help="debug logging")
    return p.parse_args(argv)


def config_from_args(args: argparse.Namespace) -> Config:
    """Build the Config, applying any CLI overrides."""
    overrides: dict = {}
    if args.sample_fps is not None:
        overrides["sample_fps"] = args.sample_fps
    if args.novelty_hamming is not None:
        overrides["novelty_hamming"] = args.novelty_hamming
    return replace(Config(), **overrides) if overrides else Config()


def set_determinism(cfg: Config, needs_torch: bool) -> None:
    """Seed RNGs so identical input + config yields identical output."""
    np.random.seed(cfg.seed)
    if needs_torch:
        try:
            import torch

            torch.manual_seed(cfg.seed)
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
        except Exception as exc:  # noqa: BLE001
            logger.warning("could not configure torch determinism: %s", exc)


def _image_for(buffer: deque, sample_no: int) -> np.ndarray:
    """Return the full-resolution image of a buffered sample by its number."""
    for sf in buffer:
        if sf.sample_no == sample_no:
            return sf.image
    raise KeyError(f"representative sample {sample_no} not in window buffer")


def run_pipeline(cfg: Config, args: argparse.Namespace) -> dict:
    """Execute the full pipeline and return the summary dict."""
    backend = get_backend(args.method, cfg)
    output_dir = Path(args.output)
    frames_dir = output_dir / "selected_frames"

    with VideoReader(args.video) as reader:
        meta = reader.meta
        assert meta is not None
        stride = cfg.stride_for(meta.fps, meta.total_frames)
        logger.info(
            "video %s | %s %s | %.3f fps | %d frames | stride %d | method %s",
            meta.path, meta.resolution, meta.orientation, meta.fps,
            meta.total_frames, stride, args.method,
        )

        selector = KeyframeSelector(cfg, backend)
        window: deque = deque(maxlen=cfg.sharpness_window)
        selected: list[tuple] = []  # (Keep, full-res image)
        frames_analyzed = 0

        for sf in reader.sample_frames(stride, cfg.proxy_long_edge):
            frames_analyzed += 1
            window.append(sf)
            feats = build_features(
                backend, sf.sample_no, sf.source_index, sf.timestamp_sec, sf.proxy
            )
            keep = selector.consider(feats)
            if keep is not None:
                selected.append((keep, _image_for(window, keep.representative.sample_no)))

    logger.info("analyzed %d sampled frames -> selected %d", frames_analyzed, len(selected))

    detector = ObjectDetector(cfg) if args.detect else None
    annotated_dir = output_dir / "annotated_frames"
    width = max(3, len(str(len(selected))))
    records: list[SelectedFrame] = []
    for i, (keep, image) in enumerate(selected, start=1):
        filename = f"frame_{i:0{width}d}.jpg"
        write_frame(image, frames_dir / filename, cfg.jpeg_quality)
        objects = None
        if detector is not None:
            detections = detector.detect(image)
            objects = unique_labels(detections)
            # Visual copy with bounding boxes + class names drawn on it.
            write_frame(annotate(image, detections), annotated_dir / filename, cfg.jpeg_quality)
        rep = keep.representative
        records.append(
            SelectedFrame(
                filename=filename,
                source_index=rep.source_index,
                timestamp=format_timestamp(rep.timestamp_sec),
                reason=keep.reason,
                distance_to_anchor=keep.distance_to_anchor,
                sharpness=rep.sharpness,
                detected_objects=objects,
            )
        )
        logger.info(
            "  %s  t=%s  reason=%s%s",
            filename, records[-1].timestamp, keep.reason,
            f"  objects={objects}" if objects is not None else "",
        )

    summary = build_summary(
        meta, cfg, args.method, stride, frames_analyzed, records, args.detect
    )
    write_json(summary, output_dir / "summary.json")
    if args.markdown:
        write_markdown(summary, output_dir / "summary.md")
    logger.info("wrote %s", output_dir / "summary.json")
    return summary


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )
    cfg = config_from_args(args)
    set_determinism(cfg, needs_torch=args.method == "clip" or args.detect)
    try:
        run_pipeline(cfg, args)
    except VideoError as exc:
        logger.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
