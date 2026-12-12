# Calibration report: take A3

Video `data/raw/calib/calib_both.mp4`, frames 1920 x 1080, square size 35.0 mm (NOMINAL square size, not yet measured).

| Step | Count |
|---|---|
| Frames kept by step 01 | 185 |
| Frames with the board detected | 183 |
| Well-spread views selected | 46 |
| Outlier views removed | 0 |
| Views in the final calibration | 46 |

| Parameter | Value |
|---|---|
| RMS reprojection error | 0.4451 px |
| fx, fy (+- 1 sigma) | 1461.19 +- 1.71, 1465.96 +- 1.70 px |
| cx, cy (+- 1 sigma) | 911.38 +- 1.71, 536.83 +- 1.27 px (image centre 960.0, 540.0) |
| fy / fx | 1.00326 |
| k1, k2, k3 (+- 1 sigma) | 0.06637 +- 0.00264, 0.01380 +- 0.01336, -0.11011 +- 0.02299 |
| p1, p2 (+- 1 sigma) | 0.00134 +- 0.00030, -0.00751 +- 0.00041 |
| Board tilt (min, median, max) | 2, 14, 48 deg |
| Horizontal, vertical field of view | 66.6, 40.4 deg |
| Board distance (min, max) | 660, 902 mm (NOMINAL square size, not yet measured) |
| Corner coverage | 43 of 48 cells |
| Square-size check: max change in K with unit squares | 5.68e-13 px |
| Square-size check: distance ratio (expected 35.0) | 35.0000 |

Figures: `corner_coverage.png`, `per_view_error.png`, `undistortion_check.png`.

## Per-view RMS error (px)

| View | RMS |
|---|---|
| frame_000210 | 0.2805 |
| frame_000220 | 0.2450 |
| frame_000230 | 0.2352 |
| frame_000260 | 0.2581 |
| frame_000280 | 0.1997 |
| frame_000340 | 0.1579 |
| frame_000460 | 0.1479 |
| frame_000480 | 0.3035 |
| frame_000500 | 0.3082 |
| frame_000510 | 0.2809 |
| frame_000630 | 0.2925 |
| frame_000650 | 0.2441 |
| frame_000710 | 0.2691 |
| frame_000720 | 0.2748 |
| frame_000730 | 0.2674 |
| frame_000820 | 0.2852 |
| frame_000850 | 0.2098 |
| frame_000860 | 0.2584 |
| frame_000870 | 0.1689 |
| frame_000890 | 0.5383 |
| frame_000910 | 0.3528 |
| frame_000930 | 0.4722 |
| frame_000950 | 0.5707 |
| frame_000960 | 0.5594 |
| frame_001120 | 0.6835 |
| frame_001140 | 0.4769 |
| frame_001150 | 0.4918 |
| frame_001320 | 0.5283 |
| frame_001340 | 0.4571 |
| frame_001400 | 0.5695 |
| frame_001540 | 0.5527 |
| frame_001550 | 0.5185 |
| frame_001560 | 0.5349 |
| frame_001570 | 0.6378 |
| frame_001580 | 0.5565 |
| frame_001590 | 0.5132 |
| frame_001710 | 0.6953 |
| frame_001740 | 0.6717 |
| frame_001760 | 0.8314 |
| frame_001830 | 0.6182 |
| frame_002160 | 0.6456 |
| frame_002200 | 0.5081 |
| frame_002210 | 0.5246 |
| frame_002230 | 0.1973 |
| frame_002290 | 0.1815 |
| frame_002300 | 0.1403 |
