"""Video input/output: the only module that touches OpenCV decoding and disk.

Responsibilities are strictly I/O — open and validate a video, stream sampled
frames at a target rate, produce the downscaled analysis proxy, format
timestamps, and write representative frames. It contains no deduplication logic,
so the algorithm core (``dedup``) stays pure and unit-testable.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class VideoError(RuntimeError):
    """Raised when a video cannot be opened or read."""


@dataclass(frozen=True)
class VideoMeta:
    """Metadata probed from the source video."""

    path: str
    width: int
    height: int
    fps: float
    total_frames: int
    duration_sec: float

    @property
    def orientation(self) -> str:
        if self.height > self.width:
            return "portrait"
        if self.width > self.height:
            return "landscape"
        return "square"

    @property
    def resolution(self) -> str:
        return f"{self.width}x{self.height}"


@dataclass
class SampledFrame:
    """One frame selected by the sampler.

    ``image`` is the full-resolution BGR frame (written to disk if selected);
    ``proxy`` is the aspect-preserving downscale used for all analysis.
    """

    sample_no: int          # 0-based index among sampled frames
    source_index: int       # 0-based index in the source video
    timestamp_sec: float    # source_index / fps
    image: np.ndarray       # full-resolution BGR
    proxy: np.ndarray       # downscaled BGR (long edge = proxy_long_edge)


def format_timestamp(seconds: float) -> str:
    """Format a time in seconds as ``HH:MM:SS`` (rounded down to the second)."""
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def to_proxy(image: np.ndarray, long_edge: int) -> np.ndarray:
    """Downscale ``image`` so its longest side is ``long_edge`` px, aspect kept.

    Uses INTER_AREA (best for shrinking). Images already smaller are returned
    unchanged, so upscaling never happens.
    """
    h, w = image.shape[:2]
    longest = max(h, w)
    if longest <= long_edge:
        return image
    scale = long_edge / longest
    new_size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)


class VideoReader:
    """Context manager around ``cv2.VideoCapture`` that guarantees release.

    Usage::

        with VideoReader(path) as reader:
            for frame in reader.sample_frames(stride, proxy_long_edge):
                ...
    """

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._cap: cv2.VideoCapture | None = None
        self.meta: VideoMeta | None = None

    def __enter__(self) -> "VideoReader":
        if not Path(self.path).exists():
            raise VideoError(f"Video not found: {self.path}")
        cap = cv2.VideoCapture(self.path)
        if not cap.isOpened():
            cap.release()
            raise VideoError(f"Could not open video (unsupported/corrupt): {self.path}")
        self._cap = cap
        self.meta = self._probe(cap)
        return self

    def __exit__(self, *exc: object) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _probe(self, cap: cv2.VideoCapture) -> VideoMeta:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0:
            logger.warning("fps metadata missing/invalid for %s; assuming 30.0", self.path)
            fps = 30.0
        if total < 0:
            total = 0
        duration = total / fps if total > 0 else 0.0
        return VideoMeta(self.path, width, height, fps, total, duration)

    def sample_frames(self, stride: int, proxy_long_edge: int) -> Iterator[SampledFrame]:
        """Yield every ``stride``-th frame, streaming (O(1) memory).

        Uses ``grab()`` to advance the decoder cheaply and ``retrieve()`` to
        fully decode only the frames we actually sample — far cheaper and more
        reliable on H.264 than seeking via ``CAP_PROP_POS_FRAMES``.
        """
        if self._cap is None or self.meta is None:
            raise VideoError("sample_frames called outside of the context manager")
        cap = self._cap
        stride = max(1, stride)
        fps = self.meta.fps

        source_index = 0
        sample_no = 0
        while True:
            if not cap.grab():
                break
            if source_index % stride == 0:
                ok, frame = cap.retrieve()
                if not ok or frame is None:
                    logger.warning("failed to decode frame %d; skipping", source_index)
                    source_index += 1
                    continue
                proxy = to_proxy(frame, proxy_long_edge)
                yield SampledFrame(
                    sample_no=sample_no,
                    source_index=source_index,
                    timestamp_sec=source_index / fps,
                    image=frame,
                    proxy=proxy,
                )
                sample_no += 1
            source_index += 1


def write_frame(image: np.ndarray, path: str | Path, jpeg_quality: int) -> None:
    """Write a BGR frame to ``path`` as JPEG, creating parent dirs if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(path), image, [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)])
    if not ok:
        raise VideoError(f"Failed to write frame: {path}")
