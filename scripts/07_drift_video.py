#!/usr/bin/env python3
"""Step 07: drift video. The phone video plays next to a top-down map on which the GPS position
and the ORB-SLAM3 position move together. ORB-SLAM3 is aligned to GPS on the first part of the
walk only (the headline drift result: the first entry of report.drift_fractions). After that part
nothing ties SLAM to GPS any more, and the two dots drift apart (METHOD.md 7.3).

Inputs: from step 06, <report.results_dir>/<take>/drift_track.csv, basemap.png and basemap.json
(optional) and <report.metrics_json>; the frames and video_info.json of step 03.
Output: <report.results_dir>/<take>/drift_video.mp4

The frames are stored the way the sensor recorded them (step 03 does not apply the video's
rotation flag, METHOD.md 4.2). Here, for display only, they are turned upright as a video
player would turn them.

Run from the repository root, inside the project .venv, after step 06:
    python scripts/07_drift_video.py [--config config.yaml] [--take test01]
"""
import argparse
import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")                    # write files only, no window
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
import numpy as np
import yaml

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent
# Rotation flag of the MP4 (degrees, as ffprobe reports it) -> the cv2 rotation that shows the
# frame upright. -90 was checked against ffmpeg's own auto-rotation: identical pixels (LOG.md).
UPRIGHT = {0: None, -90: cv2.ROTATE_90_CLOCKWISE, 270: cv2.ROTATE_90_CLOCKWISE,
           90: cv2.ROTATE_90_COUNTERCLOCKWISE, -270: cv2.ROTATE_90_COUNTERCLOCKWISE,
           180: cv2.ROTATE_180, -180: cv2.ROTATE_180}


def load_frame(path, rotation, box_px):
    """Read a frame, turn it upright and shrink it to fit a box (width, height) in pixels; RGB."""
    img = cv2.imread(str(path))
    if img is None:
        raise FileNotFoundError(path)
    if UPRIGHT[rotation] is not None:
        img = cv2.rotate(img, UPRIGHT[rotation])
    # Shrink by the same factor in both directions, so that the frame fits the box and keeps its shape.
    scale = min(box_px[0] / img.shape[1], box_px[1] / img.shape[0])
    img = cv2.resize(img, (round(img.shape[1] * scale), round(img.shape[0] * scale)), interpolation=cv2.INTER_AREA)
    # OpenCV stores colours as blue-green-red, Matplotlib expects red-green-blue.
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def make_figure(size_px, dpi=100):
    """Figure with the video on the left, the map in the middle, numbers on the right, error at the bottom."""
    fig = plt.figure(figsize=(size_px[0] / dpi, size_px[1] / dpi), dpi=dpi)
    # add_axes([left, bottom, width, height]), all as fractions of the figure.
    ax_img = fig.add_axes([0.005, 0.01, 0.37, 0.98])
    ax_map = fig.add_axes([0.40, 0.33, 0.36, 0.58])
    ax_err = fig.add_axes([0.43, 0.08, 0.55, 0.17])
    ax_img.axis("off")
    return fig, ax_img, ax_map, ax_err


