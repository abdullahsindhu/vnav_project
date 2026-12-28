#!/usr/bin/env python3
"""Step 02: calibrate the phone camera from the checkerboard frames of step 01.

For each take under `calibration.takes` in config.yaml:
  1. detect the inner checkerboard corners (sub-pixel) in every kept frame,
  2. select well-spread views: drop near-duplicates, cap the number of views,
  3. cv2.calibrateCamera with the pinhole model and radial-tangential
     distortion (k1, k2, p1, p2, k3),
  4. per-view reprojection error: remove outlier views and calibrate again,
  5. report: numbers, corner-coverage plot, per-view error plot, undistortion check,
  6. check that the printed square size does not change the intrinsics.
With several takes, the views of all takes are also pooled into one "joint"
calibration with unit squares (valid because the square size does not enter
the intrinsics). Then the ORB-SLAM3 settings YAML is written from the
`primary` take, which may be "joint".

Run from the repository root, inside the project .venv:
    python scripts/02_calibrate_camera.py [--config config.yaml]
"""
import argparse
import json
from datetime import date
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")  # draw to files only, no window needed
import matplotlib.pyplot as plt
import numpy as np
import yaml

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------- detection
def board_points(inner_cols, inner_rows, square):
    """3-D coordinates of the inner corners in the board frame: a flat grid with Z = 0.

    Units are those of `square` (millimetres). Order: row by row, left to right,
    the same order in which OpenCV returns the detected corners.
    """
    # Column and row number of every inner corner: (0,0), (1,0), ... (8,5) for a 9 x 6 board.
    cols, rows = np.meshgrid(np.arange(inner_cols), np.arange(inner_rows))
    # One row per corner: (column, row, 0). Times the square size this is X, Y, Z on the board.
    pts = np.stack([cols.ravel(), rows.ravel(), np.zeros(inner_cols * inner_rows)], axis=1)
    return (pts * square).astype(np.float32)


def detect_corners(gray, pattern):
    """Inner corners as an (N, 2) array, or None if the whole board was not found.

    findChessboardCornersSB (Duda and Frese, 2018) fits a model of the corner to
    the image intensities, so its result is already sub-pixel accurate and no
    separate cornerSubPix step is needed.
    """
    # NORMALIZE_IMAGE evens out the lighting, EXHAUSTIVE searches harder, ACCURACY refines the corners.
    flags = cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY
    found, corners = cv2.findChessboardCornersSB(gray, pattern, flags)
    # OpenCV returns the corners as (N, 1, 2); reshape to a plain list of N pixel positions (u, v).
    return corners.reshape(-1, 2) if found else None


# --------------------------------------------------------------------------- view selection
def select_spread_views(corner_sets, min_motion_px, max_views):
    """Indices of the views to keep: drop near-duplicates, then thin evenly to at most max_views.

    Two views are near-duplicates when the corners moved, on average, less than
    min_motion_px between them (the phone paused). Repeated views add no new
    information and would over-weight one pose in the least squares.
    """
    kept = []
    # Go through the views in time order. Keep a view only if it differs enough from every view kept so far.
    for i, corners in enumerate(corner_sets):
        # Mean distance, in pixels, that the corners moved between this view and each kept view.
        motion = [np.linalg.norm(corners - corner_sets[j], axis=1).mean() for j in kept]
        if not kept or min(motion) >= min_motion_px:
            kept.append(i)
    if len(kept) > max_views:  # keep views evenly spaced in time
        kept = [kept[k] for k in np.linspace(0, len(kept) - 1, max_views).round().astype(int)]
    return kept


# --------------------------------------------------------------------------- calibration
def calibrate(obj_pts, img_pts, image_size):
    """cv2.calibrateCameraExtended with the default model (fx, fy, cx, cy, k1, k2, p1, p2, k3).

    "Extended" also returns the standard deviation of every intrinsic parameter,
    computed from the covariance (J^T J)^-1 of the least squares at the solution.
    A large sigma with a small RMS means the data fit well but do not pin the
    parameter down (poor conditioning).
    """
    # obj_pts: the known 3D corners of the board, once per view. img_pts: where they were found in the image.
    # The two None mean "no starting guess": OpenCV finds K by Zhang's method, then refines K, the
    # distortion and all board poses together. Returned: the RMS error, K, the distortion coefficients
    # and the pose of the board in every view (rvecs = rotation, tvecs = translation).
    rms, K, dist, rvecs, tvecs, std_intrinsics, _, _ = cv2.calibrateCameraExtended(
        obj_pts, img_pts, image_size, None, None)
    return rms, K, dist.ravel(), rvecs, tvecs, std_intrinsics.ravel()


