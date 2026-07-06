# Deduplication summary

- **Video:** `127112-737747526.mp4` (1920x1080, landscape, 24.0 fps, 23.0 s, 552 frames)
- **Frames analyzed:** 46 (sampled at 2.0 fps, stride 12)
- **Frames selected:** 17
- **Method:** anchor-based scene dedup; imagehash-library pHash (64-bit, Hamming) + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection
- **Selection rule:** keep a frame when it differs enough from the last kept keyframe (drift) OR jumps abruptly from the previous frame (hard cut), debounced by a minimum scene gap; the sharpest well-exposed frame in the recent window is written

Sampled the video at ~2.0 fps and compared each frame to the last kept keyframe using anchor-based scene dedup; imagehash-library pHash (64-bit, Hamming) + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection. Small camera movement leaves the anchor comparison below threshold and is discarded as a near-duplicate, while genuine scene changes accumulate (slow pan) or jump (hard cut) past threshold and start a new keyframe. This reduced the landscape clip to 17 representative frame(s).

## Selected frames

| # | file | timestamp | reason | objects |
| - | ---- | --------- | ------ | ------- |
| 1 | frame_001_0m00s.jpg | 00:00:00 | first_frame | bed |
| 2 | frame_002_0m02s.jpg | 00:00:02 | novelty |  |
| 3 | frame_003_0m05s.jpg | 00:00:05 | novelty | toilet |
| 4 | frame_004_0m06s.jpg | 00:00:06 | novelty | toilet |
| 5 | frame_005_0m07s.jpg | 00:00:07 | novelty | person, toilet |
| 6 | frame_006_0m09s.jpg | 00:00:09 | novelty | toilet |
| 7 | frame_007_0m10s.jpg | 00:00:10 | hard_cut | toilet |
| 8 | frame_008_0m10s.jpg | 00:00:10 | novelty |  |
| 9 | frame_009_0m11s.jpg | 00:00:11 | novelty |  |
| 10 | frame_010_0m14s.jpg | 00:00:14 | novelty |  |
| 11 | frame_011_0m16s.jpg | 00:00:16 | hard_cut | bed |
| 12 | frame_012_0m18s.jpg | 00:00:18 | novelty | bed |
| 13 | frame_013_0m18s.jpg | 00:00:18 | hard_cut | bed |
| 14 | frame_014_0m19s.jpg | 00:00:19 | novelty | bed |
| 15 | frame_015_0m20s.jpg | 00:00:20 | novelty | bed |
| 16 | frame_016_0m21s.jpg | 00:00:21 | novelty | bed |
| 17 | frame_017_0m21s.jpg | 00:00:21 | novelty | bed |