def render(out_path, take, run_name, track, tag, t_end, frames_dir, rotation, basemap, cfg_video, fps):
    # The columns of drift_track.csv that the video needs.
    t = track["t_s"]
    gps = np.column_stack([track["gps_e_m"], track["gps_n_m"]])
    slam = np.column_stack([track[f"{tag}_e_m"], track[f"{tag}_n_m"]])
    err = track[f"{tag}_err_m"]
    fraction = tag.removeprefix("first")
    fig, ax_img, ax_map, ax_err = make_figure(cfg_video["size_px"])
    box_px = (int(0.37 * cfg_video["size_px"][0]), int(0.98 * cfg_video["size_px"][1]))

    # Draw everything once. The loop further down only moves the parts that change.
    first = load_frame(frames_dir / f"{track['t_ns'][0]}.png", rotation, box_px)
    img_artist = ax_img.imshow(first)

    if basemap is not None:
        img, info = basemap
        ax_map.imshow(img, extent=info["extent_m"], zorder=0)
        ax_map.set_xlim(info["view_m"][:2])
        ax_map.set_ylim(info["view_m"][2:])
        ax_map.text(0.99, 0.01, f"Map: {info['attribution']}", transform=ax_map.transAxes, ha="right",
                    va="bottom", fontsize=6, bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none"})
    ax_map.plot(gps[:, 0], gps[:, 1], color="k", lw=2.5, alpha=0.35, label="GPS, whole walk")
    i_end = int(np.searchsorted(t, t_end, side="right")) - 1      # last frame used for the alignment
    ax_map.plot(*gps[i_end], "x", color="tab:red", ms=9, mew=2.5, zorder=6, label=f"end of the first {fraction} %")
    # Empty lines and dots for now; they get their data frame by frame.
    trail, = ax_map.plot([], [], color="tab:blue", lw=1.6, label=f"ORB-SLAM3, aligned on the first {fraction} %")
    link, = ax_map.plot([], [], color="tab:red", lw=1.5, zorder=7)
    gps_dot, = ax_map.plot([], [], "o", color="k", ms=7, zorder=8)
    slam_dot, = ax_map.plot([], [], "o", color="tab:blue", ms=7, mec="white", zorder=8)
    ax_map.set_aspect("equal")
    ax_map.set_xlabel("East [m]", fontsize=8)
    ax_map.set_ylabel("North [m]", fontsize=8)
    ax_map.tick_params(labelsize=7)
    ax_map.legend(fontsize=7, loc="upper left")

    # Error plot: green band = the frames used for the alignment, grey curve = whole-walk alignment.
    ax_err.axvspan(t[0], t_end, color="tab:green", alpha=0.12, label="frames used for the alignment")
    ax_err.plot(t, track["whole_err_m"], color="0.6", lw=1, label="aligned on the whole walk (for comparison)")
    err_line, = ax_err.plot([], [], color="tab:blue", lw=1.5, label=f"aligned on the first {fraction} %")
    cursor = ax_err.axvline(t[0], color="k", lw=0.8)
    ax_err.set_xlim(t[0], t[-1])
    ax_err.set_ylim(0, 1.1 * max(err.max(), track["whole_err_m"].max()))
    ax_err.set_xlabel("time since video start [s]", fontsize=8)
    ax_err.set_ylabel("error [m]", fontsize=8)
    ax_err.tick_params(labelsize=7)
    ax_err.grid(True, alpha=0.4)
    ax_err.legend(fontsize=7, loc="upper left")

    fig.text(0.40, 0.955, f"{take}, ORB-SLAM3 {run_name}: drift of a single camera", fontsize=12, weight="bold")
    status = fig.text(0.78, 0.80, "", fontsize=11, va="top", family="monospace")

    # Matplotlib hands every drawn figure to ffmpeg, which encodes the MP4 (H.264, plays everywhere).
    writer = FFMpegWriter(fps=fps, codec="h264", extra_args=["-pix_fmt", "yuv420p"])
    indices = range(0, len(t), cfg_video["frame_step"])
    with writer.saving(fig, str(out_path), dpi=100):
        # For every drawn frame: update the image, the trail, the two dots, the line between them and the error curve.
        for n, i in enumerate(indices):
            img_artist.set_data(load_frame(frames_dir / f"{track['t_ns'][i]}.png", rotation, box_px))
            trail.set_data(slam[: i + 1, 0], slam[: i + 1, 1])
            gps_dot.set_data([gps[i, 0]], [gps[i, 1]])
            slam_dot.set_data([slam[i, 0]], [slam[i, 1]])
            link.set_data([gps[i, 0], slam[i, 0]], [gps[i, 1], slam[i, 1]])
            err_line.set_data(t[: i + 1], err[: i + 1])
            cursor.set_xdata([t[i], t[i]])
            phase = "aligned here\n(fitted to GPS)" if t[i] <= t_end else "SLAM on its own\n(drifting)"
            status.set_text(f"t     = {t[i]:5.1f} s\nerror = {err[i]:5.2f} m\n\n{phase}")
            writer.grab_frame()
            if n % 100 == 0:
                print(f"  frame {n + 1} of {len(indices)}")
    plt.close(fig)


def process_take(take, config):
    name, cfg = take["name"], config["report"]
    seq_dir = REPO_ROOT / config["trajectory"]["frames_dir"] / name
    report_dir = REPO_ROOT / cfg["results_dir"] / name
    metrics = json.loads((REPO_ROOT / cfg["metrics_json"]).read_text())[name]
    run_name = metrics["representative_run"]
    headline = metrics["runs"][run_name]["drift"][0]            # first entry of drift_fractions
    # The column prefix in drift_track.csv, for example first50.
    tag = f"first{100 * headline['fraction']:.0f}"
    # names=True: read the header line, so that the columns can be used by name.
    track = np.genfromtxt(report_dir / "drift_track.csv", delimiter=",", names=True, dtype=None)
    video_info = json.loads((seq_dir / "video_info.json").read_text())
    # Play at the recorded speed: each drawn frame stands for frame_step recorded frames.
    fps = 1000.0 / (video_info["intervals"]["median_ms"] * cfg["video"]["frame_step"])
    basemap = None
    if (report_dir / "basemap.png").exists():
        basemap = (plt.imread(report_dir / "basemap.png"), json.loads((report_dir / "basemap.json").read_text()))
    out_path = report_dir / "drift_video.mp4"
    print(f"\n=== {name}: {run_name}, aligned on the first {100 * headline['fraction']:.0f} % "
          f"(to {headline['t_end_s']:.1f} s), {len(track)} frames, every {cfg['video']['frame_step']} "
          f"drawn at {fps:.2f} per second, map {'yes' if basemap else 'no'}")
    render(out_path, name, run_name, track, tag, headline["t_end_s"], seq_dir / "mav0/cam0/data",
           video_info["rotation_deg"], basemap, cfg["video"], fps)
    print(f"written: {out_path.relative_to(REPO_ROOT)}")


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
