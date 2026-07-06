# Output index

Layout: `output/<video>/<method>/` — each run contains `selected_frames/` (the kept keyframes, named `frame_<n>_<minutes>m<seconds>s.jpg` after their position in the video), `annotated_frames/` (same frames with YOLO boxes), optional `furniture_frames/` (SAM 3 instance masks), `summary.json` and `summary.md`.

| video | method | source | analyzed | selected | furniture inventory (SAM 3) |
| ----- | ------ | ------ | -------- | -------- | --------------------------- |
| [127112-737747526](127112-737747526/clip/) | clip | 1920x1080 @24 fps, 23 s | 46 | 16 | bed×3, cabinet×5, curtain×2, lamp×3, mirror×1, refrigerator×1, sofa×1, table×1, wardrobe×1 |
| [127112-737747526](127112-737747526/imagehash/) | imagehash | 1920x1080 @24 fps, 23 s | 46 | 17 |  |
| [127112-737747526](127112-737747526/orb/) | orb | 1920x1080 @24 fps, 23 s | 46 | 10 |  |
| [127112-737747526](127112-737747526/phash/) | phash | 1920x1080 @24 fps, 23 s | 46 | 17 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/clip/) | clip | 2160x3840 @30 fps, 4.133 s | 13 | 1 | armchair×1, bed×2, cabinet×2, chair×5, chandelier×1, curtain×8, lamp×4, rug×1, sofa×1, stool×2, table×4, television×1, wardrobe×1 |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/imagehash/) | imagehash | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/orb/) | orb | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/phash/) | phash | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/clip/) | clip | 3840x2160 @30 fps, 21.2 s | 43 | 5 | armchair×4, cabinet×8, chair×10, kitchen island×1, lamp×5, mirror×4, potted plant×3, refrigerator×1, rug×2, sofa×1, stool×4, table×3, television×1 |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/imagehash/) | imagehash | 3840x2160 @30 fps, 21.2 s | 43 | 13 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/orb/) | orb | 3840x2160 @30 fps, 21.2 s | 43 | 8 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/phash/) | phash | 3840x2160 @30 fps, 21.2 s | 43 | 14 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/clip/) | clip | 3840x2160 @30 fps, 12.233 s | 25 | 6 | armchair×4, cabinet×2, chair×12, chandelier×1, lamp×6, mirror×1, potted plant×4, rug×5, sofa×5, stool×1, table×5 |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/imagehash/) | imagehash | 3840x2160 @30 fps, 12.233 s | 25 | 11 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/orb/) | orb | 3840x2160 @30 fps, 12.233 s | 25 | 16 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/phash/) | phash | 3840x2160 @30 fps, 12.233 s | 25 | 11 |  |
