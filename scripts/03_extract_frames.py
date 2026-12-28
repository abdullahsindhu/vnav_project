#!/usr/bin/env python3
"""Step 03: extract every frame of each trajectory video, named by its own timestamp.

For each take listed under `trajectory.takes` in config.yaml:
  1. read the presentation timestamp (PTS) of every video frame with ffprobe.
     Phone video has a variable frame rate (the phone drops a frame now and
     then), so frame_index / fps would drift away from the true time. The PTS
     is the time at which the frame belongs in the video.
  2. extract every frame as PNG with ffmpeg WITHOUT applying the video's
     rotation flag (-noautorotate). The stored pixels are the sensor pixels,
     the same pixel grid the calibration was done on, whichever way the phone
     was held (docs/METHOD.md 4.2). A size check against the calibration
     guards this.
  3. name each frame by its time in nanoseconds since the start of the video
     and write the layout ORB-SLAM3's mono_euroc reads
     (Examples/Monocular/mono_euroc.cc, function LoadImages):
         <frames_dir>/<take>/mav0/cam0/data/<t_ns>.png
         <frames_dir>/<take>/times.txt       one t_ns per line, in frame order
     mono_euroc opens "<folder>/mav0/cam0/data/" + line + ".png" and uses
     line * 1e-9 as the frame time in seconds.
  4. write frames.csv (frame index, PTS, t_s, t_ns, image file) and
     video_info.json (stream properties and frame interval statistics).

Safe to re-run: a take's output folder is deleted and written again.

Run from the repository root, inside the project .venv (needs ffmpeg + ffprobe):
    python scripts/03_extract_frames.py [--config config.yaml] [--take test01]
"""
import argparse
import csv
import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import yaml

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent


def probe_video(video):
    """Return size, time base, frame rates, start time and rotation flag of the first video stream."""
    # Ask ffprobe for the properties of the first video stream (v:0), answered as JSON.
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,time_base,r_frame_rate,avg_frame_rate,nb_frames,"
                            "start_pts,duration:stream_tags=rotate:stream_side_data=rotation",
           "-of", "json", str(video)]
    stream = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)["streams"][0]
    # The rotation flag is a stream tag in older files and "Display Matrix" side data in newer ones.
    rotation = int(float(stream.get("tags", {}).get("rotate", 0)))
    for side_data in stream.get("side_data_list", []):
        if "rotation" in side_data:
            rotation = int(side_data["rotation"])
    return {"width": stream["width"], "height": stream["height"],
            "time_base": stream["time_base"],              # e.g. "1/90000": one PTS tick in seconds
            "r_frame_rate": stream["r_frame_rate"], "avg_frame_rate": stream["avg_frame_rate"],
            "nb_frames": int(stream.get("nb_frames", 0)), "start_pts": int(stream.get("start_pts", 0)),
            "duration_s": float(stream.get("duration", 0)), "rotation_deg": rotation}


def frame_pts(video):
    """Return the PTS (integer ticks of the stream time base) of every video frame, in presentation order.

    Reads the packets, not the decoded frames, which is much faster. Each packet
    holds one frame; packets are stored in decoding order, so they are sorted
    by PTS to get presentation order. extract_frames() checks that ffmpeg
    writes exactly this many frames."""
    # "packet=pts": print only the presentation timestamp of every packet.
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "packet=pts", "-of", "json", str(video)]
    packets = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)["packets"]
    # Sort into display order, and make sure that no two frames claim the same time.
    pts = sorted(int(p["pts"]) for p in packets)
    if len(set(pts)) != len(pts):
        raise RuntimeError(f"{video}: two frames have the same PTS")
    return pts


def pts_to_ns(pts, time_base):
    """Exact conversion of PTS ticks to integer nanoseconds (Fraction avoids floating-point rounding)."""
    # ticks x seconds per tick x 1e9 = nanoseconds. Fraction("1/90000") is exact; a float would not be.
    return [round(p * Fraction(time_base) * 10**9) for p in pts]


def extract_frames(video, data_dir, n_expected):
    """Write every frame of the video as data_dir/tmp_<i>.png, i = 0, 1, 2, ... in presentation order."""
    data_dir.mkdir(parents=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-noautorotate",                 # input option: keep the stored (sensor) pixel grid
           "-i", str(video), "-map", "0:v:0",
           "-fps_mode", "passthrough",      # write each decoded frame once: no duplicates, no drops
           "-start_number", "0", str(data_dir / "tmp_%06d.png")]
    subprocess.run(cmd, check=True)
    # ffmpeg numbered the files 0, 1, 2, ... in display order, the order of the sorted timestamps.
    frames = sorted(data_dir.glob("tmp_*.png"))
    if len(frames) != n_expected:
        raise RuntimeError(f"ffmpeg wrote {len(frames)} frames, ffprobe counted {n_expected}")
    return frames


