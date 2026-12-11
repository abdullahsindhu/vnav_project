# AIAS-800 VNAV Semester Project – Notes

## The brief (docs/Semester Project VNAV 2026.pdf, issued Mon 30 Nov 2026)

- Course: AIAS-800 Visual Navigation for Autonomous Vehicles, MS AI&AS, Fall 2026, SEECS NUST
- Instructor: Dr. Latif Anjum, latif.anjum@seecs.edu.pk, office A-218 SEECS Faculty Block, 051-90852123
- Marks: 8 total. 4 for the project running (same for the group), 4 for an individual viva on contribution
- Evaluation: last week of the semester
- Groups: 3 to 4 members
- Resources: paper https://ieeexplore.ieee.org/abstract/document/9440682, code https://github.com/UZ-SLAMLab/ORB_SLAM3

Required deliverable, in the instructor's words:

1. Record a phone video of at most 1 minute while walking. Log GPS at a good frequency at the same time.
2. Synchronise video frames with GPS. One fix per frame ideally, every Nth frame is acceptable.
3. Run ORB-SLAM3 visual-only (monocular) on the video to get a 6-DOF pose per frame.
4. Plot the ORB-SLAM3 trajectory and the GPS trajectory together in one frame of reference and one unit system, and show how close they are.
5. Calibrate the phone camera first. Disable autofocus before calibrating and keep it disabled for the recording.

## Pipeline

```
checkerboard video ──► calibrate.py ──► camera.yaml ─────────────┐
                                                                  ▼
walking video ──► extract frames + timestamps ──► ORB-SLAM3 mono ──► slam_traj.txt (TUM)
                                                                               │
GPS log ──► interpolate to frame timestamps ──► gps_per_frame.csv ──► ENU metres │
                                                                               ▼
                                                   align (Umeyama sim3) + plot + ATE
```

## Technical notes

### 1. Camera calibration
- Lock focus and exposure. Android: Open Camera app or the stock Pro mode with manual focus. iOS: an app such as ProCam or Blackmagic Camera. Use the same app, resolution, and focus setting for the calibration video and the walking video.
- Print a checkerboard, for example 9x6 inner corners with 25 mm squares, glue it flat. Film it from 20 to 30 viewpoints covering the whole image, tilted and at different distances.
- OpenCV `cv2.findChessboardCorners` + `cv2.calibrateCamera` gives fx, fy, cx, cy and k1, k2, p1, p2, k3. Target reprojection error under 0.5 px.
- ORB-SLAM3 pinhole model uses k1, k2, p1, p2 and optionally k3. If frames are downscaled for SLAM, scale fx, fy, cx, cy by the same ratio. Distortion coefficients do not change.
- ORB-SLAM3 settings file (version 1.0 format): `Camera.type: "PinHole"`, `Camera1.fx/fy/cx/cy/k1/k2/p1/p2`, `Camera.width/height`, `Camera.fps`, `Camera.RGB`, `ORBextractor.nFeatures` 1500 to 2000, `ORBextractor.scaleFactor 1.2`, `ORBextractor.nLevels 8`, `ORBextractor.iniThFAST 20`, `ORBextractor.minThFAST 7`, plus the Viewer block.

### 2. Recording
- Path: 40 to 80 m, an L-shape or a loop, not a straight line. A straight line makes the alignment poorly conditioned and gives a boring plot.
- Scene: textured, static, well lit. Buildings, trees, parked cars. Avoid blank walls, sky, glass, crowds, moving traffic.
- Motion: phone landscape, held steady at chest height, pointed slightly down and forward. Start with a slow sideways step or two so the monocular initialiser gets parallax. Never do a pure rotation on the spot, monocular SLAM cannot initialise or track through it.
- Frame rate 30 fps, resolution 1080p is fine. Downscale to 640x480 or 960x540 for ORB-SLAM3 if it is slow.
- GPS: wait for a fix in the open before pressing record. Log at the highest rate the phone allows, usually 1 Hz, some phones 5 to 10 Hz.
- Timing: the video and the GPS log must share a clock. Easiest is one app that records both. Sensor Logger (Android and iOS) logs GPS, IMU and can record video with timestamps. Alternatives: GPSLogger on Android for a GPX or CSV, and note the exact video start time from the file's creation_time metadata via `ffprobe`.
- Record 2 or 3 takes. Monocular tracking loss is common and one take will be the best.

