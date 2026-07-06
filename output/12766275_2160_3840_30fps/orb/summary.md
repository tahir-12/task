# Deduplication summary

- **Video:** `12766275_2160_3840_30fps.mp4` (2160x3840, portrait, 30.0 fps, 4.133 s, 124 frames)
- **Frames analyzed:** 13 (sampled at 2.0 fps, stride 10)
- **Frames selected:** 3
- **Method:** anchor-based scene dedup; ORB keypoint descriptor matching (cross-checked Hamming, good-match ratio) vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection — feature matching tracks content under camera motion
- **Selection rule:** keep a frame when it differs enough from the last kept keyframe (drift) OR jumps abruptly from the previous frame (hard cut), debounced by a minimum scene gap; the sharpest well-exposed frame in the recent window is written

Sampled the video at ~2.0 fps and compared each frame to the last kept keyframe using anchor-based scene dedup; ORB keypoint descriptor matching (cross-checked Hamming, good-match ratio) vs the last kept keyframe, with a hard-cut neighbour term, a luminance quality gate, and sharpest-in-window frame selection — feature matching tracks content under camera motion. Small camera movement leaves the anchor comparison below threshold and is discarded as a near-duplicate, while genuine scene changes accumulate (slow pan) or jump (hard cut) past threshold and start a new keyframe. This reduced the portrait clip to 3 representative frame(s).

## Selected frames

| # | file | timestamp | reason | objects |
| - | ---- | --------- | ------ | ------- |
| 1 | frame_001_0m00s.jpg | 00:00:00 | first_frame | chair, couch |
| 2 | frame_002_0m02s.jpg | 00:00:02 | novelty | chair, couch, dining table |
| 3 | frame_003_0m04s.jpg | 00:00:04 | novelty | chair, couch, dining table |
