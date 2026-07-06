# Deduplication summary

- **Video:** `7578547-uhd_3840_2160_30fps.mp4` (3840x2160, landscape, 30.0 fps, 21.2 s, 636 frames)
- **Frames analyzed:** 43 (sampled at 2.0 fps, stride 15)
- **Frames selected:** 14
- **Method:** anchor-based scene dedup; 64-bit DCT pHash Hamming + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection
- **Selection rule:** keep a frame when it differs enough from the last kept keyframe (drift) OR jumps abruptly from the previous frame (hard cut), debounced by a minimum scene gap; the sharpest well-exposed frame in the recent window is written

Sampled the video at ~2.0 fps and compared each frame to the last kept keyframe using anchor-based scene dedup; 64-bit DCT pHash Hamming + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection. Small camera movement leaves the anchor comparison below threshold and is discarded as a near-duplicate, while genuine scene changes accumulate (slow pan) or jump (hard cut) past threshold and start a new keyframe. This reduced the landscape clip to 14 representative frame(s).

## Selected frames

| # | file | timestamp | reason | objects |
| - | ---- | --------- | ------ | ------- |
| 1 | frame_001_0m00s.jpg | 00:00:00 | first_frame | chair, toilet, tv, vase |
| 2 | frame_002_0m02s.jpg | 00:00:02 | novelty | chair, couch |
| 3 | frame_003_0m03s.jpg | 00:00:03 | novelty | chair, couch |
| 4 | frame_004_0m06s.jpg | 00:00:06 | novelty | potted plant, vase |
| 5 | frame_005_0m09s.jpg | 00:00:09 | novelty | chair, potted plant, vase |
| 6 | frame_006_0m10s.jpg | 00:00:10 | novelty |  |
| 7 | frame_007_0m12s.jpg | 00:00:12 | novelty |  |
| 8 | frame_008_0m13s.jpg | 00:00:13 | novelty |  |
| 9 | frame_009_0m14s.jpg | 00:00:14 | novelty |  |
| 10 | frame_010_0m15s.jpg | 00:00:15 | novelty |  |
| 11 | frame_011_0m16s.jpg | 00:00:16 | novelty |  |
| 12 | frame_012_0m17s.jpg | 00:00:17 | novelty | potted plant |
| 13 | frame_013_0m18s.jpg | 00:00:18 | novelty | potted plant |
| 14 | frame_014_0m19s.jpg | 00:00:19 | novelty | chair, potted plant |
