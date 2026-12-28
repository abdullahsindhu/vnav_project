#!/usr/bin/env python3
"""Step 04: give every video frame a GPS position on the video's own time axis.

For each take listed under `trajectory.takes` in config.yaml:
  1. read Open Camera's .srt subtitle file. Each entry starts at the video time
     at which the phone clock's second changed (MyApplicationInterface.java,
     startVideoSubtitlesTask: video_time_from = video_time - clock milliseconds).
     So every entry is one pair (video time, phone clock), and
         video start on the phone clock = clock_k - from_k
     for every entry k after the first (the first entry is clamped to 0).
     Minus the UTC offset this is the video start in UTC (docs/METHOD.md 4.4).
  2. cross-check that start against the MP4 `creation_time` (whole seconds,
     UTC). On this phone it is written when recording stops, so
     start = creation_time - duration.
  3. read GPSLogger's GPX: one fix per point, with the fix time in UTC
     (Gpx10FileLogger.write: loc.getTime()). Keep the fixes from gps_margin_s
     before the video start to gps_margin_s after its end, and convert each
     fix time to seconds since the video start.
  4. convert the fixes to local East-North-Up metres (origin: first fix used;
     pymap3d, checked on one fix against the conversion through ECEF written
     out by hand) and interpolate linearly, in metres, at every frame time
     from step 03.
     A frame gets no position before the first fix, after the last fix, or
     between two fixes more than max_gap_s apart (no extrapolation).
  5. write <frames_dir>/<take>/frame_gps.csv and, in <sync_dir>/<take>/,
     sync_info.json, sync_timeline.png and gps_track.png.

The SRT positions are only a cross-check: 5 decimals (about 1 m) and the last
known location at each tick (up to about 1 s old).

Run from the repository root, inside the project .venv, after step 03:
    python scripts/04_sync_gps.py [--config config.yaml] [--take test01]
"""
import argparse
import csv
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                    # write files only, no window
import matplotlib.pyplot as plt
import numpy as np
import pymap3d as pm
import yaml

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent

# One SRT block: index, "HH:MM:SS,mmm --> HH:MM:SS,mmm", "YYYY-MM-DD HH:MM:SS",
# and optionally "lat, lon, altitude m" (missing when the phone had no fix).
SRT_BLOCK = re.compile(
    r"^\d+\s*\n(\d\d):(\d\d):(\d\d),(\d\d\d) --> [^\n]*\n"
    r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)[^\n]*"
    r"(?:\n(-?\d+\.\d+), (-?\d+\.\d+)(?:, (-?\d+\.?\d*)m)?)?", re.MULTILINE)


def parse_srt(path):
    """Return a list of entries: video time of the entry start (s), phone clock (naive local datetime), lat, lon, alt."""
    entries = []
    # utf-8-sig drops an invisible marker that some programs put at the file start; Windows line ends become \n.
    for m in SRT_BLOCK.finditer(Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")):
        # Groups 1 to 4 are the entry's start time, group 5 the phone clock, groups 6 to 8 the position.
        h, mi, s, ms = (int(x) for x in m.group(1, 2, 3, 4))
        entries.append({"from_s": 3600 * h + 60 * mi + s + ms / 1000,
                        "clock": datetime.strptime(m.group(5), "%Y-%m-%d %H:%M:%S"),
                        "lat": float(m.group(6)) if m.group(6) else None,
                        "lon": float(m.group(7)) if m.group(7) else None,
                        "alt": float(m.group(8)) if m.group(8) else None})
    return entries


def video_start_from_srt(entries, utc_offset_h):
    """Video start in UTC from the SRT: median over entries of (clock - entry start), and the spread (s)."""
    # The phone clock is local time. With the time zone attached, .timestamp() gives seconds in UTC.
    tz = timezone(timedelta(hours=utc_offset_h))
    # For each entry: clock time minus video time = the clock time at video time 0.
    starts = [e["clock"].replace(tzinfo=tz).timestamp() - e["from_s"] for e in entries[1:]]
    # np.ptp = largest minus smallest: how far the entries disagree.
    return datetime.fromtimestamp(float(np.median(starts)), timezone.utc), float(np.ptp(starts))


def video_start_from_mp4(video):
    """Video start in UTC from the MP4 creation_time (taken as the stop time on this phone) minus the duration."""
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=creation_time",
           "-of", "json", str(video)]
    fmt = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)["format"]
    # The stored time ends in "Z" (= UTC); fromisoformat wants "+00:00" instead.
    stop = datetime.fromisoformat(fmt["tags"]["creation_time"].replace("Z", "+00:00"))
    return stop - timedelta(seconds=float(fmt["duration"]))


