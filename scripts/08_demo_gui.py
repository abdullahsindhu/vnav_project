#!/usr/bin/env python3
"""Step 08: demonstration window. One button per figure, file and function, and Run / Stop for ORB-SLAM3.

Start it on Windows by double-clicking demo_gui.bat in the repository root.
It only SHOWS what steps 02 to 07 already wrote; it computes no results.

How it works: a small web server on this computer (127.0.0.1, not reachable
from the network) serves scripts/demo_gui.html, and Edge or Chrome opens it as
an app window. The page tells the server when it is closed; the server then
stops any run it started and ends.
Uses only Python's standard library, so it needs no .venv.

  - figures, tables and code are read from this checkout (results/, calib/, scripts/)
  - ORB-SLAM3 runs inside WSL, in the clone WSL_REPO below, with
    scripts/run_orbslam3_viewer.sh. That writes to data/processed/viewer_demo/
    and never touches the measured runs in results/orbslam3/.
"""
import ast
import csv
import json
import mimetypes
import re
import secrets
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

# The repository root: this file is in scripts/, so go two levels up.
ROOT = Path(__file__).resolve().parent.parent
WSL = ["wsl.exe", "-d", "Ubuntu-24.04", "-e", "bash", "-c"]   # -e: no extra shell that would expand $
WSL_REPO = "$HOME/vnav_project"
PID_FILE = "/tmp/vnav_demo_gui.pid"                           # process group of the running job, in WSL
TAKES = {"test03a": "Take 3a (main)", "test03b": "Take 3b", "test01": "Test take 1", "test02": "Test take 2"}
TOKEN = secrets.token_hex(16)                                 # only our own page may start or stop a run
PAGE = {"seen": time.time(), "bye": 0.0}                      # when the page last asked for something / said goodbye


# --------------------------------------------------------------------------- small readers
def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def metrics(take):
    m = load("results/metrics.json").get(take)
    if m is None:
        raise FileNotFoundError(f"no metrics for {take}")
    return m, m["representative_run"], m["runs"][m["representative_run"]]


def main_run(take):
    """The run shown in the figures (median error); run1 for a take without a report."""
    return load("results/metrics.json").get(take, {}).get("representative_run", "run1")


def image(path, title, caption):
    if not (ROOT / path).exists():
        raise FileNotFoundError(path)
    return {"kind": "image", "title": title, "caption": caption, "src": "/file/" + path, "source": path}


def table(title, caption, head, rows, source):
    return {"kind": "table", "title": title, "caption": caption, "head": head, "rows": rows, "source": source}


def code(path, names, title, caption):
    """The named functions of a script, cut out with their real line numbers."""
    text = (ROOT / path).read_text(encoding="utf-8")
    lines, blocks = text.splitlines(), []
    for name in names:
        # ast reads the script as Python and tells us on which lines the function starts and ends.
        node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
        blocks.append({"first": node.lineno, "lines": lines[node.lineno - 1:node.end_lineno]})
    return {"kind": "code", "title": title, "caption": caption, "blocks": blocks, "source": path}


# --------------------------------------------------------------------------- views: results
def fig(name, title, caption):
    """A report figure of step 06; caption(m) gets the metrics of the run in the figure."""
    def view(take):
        _, run, m = metrics(take)
        return image(f"results/report/{take}/{name}.png", title, caption(m) + f" Shown: {run}.")
    return view


def drift_caption(m):
    d = m["drift"][0]
    s = [w["scale_m_per_slam_unit"] for w in m["local_scale"]]
    return (f"Fitted on the first {100 * d['fraction']:.0f} % only, the error grows to "
            f"{d['error_3d_at_last_frame_m']:.1f} m at the end. The scale on 10 s windows runs from "
            f"{min(s):.2f} to {max(s):.2f} m per unit.")


def view_video(take):
    path = f"results/report/{take}/drift_video.mp4"
    if not (ROOT / path).exists():
        raise FileNotFoundError(path)
    return {"kind": "video", "title": "Drift video", "src": "/file/" + path, "source": path,
            "caption": "ORB-SLAM3 is aligned on the first half only. After the red cross nothing ties it to GPS."}


