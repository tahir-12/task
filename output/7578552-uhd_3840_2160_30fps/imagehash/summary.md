# Deduplication summary

- **Video:** `7578552-uhd_3840_2160_30fps.mp4` (3840x2160, landscape, 30.0 fps, 12.233 s, 367 frames)
- **Frames analyzed:** 25 (sampled at 2.0 fps, stride 15)
- **Frames selected:** 11
- **Method:** anchor-based scene dedup; imagehash-library pHash (64-bit, Hamming) + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection
- **Selection rule:** keep a frame when it differs enough from the last kept keyframe (drift) OR jumps abruptly from the previous frame (hard cut), debounced by a minimum scene gap; the sharpest well-exposed frame in the recent window is written

Sampled the video at ~2.0 fps and compared each frame to the last kept keyframe using anchor-based scene dedup; imagehash-library pHash (64-bit, Hamming) + HSV(H,S) histogram vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection. Small camera movement leaves the anchor comparison below threshold and is discarded as a near-duplicate, while genuine scene changes accumulate (slow pan) or jump (hard cut) past threshold and start a new keyframe. This reduced the landscape clip to 11 representative frame(s).

## Selected frames

| # | file | timestamp | reason | objects |
| - | ---- | --------- | ------ | ------- |
| 1 | frame_001_0m00s.jpg | 00:00:00 | first_frame | chair, dining table, potted plant |
| 2 | frame_002_0m02s.jpg | 00:00:02 | novelty | chair, dining table, potted plant, refrigerator, vase |
| 3 | frame_003_0m04s.jpg | 00:00:04 | novelty | bowl, chair, potted plant, refrigerator, vase |
| 4 | frame_004_0m05s.jpg | 00:00:05 | novelty | chair, potted plant, refrigerator, vase |
| 5 | frame_005_0m06s.jpg | 00:00:06 | novelty | bowl, chair, dining table |
| 6 | frame_006_0m07s.jpg | 00:00:07 | novelty | bottle, bowl, chair, couch, dining table |
| 7 | frame_007_0m08s.jpg | 00:00:08 | novelty | bowl, chair |
| 8 | frame_008_0m09s.jpg | 00:00:09 | novelty | chair, dining table, vase |
| 9 | frame_009_0m10s.jpg | 00:00:10 | novelty | chair, vase |
| 10 | frame_010_0m11s.jpg | 00:00:11 | novelty | chair, potted plant, vase |
| 11 | frame_011_0m12s.jpg | 00:00:12 | novelty | bottle, chair, dining table, laptop, potted plant |