def parse_gpx(path):
    """Return fix times (UTC datetimes) and arrays lat, lon, ele of all track points, in file order."""
    times, lat, lon, ele = [], [], [], []
    # A GPX file is XML. Every <trkpt lat=.. lon=..> is one fix, with <time> and <ele> (height) inside it.
    for p in ET.parse(path).getroot().findall(".//{*}trkpt"):  # {*}: any namespace (GPX 1.0 or 1.1)
        times.append(datetime.fromisoformat(p.find("{*}time").text.replace("Z", "+00:00")))
        lat.append(float(p.get("lat")))
        lon.append(float(p.get("lon")))
        e = p.find("{*}ele")
        ele.append(float(e.text) if e is not None else np.nan)
    return times, np.array(lat), np.array(lon), np.array(ele)


def count_repeats(lat, lon):
    """Number of points whose position equals the previous point's: a stale (not updated) fix."""
    # np.diff = each value minus the one before. Zero in latitude and in longitude = the same position again.
    return int(np.sum((np.diff(lat) == 0) & (np.diff(lon) == 0)))


def enu_by_hand(lat, lon, h, lat0, lon0, h0):
    """Geodetic -> ECEF -> ENU written out (docs/METHOD.md 6.1), to check pymap3d on one point."""
    a, f = 6378137.0, 1 / 298.257223563            # WGS-84 semi-major axis [m] and flattening
    e2 = f * (2 - f)                                # first eccentricity squared

    def ecef(lat_deg, lon_deg, height):
        phi, lam = np.radians(lat_deg), np.radians(lon_deg)
        n = a / np.sqrt(1 - e2 * np.sin(phi) ** 2)  # prime vertical radius of curvature
        return np.array([(n + height) * np.cos(phi) * np.cos(lam),
                         (n + height) * np.cos(phi) * np.sin(lam),
                         (n * (1 - e2) + height) * np.sin(phi)])

    phi0, lam0 = np.radians(lat0), np.radians(lon0)
    rot = np.array([[-np.sin(lam0), np.cos(lam0), 0],                     # East
                    [-np.sin(phi0) * np.cos(lam0), -np.sin(phi0) * np.sin(lam0), np.cos(phi0)],   # North
                    [np.cos(phi0) * np.cos(lam0), np.cos(phi0) * np.sin(lam0), np.sin(phi0)]])    # Up
    # The vector from the origin to the point, in ECEF, turned into the local East, North, Up axes.
    return rot @ (ecef(lat, lon, h) - ecef(lat0, lon0, h0))


def interpolate_at(t_query, t_fix, values, max_gap_s):
    """Linear interpolation of values (n_fix x k) at t_query; NaN outside the fixes or across a gap > max_gap_s."""
    # Start with "no position" (NaN) for every query time.
    out = np.full((len(t_query), values.shape[1]), np.nan)
    i = np.searchsorted(t_fix, t_query, side="right") - 1    # fix at or before each query time
    # Usable only if there is a fix before AND a fix after the query time.
    ok = (i >= 0) & (i < len(t_fix) - 1)
    i_ok, t_ok = i[ok], t_query[ok]
    t0, t1 = t_fix[i_ok], t_fix[i_ok + 1]
    w = ((t_ok - t0) / (t1 - t0))[:, None]                   # 0 at the earlier fix, 1 at the later one
    vals = (1 - w) * values[i_ok] + w * values[i_ok + 1]
    vals[(t1 - t0) > max_gap_s] = np.nan                     # do not bridge long gaps
    out[ok] = vals
    return out


