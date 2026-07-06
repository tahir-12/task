# Deduplication summary

- **Video:** `7578547-uhd_3840_2160_30fps.mp4` (3840x2160, landscape, 30.0 fps, 21.2 s, 636 frames)
- **Frames analyzed:** 43 (sampled at 2.0 fps, stride 15)
- **Frames selected:** 8
- **Method:** anchor-based scene dedup; ORB keypoint descriptor matching (cross-checked Hamming, good-match ratio) vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection — feature matching tracks content under camera motion
- **Selection rule:** keep a frame when it differs enough from the last kept keyframe (drift) OR jumps abruptly from the previous frame (hard cut), debounced by a minimum scene gap; the sharpest well-exposed frame in the recent window is written

Sampled the video at ~2.0 fps and compared each frame to the last kept keyframe using anchor-based scene dedup; ORB keypoint descriptor matching (cross-checked Hamming, good-match ratio) vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection — feature matching tracks content under camera motion. Small camera movement leaves the anchor comparison below threshold and is discarded as a near-duplicate, while genuine scene changes accumulate (slow pan) or jump (hard cut) past threshold and start a new keyframe. This reduced the landscape clip to 8 representative frame(s).

## Selected frames

| # | file | timestamp | reason | objects |
| - | ---- | --------- | ------ | ------- |
| 1 | frame_001_0m00s.jpg | 00:00:00 | first_frame | chair, toilet, tv, vase |
| 2 | frame_002_0m02s.jpg | 00:00:02 | novelty | chair, couch |
| 3 | frame_003_0m04s.jpg | 00:00:04 | novelty | bed, chair, potted plant |
| 4 | frame_004_0m07s.jpg | 00:00:07 | novelty | chair, dining table, potted plant, vase |
| 5 | frame_005_0m09s.jpg | 00:00:09 | novelty | chair, potted plant, vase |
| 6 | frame_006_0m12s.jpg | 00:00:12 | novelty |  |
| 7 | frame_007_0m15s.jpg | 00:00:15 | novelty |  |
| 8 | frame_008_0m19s.jpg | 00:00:19 | novelty | chair, potted plant |
