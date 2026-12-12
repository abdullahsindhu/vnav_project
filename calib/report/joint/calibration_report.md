# Calibration report: joint (all takes pooled)

One calibration on the final views of every take, with unit squares: the
intrinsics do not depend on the square size (docs/METHOD.md, 3.5), so boards
with different square sizes can share one fit. Distances are therefore not reported.

| Take | Views contributed |
|---|---|
| A4 | 52 |
| A3 | 46 |
| Outlier views removed | 1 |
| Views in the joint calibration | 97 |

| Parameter | Value |
|---|---|
| RMS reprojection error | 0.4030 px |
| fx, fy (+- 1 sigma) | 1462.57 +- 1.23, 1468.53 +- 1.23 px |
| cx, cy (+- 1 sigma) | 922.22 +- 1.17, 539.06 +- 0.96 px (image centre 960.0, 540.0) |
| fy / fx | 1.00407 |
| k1, k2, k3 (+- 1 sigma) | 0.08595 +- 0.00182, -0.05376 +- 0.00909, -0.01989 +- 0.01612 |
| p1, p2 (+- 1 sigma) | 0.00060 +- 0.00022, -0.00423 +- 0.00027 |
| Board tilt (min, median, max) | 2, 14, 48 deg |
| Horizontal, vertical field of view | 66.6, 40.4 deg |
| Corner coverage | 45 of 48 cells |

Figures: `corner_coverage.png`, `per_view_error.png`, `undistortion_check.png`.

## Per-view RMS error (px)

| View | RMS |
|---|---|
| A4/frame_000000 | 0.1474 |
| A4/frame_000130 | 0.2745 |
| A4/frame_000150 | 0.1704 |
| A4/frame_000340 | 0.1413 |
| A4/frame_000350 | 0.2960 |
| A4/frame_000360 | 0.2596 |
| A4/frame_000370 | 0.3128 |
| A4/frame_000380 | 0.2653 |
| A4/frame_000420 | 0.2550 |
| A4/frame_000440 | 0.4892 |
| A4/frame_000490 | 0.1944 |
| A4/frame_000620 | 0.4245 |
| A4/frame_000630 | 0.2263 |
| A4/frame_000660 | 0.6101 |
| A4/frame_000720 | 0.3320 |
| A4/frame_000750 | 0.6541 |
| A4/frame_000760 | 0.5286 |
| A4/frame_000770 | 0.5544 |
| A4/frame_000790 | 0.4382 |
| A4/frame_000860 | 0.5937 |
| A4/frame_000900 | 0.3153 |
| A4/frame_000910 | 0.4289 |
| A4/frame_000920 | 0.4084 |
| A4/frame_000970 | 0.2177 |
| A4/frame_001030 | 0.4485 |
| A4/frame_001050 | 0.2680 |
| A4/frame_001060 | 0.2776 |
| A4/frame_001070 | 0.2518 |
| A4/frame_001150 | 0.4649 |
| A4/frame_001170 | 0.2956 |
| A4/frame_001180 | 0.2738 |
| A4/frame_001340 | 0.3042 |
| A4/frame_001370 | 0.3974 |
| A4/frame_001400 | 0.3897 |
| A4/frame_001420 | 0.3287 |
| A4/frame_001640 | 0.3371 |
| A4/frame_001690 | 0.2257 |
| A4/frame_001810 | 0.2618 |
| A4/frame_001840 | 0.2725 |
| A4/frame_001870 | 0.3155 |
| A4/frame_001890 | 0.3826 |
| A4/frame_001900 | 0.2564 |
| A4/frame_001940 | 0.1959 |
| A4/frame_002000 | 0.3201 |
| A4/frame_002010 | 0.3559 |
| A4/frame_002050 | 0.4895 |
| A4/frame_002070 | 0.4800 |
| A4/frame_002080 | 0.5131 |
| A4/frame_002100 | 0.2838 |
| A4/frame_002140 | 0.3429 |
| A4/frame_002150 | 0.1697 |
| A4/frame_002230 | 0.1695 |
| A3/frame_000210 | 0.2851 |
| A3/frame_000220 | 0.3311 |
| A3/frame_000230 | 0.3096 |
| A3/frame_000260 | 0.3278 |
| A3/frame_000280 | 0.2559 |
| A3/frame_000340 | 0.2083 |
| A3/frame_000460 | 0.2040 |
| A3/frame_000480 | 0.3143 |
| A3/frame_000500 | 0.2835 |
| A3/frame_000510 | 0.2949 |
| A3/frame_000630 | 0.3762 |
| A3/frame_000650 | 0.2524 |
| A3/frame_000710 | 0.2629 |
| A3/frame_000720 | 0.2924 |
| A3/frame_000730 | 0.2560 |
| A3/frame_000820 | 0.3465 |
| A3/frame_000850 | 0.1790 |
| A3/frame_000860 | 0.3432 |
| A3/frame_000870 | 0.2194 |
| A3/frame_000890 | 0.4961 |
| A3/frame_000910 | 0.3583 |
| A3/frame_000930 | 0.4103 |
| A3/frame_000950 | 0.5000 |
| A3/frame_000960 | 0.5864 |
| A3/frame_001120 | 0.6918 |
| A3/frame_001140 | 0.4677 |
| A3/frame_001150 | 0.4766 |
| A3/frame_001320 | 0.5573 |
| A3/frame_001340 | 0.5204 |
| A3/frame_001400 | 0.6191 |
| A3/frame_001540 | 0.6112 |
| A3/frame_001550 | 0.5325 |
| A3/frame_001560 | 0.5845 |
| A3/frame_001570 | 0.6328 |
| A3/frame_001580 | 0.5644 |
| A3/frame_001590 | 0.5666 |
| A3/frame_001710 | 0.6434 |
| A3/frame_001740 | 0.6681 |
| A3/frame_001830 | 0.6093 |
| A3/frame_002160 | 0.6331 |
| A3/frame_002200 | 0.5258 |
| A3/frame_002210 | 0.5702 |
| A3/frame_002230 | 0.2486 |
| A3/frame_002290 | 0.2092 |
| A3/frame_002300 | 0.1887 |

Removed as outliers: A3/frame_001760
