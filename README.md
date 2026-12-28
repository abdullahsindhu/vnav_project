# ORB-SLAM3 monocular trajectory vs phone GPS

AIAS-800 Visual Navigation for Autonomous Vehicles, semester project. A phone
video of a walk is run through ORB-SLAM3 (one camera, no IMU). The resulting
trajectory is brought into the GPS frame (East-North-Up, metres) with a
similarity transform and compared with the phone's GPS track.

The maths and the reasoning behind every step are in
[docs/METHOD.md](docs/METHOD.md); the history, decisions and numbers are in
[docs/LOG.md](docs/LOG.md). All paths and parameters are in
[config.yaml](config.yaml). Questions and answers for the oral exam are in
[docs/VIVA_PREP.md](docs/VIVA_PREP.md). The commands to type in a
demonstration, with what each one shows, are in
[docs/COMMANDS.md](docs/COMMANDS.md). Questions the instructor asked in the
demonstrations are in [docs/INSTRUCTOR_QUESTIONS.md](docs/INSTRUCTOR_QUESTIONS.md).

## Running it

Everything runs in Ubuntu (22.04 or 24.04, natively or in WSL2; see
[docs/PORTING_TO_WSL.md](docs/PORTING_TO_WSL.md)) from the repository root.
Recording the videos: [docs/RECORDING_PROTOCOL.md](docs/RECORDING_PROTOCOL.md).
Raw files go in `data/raw/` and each take is listed under `trajectory.takes`
in `config.yaml`.

| Step | Command | Output |
|---|---|---|
| Setup (once per machine) | `bash setup/install_deps.sh` (sudo), `bash setup/build_orbslam3.sh`, `bash setup/create_venv.sh` | `third_party/`, `.venv/` |
| Calibration target | `.venv/bin/python scripts/00_make_checkerboard.py` | `calib/*.pdf` |
| Calibration frames | `.venv/bin/python scripts/01_extract_calib_frames.py` | `data/processed/calib_frames/` |
| Calibration | `.venv/bin/python scripts/02_calibrate_camera.py` | `calib/phone_camera.yaml`, `calib/report/` |
| Frames and timestamps | `.venv/bin/python scripts/03_extract_frames.py --take <take>` | `data/processed/sequences/<take>/` |
| GPS per frame | `.venv/bin/python scripts/04_sync_gps.py --take <take>` | `frame_gps.csv`, `results/sync/<take>/` |
| ORB-SLAM3, 3 runs | `bash scripts/run_orbslam3.sh <take>` | `results/orbslam3/<take>/run<k>/` |
| ORB-SLAM3 with the viewer window (to watch, not measured) | `bash scripts/run_orbslam3_viewer.sh <take>` | two windows: map and current frame |
| Alignment to GPS | `.venv/bin/python scripts/05_align_trajectory.py --take <take>` | `results/alignment/<take>/` |
| Figures and metrics | `.venv/bin/python scripts/06_results.py --take <take>` (downloads map tiles; `report.map.enabled: false` to skip) | `results/report/<take>/`, `results/metrics.json` |
| Drift video | `.venv/bin/python scripts/07_drift_video.py --take <take>` | `results/report/<take>/drift_video.mp4` |

### Demonstration window (Windows with WSL)

Double-click `demo_gui.bat` in the repository root (it runs
`python scripts\08_demo_gui.py` with the Windows Python; no packages needed).
One window opens with a button for each figure, table and code excerpt, a
take selector, and buttons that start and stop the ORB-SLAM3 viewer run and
recompute the alignment in WSL. It only displays what the steps above wrote
to `results/` and `calib/`. The WSL distro name and the path of the clone
inside WSL are the two constants `WSL` and `WSL_REPO` at the top of
`scripts/08_demo_gui.py`.

## Results

Status (2026-12-27). Two landscape takes were recorded on 2026-12-27 with
Focus Infinity, the setting of the calibration video:

- **test03a**, the main result: 61.5 s, an L-shaped walk of 76 m. All three
  runs track 99.1 % of the frames in one map.
