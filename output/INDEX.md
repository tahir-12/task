# Output index

Layout: `output/<video>/<method>/` — each run contains `selected_frames/` (the kept keyframes, named `frame_<n>_<minutes>m<seconds>s.jpg` after their position in the video), `annotated_frames/` (same frames with YOLO boxes), optional `furniture_frames/` (SAM 3 instance masks), `summary.json` and `summary.md`.

| video | method | source | analyzed | selected | furniture inventory (SAM 3) |
| ----- | ------ | ------ | -------- | -------- | --------------------------- |
| [127112-737747526](127112-737747526/clip/) | clip | 1920x1080 @24 fps, 23 s | 46 | 16 | bed×3, blanket×3, bookshelf×3, cabinet×5, clock×1, curtain×2, cushion×15, dresser×2, fan×2, lamp×3, mirror×1, nightstand×2, painting×6, pillow×14, refrigerator×1, shelf×4, sofa×1, table×1, vase×2, wardrobe×1 |
| [127112-737747526](127112-737747526/imagehash/) | imagehash | 1920x1080 @24 fps, 23 s | 46 | 17 |  |
| [127112-737747526](127112-737747526/orb/) | orb | 1920x1080 @24 fps, 23 s | 46 | 10 |  |
| [127112-737747526](127112-737747526/phash/) | phash | 1920x1080 @24 fps, 23 s | 46 | 17 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/clip/) | clip | 2160x3840 @30 fps, 4.133 s | 13 | 1 | bed×2, cabinet×1, chair×4, chandelier×1, clock×1, curtain×8, cushion×9, lamp×3, nightstand×1, pillow×5, rug×1, sofa×1, stool×1, table×3, television×1 |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/imagehash/) | imagehash | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/orb/) | orb | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [12766275_2160_3840_30fps](12766275_2160_3840_30fps/phash/) | phash | 2160x3840 @30 fps, 4.133 s | 13 | 3 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/clip/) | clip | 3840x2160 @30 fps, 21.2 s | 43 | 5 | armchair×4, cabinet×8, chair×10, cushion×6, desk×4, dresser×1, fireplace×1, kitchen island×1, lamp×5, mirror×4, oven×2, painting×2, pillow×2, potted plant×3, refrigerator×1, rug×2, sofa×1, stool×4, stove×2, table×3, television×1, vase×5 |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/imagehash/) | imagehash | 3840x2160 @30 fps, 21.2 s | 43 | 13 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/orb/) | orb | 3840x2160 @30 fps, 21.2 s | 43 | 8 |  |
| [7578547-uhd_3840_2160_30fps](7578547-uhd_3840_2160_30fps/phash/) | phash | 3840x2160 @30 fps, 21.2 s | 43 | 14 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/clip/) | clip | 3840x2160 @30 fps, 12.233 s | 25 | 6 | armchair×4, cabinet×2, chair×12, chandelier×1, cushion×19, desk×4, dresser×2, lamp×6, mirror×1, ottoman×1, painting×4, pillow×8, potted plant×4, rug×5, shelf×3, sofa×5, stool×1, table×5, towel×1, vase×8 |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/imagehash/) | imagehash | 3840x2160 @30 fps, 12.233 s | 25 | 11 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/orb/) | orb | 3840x2160 @30 fps, 12.233 s | 25 | 16 |  |
| [7578552-uhd_3840_2160_30fps](7578552-uhd_3840_2160_30fps/phash/) | phash | 3840x2160 @30 fps, 12.233 s | 25 | 11 |  |
