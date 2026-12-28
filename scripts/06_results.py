#!/usr/bin/env python3
"""Step 06: report figures, metrics and the drift analysis.

For each take under `trajectory.takes`, from the outputs of steps 03 to 05:
  1. metrics of every ORB-SLAM3 run: frames tracked, scale, position error
     (ATE, 3D and horizontal), path length of both trajectories, and the error
     split into along-track, cross-track and vertical parts (METHOD.md 7.2).
  2. drift analysis: align on the first part of the walk only, with the same
     umeyama() as step 05, then measure the error on the whole walk; and the
     scale fitted separately in short windows along the walk (METHOD.md 7.3).
  3. figures of the run with the median ATE RMSE, as PNG and PDF, in
     <report.results_dir>/<take>/:
       fig1_overlay   top-down East-North view of GPS and aligned ORB-SLAM3
       fig2_error     position error against time
       fig3_raw_slam  ORB-SLAM3 before alignment, next to GPS
       fig4_drift     aligned on the first part only vs on the whole walk
       fig5_map       figure 1 on a map background (report.map, downloads tiles)
     and, for step 07: drift_track.csv (every trajectory of that run, per
     frame) and basemap.png / basemap.json (the map, already in metres).
  4. <report.metrics_json>: the numbers of every take processed so far. The
     Markdown table printed at the end goes into README.md.

Run from the repository root, inside the project .venv, after step 05:
    python scripts/06_results.py [--config config.yaml] [--take test01]
"""
import argparse
import csv
import importlib
import json

import matplotlib
matplotlib.use("Agg")                    # write files only, no window
import matplotlib.pyplot as plt
import numpy as np
import yaml

# Step 05's file name starts with a digit, which an import statement cannot
# spell; import_module can. Reusing its umeyama(), load_slam() and
# error_stats() keeps the alignment maths in one place.
align = importlib.import_module("05_align_trajectory")
REPO_ROOT = align.REPO_ROOT
COLOURS = ["tab:orange", "tab:red", "tab:purple", "tab:brown"]   # one per drift fraction


def rms(v):
    return float(np.sqrt(np.nanmean(v ** 2)))


def rotation_angle_deg(rot):
    """Angle of a rotation matrix: trace(R) = 1 + 2 cos(angle)."""
    return float(np.degrees(np.arccos(np.clip((np.trace(rot) - 1) / 2, -1, 1))))


def load_run(run_dir):
    """One run aligned by step 05: its summary, frame times [s], SLAM positions [SLAM units],
    GPS positions and aligned SLAM positions [ENU m], one row per paired frame."""
    info = json.loads((run_dir / "alignment.json").read_text())
    slam = np.loadtxt(run_dir / "slam_tum.txt")            # t x y z qx qy qz qw
    gps = np.loadtxt(run_dir / "gps_tum.txt")              # t E N U (quaternion unused)
    if not np.array_equal(slam[:, 0], gps[:, 0]):
        raise ValueError(f"{run_dir}: SLAM and GPS rows are not paired")
    t, x, y = slam[:, 0], slam[:, 1:4], gps[:, 1:4]
    # The transform that step 05 estimated; applying it again gives the aligned positions.
    scale, rot, trans = info["scale_m_per_slam_unit"], np.array(info["R"]), np.array(info["t_m"])
    return {"name": run_dir.name, "info": info, "t": t, "x": x, "y": y, "rot": rot,
            "aligned": scale * x @ rot.T + trans}          # s R x_i + t, as in step 05


def path_length(p):
    """Length of a polyline in the East-North plane [m]."""
    # The step from each point to the next (East and North only), its length, and the sum of all steps.
    return float(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1).sum())


def walking_direction(t, y, baseline_s, min_speed):
    """Unit walking direction (East, North) from the GPS track, by a central difference over
    +-baseline_s. NaN where slower than min_speed: someone standing still has no direction."""
    # Index of the frame about baseline_s before (i_a) and after (i_b) each frame, kept inside the array.
    i_a = np.searchsorted(t, t - baseline_s).clip(0, len(t) - 1)
    i_b = np.searchsorted(t, t + baseline_s).clip(0, len(t) - 1)
    # Velocity = displacement over time. Its length is the speed; divided by the speed it is the direction.
    vel = (y[i_b, :2] - y[i_a, :2]) / (t[i_b] - t[i_a])[:, None]
    speed = np.linalg.norm(vel, axis=1)
    u = vel / np.maximum(speed, 1e-9)[:, None]
    u[speed < min_speed] = np.nan
    return u