- **test03b**: 76.1 s, the same L walked the other way, then a short
  out-and-back, 95 m. ORB-SLAM3 lost tracking in two of its three runs.
- test01 is the earlier portrait test take (63 s, 83 m), kept for comparison.

Alignment: 3D similarity transform (Umeyama) of the ORB-SLAM3 camera centres
onto GPS East-North with the height set to 0, fitted on the whole walk. ATE =
3D distance between aligned SLAM and GPS for the same frame. Path lengths are
horizontal, over the tracked frames. `*` = the run shown in the figures (the
median ATE RMSE).

| Take | Run | Frames tracked | Scale [m/unit] | ATE RMSE [m] | Mean [m] | Median [m] | Max [m] | GPS path [m] | SLAM path [m] |
|---|---|---|---|---|---|---|---|---|---|
| test03a | run1 * | 1823/1839 (99.1 %) | 15.72 | 0.91 | 0.78 | 0.75 | 2.23 | 76.1 | 78.5 |
| test03a | run2 | 1823/1839 (99.1 %) | 15.65 | 0.96 | 0.83 | 0.79 | 2.37 | 76.1 | 78.0 |
| test03a | run3 | 1823/1839 (99.1 %) | 15.80 | 0.86 | 0.73 | 0.70 | 2.12 | 76.1 | 79.0 |
| test03b | run1 * | 1640/2281 (71.9 %) | 7.11 | 0.97 | 0.88 | 0.89 | 2.25 | 71.9 | 69.0 |
| test03b | run2 | 848/2281 (37.2 %) | 7.05 | 0.30 | 0.27 | 0.27 | 0.57 | 37.6 | 38.1 |
| test03b | run3 | 2190/2281 (96.0 %) | 7.23 | 1.72 | 1.47 | 1.56 | 3.64 | 95.4 | 94.9 |
| test01 | run1 | 1823/1891 (96.4 %) | 3.71 | 0.80 | 0.71 | 0.60 | 2.01 | 82.5 | 83.8 |
| test01 | run2 | 1823/1891 (96.4 %) | 3.89 | 0.87 | 0.78 | 0.65 | 2.22 | 82.5 | 84.1 |
| test01 | run3 * | 1823/1891 (96.4 %) | 3.84 | 0.84 | 0.75 | 0.63 | 2.15 | 82.5 | 83.9 |

The rows of test03b are not comparable with each other. Run 2 lost tracking
at 31.3 s and run 1 at 57.8 s; run 3 lost nothing. After a loss ORB-SLAM3
starts a new map, and the saved trajectory holds only the largest map, so each
row covers a different part of the walk (a shorter part gives a smaller ATE).
The scale differs between takes because one ORB-SLAM3 unit is the median
distance to the scene when that take's map was initialised.

Drift on test03a (run 1, METHOD.md 7.3). These rows are fitted on part of the
walk only. The error columns are measured over the frames after that part. The
first 50 % is the headline result; d2/d1 near 0 means the frames used lie on a
straight line, which leaves the rotation undetermined.

| Aligned on | d2/d1 | Scale [m/unit] | RMSE after [m] | Error at the end [m] |
|---|---|---|---|---|
| **first 50 %** (to 31.0 s, reaches into the turn) | 0.024 | 14.86 | 2.47 | 4.64 |
| first 30 % (to 18.8 s, straight leg only; rotation undetermined) | 0.0002 | 14.84 | 8.54 | 14.87 |
| whole walk | 0.53 | 15.72 | | 1.78 |

Scale fitted on 10 s windows alone ranges from 14.3 to 17.3 m per SLAM unit
along the walk: monocular scale drift of about 21 %.

Figures (also as PDF), in `results/report/<take>/` for test03a, test03b and
test01:
[overlay](results/report/test03a/fig1_overlay.png),
[error against time](results/report/test03a/fig2_error.png),
[ORB-SLAM3 before alignment](results/report/test03a/fig3_raw_slam.png),
[drift](results/report/test03a/fig4_drift.png),
[on the map](results/report/test03a/fig5_map.png).
The drift video is `results/report/<take>/drift_video.mp4`. It is not in
the repository (`*.mp4` is gitignored); step 07 recreates it.