### 3. Synchronisation
- Frame i has timestamp t0 + i / fps where t0 is the video start on the phone clock.
- Linearly interpolate lat, lon, alt from the GPS log to every frame timestamp. Write `data/gps_per_frame.csv` with columns frame, timestamp, lat, lon, alt.
- Export frames for ORB-SLAM3 in TUM format: an `rgb/` folder of PNGs and an `rgb.txt` listing `timestamp filename`. Then `mono_tum` runs unchanged. Use the same timestamps in the GPS CSV so pairing later is a join on timestamp.

### 4. ORB-SLAM3
- Linux only. Use WSL2 Ubuntu-24.04, already installed on this machine. Docker is not installed.
- Dependencies: build-essential, cmake, git, libeigen3-dev, libopencv-dev, libboost-all-dev, libssl-dev, libglew-dev, and Pangolin built from source (https://github.com/stevenlovegrove/Pangolin).
- Ubuntu 24.04 build fixes known to be needed: change `-std=c++11` / `C++14` to `C++17` in the root CMakeLists.txt and in Thirdparty/DBoW2 and g2o, and add `#include <stdint.h>`-type patches if the compiler complains. Many community forks have these already.
- Run: `./Examples/Monocular/mono_tum Vocabulary/ORBvoc.txt camera.yaml path/to/sequence` for a TUM-format sequence. It writes `KeyFrameTrajectory.txt` on exit. To get every frame, call `SaveTrajectoryTUM` by passing a name, or use the `mono_euroc` example which saves `f_<name>.txt` (all frames) and `kf_<name>.txt` (keyframes).
- Output format (TUM): `timestamp tx ty tz qx qy qz qw`, camera position in the world frame, where the world frame is the first camera frame. Scale is arbitrary.
- Viewer: Pangolin works under WSLg on Windows 11. If it crashes, pass the use-viewer flag as false.
- If tracking is lost the map resets and the trajectory breaks. Fixes: more features, slower walking, downscaling, a better take.

### 5. Alignment and plotting
- GPS to metres: convert lat, lon, alt to local ENU with origin at the first fix. `pyproj` does it properly. For a sub-kilometre walk an equirectangular approximation is fine: x = R * dlon * cos(lat0), y = R * dlat.
- SLAM to GPS frame: the SLAM trajectory has unknown scale, rotation and translation. Estimate a similarity transform (sim3) with the Umeyama method on matched pairs of SLAM position and ENU position at the same timestamp. About 15 lines of numpy with an SVD, or `pip install evo` and run `evo_ape tum gps.tum slam.tum --align --correct_scale --plot`.
- Only frames that ORB-SLAM3 tracked appear in the pose file. Join on timestamp, drop the rest.
- Report: top-down east-north plot of both trajectories, 3D plot optional, ATE RMSE in metres after alignment. Plot per-frame error against time as well.
- Expectation: consumer GPS is 3 to 5 m noisy. On a 60 m walk the shapes should match with a few metres of residual. That is the honest result and a good viva discussion point.

## Environment on this machine
- Windows 11. WSL2 with Ubuntu-24.04 and Ubuntu, both stopped. No Docker. No ffmpeg on Windows, install it in WSL.
- Windows Python 3.14.8 with OpenCV 5.0.0 and numpy 2.5.3. Good enough for calibration, sync and plotting. Add matplotlib, pyproj, scipy as needed.

## Folder layout
- `docs/` the brief and any report
- `calibration/` checkerboard video, calibration script output, camera.yaml
- `data/video/` walking takes, `data/gps/` GPS logs, plus the per-frame CSV
- `scripts/` calibrate, extract frames, sync, align and plot
- `results/` trajectories, plots, metrics

## Decisions
- ORB-SLAM3 runs in WSL2 Ubuntu-24.04.
- Frames fed to ORB-SLAM3 in TUM format so the stock `mono_tum` example works.
- Alignment by Umeyama sim3, implemented in numpy or via evo.

## Open questions
- Which phone and OS. Determines the GPS app and how to lock focus.
- Group members and who owns what. See TASKS.md.
- Whether a written report is expected in addition to the demo and viva. Ask the instructor.