def split_error(run, cfg):
    """Error e = aligned SLAM - GPS of every frame, split into three perpendicular parts [m]:
    along-track (+ = SLAM ahead of GPS), cross-track (+ = SLAM right of GPS) and vertical."""
    u = walking_direction(run["t"], run["y"], cfg["velocity_baseline_s"], cfg["min_speed_mps"])
    e = run["aligned"] - run["y"]
    # Dot product with the walking direction, then with the direction to the right of it.
    along = e[:, 0] * u[:, 0] + e[:, 1] * u[:, 1]
    cross = e[:, 0] * u[:, 1] - e[:, 1] * u[:, 0]          # right-hand normal of (uE, uN) is (uN, -uE)
    return along, cross, e[:, 2]


def align_on_first_part(run, fraction):
    """Align on the frames of the first `fraction` of the tracked time span only, then apply
    that transform to the whole walk. Returns the aligned positions, the 3D error and a summary."""
    t, x, y = run["t"], run["x"], run["y"]
    # True for the frames in the first part of the tracked time.
    inside = t <= t[0] + fraction * (t[-1] - t[0])
    # The transform is estimated from those frames only ...
    scale, rot, trans = align.umeyama(x[inside], y[inside])
    # ... but applied to every frame of the walk.
    aligned = scale * x @ rot.T + trans
    err = np.linalg.norm(aligned - y, axis=1)
    err_h = np.linalg.norm(aligned[:, :2] - y[:, :2], axis=1)
    # Conditioning (METHOD.md 1.5): singular values of Sigma_xy over the frames used.
    # d2/d1 near 0 = the points used lie on a line, the rotation about it is free.
    xc, yc = x[inside] - x[inside].mean(axis=0), y[inside] - y[inside].mean(axis=0)
    d = np.linalg.svd(yc.T @ xc / inside.sum(), compute_uv=False)
    after = ~inside
    summary = {"fraction": fraction, "t_end_s": float(t[inside][-1]), "pairs_used": int(inside.sum()),
               "d2_over_d1": float(d[1] / d[0]), "scale_m_per_slam_unit": float(scale),
               "rotation_vs_whole_walk_deg": rotation_angle_deg(rot @ run["rot"].T),
               "error_3d_all_frames_m": align.error_stats(err),     # = evo_ape --n_to_align pairs_used
               "error_3d_inside_m": align.error_stats(err[inside]),
               "error_3d_after_m": align.error_stats(err[after]) if after.any() else None,
               "error_horizontal_after_m": align.error_stats(err_h[after]) if after.any() else None,
               "error_3d_at_last_frame_m": float(err[-1]),
               "aligned_height_range_m": [float(aligned[:, 2].min()), float(aligned[:, 2].max())]}
    return {"aligned": aligned, "err": err, "err_h": err_h, "summary": summary}


def local_scale(run, window_s):
    """Scale fitted separately in consecutive windows of window_s seconds (METHOD.md 7.3).
    A window covering less than half its length (the last one) is skipped."""
    t, x, y = run["t"], run["x"], run["y"]
    out = []
    # A window starts every window_s seconds; m marks the frames inside the current window.
    for t0 in np.arange(t[0], t[-1], window_s):
        m = (t >= t0) & (t < t0 + window_s)
        if m.sum() > 2 and t[m][-1] - t[m][0] >= window_s / 2:
            out.append({"t_start_s": float(t0), "t_end_s": float(t[m][-1]),
                        "scale_m_per_slam_unit": float(align.umeyama(x[m], y[m])[0])})
    return out


