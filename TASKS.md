# Tasks

Owner column is for the group. Tick with [x] when done. Phases 1 and 2 can run in parallel.

## Phase 0: Setup
- [ ] Confirm group members and assign owners below. Owner:
- [ ] Ask instructor whether a written report is required beyond demo and viva. Owner:
- [ ] Decide which phone records. Confirm it can lock focus and log GPS. Owner:
- [ ] Put the project under git so the group can share scripts and results. Owner:

## Phase 1: ORB-SLAM3 build (longest step, start now)
- [ ] Start WSL2 Ubuntu-24.04, update, install build deps: build-essential cmake git libeigen3-dev libopencv-dev libboost-all-dev libssl-dev libglew-dev ffmpeg python3-pip. Owner:
- [ ] Build and install Pangolin from source. Owner:
- [ ] Clone ORB_SLAM3, apply C++17 fixes for Ubuntu 24.04, run build.sh. Owner:
- [ ] Download a TUM RGB-D sequence (for example freiburg1_xyz) and run `mono_tum` on it to prove the build works. Owner:
- [ ] Confirm the Pangolin viewer opens under WSLg, or note that it must be disabled. Owner:
- [ ] Write down the exact build steps that worked in NOTES.md. Owner:

## Phase 2: Calibration
- [ ] Print a checkerboard (9x6 inner corners, 25 mm squares), mount it flat, measure the square size. Owner:
- [ ] Lock focus and exposure on the phone. Record the resolution and fps used. Owner:
- [ ] Record the calibration video, 20 to 30 varied views. Owner:
- [ ] Write `scripts/calibrate.py`: extract frames, detect corners, calibrateCamera, print reprojection error, write `calibration/camera.yaml` in ORB-SLAM3 format. Owner:
- [ ] Reprojection error below 0.5 px. If not, re-record. Owner:

## Phase 3: Data capture
- [ ] Install the GPS logging app (Sensor Logger recommended) and test that it exports timestamps, lat, lon, alt. Owner:
- [ ] Pick a 40 to 80 m L-shaped or loop route with texture and no traffic. Owner:
- [ ] Record 2 or 3 takes under 1 minute each, same focus lock as calibration, GPS logging running. Owner:
- [ ] Copy videos to `data/video/` and GPS logs to `data/gps/`. Note the start timestamp of each video. Owner:

## Phase 4: Sync and frame extraction
- [ ] Write `scripts/extract_frames.py`: video to TUM-format `rgb/` folder plus `rgb.txt` with timestamps, optional downscale. Owner:
- [ ] Write `scripts/sync_gps.py`: interpolate GPS to each frame timestamp, write `data/gps_per_frame.csv`. Owner:
- [ ] Sanity plot: GPS track in ENU metres on its own. Does the shape match the route walked. Owner:

## Phase 5: Run ORB-SLAM3 on our data
- [ ] Run `mono_tum` with `calibration/camera.yaml` on each take. Owner:
- [ ] Save the full-frame trajectory in TUM format to `results/`. Owner:
- [ ] Pick the take with the least tracking loss. Tune nFeatures or downscale if needed. Owner:

## Phase 6: Alignment and plots
- [ ] Write `scripts/align_plot.py`: load SLAM TUM file and GPS CSV, join on timestamp, convert GPS to ENU, Umeyama sim3 align, print ATE RMSE, save top-down plot and error-vs-time plot to `results/`. Owner:
- [ ] Cross-check the alignment with evo (`evo_ape tum --align --correct_scale`). Owner:
- [ ] Write the result numbers and the plot into NOTES.md. Owner:

## Phase 7: Deliverable and viva prep
- [ ] One-command demo script or a short recorded screen capture of the whole pipeline. Owner:
- [ ] Short report or slides if the instructor wants one: setup, calibration, results, limitations. Owner:
- [ ] Every member can explain: how ORB-SLAM3 works, why monocular has no scale, how the alignment works, what the GPS error is. Owner: everyone