def per_view_rms(obj_pts, img_pts, rvecs, tvecs, K, dist):
    """RMS reprojection error of each view in pixels: project the board with the
    estimated pose and intrinsics, compare with the detected corners."""
    errors = []
    for obj, img, rvec, tvec in zip(obj_pts, img_pts, rvecs, tvecs):
        # Where the model says the corners should be in this view ...
        proj, _ = cv2.projectPoints(obj, rvec, tvec, K, dist)
        # ... against where they were detected: squared distance per corner, then the mean, then the root.
        errors.append(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - img) ** 2, axis=1))))
    return np.array(errors)


def view_tilts_deg(rvecs):
    """Angle between the board normal and the optical axis for each view (0 = board faces the camera)."""
    tilts = []
    for rvec in rvecs:
        # rvec is a rotation written as (axis x angle); Rodrigues turns it into a 3 x 3 matrix.
        R, _ = cv2.Rodrigues(rvec)
        normal = R[:, 2]  # the board's Z axis expressed in the camera frame
        # The optical axis is (0, 0, 1) in the camera frame, so the angle to it comes from the z part of the normal.
        tilts.append(np.degrees(np.arccos(abs(normal[2]))))
    return np.array(tilts)


def calibrate_with_outlier_removal(obj_pts, img_pts, image_size, factor, max_rounds=3):
    """Calibrate, drop the views whose RMS is above factor x the overall RMS, repeat until none are dropped."""
    # use: the views still in the calibration. removed: the ones thrown out.
    use = list(range(len(img_pts)))
    removed = []
    for _ in range(max_rounds):
        rms, K, dist, rvecs, tvecs, std = calibrate([obj_pts[i] for i in use], [img_pts[i] for i in use], image_size)
        view_rms = per_view_rms([obj_pts[i] for i in use], [img_pts[i] for i in use], rvecs, tvecs, K, dist)
        # A view whose own error is far above the overall error has a problem (blur, bent board, wrong corner).
        bad = [use[k] for k in np.where(view_rms > factor * rms)[0]]
        if not bad:
            break
        removed += bad
        use = [i for i in use if i not in bad]
    return dict(rms=rms, K=K, dist=dist, rvecs=rvecs, tvecs=tvecs, std=std, view_rms=view_rms, used=use, removed=removed)


def square_size_check(obj_pts, img_pts, image_size, K_ref, tvecs_ref, square):
    """Calibrate again with unit squares. K must stay the same; only the distances scale by 1/square."""
    # The same views, but the board is described with squares of size 1 instead of `square` mm.
    _, K_unit, _, _, tvecs_unit, _ = calibrate([o / square for o in obj_pts], img_pts, image_size)
    max_dK = float(np.abs(K_unit - K_ref).max())
    # Board-to-camera distance of the first view in mm, over the same distance counted in squares.
    distance_ratio = float(np.linalg.norm(tvecs_ref[0]) / np.linalg.norm(tvecs_unit[0]))
    return max_dK, distance_ratio


# --------------------------------------------------------------------------- report
def plot_coverage(img_pts, image_size, grid, out):
    """All used corners over the image area, and how many grid cells contain at least one corner."""
    w, h = image_size
    # Which grid cell does each corner fall into? Count the cells that got at least one corner.
    all_pts = np.vstack(img_pts)
    cell_x = np.minimum((all_pts[:, 0] / w * grid[0]).astype(int), grid[0] - 1)
    cell_y = np.minimum((all_pts[:, 1] / h * grid[1]).astype(int), grid[1] - 1)
    occupied = len(set(zip(cell_x, cell_y)))

    # Draw every corner as a dot, coloured by the time of its view.
    fig, ax = plt.subplots(figsize=(8, 8 * h / w + 0.6))
    for k, pts in enumerate(img_pts):
        ax.scatter(pts[:, 0], pts[:, 1], s=4, color=plt.cm.viridis(k / max(1, len(img_pts) - 1)))
    ax.set_xticks(np.linspace(0, w, grid[0] + 1))
    ax.set_yticks(np.linspace(0, h, grid[1] + 1))
    ax.grid(True, color="0.8")
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)  # image convention: v grows downwards
    ax.set_aspect("equal")
    ax.set_xlabel("u (px)")
    ax.set_ylabel("v (px)")
    ax.set_title(f"Corner coverage: {len(img_pts)} views (colour = time), "
                 f"{occupied} of {grid[0] * grid[1]} cells touched")
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return occupied