def interval_stats(t_ns):
    """Frame interval statistics in milliseconds; a gap is an interval longer than 1.5 x the median."""
    # Time between consecutive frames. At 30 fps it is 33.3 ms; a dropped frame shows as about 66.7 ms.
    dt_ms = np.diff(np.array(t_ns, dtype=np.int64)) / 1e6
    median = float(np.median(dt_ms))
    return {"median_ms": median, "min_ms": float(dt_ms.min()), "max_ms": float(dt_ms.max()),
            "gaps_over_1.5x_median": int((dt_ms > 1.5 * median).sum()),
            "mean_fps": (len(t_ns) - 1) / ((t_ns[-1] - t_ns[0]) / 1e9)}


def process_take(take, frames_root, calib_size):
    video = REPO_ROOT / take["video"]
    out = frames_root / take["name"]
    print(f"\n=== {take['name']}: {take['video']}")
    info = probe_video(video)
    print(f"stream {info['width']} x {info['height']}, rotation flag {info['rotation_deg']} deg, "
          f"r_frame_rate {info['r_frame_rate']}, avg_frame_rate {info['avg_frame_rate']}")
    # Without auto-rotation the frames have the stored size; it must be the calibration size.
    if [info["width"], info["height"]] != calib_size:
        raise RuntimeError(f"stored frame size {info['width']} x {info['height']} differs from the "
                           f"calibration image size {calib_size[0]} x {calib_size[1]}")

    # One timestamp per frame: in ticks (pts) and in nanoseconds since the video start (t_ns).
    pts = frame_pts(video)
    t_ns = pts_to_ns(pts, info["time_base"])
    if out.exists():
        shutil.rmtree(out)                   # re-run: start from an empty folder
    data_dir = out / "mav0" / "cam0" / "data"
    tmp_frames = extract_frames(video, data_dir, len(pts))

    # Rename every frame from its running number to its own time in nanoseconds.
    rows = []
    for i, (f, p, t) in enumerate(zip(tmp_frames, pts, t_ns)):
        target = data_dir / f"{t}.png"
        f.rename(target)
        rows.append([i, p, f"{t / 1e9:.9f}", t, str(target.relative_to(out))])
    # times.txt: exactly the file names without ".png", one per line, as mono_euroc expects.
    (out / "times.txt").write_text("".join(f"{t}\n" for t in t_ns))
    # frames.csv: the same list with the frame index, for step 04 and for people to read.
    with open(out / "frames.csv", "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["frame_index", "pts", "t_s", "t_ns", "image_file"])
        writer.writerows(rows)

    # video_info.json: what later steps need to know about the video (rotation flag, frame interval).
    info.update({"video": take["video"], "n_frames": len(t_ns), "first_t_s": t_ns[0] / 1e9,
                 "last_t_s": t_ns[-1] / 1e9, "autorotate": False, "intervals": interval_stats(t_ns)})
    (out / "video_info.json").write_text(json.dumps(info, indent=2))
    s = info["intervals"]
    print(f"{len(t_ns)} frames from t = {t_ns[0] / 1e9:.4f} s to {t_ns[-1] / 1e9:.4f} s, "
          f"mean {s['mean_fps']:.3f} fps")
    print(f"frame interval median {s['median_ms']:.2f} ms, min {s['min_ms']:.2f}, max {s['max_ms']:.2f}, "
          f"{s['gaps_over_1.5x_median']} gaps (dropped frames)")
    print(f"written: {out.relative_to(REPO_ROOT)}/mav0/cam0/data/*.png, times.txt, frames.csv, video_info.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=REPO_ROOT / "config.yaml")
    parser.add_argument("--take", help="process only this take (default: all)")
    args = parser.parse_args()
    config = yaml.safe_load(open(args.config))
    traj, calib = config["trajectory"], config["calibration"]

    # Image size the camera YAML was calibrated at ([width, height]).
    results = json.loads((REPO_ROOT / calib["results_json"]).read_text())
    calib_size = results[calib["primary"]]["image_size"]

    # All takes of config.yaml, or only the one named with --take.
    takes = [t for t in traj["takes"] if args.take in (None, t["name"])]
    if not takes:
        raise SystemExit(f"no take named {args.take} in config.yaml")
    for take in takes:
        process_take(take, REPO_ROOT / traj["frames_dir"], calib_size)


if __name__ == "__main__":
    main()