def analyse_run(run, n_frames, n_tracked, cfg):
    """All numbers of one run; stores the drift alignments on `run` for the figures."""
    # Error of every frame after the whole-walk alignment: in 3D, and in the East-North plane only.
    err_3d = np.linalg.norm(run["aligned"] - run["y"], axis=1)
    err_h = np.linalg.norm(run["aligned"][:, :2] - run["y"][:, :2], axis=1)
    along, cross, vertical = split_error(run, cfg)
    run["drift"] = [align_on_first_part(run, f) for f in cfg["drift_fractions"]]
    run["local_scale"] = local_scale(run, cfg["local_scale_window_s"])
    return {"frames_total": n_frames, "frames_tracked": n_tracked,
            "pct_tracked": round(100 * n_tracked / n_frames, 2),
            "pairs": len(run["t"]), "t_first_last_s": [float(run["t"][0]), float(run["t"][-1])],
            "scale_m_per_slam_unit": run["info"]["scale_m_per_slam_unit"],
            "ate_3d_m": align.error_stats(err_3d), "error_horizontal_m": align.error_stats(err_h),
            "error_parts_rms_m": {"along_track": rms(along), "cross_track": rms(cross), "vertical": rms(vertical)},
            "path_length_horizontal_m": {"gps": path_length(run["y"]), "slam_aligned": path_length(run["aligned"])},
            "drift": [d["summary"] for d in run["drift"]],
            "local_scale": run["local_scale"]}


def write_drift_track(path, run):
    """Per frame of one run: GPS, SLAM aligned on the whole walk and on each first part, and the
    3D errors [m]. Step 07 draws the drift video from it."""
    names = ["gps_e_m", "gps_n_m", "whole_e_m", "whole_n_m", "whole_u_m", "whole_err_m"]
    columns = [run["y"][:, 0], run["y"][:, 1], *run["aligned"].T,
               np.linalg.norm(run["aligned"] - run["y"], axis=1)]
    # Four more columns for each first-part alignment (first50, first30).
    for d in run["drift"]:
        tag = f"first{100 * d['summary']['fraction']:.0f}"
        names += [f"{tag}_e_m", f"{tag}_n_m", f"{tag}_u_m", f"{tag}_err_m"]
        columns += [*d["aligned"].T, d["err"]]
    t_ns = np.round(run["t"] * 1e9).astype(np.int64)      # the frame's file name in step 03
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t_ns", "t_s"] + names)
        for i in range(len(t_ns)):
            w.writerow([t_ns[i], f"{run['t'][i]:.9f}"] + [f"{c[i]:.4f}" for c in columns])


def local_plane(lat0, lon0):
    """Transverse Mercator projection centred on the ENU origin (scale 1 there). Over a few hundred
    metres its (x, y) are the (East, North) of our ENU frame; fetch_basemap() checks this."""
    return f"+proj=tmerc +lat_0={lat0} +lon_0={lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m +no_defs"


def fetch_basemap(out_dir, origin, y, cfg):
    """Download map tiles around the GPS track, warp them from Web Mercator into the local plane
    (= ENU metres) and save them as basemap.png and basemap.json. Returns (image, info)."""
    import contextily as ctx                               # only the map needs these libraries
    import pymap3d
    import rasterio.warp
    import xyzservices.providers as xyz
    # The area to show: the GPS track plus a margin in metres, then its four corners in degrees.
    lat0, lon0, h0 = origin
    m = cfg["margin_m"]
    e_lim = [y[:, 0].min() - m, y[:, 0].max() + m]
    n_lim = [y[:, 1].min() - m, y[:, 1].max() + m]
    lat, lon, _ = pymap3d.enu2geodetic(np.repeat(e_lim, 2), np.tile(n_lim, 2), 0.0, lat0, lon0, h0)
    # Download the tiles that cover the area. They arrive in the Web Mercator projection.
    provider = xyz.query_name(cfg["provider"])
    img, ext = ctx.bounds2img(lon.min(), lat.min(), lon.max(), lat.max(), zoom=cfg["zoom"], source=provider,
                              ll=True, headers={"user-agent": cfg["user_agent"]})   # extent in Web Mercator
    # Resample the picture into our local plane, where one unit is one metre to the East or North.
    img, ext = ctx.warp_tiles(img, ext, t_crs=local_plane(lat0, lon0))
    # Check the claim "local plane = ENU" on the GPS point farthest from the origin.
    i = int(np.argmax(np.linalg.norm(y[:, :2], axis=1)))
    lat_i, lon_i, _ = pymap3d.enu2geodetic(y[i, 0], y[i, 1], 0.0, lat0, lon0, h0)
    px, py = rasterio.warp.transform("EPSG:4326", local_plane(lat0, lon0), [lon_i], [lat_i])
    info = {"provider": provider.name, "attribution": provider.get("attribution", ""), "zoom": cfg["zoom"],
            "extent_m": [float(v) for v in ext],            # left, right, bottom, top, as imshow wants
            "view_m": e_lim + n_lim,                        # the part to show: track plus margin
            "plane_vs_enu_check": {"enu_m": [float(y[i, 0]), float(y[i, 1])],
                                   "plane_m": [float(px[0]), float(py[0])],
                                   "difference_m": float(np.hypot(px[0] - y[i, 0], py[0] - y[i, 1]))}}
    plt.imsave(out_dir / "basemap.png", img)
    (out_dir / "basemap.json").write_text(json.dumps(info, indent=2))
    return img, info


