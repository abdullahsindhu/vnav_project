#!/usr/bin/env python3
"""Step 05: bring each ORB-SLAM3 trajectory into the GPS frame (metres, East-North-Up).

For each take under `trajectory.takes` and each ORB-SLAM3 run of it
(<orbslam3.results_dir>/<take>/run<k>/CameraTrajectory.txt):
  1. read the SLAM camera centres: the translation part of Twc (camera to
     world) on every line, in SLAM units, in the frame of the first keyframe
     of the saved map (docs/METHOD.md 4.3). A repeated timestamp is a copy of
     the last pose, written while tracking was "recently lost": dropped.
  2. pair every SLAM pose with the GPS position of the same frame from step 04
     (frame_gps.csv). Both carry the frame's t_ns, so the match is exact.
  3. estimate the similarity transform  y = s R x + t  (scale s, rotation R,
     translation t) from the SLAM positions x to the GPS positions y with
     Umeyama's closed-form least-squares solution (umeyama() below,
     METHOD.md 6.4). GPS height: 0 (flat ground) or the phone altitude,
     set by alignment.vertical in config.yaml (METHOD.md 6.3).
  4. apply it and measure the position error of every frame.
  5. cross-check: write both trajectories in TUM format and run
     evo_ape --align --correct_scale, which solves the same problem with its
     own code. Scale, rotation and RMSE must agree.

Outputs per run, in <alignment.results_dir>/<take>/run<k>/: alignment.json,
aligned.csv, gps_tum.txt, slam_tum.txt, evo_ape.txt. Per take: summary.csv
and overlay.png (a check plot; the report figures come in Phase 7).

Run from the repository root, inside the project .venv, after steps 03, 04 and
scripts/run_orbslam3.sh:
    python scripts/05_align_trajectory.py [--config config.yaml] [--take test01]
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                    # write files only, no window
import matplotlib.pyplot as plt
import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def umeyama(x, y, with_scale=True):
    """Least-squares similarity transform y_i = s R x_i + t between paired points x, y (n x 3 each).

    S. Umeyama, "Least-squares estimation of transformation parameters between
    two point patterns", IEEE TPAMI 13(4), 1991. Derivation in METHOD.md 6.4.
    Returns s (float), R (3 x 3 rotation, det = +1), t (3,)."""
    n = len(x)
    mu_x, mu_y = x.mean(axis=0), y.mean(axis=0)            # centroids
    xc, yc = x - mu_x, y - mu_y                             # centred point sets
    cov = yc.T @ xc / n                                     # Sigma_xy = 1/n sum (y_i - mu_y)(x_i - mu_x)^T
    u, d, vt = np.linalg.svd(cov)                           # Sigma_xy = U diag(d) V^T
    sign = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:            # best orthogonal matrix is a reflection:
        sign[2, 2] = -1                                     # flip the weakest axis to get a rotation
    rot = u @ sign @ vt
    var_x = (xc ** 2).sum() / n                             # sigma_x^2, mean squared distance from centroid
    scale = float(np.sum(d * np.diag(sign)) / var_x) if with_scale else 1.0   # tr(D S) / sigma_x^2
    trans = mu_y - scale * rot @ mu_x
    return scale, rot, trans


def load_slam(path):
    """Return t_ns, camera centres (n x 3), quaternions qx qy qz qw (n x 4) and the number of dropped copies."""
    data = np.loadtxt(path, ndmin=2)
    t_ns = np.round(data[:, 0]).astype(np.int64)            # written as 1e9 * t with 6 decimals
    _, first = np.unique(t_ns, return_index=True)           # first line of every distinct timestamp
    keep = np.sort(first)
    return t_ns[keep], data[keep, 1:4], data[keep, 4:8], len(t_ns) - len(keep)


def load_gps(path, vertical):
    """Return t_ns and ENU positions (n x 3) of the frames that have a GPS position."""
    with open(path) as fh:
        # Keep only the frames that got a GPS position in step 04.
        rows = [r for r in csv.DictReader(fh) if r["gps_flag"] != "none"]
    t_ns = np.array([int(r["t_ns"]) for r in rows], dtype=np.int64)
    enu = np.array([[float(r["e_m"]), float(r["n_m"]), float(r["u_m"])] for r in rows])
    if vertical == "zero":
        enu[:, 2] = 0.0                                     # flat ground: the target has no height
    elif vertical != "gps":
        raise ValueError(f"alignment.vertical must be 'zero' or 'gps', not {vertical!r}")
    return t_ns, enu


def error_stats(err):
    # RMSE = root of the mean of the squared errors. It weighs large errors more than the mean does.
    return {"rmse": float(np.sqrt(np.mean(err ** 2))), "mean": float(err.mean()),
            "median": float(np.median(err)), "max": float(err.max())}


def write_tum(path, t_ns, xyz, quat):
    """TUM trajectory format, read by evo: 'timestamp[s] x y z qx qy qz qw' per line."""
    with open(path, "w") as fh:
        for t, p, q in zip(t_ns, xyz, quat):
            fh.write(f"{t / 1e9:.9f} {p[0]:.9f} {p[1]:.9f} {p[2]:.9f} {q[0]:.9f} {q[1]:.9f} {q[2]:.9f} {q[3]:.9f}\n")


def run_evo(gps_tum, slam_tum, out_txt):
    """evo_ape with Sim(3) Umeyama alignment; returns its scale, rotation, translation and RMSE."""
    evo_ape = Path(sys.executable).parent / "evo_ape"       # installed in the same .venv
    # First file = reference (GPS), second = estimate (SLAM). --align --correct_scale = Umeyama with
    # scale. -v makes evo print the transform it found.
    cmd = [str(evo_ape), "tum", str(gps_tum), str(slam_tum), "--align", "--correct_scale", "-v"]
    text = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    out_txt.write_text(text)
    # evo answers as text. Pick the numbers out with a pattern for a decimal number (exponent allowed).
    number = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
    rot_block = text.split("Rotation of alignment:")[1].split("Translation of alignment:")[0]
    trans_block = text.split("Translation of alignment:")[1].split("Scale correction:")[0]
    return {"scale": float(re.search(r"Scale correction:\s*(" + number + ")", text).group(1)),
            "R": np.array(re.findall(number, rot_block), dtype=float).reshape(3, 3),
            "t": np.array(re.findall(number, trans_block), dtype=float),
            "rmse": float(re.search(r"rmse\s+(" + number + ")", text).group(1))}


def align_run(run_dir, out_dir, gps_t, gps_enu, n_frames):
    """Align one ORB-SLAM3 run to the GPS positions; write its outputs and return a summary dict."""
    t_slam, xyz, quat, n_copies = load_slam(run_dir / "CameraTrajectory.txt")
    t, i_slam, i_gps = np.intersect1d(t_slam, gps_t, return_indices=True)   # exact timestamp match
    x, y = xyz[i_slam], gps_enu[i_gps]
    scale, rot, trans = umeyama(x, y)
    aligned = scale * x @ rot.T + trans                     # s R x_i + t for every row
    err_3d = np.linalg.norm(aligned - y, axis=1)
    err_h = np.linalg.norm(aligned[:, :2] - y[:, :2], axis=1)   # East-North only

    # Cross-check with evo. GPS has no orientation, so it gets the quaternion "no rotation" (0, 0, 0, 1).
    out_dir.mkdir(parents=True, exist_ok=True)
    write_tum(out_dir / "gps_tum.txt", t, y, np.tile([0.0, 0.0, 0.0, 1.0], (len(t), 1)))
    write_tum(out_dir / "slam_tum.txt", t, x, quat[i_slam])
    evo = run_evo(out_dir / "gps_tum.txt", out_dir / "slam_tum.txt", out_dir / "evo_ape.txt")

    # One row per frame: both positions in East-North-Up metres and the distance between them.
    with open(out_dir / "aligned.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t_s", "slam_e_m", "slam_n_m", "slam_u_m", "gps_e_m", "gps_n_m", "gps_u_m", "err_3d_m", "err_h_m"])
        for row in zip(t / 1e9, *aligned.T, *y.T, err_3d, err_h):
            w.writerow([f"{row[0]:.9f}"] + [f"{v:.4f}" for v in row[1:]])

    # Total angle of the rotation R, from trace(R) = 1 + 2 cos(angle).
    angle = float(np.degrees(np.arccos(np.clip((np.trace(rot) - 1) / 2, -1, 1))))
    result = {"run": run_dir.name, "pairs": int(len(t)), "frames": int(n_frames), "dropped_copies": int(n_copies),
              "t_first_last_s": [float(t[0] / 1e9), float(t[-1] / 1e9)],
              "scale_m_per_slam_unit": scale, "R": rot.tolist(), "t_m": trans.tolist(),
              "rotation_angle_deg": angle,
              # Column k of R is the direction of SLAM axis k (camera x right, y down, z forward
              # at the first keyframe) expressed in East-North-Up.
              "slam_axes_in_enu": {"x": rot[:, 0].tolist(), "y": rot[:, 1].tolist(), "z": rot[:, 2].tolist()},
              "error_3d_m": error_stats(err_3d), "error_horizontal_m": error_stats(err_h),
              "evo": {"scale": evo["scale"], "rmse_m": evo["rmse"],
                      "max_abs_diff_R": float(np.abs(evo["R"] - rot).max()),
                      "max_abs_diff_t_m": float(np.abs(evo["t"] - trans).max())}}
    (out_dir / "alignment.json").write_text(json.dumps(result, indent=2))
    return result, t / 1e9, aligned, y, err_h


def plot_overlay(path, take, curves):
    """Check plot: GPS and every aligned run in East-North, and the horizontal error over time."""
    fig, (ax, ax_err) = plt.subplots(1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1, 1.2]})
    gps_done = False
    # Left: every run on top of GPS (GPS is drawn once). Right: the error of every run against time.
    for name, t, aligned, y, err_h in curves:
        if not gps_done:
            ax.plot(y[:, 0], y[:, 1], "k-", lw=2.5, alpha=0.35, label="GPS (frames with a fix)")
            gps_done = True
        ax.plot(aligned[:, 0], aligned[:, 1], lw=1, label=f"ORB-SLAM3 {name}, aligned")
        ax_err.plot(t, err_h, lw=1, label=name)
    ax.set_xlabel("East [m]")
    ax.set_ylabel("North [m]")
    ax.set_aspect("equal")
    ax.grid(True)
    ax.legend(fontsize=8)
    ax.set_title(f"{take}: aligned trajectories (Sim(3), whole walk)")
    ax_err.set_xlabel("time since video start [s]")
    ax_err.set_ylabel("horizontal position error [m]")
    ax_err.grid(True)
    ax_err.legend(fontsize=8)
    ax_err.set_title("distance between aligned SLAM and GPS")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def process_take(take, config):
    name = take["name"]
    seq_dir = REPO_ROOT / config["trajectory"]["frames_dir"] / name
    slam_dir = REPO_ROOT / config["orbslam3"]["results_dir"] / name
    out_root = REPO_ROOT / config["alignment"]["results_dir"] / name
    # The GPS positions of the frames, the number of frames, and the ORB-SLAM3 runs found for this take.
    gps_t, gps_enu = load_gps(seq_dir / "frame_gps.csv", config["alignment"]["vertical"])
    n_frames = len((seq_dir / "times.txt").read_text().split())
    runs = sorted(p for p in slam_dir.glob("run*") if (p / "CameraTrajectory.txt").exists())
    print(f"\n=== {name}: {len(runs)} runs, {len(gps_t)} frames with GPS, vertical = {config['alignment']['vertical']}")
    print("run   pairs  copies  scale[m/unit]  angle[deg]  RMSE 3D  RMSE horiz  median h  max h   "
          "| evo scale  evo RMSE  |dR|max   |dt|max[m]")
    rows, curves = [], []
    # Align each run on its own: every run has its own map and therefore its own scale.
    for run_dir in runs:
        r, t, aligned, y, err_h = align_run(run_dir, out_root / run_dir.name, gps_t, gps_enu, n_frames)
        e3, eh, ev = r["error_3d_m"], r["error_horizontal_m"], r["evo"]
        print(f"{r['run']:5} {r['pairs']:6d} {r['dropped_copies']:6d}  {r['scale_m_per_slam_unit']:12.4f}  "
              f"{r['rotation_angle_deg']:9.1f}  {e3['rmse']:7.3f}  {eh['rmse']:10.3f}  {eh['median']:8.3f}  "
              f"{eh['max']:6.3f}  | {ev['scale']:9.4f}  {ev['rmse_m']:8.3f}  {ev['max_abs_diff_R']:.1e}  "
              f"{ev['max_abs_diff_t_m']:.1e}")
        rows.append([r["run"], r["pairs"], f"{100 * r['pairs'] / n_frames:.1f}", f"{r['scale_m_per_slam_unit']:.5f}",
                     f"{r['rotation_angle_deg']:.2f}", f"{e3['rmse']:.4f}", f"{eh['rmse']:.4f}", f"{eh['mean']:.4f}",
                     f"{eh['median']:.4f}", f"{eh['max']:.4f}", f"{ev['scale']:.5f}", f"{ev['rmse_m']:.4f}"])
        curves.append((r["run"], t, aligned, y, err_h))
    with open(out_root / "summary.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["run", "pairs", "pct_of_frames", "scale_m_per_unit", "rotation_deg", "rmse_3d_m",
                    "rmse_h_m", "mean_h_m", "median_h_m", "max_h_m", "evo_scale", "evo_rmse_m"])
        w.writerows(rows)
    plot_overlay(out_root / "overlay.png", name, curves)
    print(f"written: {out_root.relative_to(REPO_ROOT)}/")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=REPO_ROOT / "config.yaml")
    parser.add_argument("--take", help="process only this take (default: all)")
    args = parser.parse_args()
    config = yaml.safe_load(open(args.config))
    # All takes of config.yaml, or only the one named with --take.
    takes = [t for t in config["trajectory"]["takes"] if args.take in (None, t["name"])]
    if not takes:
        raise SystemExit(f"no take named {args.take} in config.yaml")
    for take in takes:
        process_take(take, config)


if __name__ == "__main__":
    main()