def load_frames(frames_csv):
    with open(frames_csv) as fh:
        rows = list(csv.DictReader(fh))
    # The rows as read, and the frame times converted from nanoseconds to seconds.
    return rows, np.array([int(r["t_ns"]) for r in rows]) / 1e9


def plot_timeline(path, take, t_frames, flags, t_fix, t_srt):
    """Frames, GPX fixes and SRT entries on one time axis (seconds since the video start)."""
    fig, ax = plt.subplots(figsize=(11, 3.6))
    # Row 3: every frame, coloured by whether it got a position. Row 2: only the
    # "measured" frames (a fix within half a frame interval), which would be
    # hidden among ~2000 frame lines in row 3.
    for flag, c in {"interpolated": "tab:blue", "measured": "tab:blue", "none": "tab:red"}.items():
        sel = flags == flag
        if sel.any():
            ax.eventplot(t_frames[sel], lineoffsets=3, linelengths=0.6, colors=c, linewidths=0.4)
    has = flags != "none"
    ax.plot([], [], color="tab:blue", label=f"frames with a GPS position ({has.sum()})")
    ax.plot([], [], color="tab:red", label=f"frames without ({(~has).sum()})")
    measured = flags == "measured"
    ax.eventplot(t_frames[measured], lineoffsets=2, linelengths=0.6, colors="tab:green",
                 label=f"measured frames ({measured.sum()})")
    # Rows 1 and 0: the fixes of the GPS logger and the entries of the subtitle file.
    ax.eventplot(t_fix, lineoffsets=1, linelengths=0.6, colors="k", label=f"GPX fixes ({len(t_fix)})")
    ax.eventplot(t_srt, lineoffsets=0, linelengths=0.6, colors="tab:orange", label=f"SRT entries ({len(t_srt)})")
    ax.axvspan(t_frames[0], t_frames[-1], color="0.9", zorder=0)
    ax.set_yticks([0, 1, 2, 3], ["SRT", "GPX", "measured", "frames"])
    ax.set_xlabel("time since video start [s]")
    ax.set_title(f"{take}: GPS samples and video frames on one time axis (grey: video)")
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.32), ncol=5)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def plot_track(path, take, enu_fix, enu_srt, enu_frames, flags):
    """Top view in local metres: GPX fixes, SRT entries and the interpolated frame positions."""
    fig, ax = plt.subplots(figsize=(7, 7))
    sel = flags != "none"
    ax.plot(enu_frames[sel, 0], enu_frames[sel, 1], "-", color="tab:blue", lw=2, alpha=0.5, label="frames (interpolated)")
    ax.plot(enu_fix[:, 0], enu_fix[:, 1], "k.", label="GPX fixes")
    ax.plot(enu_srt[:, 0], enu_srt[:, 1], "x", color="tab:orange", ms=4, label="SRT positions")
    ax.plot(*enu_frames[sel][0, :2], "go", label="first frame with GPS")
    ax.plot(*enu_frames[sel][-1, :2], "rs", label="last frame with GPS")
    ax.set_xlabel("East [m]")
    ax.set_ylabel("North [m]")
    ax.set_aspect("equal")
    ax.grid(True)
    ax.legend(fontsize=8)
    ax.set_title(f"{take}: GPS in local East-North metres (origin: first fix used)")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def process_take(take, traj):
    name = take["name"]
    seq_dir = REPO_ROOT / traj["frames_dir"] / name
    out_dir = REPO_ROOT / traj["sync_dir"] / name
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {name}")

    # 1-2. Video start in UTC, from the SRT, cross-checked with the MP4 metadata.
    srt = parse_srt(REPO_ROOT / take["srt"])
    start_utc, srt_spread = video_start_from_srt(srt, traj["utc_offset_h"])
    start_mp4 = video_start_from_mp4(REPO_ROOT / take["video"])
    diff_mp4 = (start_utc - start_mp4).total_seconds()
    print(f"video start (UTC) from SRT: {start_utc.isoformat(timespec='milliseconds')}  "
          f"(spread over {len(srt) - 1} entries {srt_spread * 1e3:.0f} ms)")
    print(f"video start (UTC) from MP4 creation_time - duration: {start_mp4.isoformat(timespec='milliseconds')}  "
          f"(SRT - MP4 = {diff_mp4:+.3f} s)")
    if abs(diff_mp4) > 2:
        raise RuntimeError("SRT and MP4 disagree by more than 2 s: check utc_offset_h and the phone clock")

    # 3. GPX fixes around the video, on the video time axis.
    rows, t_frames = load_frames(seq_dir / "frames.csv")
    gpx_t, lat, lon, ele = parse_gpx(REPO_ROOT / take["gpx"])
    # The key line of the synchronisation: fix time (UTC) minus video start (UTC) = time on the video's clock.
    t_gpx = np.array([(t - start_utc).total_seconds() for t in gpx_t])
    keep = (t_gpx >= t_frames[0] - traj["gps_margin_s"]) & (t_gpx <= t_frames[-1] + traj["gps_margin_s"])
    t_fix, lat, lon, ele = t_gpx[keep], lat[keep], lon[keep], ele[keep]
    # Put the fixes in time order; the interpolation needs that.
    order = np.argsort(t_fix)
    t_fix, lat, lon, ele = t_fix[order], lat[order], lon[order], ele[order]
    if len(t_fix) < 2 or np.any(np.diff(t_fix) <= 0):
        raise RuntimeError("fewer than 2 GPX fixes around the video, or repeated fix times")
    print(f"GPX fixes used: {len(t_fix)}, t = {t_fix[0]:.2f} to {t_fix[-1]:.2f} s, "
          f"interval median {np.median(np.diff(t_fix)):.2f} s, max {np.diff(t_fix).max():.2f} s, "
          f"repeated positions {count_repeats(lat, lon)}")
    srt_lat = np.array([e["lat"] for e in srt if e["lat"] is not None])
    srt_lon = np.array([e["lon"] for e in srt if e["lat"] is not None])
    print(f"SRT entries: {len(srt)}, with position {len(srt_lat)}, repeated positions {count_repeats(srt_lat, srt_lon)}")

    # 4. Local metric frame and interpolation at the frame times.
    # The first fix used becomes the origin (0, 0, 0) of the local East-North-Up frame.
    origin = (lat[0], lon[0], ele[0])
    enu_fix = np.column_stack(pm.geodetic2enu(lat, lon, ele, *origin))
    # Check pymap3d against the hand calculation through ECEF on the fix farthest from the origin.
    far = int(np.argmax(np.hypot(enu_fix[:, 0], enu_fix[:, 1])))
    enu_check = enu_by_hand(lat[far], lon[far], ele[far], *origin)
    check_diff = float(np.abs(enu_check - enu_fix[far]).max())
    print(f"ENU check on fix {far}: pymap3d {np.round(enu_fix[far], 4)} m, by hand {np.round(enu_check, 4)} m, "
          f"max difference {check_diff * 1e3:.3f} mm")
    enu_frames = interpolate_at(t_frames, t_fix, enu_fix, traj["max_gap_s"])
    has_gps = ~np.isnan(enu_frames[:, 0])
    # "measured": a fix lies within half a frame interval of the frame time.
    half_dt = np.median(np.diff(t_frames)) / 2
    nearest = np.abs(t_frames[:, None] - t_fix[None, :]).min(axis=1)
    flags = np.where(~has_gps, "none", np.where(nearest <= half_dt, "measured", "interpolated"))
    # The interpolated metres converted back to latitude and longitude, for the CSV file.
    geo = np.full((len(t_frames), 3), np.nan)
    geo[has_gps] = np.column_stack(pm.enu2geodetic(*enu_frames[has_gps].T, *origin))
    counts = {f: int((flags == f).sum()) for f in ("measured", "interpolated", "none")}
    print(f"frames: {len(t_frames)}, measured {counts['measured']}, interpolated {counts['interpolated']}, "
          f"no GPS {counts['none']}")

    # Cross-check: SRT positions against the GPX track interpolated at the SRT entry times.
    t_srt = np.array([e["from_s"] for e in srt if e["lat"] is not None])
    alt_srt = np.array([e["alt"] if e["alt"] is not None else origin[2] for e in srt if e["lat"] is not None])
    enu_srt = np.column_stack(pm.geodetic2enu(srt_lat, srt_lon, alt_srt, *origin))
    gpx_at_srt = interpolate_at(t_srt, t_fix, enu_fix, traj["max_gap_s"])
    # Horizontal distance between the two sources at the same instants.
    d = np.hypot(*(enu_srt[:, :2] - gpx_at_srt[:, :2]).T)
    d = d[~np.isnan(d)]
    print(f"SRT vs GPX horizontal distance: median {np.median(d):.2f} m, 90th percentile "
          f"{np.percentile(d, 90):.2f} m, max {d.max():.2f} m ({len(d)} entries)")

    # 5. Outputs.
    with open(seq_dir / "frame_gps.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["frame_index", "t_s", "t_ns", "image_file", "gps_flag", "lat", "lon", "alt_m",
                    "e_m", "n_m", "u_m"])
        for r, flag, g, p in zip(rows, flags, geo, enu_frames):
            vals = [""] * 6 if flag == "none" else [f"{g[0]:.8f}", f"{g[1]:.8f}", f"{g[2]:.2f}",
                                                    f"{p[0]:.3f}", f"{p[1]:.3f}", f"{p[2]:.3f}"]
            w.writerow([r["frame_index"], r["t_s"], r["t_ns"], r["image_file"], flag] + vals)
    info = {"video_start_utc": start_utc.isoformat(timespec="milliseconds"),
            "video_start_utc_mp4": start_mp4.isoformat(timespec="milliseconds"),
            "srt_minus_mp4_s": diff_mp4, "srt_start_spread_s": srt_spread,
            "utc_offset_h": traj["utc_offset_h"], "enu_origin_lat_lon_ele": list(map(float, origin)),
            "enu_check": {"fix": far, "pymap3d_m": enu_fix[far].tolist(), "by_hand_m": enu_check.tolist(),
                          "max_difference_m": check_diff},
            "gpx_fixes_used": len(t_fix), "gpx_first_last_t_s": [float(t_fix[0]), float(t_fix[-1])],
            "gpx_interval_median_s": float(np.median(np.diff(t_fix))),
            "gpx_repeated_positions": count_repeats(lat, lon),
            "srt_entries": len(srt), "srt_repeated_positions": count_repeats(srt_lat, srt_lon),
            "frames": len(t_frames), "frames_by_flag": counts,
            "srt_vs_gpx_m": {"median": float(np.median(d)), "p90": float(np.percentile(d, 90)), "max": float(d.max())}}
    (out_dir / "sync_info.json").write_text(json.dumps(info, indent=2))
    plot_timeline(out_dir / "sync_timeline.png", name, t_frames, flags, t_fix, t_srt)
    plot_track(out_dir / "gps_track.png", name, enu_fix, enu_srt, enu_frames, flags)
    print(f"written: {(seq_dir / 'frame_gps.csv').relative_to(REPO_ROOT)}, {out_dir.relative_to(REPO_ROOT)}/")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=REPO_ROOT / "config.yaml")
    parser.add_argument("--take", help="process only this take (default: all)")
    args = parser.parse_args()
    traj = yaml.safe_load(open(args.config))["trajectory"]
    # All takes of config.yaml, or only the one named with --take.
    takes = [t for t in traj["takes"] if args.take in (None, t["name"])]
    if not takes:
        raise SystemExit(f"no take named {args.take} in config.yaml")
    for take in takes:
        process_take(take, traj)


if __name__ == "__main__":
    main()
