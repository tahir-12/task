"""Generate ``output/INDEX.md`` — a one-page map of every run in the output tree.

The output tree is grouped by video, then by dedup method::

    output/<video name>/<method>/selected_frames/frame_001_0m04s.jpg ...

This script scans every ``summary.json`` under the given root and writes a
table so a reader can navigate the results without opening any JSON.

Usage::

    python3 -m src.index [output]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def build_index(root: Path) -> str:
    """Return the INDEX.md content for all runs found under ``root``."""
    rows = []
    for summary_path in sorted(root.glob("*/*/summary.json")):
        with open(summary_path, encoding="utf-8") as f:
            s = json.load(f)
        run_dir = summary_path.parent
        video_dir, method_dir = run_dir.parent.name, run_dir.name
        d = s["dedup"]
        v = s["video"]
        furniture = s.get("furniture_inventory")
        rows.append(
            {
                "video": video_dir,
                "method": method_dir,
                "meta": f"{v['resolution']} @{v['fps']:g} fps, {v['duration_sec']:g} s",
                "analyzed": d["frames_analyzed"],
                "selected": d["frames_selected"],
                "detect": s.get("detection", {}).get("enabled", False),
                "furniture": (
                    ", ".join(f"{k}×{n}" for k, n in furniture["items"].items())
                    if furniture
                    else ""
                ),
                "path": f"{video_dir}/{method_dir}/",
            }
        )

    lines = [
        "# Output index",
        "",
        "Layout: `output/<video>/<method>/` — each run contains "
        "`selected_frames/` (the kept keyframes, named "
        "`frame_<n>_<minutes>m<seconds>s.jpg` after their position in the "
        "video), `annotated_frames/` (same frames with YOLO boxes), optional "
        "`furniture_frames/` (SAM 3 instance masks), `summary.json` and "
        "`summary.md`.",
        "",
        "| video | method | source | analyzed | selected | furniture inventory (SAM 3) |",
        "| ----- | ------ | ------ | -------- | -------- | --------------------------- |",
    ]
    for r in rows:
        lines.append(
            f"| [{r['video']}]({r['path']}) | {r['method']} | {r['meta']} "
            f"| {r['analyzed']} | {r['selected']} | {r['furniture']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    root = Path(args[0]) if args else Path("output")
    if not root.is_dir():
        print(f"error: no such output directory: {root}", file=sys.stderr)
        return 1
    index_path = root / "INDEX.md"
    index_path.write_text(build_index(root), encoding="utf-8")
    print(f"wrote {index_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
