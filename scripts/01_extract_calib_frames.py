#!/usr/bin/env python3
"""Step 01: extract candidate frames from the calibration video(s).

For each take listed under `calibration.takes` in config.yaml:
  1. read the video stream info with ffprobe (size, frame rate, rotation flag),
  2. extract every Nth frame with ffmpeg as PNG (ffmpeg applies the rotation
     flag, so the frames come out upright, as the phone displayed them). A take
     may cover only a time window of its video (`start_s`, `end_s`), so one
     video that shows several boards one after the other gives several takes,
  3. measure the sharpness of every frame (variance of the Laplacian) and move
     the blurry ones to a `rejected/` folder.

Output per take: <frames_dir>/<take>/frame_<index>.png, frames.csv, video_info.json
The index counts video frames from the start of the take's time window.

Run from the repository root, inside the project .venv (needs ffmpeg + ffprobe):
    python scripts/01_extract_calib_frames.py [--config config.yaml]
"""
import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
import yaml

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent


def probe_video(video):
    """Return size, frame rates, frame count, duration and rotation flag of the first video stream."""
    # Ask ffprobe for the properties of the first video stream (v:0), answered as JSON.
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration"
                            ":stream_tags=rotate:stream_side_data=rotation",
           "-of", "json", str(video)]
    # Run it. check=True stops the script if ffprobe fails; ["streams"][0] is that one stream.
    stream = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)["streams"][0]
    # The rotation flag is stored either as a stream tag (older files) or in the
    # "Display Matrix" side data (newer ffmpeg). 0 means the stored frames are upright.
    rotation = int(float(stream.get("tags", {}).get("rotate", 0)))
    for side_data in stream.get("side_data_list", []):
        if "rotation" in side_data:
            rotation = int(side_data["rotation"])
    return {"width": stream["width"], "height": stream["height"],
            "r_frame_rate": stream["r_frame_rate"], "avg_frame_rate": stream["avg_frame_rate"],
            "nb_frames": int(stream.get("nb_frames", 0)), "duration_s": float(stream.get("duration", 0)),
            "rotation_deg": rotation}


def extract_every_nth(video, out_dir, n, start_s=None, end_s=None):
    """Write every n-th frame of the video, or of its [start_s, end_s] window, to
    out_dir/frame_<index>.png and return the paths. The index counts frames from
    the start of the window (from the start of the video when start_s is None)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # Build the ffmpeg command piece by piece.
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    # -ss and -t BEFORE -i cut the input: ffmpeg decodes from the cut (frame
    # accurate) and the filter below sees the window as if it were the whole video.
    if start_s is not None:
        cmd += ["-ss", str(start_s)]
    if end_s is not None:
        cmd += ["-t", str(end_s - (start_s or 0))]  # -t is a duration, not an end time
    cmd += ["-i", str(video),
            "-vf", rf"select=not(mod(n\,{n}))",  # keep the frames whose index is a multiple of n
            "-fps_mode", "vfr",                   # write only the selected frames, do not duplicate to fill gaps
            "-start_number", "0", str(out_dir / "sample_%06d.png")]
    subprocess.run(cmd, check=True)
    # ffmpeg numbers its output 0, 1, 2, ...; the i-th selected frame is frame i * n of the window.
    frames = []
    for i, f in enumerate(sorted(out_dir.glob("sample_*.png"))):
        target = out_dir / f"frame_{i * n:06d}.png"
        f.rename(target)
        frames.append(target)
    return frames


def sharpness(path):
    """Variance of the Laplacian: large for sharp edges, small for a blurred image."""
    # Sharpness does not depend on colour: read the frame as a grey image.
    gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    # The Laplacian is the second derivative of the brightness: large at sharp edges, small in
    # blurred areas. Its variance over the image is one number that says how sharp the frame is.
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def process_take(take, cfg, root):
    video = root / take["video"]
    frames_dir = root / cfg["frames_dir"] / take["name"]
    if frames_dir.exists():
        shutil.rmtree(frames_dir)  # start from scratch, so a re-run gives the same result

    # The video's properties, and the time window of this take from config.yaml.
    info = probe_video(video)
    start_s, end_s = take.get("start_s"), take.get("end_s")  # None = from the start / to the end
    if start_s is not None and end_s is not None and end_s <= start_s:
        raise ValueError(f"[{take['name']}] end_s ({end_s}) must be larger than start_s ({start_s})")
    info["window_s"] = [start_s, end_s]
    print(f"[{take['name']}] {video.name}: {info['width']}x{info['height']}, "
          f"r_frame_rate {info['r_frame_rate']}, avg_frame_rate {info['avg_frame_rate']}, "
          f"{info['nb_frames']} frames, {info['duration_s']:.2f} s, rotation flag {info['rotation_deg']} deg, "
          f"window {'start' if start_s is None else start_s} to {'end' if end_s is None else end_s} s")

    # Extract every Nth frame, then measure the sharpness of each one.
    frames = extract_every_nth(video, frames_dir, cfg["sample_every_n"], start_s, end_s)
    lapvar = np.array([sharpness(f) for f in frames])
    # A frame counts as blurry when it is much less sharp than the typical frame
    # of the same video. A relative threshold adapts to the scene and the lighting.
    threshold = cfg["blur_keep_fraction_of_median"] * np.median(lapvar)

    # Sort the frames: sharp ones stay, blurry ones move to rejected/ (kept, so that we can look at them).
    rejected_dir = frames_dir / "rejected"
    rejected_dir.mkdir()
    rows = []
    for f, v in zip(frames, lapvar):
        keep = bool(v >= threshold)
        if not keep:
            f.rename(rejected_dir / f.name)
        rows.append([int(f.stem.split("_")[1]), f"{v:.1f}", int(keep)])

    # Record the decision for every frame, and the video properties, next to the frames.
    with open(frames_dir / "frames.csv", "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["frame_index", "laplacian_var", "kept"])  # frame_index counts from the window start
        writer.writerows(rows)
    (frames_dir / "video_info.json").write_text(json.dumps(info, indent=2))

    n_kept = sum(r[2] for r in rows)
    print(f"  extracted {len(frames)} frames; sharpness median {np.median(lapvar):.0f} "
          f"(min {lapvar.min():.0f}, max {lapvar.max():.0f}); threshold {threshold:.0f}; "
          f"kept {n_kept}, rejected {len(frames) - n_kept} -> {frames_dir.relative_to(root)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "config.yaml")
    args = parser.parse_args()
    # Only the calibration section of config.yaml is needed here.
    cfg = yaml.safe_load(args.config.read_text())["calibration"]
    root = args.config.resolve().parent  # paths in the config are relative to the repository root
    for take in cfg["takes"]:
        process_take(take, cfg, root)


if __name__ == "__main__":
    main()
