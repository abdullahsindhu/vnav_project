# ORB-SLAM3 monocular trajectory vs phone GPS

AIAS-800 Visual Navigation for Autonomous Vehicles, semester project. A phone
video of a walk is run through ORB-SLAM3 (one camera, no IMU). The resulting
trajectory is brought into the GPS frame (East-North-Up, metres) with a
similarity transform and compared with the phone's GPS track.

The maths and the reasoning behind every step are in
[docs/METHOD.md](docs/METHOD.md); the history, decisions and numbers are in
[docs/LOG.md](docs/LOG.md). All paths and parameters are in
[config.yaml](config.yaml). Questions and answers for the oral exam are in
[docs/VIVA_PREP.md](docs/VIVA_PREP.md).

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
| Alignment to GPS | `.venv/bin/python scripts/05_align_trajectory.py --take <take>` | `results/alignment/<take>/` |
| Figures and metrics | `.venv/bin/python scripts/06_results.py --take <take>` (downloads map tiles; `report.map.enabled: false` to skip) | `results/report/<take>/`, `results/metrics.json` |
| Drift video | `.venv/bin/python scripts/07_drift_video.py --take <take>` | `results/report/<take>/drift_video.mp4` |

## Results

Status (2026-12-22): **test take 1 only** (portrait test recording, 63 s,
L-shaped walk of 83 m). The final landscape takes are still to be recorded.

Alignment: 3D similarity transform (Umeyama) of the ORB-SLAM3 camera centres
onto GPS East-North with the height set to 0, fitted on the whole walk. ATE =
3D distance between aligned SLAM and GPS for the same frame. Path lengths are
horizontal, over the tracked frames. `*` = the run shown in the figures (the
median ATE RMSE).

| Take | Run | Frames tracked | Scale [m/unit] | ATE RMSE [m] | Mean [m] | Median [m] | Max [m] | GPS path [m] | SLAM path [m] |
|---|---|---|---|---|---|---|---|---|---|
| test01 | run1 | 1823/1891 (96.4 %) | 3.71 | 0.80 | 0.71 | 0.60 | 2.01 | 82.5 | 83.8 |
| test01 | run2 | 1823/1891 (96.4 %) | 3.89 | 0.87 | 0.78 | 0.65 | 2.22 | 82.5 | 84.1 |
| test01 | run3 * | 1823/1891 (96.4 %) | 3.84 | 0.84 | 0.75 | 0.63 | 2.15 | 82.5 | 83.9 |

Drift (run 3, METHOD.md 7.3). These rows are fitted on part of the walk only.
The error columns are measured over the frames after that part. The first
50 % is the headline result; d2/d1 near 0 means the frames used lie on a
straight line, which leaves the rotation undetermined.

| Aligned on | d2/d1 | Scale [m/unit] | RMSE after [m] | Error at the end [m] |
|---|---|---|---|---|
| **first 50 %** (includes the turn) | 0.11 | 3.58 | 3.01 | 4.28 |
| first 30 % (straight leg only; rotation undetermined) | 0.0004 | 3.58 | 5.91 | 9.57 |
| whole walk | 0.28 | 3.84 | | 0.58 |

Scale fitted on 10 s windows alone ranges from 3.52 to 4.06 m per SLAM unit
along the walk: monocular scale drift of about 15 %.

Figures for test take 1 (also as PDF):
[overlay](results/report/test01/fig1_overlay.png),
[error against time](results/report/test01/fig2_error.png),
[ORB-SLAM3 before alignment](results/report/test01/fig3_raw_slam.png),
[drift](results/report/test01/fig4_drift.png),
[on the map](results/report/test01/fig5_map.png).
The drift video is `results/report/test01/drift_video.mp4`. It is not in
the repository (`*.mp4` is gitignored); step 07 recreates it.
