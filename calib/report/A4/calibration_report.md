# Calibration report: take A4

Video `data/raw/calib/calib_both.mp4`, frames 1920 x 1080, square size 25.0 mm (NOMINAL square size, not yet measured).

| Step | Count |
|---|---|
| Frames kept by step 01 | 198 |
| Frames with the board detected | 198 |
| Well-spread views selected | 54 |
| Outlier views removed | 2 |
| Views in the final calibration | 52 |

| Parameter | Value |
|---|---|
| RMS reprojection error | 0.3441 px |
| fx, fy (+- 1 sigma) | 1453.31 +- 2.06, 1459.82 +- 2.07 px |
| cx, cy (+- 1 sigma) | 946.82 +- 1.48, 547.72 +- 1.40 px (image centre 960.0, 540.0) |
| fy / fx | 1.00448 |
| k1, k2, k3 (+- 1 sigma) | 0.09870 +- 0.00232, -0.11255 +- 0.01073, 0.05419 +- 0.01863 |
| p1, p2 (+- 1 sigma) | 0.00200 +- 0.00031, 0.00159 +- 0.00033 |
| Board tilt (min, median, max) | 3, 14, 43 deg |
| Horizontal, vertical field of view | 66.9, 40.6 deg |
| Board distance (min, max) | 485, 821 mm (NOMINAL square size, not yet measured) |
| Corner coverage | 42 of 48 cells |
| Square-size check: max change in K with unit squares | 4.78e-07 px |
| Square-size check: distance ratio (expected 25.0) | 25.0000 |

Figures: `corner_coverage.png`, `per_view_error.png`, `undistortion_check.png`.

## Per-view RMS error (px)

| View | RMS |
|---|---|
| frame_000000 | 0.1431 |
| frame_000130 | 0.2641 |
| frame_000150 | 0.1509 |
| frame_000340 | 0.1489 |
| frame_000350 | 0.2766 |
| frame_000360 | 0.2550 |
| frame_000370 | 0.2784 |
| frame_000380 | 0.2579 |
| frame_000420 | 0.2408 |
| frame_000440 | 0.5727 |
| frame_000490 | 0.2555 |
| frame_000620 | 0.4336 |
| frame_000630 | 0.2459 |
| frame_000660 | 0.5412 |
| frame_000720 | 0.2732 |
| frame_000750 | 0.5279 |
| frame_000760 | 0.4147 |
| frame_000770 | 0.4216 |
| frame_000790 | 0.5585 |
| frame_000860 | 0.6145 |
| frame_000900 | 0.3131 |
| frame_000910 | 0.4618 |
| frame_000920 | 0.4310 |
| frame_000970 | 0.1758 |
| frame_001030 | 0.4224 |
| frame_001050 | 0.2389 |
| frame_001060 | 0.2973 |
| frame_001070 | 0.2650 |
| frame_001150 | 0.3859 |
| frame_001170 | 0.3039 |
| frame_001180 | 0.2776 |
| frame_001340 | 0.2438 |
| frame_001370 | 0.4593 |
| frame_001400 | 0.3842 |
| frame_001420 | 0.3455 |
| frame_001640 | 0.2748 |
| frame_001690 | 0.1974 |
| frame_001810 | 0.2926 |
| frame_001840 | 0.2915 |
| frame_001870 | 0.2838 |
| frame_001890 | 0.3685 |
| frame_001900 | 0.2392 |
| frame_001940 | 0.2057 |
| frame_002000 | 0.2777 |
| frame_002010 | 0.3280 |
| frame_002050 | 0.3618 |
| frame_002070 | 0.5132 |
| frame_002080 | 0.3776 |
| frame_002100 | 0.2923 |
| frame_002140 | 0.3180 |
| frame_002150 | 0.1981 |
| frame_002230 | 0.1597 |

Removed as outliers: frame_000460, frame_000530