def gps_fix_mask(frame_gps_csv, t):
    """True for the frames that coincide with a GPS fix (gps_flag 'measured' in step 04)."""
    with open(frame_gps_csv) as fh:
        fix_ns = [int(r["t_ns"]) for r in csv.DictReader(fh) if r["gps_flag"] == "measured"]
    return np.isin(np.round(t * 1e9).astype(np.int64), fix_ns)


def save(fig, stem):
    # Every figure is saved twice: PNG for the screen, PDF for print.
    fig.tight_layout()
    fig.savefig(stem.with_suffix(".png"), dpi=150)
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)


def mark_start_end(ax, p, colour):
    # A circle at the first point, a square at the last.
    ax.plot(p[0, 0], p[0, 1], "o", color=colour, ms=9, mfc="none", mew=2, zorder=5)
    ax.plot(p[-1, 0], p[-1, 1], "s", color=colour, ms=9, mfc="none", mew=2, zorder=5)


def start_end_legend(ax):
    # Empty plots: they draw nothing, but they put the two symbols into the legend.
    ax.plot([], [], "o", color="0.3", mfc="none", mew=2, label="start")
    ax.plot([], [], "s", color="0.3", mfc="none", mew=2, label="end")


def fig_overlay(stem, take, run, fix_mask):
    """Figure 1: GPS and aligned ORB-SLAM3 seen from above, with the error at every GPS fix."""
    y, a, m = run["y"], run["aligned"], run["metrics"]
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    for i in np.flatnonzero(fix_mask):                     # grey segment: GPS fix to SLAM, same frame
        ax.plot([y[i, 0], a[i, 0]], [y[i, 1], a[i, 1]], color="0.55", lw=0.8, zorder=1)
    # GPS as a thick grey line with its fixes as dots, ORB-SLAM3 as a thin blue line on top.
    ax.plot(y[:, 0], y[:, 1], color="k", lw=2.5, alpha=0.45, label="GPS, interpolated to every frame")
    ax.plot(y[fix_mask, 0], y[fix_mask, 1], "k.", ms=6, label="GPS fixes (grey: error at the fix)")
    ax.plot(a[:, 0], a[:, 1], color="tab:blue", lw=1.3, label="ORB-SLAM3, aligned")
    mark_start_end(ax, y, "k")
    mark_start_end(ax, a, "tab:blue")
    start_end_legend(ax)
    ax.set_xlabel("East [m]")
    ax.set_ylabel("North [m]")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.4)
    ax.legend(fontsize=8, loc="best")
    ax.set_title(f"{take}, {run['name']}: ORB-SLAM3 aligned to GPS on the whole walk\n"
                 f"s = {m['scale_m_per_slam_unit']:.2f} m per SLAM unit, ATE RMSE = {m['ate_3d_m']['rmse']:.2f} m",
                 fontsize=10)
    save(fig, stem)