def plot_view_errors(view_rms, labels, rms, out):
    fig, ax = plt.subplots(figsize=(10, 3.5))
    # One bar per view, and a dashed line at the overall RMS for comparison.
    ax.bar(range(len(view_rms)), view_rms, color="steelblue")
    ax.axhline(rms, color="k", ls="--", lw=1, label=f"overall RMS {rms:.3f} px")
    ax.set_xticks(range(len(view_rms)))
    ax.set_xticklabels(labels, rotation=90, fontsize=6)
    ax.set_ylabel("RMS reprojection error (px)")
    ax.set_xlabel("view (source frame)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)


def undistortion_check(frame_path, K, dist, out):
    """Original and undistorted frame side by side. Straight edges must look straight on the right."""
    img = cv2.imread(str(frame_path))
    # cv2.undistort removes the lens distortion using K and the coefficients. Both images side by side.
    both = np.hstack([img, cv2.undistort(img, K, dist)])
    cv2.putText(both, "original", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
    cv2.putText(both, "undistorted", (img.shape[1] + 20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
    cv2.imwrite(str(out), both)


def intrinsics_lines(result, image_size):
    """Markdown table rows for the estimated intrinsics (shared by the take and joint reports)."""
    K, dist, sd = np.array(result["K"]), result["dist"], result["std"]
    w, h = image_size
    # Field of view from the pinhole model: the angle under which half the image is seen from the
    # focal length, times two.
    hfov = 2 * np.degrees(np.arctan(w / (2 * K[0, 0])))
    vfov = 2 * np.degrees(np.arctan(h / (2 * K[1, 1])))
    return [
        "| Parameter | Value |", "|---|---|",
        f"| RMS reprojection error | {result['rms_px']:.4f} px |",
        f"| fx, fy (+- 1 sigma) | {K[0, 0]:.2f} +- {sd['fx']:.2f}, {K[1, 1]:.2f} +- {sd['fy']:.2f} px |",
        f"| cx, cy (+- 1 sigma) | {K[0, 2]:.2f} +- {sd['cx']:.2f}, {K[1, 2]:.2f} +- {sd['cy']:.2f} px "
        f"(image centre {w / 2:.1f}, {h / 2:.1f}) |",
        f"| fy / fx | {K[1, 1] / K[0, 0]:.5f} |",
        f"| k1, k2, k3 (+- 1 sigma) | {dist[0]:.5f} +- {sd['k1']:.5f}, {dist[1]:.5f} +- {sd['k2']:.5f}, "
        f"{dist[4]:.5f} +- {sd['k3']:.5f} |",
        f"| p1, p2 (+- 1 sigma) | {dist[2]:.5f} +- {sd['p1']:.5f}, {dist[3]:.5f} +- {sd['p2']:.5f} |",
        f"| Board tilt (min, median, max) | {min(result['tilt_deg']):.0f}, {np.median(result['tilt_deg']):.0f}, "
        f"{max(result['tilt_deg']):.0f} deg |",
        f"| Horizontal, vertical field of view | {hfov:.1f}, {vfov:.1f} deg |",
    ]


def write_report(path, name, take, result, image_size, n_frames, n_detected, n_selected, occupied, grid, used_labels):
    w, h = image_size
    unit = "mm" if take.get("square_measured") else "mm (NOMINAL square size, not yet measured)"
    lines = [
        f"# Calibration report: take {name}", "",
        f"Video `{take['video']}`, frames {w} x {h}, square size {take['square_mm']} {unit}.", "",
        "| Step | Count |", "|---|---|",
        f"| Frames kept by step 01 | {n_frames} |",
        f"| Frames with the board detected | {n_detected} |",
        f"| Well-spread views selected | {n_selected} |",
        f"| Outlier views removed | {len(result['removed'])} |",
        f"| Views in the final calibration | {len(result['used'])} |", "",
    ] + intrinsics_lines(result, image_size) + [
        f"| Board distance (min, max) | {min(result['distances_mm']):.0f}, {max(result['distances_mm']):.0f} {unit} |",
        f"| Corner coverage | {occupied} of {grid[0] * grid[1]} cells |",
        f"| Square-size check: max change in K with unit squares | {result['square_check']['max_dK']:.2e} px |",
        f"| Square-size check: distance ratio (expected {take['square_mm']}) | {result['square_check']['distance_ratio']:.4f} |",
        "",
        "Figures: `corner_coverage.png`, `per_view_error.png`, `undistortion_check.png`.", "",
        "## Per-view RMS error (px)", "", "| View | RMS |", "|---|---|",
    ] + [f"| {lbl} | {e:.4f} |" for lbl, e in zip(used_labels, result["view_rms"])]
    if result["removed_labels"]:
        lines += ["", "Removed as outliers: " + ", ".join(result["removed_labels"])]
    Path(path).write_text("\n".join(lines) + "\n")


def write_joint_report(path, result, image_size, n_per_take, occupied, grid, used_labels):
    lines = [
        "# Calibration report: joint (all takes pooled)", "",
        "One calibration on the final views of every take, with unit squares: the",
        "intrinsics do not depend on the square size (docs/METHOD.md, 3.5), so boards",
        "with different square sizes can share one fit. Distances are therefore not reported.", "",
        "| Take | Views contributed |", "|---|---|",
    ] + [f"| {name} | {n} |" for name, n in n_per_take.items()] + [
        f"| Outlier views removed | {len(result['removed'])} |",
        f"| Views in the joint calibration | {len(result['used'])} |", "",
    ] + intrinsics_lines(result, image_size) + [
        f"| Corner coverage | {occupied} of {grid[0] * grid[1]} cells |", "",
        "Figures: `corner_coverage.png`, `per_view_error.png`, `undistortion_check.png`.", "",
        "## Per-view RMS error (px)", "", "| View | RMS |", "|---|---|",
    ] + [f"| {lbl} | {e:.4f} |" for lbl, e in zip(used_labels, result["view_rms"])]
    if result["removed_labels"]:
        lines += ["", "Removed as outliers: " + ", ".join(result["removed_labels"])]
    Path(path).write_text("\n".join(lines) + "\n")


# --------------------------------------------------------------------------- ORB-SLAM3 YAML
# OpenCV FileStorage dialect: it must start with "%YAML:1.0". Key names are those
# read by third_party/ORB_SLAM3/src/Settings.cc; the layout follows Examples/Monocular/TUM1.yaml.
YAML_TEMPLATE = """%YAML:1.0

# ORB-SLAM3 settings for the phone camera.
# Written by scripts/02_calibrate_camera.py on {date} from calibration take "{name}"
# ({n_views} views, RMS reprojection error {rms:.4f} px).
# Do not edit by hand: change config.yaml and re-run step 02.

File.version: "1.0"

Camera.type: "PinHole"

# Intrinsics in pixels at the calibration resolution ({w} x {h}), OpenCV pinhole model
Camera1.fx: {fx:.6f}
Camera1.fy: {fy:.6f}
Camera1.cx: {cx:.6f}
Camera1.cy: {cy:.6f}

# OpenCV radial-tangential distortion. Dimensionless: it does not change with the image size.
Camera1.k1: {k1:.6f}
Camera1.k2: {k2:.6f}
Camera1.p1: {p1:.6f}
Camera1.p2: {p2:.6f}
Camera1.k3: {k3:.6f}

# Frames per second (integer) and colour order of the images (0: BGR as cv::imread loads them, 1: RGB)
Camera.fps: {fps}
Camera.RGB: {rgb}

# Resolution of the input images
Camera.width: {w}
Camera.height: {h}

{resize_block}
#--------------------------------------------------------------------------------------------
# ORB Parameters
#--------------------------------------------------------------------------------------------
ORBextractor.nFeatures: {nFeatures}
ORBextractor.scaleFactor: {scaleFactor}
ORBextractor.nLevels: {nLevels}
ORBextractor.iniThFAST: {iniThFAST}
ORBextractor.minThFAST: {minThFAST}

#--------------------------------------------------------------------------------------------
# Viewer Parameters (as in Examples/Monocular/TUM1.yaml)
#--------------------------------------------------------------------------------------------
Viewer.KeyFrameSize: 0.05
Viewer.KeyFrameLineWidth: 1.0
Viewer.GraphLineWidth: 0.9
Viewer.PointSize: 2.0
Viewer.CameraSize: 0.08
Viewer.CameraLineWidth: 3.0
Viewer.ViewpointX: 0.0
Viewer.ViewpointY: -0.7
Viewer.ViewpointZ: -1.8
Viewer.ViewpointF: 500.0
"""

RESIZE_ON = """# Processing resolution: ORB-SLAM3 resizes every frame to this size and scales
# fx, cx by newWidth/width and fy, cy by newHeight/height itself (src/Settings.cc).
Camera.newWidth: {new_width}
Camera.newHeight: {new_height}
"""
RESIZE_OFF = """# Processing resolution: full calibration resolution (set orbslam3.new_width /
# new_height in config.yaml to let ORB-SLAM3 downscale the frames and the intrinsics).
"""


def write_orbslam3_yaml(path, name, result, image_size, slam_cfg):
    # Fill the template above with the calibration numbers and the ORB-SLAM3 settings of config.yaml.
    K, dist = np.array(result["K"]), result["dist"]
    if slam_cfg.get("new_width"):
        resize_block = RESIZE_ON.format(new_width=slam_cfg["new_width"], new_height=slam_cfg["new_height"])
    else:
        resize_block = RESIZE_OFF
    text = YAML_TEMPLATE.format(
        date=date.today().isoformat(), name=name, n_views=len(result["used"]), rms=result["rms_px"],
        w=image_size[0], h=image_size[1], fx=K[0, 0], fy=K[1, 1], cx=K[0, 2], cy=K[1, 2],
        k1=dist[0], k2=dist[1], p1=dist[2], p2=dist[3], k3=dist[4],
        fps=slam_cfg["fps"], rgb=slam_cfg["rgb"], resize_block=resize_block, **slam_cfg["orb_extractor"])
    Path(path).write_text(text)
    # Read it back with OpenCV, the same parser ORB-SLAM3 uses, to be sure it is valid.
    fs = cv2.FileStorage(str(path), cv2.FILE_STORAGE_READ)
    assert fs.isOpened() and abs(fs.getNode("Camera1.fx").real() - K[0, 0]) < 1e-5, "YAML read-back failed"
    fs.release()


# --------------------------------------------------------------------------- main
def process_take(take, cfg, pattern, root):
    name = take["name"]
    frames_dir = root / cfg["frames_dir"] / name
    report_dir = root / cfg["report_dir"] / name
    report_dir.mkdir(parents=True, exist_ok=True)
    square = float(take["square_mm"])

    # Step 1: find the checkerboard corners in every frame kept by step 01.
    frames = sorted(frames_dir.glob("*.png"))  # the rejected/ subfolder is not included
    if not frames:
        raise SystemExit(f"no frames in {frames_dir}; run scripts/01_extract_calib_frames.py first")
    detected, labels, image_size = [], [], None
    for f in frames:
        gray = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
        image_size = (gray.shape[1], gray.shape[0])  # (width, height) as OpenCV wants it
        corners = detect_corners(gray, pattern)
        if corners is not None:
            detected.append(corners)
            labels.append(f.stem)
    print(f"[{name}] board found in {len(detected)} of {len(frames)} frames ({image_size[0]}x{image_size[1]})")

    # Step 2: keep well-spread views only. The 3D board points are the same for every view.
    selected = select_spread_views(detected, cfg["min_corner_motion_px"], cfg["max_views"])
    img_pts = [detected[i] for i in selected]
    sel_labels = [labels[i] for i in selected]
    obj_pts = [board_points(pattern[0], pattern[1], square)] * len(img_pts)
    print(f"  {len(selected)} well-spread views selected, {len(detected) - len(selected)} near-duplicates dropped")

    # Steps 3 and 4: calibrate, remove outlier views, calibrate again.
    res = calibrate_with_outlier_removal(obj_pts, img_pts, image_size, cfg["outlier_factor"])
    used_pts = [img_pts[i] for i in res["used"]]
    used_labels = [sel_labels[i] for i in res["used"]]
    K, dist = res["K"], res["dist"]
    print(f"  {len(res['removed'])} outlier views removed; final {len(res['used'])} views, RMS {res['rms']:.4f} px")
    # Standard deviation (1 sigma) of each parameter, by name.
    sd = dict(zip(["fx", "fy", "cx", "cy", "k1", "k2", "p1", "p2", "k3"], res["std"][:9].tolist()))
    tilts = view_tilts_deg(res["rvecs"])
    print(f"  fx {K[0, 0]:.2f} +- {sd['fx']:.2f}  fy {K[1, 1]:.2f} +- {sd['fy']:.2f}  "
          f"cx {K[0, 2]:.2f} +- {sd['cx']:.2f}  cy {K[1, 2]:.2f} +- {sd['cy']:.2f}   (+- is 1 sigma)")
    print(f"  board tilt: min {tilts.min():.0f}, median {np.median(tilts):.0f}, max {tilts.max():.0f} deg")
    print(f"  k1 {dist[0]:.5f}  k2 {dist[1]:.5f}  p1 {dist[2]:.5f}  p2 {dist[3]:.5f}  k3 {dist[4]:.5f}")

    # Step 5: the report figures.
    occupied = plot_coverage(used_pts, image_size, cfg["coverage_grid"], report_dir / "corner_coverage.png")
    plot_view_errors(res["view_rms"], used_labels, res["rms"], report_dir / "per_view_error.png")
    # Undistortion check on the view whose corners lie farthest from the image centre.
    centre = np.array(image_size) / 2
    far = int(np.argmax([np.linalg.norm(p - centre, axis=1).mean() for p in used_pts]))
    undistortion_check(frames_dir / f"{used_labels[far]}.png", K, dist, report_dir / "undistortion_check.png")
    # Step 6: check that the square size does not change the intrinsics.
    max_dK, ratio = square_size_check([obj_pts[i] for i in res["used"]], used_pts, image_size, K, res["tvecs"], square)
    print(f"  square-size check: max |dK| {max_dK:.2e} px, distance ratio {ratio:.4f} (expected {square})")

    # Everything worth keeping, as plain numbers and lists, for calibration_results.json.
    result = {
        "video": take["video"], "image_size": list(image_size), "square_mm": square,
        "square_measured": bool(take.get("square_measured")),
        "n_frames": len(frames), "n_detected": len(detected), "n_selected": len(selected),
        "n_used": len(res["used"]), "rms_px": float(res["rms"]),
        "K": K.tolist(), "dist": dist.tolist(), "fx": K[0, 0], "fy": K[1, 1], "cx": K[0, 2], "cy": K[1, 2],
        "view_rms": res["view_rms"].tolist(), "used": used_labels,
        "std": sd, "tilt_deg": tilts.tolist(),
        "removed_labels": [sel_labels[i] for i in res["removed"]],
        "distances_mm": [float(np.linalg.norm(t)) for t in res["tvecs"]],
        "coverage_cells": occupied, "coverage_grid": cfg["coverage_grid"],
        "square_check": {"max_dK": max_dK, "distance_ratio": ratio},
    }
    result["removed"] = res["removed"]
    result["used_idx"] = res["used"]
    write_report(report_dir / "calibration_report.md", name, take, result, image_size,
                 len(frames), len(detected), len(selected), occupied, cfg["coverage_grid"], used_labels)
    return result, used_pts


def process_joint(per_take, image_size, cfg, pattern, root):
    """One calibration on the final views of all takes together, with unit squares.

    per_take: {take name: (result, image points of its final views)}. Pooling is
    valid because the square size only scales the board-to-camera distances, not
    the intrinsics (docs/METHOD.md, 3.5). The takes must come from the same camera
    state (same focus, same video mode), which is why they are recorded in one video.
    """
    report_dir = root / cfg["report_dir"] / "joint"
    report_dir.mkdir(parents=True, exist_ok=True)
    # Collect the image points of all takes in one list.
    img_pts, labels = [], []
    for name, (result, pts) in per_take.items():
        img_pts += pts
        labels += [f"{name}/{lbl}" for lbl in result["used"]]  # label = take/frame, to find the file again
    # Unit squares (size 1.0) for every view, whichever board it shows.
    obj_pts = [board_points(pattern[0], pattern[1], 1.0)] * len(img_pts)
    n_per_take = {name: len(pts) for name, (_, pts) in per_take.items()}
    print(f"[joint] {len(img_pts)} views pooled from {n_per_take}")

    # The same calibration as for a single take, now on the pooled views.
    res = calibrate_with_outlier_removal(obj_pts, img_pts, image_size, cfg["outlier_factor"])
    used_pts = [img_pts[i] for i in res["used"]]
    used_labels = [labels[i] for i in res["used"]]
    K, dist = res["K"], res["dist"]
    print(f"  {len(res['removed'])} outlier views removed; final {len(res['used'])} views, RMS {res['rms']:.4f} px")
    sd = dict(zip(["fx", "fy", "cx", "cy", "k1", "k2", "p1", "p2", "k3"], res["std"][:9].tolist()))
    tilts = view_tilts_deg(res["rvecs"])
    print(f"  fx {K[0, 0]:.2f} +- {sd['fx']:.2f}  fy {K[1, 1]:.2f} +- {sd['fy']:.2f}  "
          f"cx {K[0, 2]:.2f} +- {sd['cx']:.2f}  cy {K[1, 2]:.2f} +- {sd['cy']:.2f}   (+- is 1 sigma)")
    print(f"  board tilt: min {tilts.min():.0f}, median {np.median(tilts):.0f}, max {tilts.max():.0f} deg")
    print(f"  k1 {dist[0]:.5f}  k2 {dist[1]:.5f}  p1 {dist[2]:.5f}  p2 {dist[3]:.5f}  k3 {dist[4]:.5f}")

    occupied = plot_coverage(used_pts, image_size, cfg["coverage_grid"], report_dir / "corner_coverage.png")
    plot_view_errors(res["view_rms"], used_labels, res["rms"], report_dir / "per_view_error.png")
    centre = np.array(image_size) / 2
    far = int(np.argmax([np.linalg.norm(p - centre, axis=1).mean() for p in used_pts]))
    take_name, frame = used_labels[far].split("/")
    undistortion_check(root / cfg["frames_dir"] / take_name / f"{frame}.png", K, dist,
                       report_dir / "undistortion_check.png")

    result = {
        "video": "joint: " + ", ".join(per_take), "image_size": list(image_size), "square_mm": None,
        "n_per_take": n_per_take, "n_used": len(res["used"]), "rms_px": float(res["rms"]),
        "K": K.tolist(), "dist": dist.tolist(), "fx": K[0, 0], "fy": K[1, 1], "cx": K[0, 2], "cy": K[1, 2],
        "view_rms": res["view_rms"].tolist(), "used": used_labels,
        "std": sd, "tilt_deg": tilts.tolist(),
        "removed_labels": [labels[i] for i in res["removed"]], "removed": res["removed"],
        "coverage_cells": occupied, "coverage_grid": cfg["coverage_grid"],
    }
    write_joint_report(report_dir / "calibration_report.md", result, image_size, n_per_take,
                       occupied, cfg["coverage_grid"], used_labels)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "config.yaml")
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text())
    cfg, slam_cfg = config["calibration"], config["orbslam3"]
    pattern = tuple(config["checkerboard"]["inner_corners"])
    root = args.config.resolve().parent  # paths in the config are relative to the repository root

    # Calibrate every take on its own, then all takes together ("joint").
    per_take = {take["name"]: process_take(take, cfg, pattern, root) for take in cfg["takes"]}
    results = {name: result for name, (result, _) in per_take.items()}
    if len(per_take) > 1:
        sizes = {tuple(r["image_size"]) for r in results.values()}
        assert len(sizes) == 1, f"takes have different image sizes {sizes}; they cannot be pooled"
        results["joint"] = process_joint(per_take, sizes.pop(), cfg, pattern, root)
    (root / cfg["results_json"]).write_text(json.dumps(results, indent=2))

    # The take named as primary in config.yaml supplies the numbers for ORB-SLAM3.
    primary = results[cfg["primary"]]
    write_orbslam3_yaml(root / cfg["camera_yaml"], cfg["primary"], primary, tuple(primary["image_size"]), slam_cfg)
    print(f"wrote {cfg['results_json']} and {cfg['camera_yaml']} (from take {cfg['primary']})")


if __name__ == "__main__":
    main()