def view_numbers(take):
    m, rep, _ = metrics(take)
    rows = []
    for name, r in m["runs"].items():
        e, p = r["ate_3d_m"], r["path_length_horizontal_m"]
        rows.append([name + (" *" if name == rep else ""), f"{r['frames_tracked']} / {r['frames_total']} ({r['pct_tracked']:.1f} %)",
                     f"{r['scale_m_per_slam_unit']:.2f}", f"{e['rmse']:.2f}", f"{e['median']:.2f}", f"{e['max']:.2f}",
                     f"{p['gps']:.1f}", f"{p['slam_aligned']:.1f}"])
    return table("Numbers of all runs", "ATE is the distance between aligned SLAM and GPS for the same frame. * = run in the figures.",
                 ["Run", "Frames tracked", "Scale [m/unit]", "ATE RMSE [m]", "Median [m]", "Max [m]", "GPS path [m]", "SLAM path [m]"],
                 rows, "results/metrics.json")


# --------------------------------------------------------------------------- views: data
def view_pose(take):
    path = f"results/orbslam3/{take}/{main_run(take)}/CameraTrajectory.txt"
    lines = (ROOT / path).read_text().splitlines()
    # Too many lines for one screen: show about 14 of them, evenly spread over the file.
    step = max(1, len(lines) // 14)
    rows = []
    for i in range(0, len(lines), step):
        v = lines[i].split()
        rows.append([str(i + 1), str(int(float(v[0])))] + [f"{float(x):.5f}" for x in v[1:]])
    return table("Pose file from ORB-SLAM3", f"6-DoF camera pose (Twc) of every tracked frame: {len(lines)} lines, every {step}th shown. "
                 "Position in SLAM units, orientation as a quaternion.",
                 ["Line", "time [ns]", "x", "y", "z", "qx", "qy", "qz", "qw"], rows, path)


def view_pairs(take):
    path = f"results/alignment/{take}/{main_run(take)}/aligned.csv"
    with open(ROOT / path) as fh:
        data = list(csv.DictReader(fh))
    step = max(1, len(data) // 14)
    rows = [[f"{float(r['t_s']):.3f}"] + [f"{float(r[k]):.2f}" for k in ("gps_e_m", "gps_n_m", "slam_e_m", "slam_n_m", "err_3d_m")]
            for r in data[::step]]
    return table("GPS and SLAM position of each frame", f"Both in East-North metres after alignment: {len(data)} frames, every {step}th shown.",
                 ["time [s]", "GPS East", "GPS North", "SLAM East", "SLAM North", "error [m]"], rows, path)


def view_timeline(take):
    s = load(f"results/sync/{take}/sync_info.json")
    f = s["frames_by_flag"]
    return image(f"results/sync/{take}/sync_timeline.png", "Video frames and GPS on one clock",
                 f"{s['frames']} frames: {f['measured']} coincide with a GPS fix, {f['interpolated']} are interpolated, "
                 f"{f['none']} have no position. A fix every {s['gpx_interval_median_s']:.0f} s.")


def view_track(take):
    return image(f"results/sync/{take}/gps_track.png", "GPS track in metres", "Latitude and longitude converted to East-North metres. Origin: the first fix used.")


def view_checks(take):
    s = load(f"results/sync/{take}/sync_info.json")
    a = load(f"results/alignment/{take}/{main_run(take)}/alignment.json")
    e, c = a["evo"], s["enu_check"]
    vec = lambda v: "(" + ", ".join(f"{x:.4f}" for x in v) + ") m"
    rows = [["Video start: subtitle file against MP4 metadata", s["video_start_utc"][11:23], s["video_start_utc_mp4"][11:23], f"{s['srt_minus_mp4_s']:.2f} s"],
            ["GPS to East-North-Up: by hand against pymap3d", vec(c["by_hand_m"]), vec(c["pymap3d_m"]), f"{c['max_difference_m']:.0e} m"],
            ["Alignment scale: our Umeyama against evo", f"{a['scale_m_per_slam_unit']:.6f}", f"{e['scale']:.6f}", f"{abs(a['scale_m_per_slam_unit'] - e['scale']):.0e}"],
            ["ATE RMSE: ours against evo", f"{a['error_3d_m']['rmse']:.6f} m", f"{e['rmse_m']:.6f} m", "below 1e-06 m (evo prints 6 decimals)"]]
    return table("How we checked our own code", "Each step compared with an independent second way.",
                 ["Check", "First", "Second", "Difference"], rows, f"results/sync/{take}/, results/alignment/{take}/")


def view_transform(take):
    path = f"results/alignment/{take}/{main_run(take)}/alignment.json"
    a = load(path)
    f3 = lambda v: "   ".join(f"{x:+.3f}" for x in v)
    rows = [["Scale s", f"{a['scale_m_per_slam_unit']:.3f} m per SLAM unit"]] + \
           [["Rotation R" if i == 0 else "", f3(r)] for i, r in enumerate(a["R"])] + \
           [["Translation t", f3(a["t_m"]) + "   m"],
            ["Camera forward at the start (East, North, Up)", f3(a["slam_axes_in_enu"]["z"])]]
    return table("The transform from SLAM to GPS", "GPS position = s R (SLAM position) + t. One scale, one rotation and one translation for the whole walk.",
                 ["Part", "Value"], rows, path)


def view_tracking(take):
    path = f"results/orbslam3/{take}/summary.txt"
    # Pick the numbers out of each line of summary.txt, which scripts/run_orbslam3.sh wrote.
    pat = re.compile(r"run (\d+): (\d+) of (\d+) frames.*?\(([\d.]+) %\).*?(\d+) keyframes, (\d+) map.*?covers t = ([\d.]+) to ([\d.]+) s")
    rows = [[f"run{g[0]}", f"{g[1]} / {g[2]} ({g[3]} %)", g[4], g[5], f"{g[6]} to {g[7]} s"]
            for g in (m.groups() for m in pat.finditer((ROOT / path).read_text()))]
    return table("Tracking: did ORB-SLAM3 get lost?", "More than one map means tracking was lost and a new map was started. Only the map with the most keyframes is saved.",
                 ["Run", "Frames in the saved map", "Keyframes", "Maps created", "Saved map covers"], rows, path)


# --------------------------------------------------------------------------- views: calibration
def view_intrinsics(_):
    c = load("calib/calibration_results.json")["joint"]
    sd, d = c["std"], c["dist"]
    rows = [[k, f"{c[k]:.2f} px", f"{sd[k]:.2f} px"] for k in ("fx", "fy", "cx", "cy")]
    rows += [[k, f"{v:.5f}", f"{sd[k]:.5f}"] for k, v in zip(("k1", "k2", "p1", "p2", "k3"), d)]
    return table("Camera calibration", f"Reprojection error {c['rms_px']:.2f} px RMS over {c['n_used']} checkerboard views at "
                 f"{c['image_size'][0]} x {c['image_size'][1]}, Focus Infinity.", ["Parameter", "Value", "1 sigma"], rows, "calib/calibration_results.json")


def calib_fig(name, title, caption):
    return lambda _: image(f"calib/report/joint/{name}.png", title, caption)


def view_yaml(_):
    path = "calib/phone_camera.yaml"
    return {"kind": "code", "title": "Camera file given to ORB-SLAM3", "caption": "Written by step 02 from the calibration.", "source": path,
            "blocks": [{"first": 1, "lines": (ROOT / path).read_text(encoding="utf-8").splitlines()}]}


def fn(path, names, title, caption):
    return lambda _: code("scripts/" + path, names, title, caption)


# group -> (id, button text, view, does it depend on the take?)
VIEWS = {
    "Results": [
        ("both", "Both trajectories", fig("fig1_overlay", "ORB-SLAM3 and GPS in one frame, in metres", lambda m:
            f"RMS distance {m['ate_3d_m']['rmse']:.2f} m over a walk of {m['path_length_horizontal_m']['gps']:.0f} m. Scale {m['scale_m_per_slam_unit']:.2f} m per SLAM unit."), True),
        ("map", "On the map", fig("fig5_map", "Both trajectories on the map", lambda m: "Same metres, drawn on OpenStreetMap. The map is not ground truth."), True),
        ("error", "Error against time", fig("fig2_error", "Position error against time", lambda m:
            "RMS along the path {along_track:.2f} m, across it {cross_track:.2f} m, vertical {vertical:.2f} m.".format(**m["error_parts_rms_m"])), True),
        ("raw", "Before alignment", fig("fig3_raw_slam", "ORB-SLAM3 before alignment", lambda m: "Its own axes and its own unit: one camera cannot measure scale."), True),
        ("drift", "Drift", fig("fig4_drift", "Drift: aligned on the first part only", drift_caption), True),
        ("video", "Drift video", view_video, True),
        ("overlay", "All runs together", lambda t: image(f"results/alignment/{t}/overlay.png", "All runs together", "The same video run three times. ORB-SLAM3 is not deterministic."), True),
        ("numbers", "Numbers", view_numbers, True)],
    "Data": [
        ("pose", "Pose file", view_pose, True),
        ("pairs", "Position per frame", view_pairs, True),
        ("timeline", "Frame-GPS sync", view_timeline, True),
        ("track", "GPS track", view_track, True),
        ("transform", "Scale, R and t", view_transform, True),
        ("tracking", "Tracking and maps", view_tracking, True),
        ("checks", "Our checks", view_checks, True)],
    "Calibration": [
        ("intrinsics", "Intrinsics", view_intrinsics, False),
        ("coverage", "Corner coverage", calib_fig("corner_coverage", "Checkerboard corners over the image", "Distortion can only be measured where there are corners."), False),
        ("viewerr", "Error per view", calib_fig("per_view_error", "Reprojection error of each view", "Distance between detected corners and the fitted model."), False),
        ("undist", "Undistortion", calib_fig("undistortion_check", "Original and undistorted image", "Straight edges must look straight on the right."), False),
        ("yaml", "Camera file", view_yaml, False)],
    "Code": [
        ("c_ume", "Umeyama alignment", fn("05_align_trajectory.py", ["umeyama"], "Umeyama: scale, rotation, translation", "Closed-form least squares with the SVD."), False),
        ("c_enu", "GPS to metres", fn("04_sync_gps.py", ["enu_by_hand"], "Latitude and longitude to East-North-Up", "Written out by hand to check pymap3d."), False),
        ("c_int", "GPS per frame", fn("04_sync_gps.py", ["interpolate_at"], "A GPS position for every frame", "Linear between two fixes, never beyond them."), False),
        ("c_syn", "Video start in UTC", fn("04_sync_gps.py", ["video_start_from_srt", "video_start_from_mp4"], "When did the video start?", "Two independent estimates."), False),
        ("c_pts", "Frame times", fn("03_extract_frames.py", ["frame_pts", "pts_to_ns"], "The time of every frame", "Read from the video, not frame number / 30."), False),
        ("c_cal", "Calibration", fn("02_calibrate_camera.py", ["detect_corners", "calibrate", "per_view_rms"], "Camera calibration", "Corners, OpenCV calibration, error of each view."), False),
        ("c_dri", "Drift", fn("06_results.py", ["align_on_first_part", "local_scale"], "Measuring drift", "Fit on the first part, apply to the whole walk."), False)],
}
# The same list, looked up by id when the page asks for a view.
BY_ID = {v[0]: v for group in VIEWS.values() for v in group}


# --------------------------------------------------------------------------- the job in WSL
class Job:
    """At most one job at a time: ORB-SLAM3 with its viewer, or step 05."""
    COMMANDS = {
        "slam": 'L=data/processed/viewer_demo/{t}/console.log; mkdir -p "$(dirname "$L")"; : > "$L"; '
                'tail -n +1 -F "$L" 2>/dev/null & T=$!; bash scripts/run_orbslam3_viewer.sh {t}; S=$?; sleep 1; kill $T; exit $S',
        "align": ".venv/bin/python -u scripts/05_align_trajectory.py --take {t}"}

    def __init__(self):
        self.lock, self.proc, self.lines = threading.Lock(), None, []
        self.name = self.take = None
        self.start = self.end = 0.0
        self.stopped = False

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def launch(self, name, take):
        with self.lock:
            if self.running():
                return
            inner = f'echo $$ > {PID_FILE}; cd "{WSL_REPO}" || exit 1; ' + self.COMMANDS[name].format(t=take)
            # setsid: a process group of its own, so that Stop ends exactly this job and nothing else.
            # The inner script goes in as $1, so its $ and quotes stay untouched.
            self.proc = subprocess.Popen(WSL + ['exec setsid --wait bash -c "$1"', "demo", inner], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            self.name, self.take, self.lines, self.stopped = name, take, [], False
            self.start, self.end = time.time(), 0.0
            threading.Thread(target=self._read, args=(self.proc, self.lines), daemon=True).start()

    def _read(self, proc, lines):
        # Runs in its own thread: collect what the job prints, line by line, until it ends.
        for line in proc.stdout:
            if line.strip():
                lines.append(line.rstrip())
        proc.wait()
        self.end = time.time()

    def stop(self):
        with self.lock:
            if self.running():
                self.stopped = True
                # The minus sign before the number means the whole process group: bash, ORB-SLAM3 and its helpers.
                # First ask (TERM); after 2 s force what is still there (KILL).
                subprocess.run(WSL + [f'P=$(cat {PID_FILE}) && kill -TERM -- "-$P"; sleep 2; kill -KILL -- "-$P" 2>/dev/null; true'],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)

    def status(self):
        run = self.running()
        if self.proc is None:
            state = "idle"
        elif run:
            state = "running"
        else:
            state = "stopped" if self.stopped else "finished" if self.proc.returncode == 0 else "failed"
        return {"state": state, "job": self.name, "take": TAKES.get(self.take), "log": self.lines[-200:],
                "seconds": int((time.time() if run else self.end or time.time()) - self.start) if self.proc else 0}


JOB = Job()


# --------------------------------------------------------------------------- web server
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, body, ctype="application/json", status=200, extra=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj, status=200):
        self.send(json.dumps(obj).encode(), status=status)

    def ours(self):
        """Refuse requests that reached us under another host name (another web page trying to read the data)."""
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not self.ours():
            return self.send_json({"error": "refused"}, 403)
        if url.path in ("/", "/status"):
            PAGE["seen"], PAGE["bye"] = time.time(), 0.0      # the page is open (again)
        if url.path == "/":
            groups = [[g, [[i, text, per_take] for i, text, _, per_take in views]] for g, views in VIEWS.items()]
            # Put the takes and the list of buttons into the page, where its script finds them as S.
            setup = json.dumps({"token": TOKEN, "takes": TAKES, "groups": groups})
            page = (ROOT / "scripts/demo_gui.html").read_text(encoding="utf-8").replace("/*SETUP*/null", setup)
            return self.send(page.encode(), "text/html; charset=utf-8")
        if url.path == "/view":
            view, take = BY_ID.get(q.get("id")), q.get("take")
            if view is None or take not in TAKES:
                return self.send_json({"error": "unknown view"}, 404)
            try:
                return self.send_json(view[2](take))
            except FileNotFoundError:
                return self.send_json({"error": f"{view[1]} was not made for {TAKES[take]}. Choose another take."})
            except Exception as exc:                          # keep the window usable; say what went wrong
                return self.send_json({"error": f"{view[1]} could not be read: {type(exc).__name__}: {exc}"})
        if url.path == "/status":
            return self.send_json(JOB.status())
        if url.path.startswith("/file/"):
            return self.send_file(unquote(url.path[6:]))
        self.send_json({"error": "not found"}, 404)

    def send_file(self, rel):
        path = (ROOT / rel).resolve()
        # Only pictures and videos below results/ and calib/ are handed out, nothing else on the disk.
        allowed = any(path.is_relative_to(ROOT / d) for d in ("results", "calib")) and path.suffix in (".png", ".mp4")
        if not allowed or not path.is_file():
            return self.send_json({"error": "not found"}, 404)
        data, ctype = path.read_bytes(), mimetypes.guess_type(path.name)[0]
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))   # the video player seeks with ranges
        if m and int(m[1]) < len(data):
            a, b = int(m[1]), min(int(m[2] or len(data) - 1), len(data) - 1)
            return self.send(data[a:b + 1], ctype, 206, [("Content-Range", f"bytes {a}-{b}/{len(data)}"), ("Accept-Ranges", "bytes")])
        self.send(data, ctype, extra=[("Accept-Ranges", "bytes")])

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        if not self.ours() or TOKEN not in (self.headers.get("X-Token"), q.get("t")):
            return self.send_json({"error": "refused"}, 403)
        if self.path.startswith("/bye"):                      # sent by the page when its window closes
            PAGE["bye"] = time.time()
        elif self.path == "/stop":
            JOB.stop()
        elif self.path.startswith("/run") and q.get("job") in Job.COMMANDS and q.get("take") in TAKES:
            JOB.launch(q["job"], q["take"])
        else:
            return self.send_json({"error": "unknown command"}, 404)
        self.send_json(JOB.status())


def open_window(url):
    """Open the page as an app window (no address bar). Edge first (part of Windows), then Chrome, then any browser."""
    for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(exe).exists():
            subprocess.Popen([exe, f"--app={url}", "--start-maximized"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    webbrowser.open(url)


def wait_until_closed():
    """Return when the page has gone: it said goodbye and did not come back within 3 s (a reload
    comes back), or it has asked for nothing for 3 minutes (a hidden window still asks once a minute)."""
    while True:
        time.sleep(0.5)
        now = time.time()
        if (PAGE["bye"] and now - PAGE["bye"] > 3) or now - PAGE["seen"] > 180:
            return


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)   # port 0: any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Demo window: {url}\nClose the demo window to end. Closing it also stops a running ORB-SLAM3.", flush=True)
    try:
        open_window(url)
        wait_until_closed()
    except KeyboardInterrupt:
        pass
    finally:
        JOB.stop()
        server.shutdown()


if __name__ == "__main__":
    main()