def fig_error(stem, take, runs, rep, cfg):
    """Figure 2: position error against time, every run, and its three parts for the shown run."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7.5), sharex=True)
    # Top panel: the error of every run. The run shown in the other figures is drawn thick and black.
    for run in runs:
        err = np.linalg.norm(run["aligned"] - run["y"], axis=1)
        if run is rep:
            ax1.plot(run["t"], err, color="k", lw=1.6, label=f"{run['name']} (shown in the other figures): "
                                                             f"RMSE {rms(err):.2f} m")
        else:
            ax1.plot(run["t"], err, lw=0.8, alpha=0.6, label=f"{run['name']}: RMSE {rms(err):.2f} m")
    ax1.set_ylabel("position error [m]")
    ax1.set_ylim(bottom=0)
    ax1.grid(True, alpha=0.4)
    ax1.legend(fontsize=8)
    ax1.set_title(f"{take}: distance between aligned ORB-SLAM3 and GPS, same frame (alignment on the whole walk)",
                  fontsize=10)
    # Bottom panel: the error of the shown run, split into its three perpendicular parts.
    along, cross, vertical = split_error(rep, cfg)
    ax2.plot(rep["t"], along, lw=1, label="along-track (+ = SLAM ahead of GPS)")
    ax2.plot(rep["t"], cross, lw=1, label="cross-track (+ = SLAM to the right of GPS)")
    ax2.plot(rep["t"], vertical, lw=1, label="vertical (SLAM height; GPS height set to 0)")
    ax2.axhline(0, color="k", lw=0.6)
    ax2.set_xlabel("time since video start [s]")
    ax2.set_ylabel("error part [m]")
    ax2.grid(True, alpha=0.4)
    ax2.legend(fontsize=8)
    ax2.set_title(f"{rep['name']}: the same error split along and across the walking direction", fontsize=10)
    save(fig, stem)


def fig_raw(stem, take, run_name, t_slam, p_slam, y):
    """Figure 3: the trajectory as ORB-SLAM3 saved it (own axes, own unit) next to GPS in metres."""
    order = np.argsort(np.ptp(p_slam, axis=0))[::-1]      # SLAM axes, largest spread first
    # a, b: the two SLAM axes along which the walk extends most. c: the remaining axis.
    a, b, c = order
    names = "xyz"
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 5.5), gridspec_kw={"width_ratios": [1, 1.1, 1]})
    # (a) the trajectory as saved, in its two main axes.
    ax1.plot(p_slam[:, a], p_slam[:, b], color="tab:blue", lw=1.3)
    mark_start_end(ax1, p_slam[:, [a, b]], "tab:blue")
    start_end_legend(ax1)
    ax1.set_xlabel(f"SLAM {names[a]} [SLAM units]")
    ax1.set_ylabel(f"SLAM {names[b]} [SLAM units]")
    ax1.set_aspect("equal")
    ax1.grid(True, alpha=0.4)
    ax1.legend(fontsize=8)
    ax1.set_title(f"(a) ORB-SLAM3 {run_name} as saved: the two axes\nwith the largest spread", fontsize=10)
    half = np.ptp(p_slam[:, a]) / 2                        # same scale as (a), to show how small it is
    mid = (p_slam[:, c].max() + p_slam[:, c].min()) / 2
    ax2.plot(t_slam, p_slam[:, c], color="tab:blue", lw=1)
    ax2.set_ylim(mid - half, mid + half)
    ax2.set_xlabel("time since video start [s]")
    ax2.set_ylabel(f"SLAM {names[c]} [SLAM units]")
    ax2.grid(True, alpha=0.4)
    ax2.set_title(f"(b) the third axis, {names[c]}, against time,\nat the same scale as (a)", fontsize=10)
    # (c) GPS in metres, to compare shape, orientation and size.
    ax3.plot(y[:, 0], y[:, 1], color="k", lw=2, alpha=0.6)
    mark_start_end(ax3, y, "k")
    ax3.set_xlabel("East [m]")
    ax3.set_ylabel("North [m]")
    ax3.set_aspect("equal")
    ax3.grid(True, alpha=0.4)
    ax3.set_title("(c) GPS over the same frames:\nEast-North-Up, metres", fontsize=10)
    fig.suptitle(f"{take}: before alignment, ORB-SLAM3 has its own axes (camera at its first keyframe) "
                 "and its own unit (median scene depth at initialisation)", fontsize=11)
    save(fig, stem)


def fig_drift(stem, take, run):
    """Figure 4: alignment on the first part of the walk only, against alignment on the whole walk."""
    t, y, m = run["t"], run["y"], run["metrics"]
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(17, 5.8), gridspec_kw={"width_ratios": [1, 1.25, 1.1]})
    # Panel (a) is the top view, panel (b) the error against time. First the whole-walk alignment, in blue.
    ax1.plot(y[:, 0], y[:, 1], color="k", lw=2.5, alpha=0.45, label="GPS")
    ax1.plot(run["aligned"][:, 0], run["aligned"][:, 1], color="tab:blue", lw=1.2, label="aligned on the whole walk")
    err_whole = np.linalg.norm(run["aligned"] - y, axis=1)
    ax2.plot(t, err_whole, color="tab:blue", lw=1.2, label=f"whole walk: RMSE {rms(err_whole):.2f} m")
    # Then, in one colour per first-part alignment: its track, a cross where its frames end, and its error.
    for k, (d, colour) in enumerate(zip(run["drift"], COLOURS)):
        s, a = d["summary"], d["aligned"]
        tag = f"first {100 * s['fraction']:.0f} % (to {s['t_end_s']:.1f} s){', headline' if k == 0 else ''}"
        i_end = s["pairs_used"] - 1
        ax1.plot(a[:, 0], a[:, 1], color=colour, lw=1.2, label=f"aligned on the {tag}")
        ax1.plot(a[i_end, 0], a[i_end, 1], "x", color=colour, ms=10, mew=2.5, zorder=6)
        ax2.plot(t, d["err"], color=colour, lw=1.2,
                 label=f"{tag}: 3D RMSE after {s['error_3d_after_m']['rmse']:.2f} m, d2/d1 = {s['d2_over_d1']:.4f}")
        # Horizontal part only: the gap to the 3D curve is height error, invisible in (a)
        ax2.plot(t, d["err_h"], color=colour, lw=1, ls=":")
        ax2.axvline(s["t_end_s"], color=colour, ls="--", lw=1)
    ax2.plot([], [], color="0.3", lw=1, ls=":", label="dotted: horizontal part of the same error")
    mark_start_end(ax1, y, "k")
    ax1.set_xlabel("East [m]")
    ax1.set_ylabel("North [m]")
    ax1.set_aspect("equal")
    ax1.grid(True, alpha=0.4)
    ax1.legend(fontsize=7.5, loc="best")
    ax1.set_title("(a) top-down; x = end of the frames used", fontsize=10)
    ax2.set_xlabel("time since video start [s]")
    ax2.set_ylabel("position error [m]")
    ax2.set_ylim(bottom=0)
    ax2.grid(True, alpha=0.4)
    ax2.legend(fontsize=7.5, loc="upper left")
    ax2.set_title("(b) 3D position error; dashed = end of the frames used", fontsize=10)
    # Panel (c): the scale of each 10 s window as a short green bar, and the scale of each alignment as a horizontal line.
    for w in run["local_scale"]:
        ax3.plot([w["t_start_s"], w["t_end_s"]], [w["scale_m_per_slam_unit"]] * 2, color="tab:green", lw=2.5)
    ax3.plot([], [], color="tab:green", lw=2.5, label="fitted on each window alone")
    ax3.axhline(m["scale_m_per_slam_unit"], color="tab:blue", lw=1.2, label="fitted on the whole walk")
    for d, colour in zip(run["drift"], COLOURS):
        ax3.axhline(d["summary"]["scale_m_per_slam_unit"], color=colour, ls="--", lw=1.2,
                    label=f"fitted on the first {100 * d['summary']['fraction']:.0f} %")
    ax3.set_xlabel("time since video start [s]")
    ax3.set_ylabel("scale s [m per SLAM unit]")
    ax3.grid(True, alpha=0.4)
    ax3.legend(fontsize=7.5)
    ax3.set_title("(c) scale along the walk (scale drift)", fontsize=10)
    fig.suptitle(f"{take}, {run['name']}: how the error grows when only the first part of the walk is aligned",
                 fontsize=11)
    save(fig, stem)


def fig_map(stem, take, run, img, info, fix_mask):
    """Figure 5: figure 1 drawn on the map background, in the same East-North metres."""
    y, a = run["y"], run["aligned"]
    fig, ax = plt.subplots(figsize=(8, 8))
    # extent tells Matplotlib which East and North values the edges of the picture have, so that
    # the tracks land on the right streets.
    ax.imshow(img, extent=info["extent_m"], zorder=0)
    ax.plot(y[:, 0], y[:, 1], color="k", lw=3, alpha=0.6, label="GPS")
    ax.plot(y[fix_mask, 0], y[fix_mask, 1], "k.", ms=6, label="GPS fixes")
    ax.plot(a[:, 0], a[:, 1], color="tab:blue", lw=1.6, label="ORB-SLAM3, aligned on the whole walk")
    mark_start_end(ax, y, "k")
    mark_start_end(ax, a, "tab:blue")
    start_end_legend(ax)
    ax.set_xlim(info["view_m"][:2])
    ax.set_ylim(info["view_m"][2:])
    ax.set_xlabel("East [m]")
    ax.set_ylabel("North [m]")
    ax.set_aspect("equal")
    ax.legend(fontsize=8, loc="best")
    ax.text(0.99, 0.01, f"Map: {info['attribution']}", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=7, bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none"})
    ax.set_title(f"{take}, {run['name']}: GPS and aligned ORB-SLAM3 on the map\n"
                 "(the map itself has its own position error)", fontsize=10)
    save(fig, stem)


def markdown_table(take, runs, rep):
    # One table row per run, in the Markdown format of README.md.
    lines = []
    for run in runs:
        m = run["metrics"]
        e, p = m["ate_3d_m"], m["path_length_horizontal_m"]
        lines.append(f"| {take} | {run['name']}{' *' if run is rep else ''} | {m['frames_tracked']}/{m['frames_total']} "
                     f"({m['pct_tracked']:.1f} %) | {m['scale_m_per_slam_unit']:.2f} | {e['rmse']:.2f} | "
                     f"{e['mean']:.2f} | {e['median']:.2f} | {e['max']:.2f} | {p['gps']:.1f} | {p['slam_aligned']:.1f} |")
    return lines


def process_take(take, config):
    name, cfg = take["name"], config["report"]
    seq_dir = REPO_ROOT / config["trajectory"]["frames_dir"] / name
    slam_root = REPO_ROOT / config["orbslam3"]["results_dir"] / name
    align_root = REPO_ROOT / config["alignment"]["results_dir"] / name
    out_dir = REPO_ROOT / cfg["results_dir"] / name
    out_dir.mkdir(parents=True, exist_ok=True)
    n_frames = len((seq_dir / "times.txt").read_text().split())

    # Load every aligned run of this take and compute its numbers.
    runs = [load_run(d) for d in sorted(align_root.glob("run*")) if (d / "alignment.json").exists()]
    if not runs:
        raise SystemExit(f"{name}: no aligned runs in {align_root}, run step 05 first")
    for run in runs:
        n_tracked = len(align.load_slam(slam_root / run["name"] / "CameraTrajectory.txt")[0])
        run["metrics"] = analyse_run(run, n_frames, n_tracked, cfg)
    # The figures show one run: the one with the median ATE RMSE, neither the best nor the worst.
    rep = sorted(runs, key=lambda r: r["metrics"]["ate_3d_m"]["rmse"])[len(runs) // 2]

    print(f"\n=== {name}: {len(runs)} runs, figures from {rep['name']} (median ATE RMSE)")
    print("run    tracked  scale   ATE RMSE  median  max    | along  cross  vert (RMS) | path GPS  path SLAM")
    for run in runs:
        m = run["metrics"]
        e, parts, p = m["ate_3d_m"], m["error_parts_rms_m"], m["path_length_horizontal_m"]
        print(f"{run['name']:5}  {m['pct_tracked']:5.1f} %  {m['scale_m_per_slam_unit']:5.3f}  {e['rmse']:7.3f}  "
              f"{e['median']:6.3f}  {e['max']:5.3f}  | {parts['along_track']:5.3f}  {parts['cross_track']:5.3f}  "
              f"{parts['vertical']:5.3f}      | {p['gps']:7.1f}  {p['slam_aligned']:8.1f}")
    print("drift: run  fraction  t_end   d2/d1    scale  rot vs whole  RMSE inside  RMSE after  error at end  height range")
    for run in runs:
        for s in run["metrics"]["drift"]:
            print(f"       {run['name']:4} {100 * s['fraction']:6.0f} %  {s['t_end_s']:5.1f}  {s['d2_over_d1']:7.4f}  "
                  f"{s['scale_m_per_slam_unit']:6.3f}  {s['rotation_vs_whole_walk_deg']:8.1f} deg  "
                  f"{s['error_3d_inside_m']['rmse']:10.3f}  {s['error_3d_after_m']['rmse']:10.3f}  "
                  f"{s['error_3d_at_last_frame_m']:11.3f}  {s['aligned_height_range_m'][0]:+.1f} .. "
                  f"{s['aligned_height_range_m'][1]:+.1f} m")
        print("       local scale " + run["name"] + ": " + ", ".join(
            f"{w['t_start_s']:.0f}-{w['t_end_s']:.0f} s {w['scale_m_per_slam_unit']:.2f}" for w in run["local_scale"]))

    # The figures, all from the representative run.
    fix_mask = gps_fix_mask(seq_dir / "frame_gps.csv", rep["t"])
    t_slam, p_slam = align.load_slam(slam_root / rep["name"] / "CameraTrajectory.txt")[:2]
    fig_overlay(out_dir / "fig1_overlay", name, rep, fix_mask)
    fig_error(out_dir / "fig2_error", name, runs, rep, cfg)
    fig_raw(out_dir / "fig3_raw_slam", name, rep["name"], t_slam / 1e9, p_slam, rep["y"])
    fig_drift(out_dir / "fig4_drift", name, rep)
    write_drift_track(out_dir / "drift_track.csv", rep)
    if cfg["map"]["enabled"]:
        sync_info = json.loads((REPO_ROOT / config["trajectory"]["sync_dir"] / name / "sync_info.json").read_text())
        try:
            img, info = fetch_basemap(out_dir, sync_info["enu_origin_lat_lon_ele"], rep["y"], cfg["map"])
        except Exception as exc:                           # no internet or provider down: report the rest
            print(f"map background skipped: {exc}")
        else:
            print(f"map: {info['provider']}, zoom {info['zoom']}, local plane vs ENU at "
                  f"{info['plane_vs_enu_check']['enu_m']}: {1000 * info['plane_vs_enu_check']['difference_m']:.4f} mm")
            fig_map(out_dir / "fig5_map", name, rep, img, info, fix_mask)

    # Smallest and largest value over the runs: the spread that comes from ORB-SLAM3 not being deterministic.
    scales = [r["metrics"]["scale_m_per_slam_unit"] for r in runs]
    rmses = [r["metrics"]["ate_3d_m"]["rmse"] for r in runs]
    tracked = [r["metrics"]["pct_tracked"] for r in runs]
    result = {"representative_run": rep["name"], "alignment_vertical": config["alignment"]["vertical"],
              "spread_over_runs": {"scale_m_per_slam_unit": [min(scales), max(scales)],
                                   "ate_3d_rmse_m": [min(rmses), max(rmses)],
                                   "pct_tracked": [min(tracked), max(tracked)]},
              "runs": {r["name"]: r["metrics"] for r in runs}}
    print(f"written: {out_dir.relative_to(REPO_ROOT)}/")
    return result, markdown_table(name, runs, rep)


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

    metrics_path = REPO_ROOT / config["report"]["metrics_json"]
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}   # keep other takes
    table = ["| Take | Run | Frames tracked | Scale [m/unit] | ATE RMSE [m] | Mean [m] | Median [m] | Max [m] "
             "| GPS path [m] | SLAM path [m] |", "|---|---|---|---|---|---|---|---|---|---|"]
    for take in takes:
        metrics[take["name"]], lines = process_take(take, config)
        table += lines
    metrics_path.write_text(json.dumps(metrics, indent=2))
    print(f"written: {metrics_path.relative_to(REPO_ROOT)}")
    print("\nTable for README.md (* = run shown in the figures):\n" + "\n".join(table))


if __name__ == "__main__":
    main()
