# Claude Code prompt: ORB-SLAM3 vs phone GPS (AIAS-80 VNAV semester project)

## How to use

1. On the Ubuntu machine, create an empty folder (for example `~/vnav-orbslam3-gps`), run `git init` in it, and start Claude Code there.
2. Paste everything between the two `====` lines below as your first message.
3. Claude Code's first action is to save the brief as `CLAUDE.md` in the repo. Every later session, including the one on the WSL laptop, loads it automatically, so the context moves with the repo.

====================================================================

# Project brief: ORB-SLAM3 monocular trajectory vs phone GPS

## 1. Context

I am doing the semester project for AIAS-80 Visual Navigation for Autonomous Vehicles (MS AI&AS, Fall 2026) in a group of 3 to 4 students. Grading is 4 points for a working project and 4 points for an individual viva, where each member is questioned on how the work was done. I must be able to explain every step and every line of code, not only show plots.

The handout asks for the following:

1. Record a short video (max 1 minute) with a phone camera while moving (walking is fine). Log the phone's GPS position at a good rate.
2. Synchronize video frames with GPS. Ideally every frame gets a GPS position. If GPS is slower, link GPS to every Nth frame.
3. Run ORB-SLAM3 on the video, visual only (monocular). It produces a pose file with the 6-DoF pose of every frame.
4. Plot the ORB-SLAM3 trajectory and the GPS trajectory together and show how close they are. The challenge is to bring both into one frame of reference and one system of units.
5. Calibrate the phone camera, because ORB-SLAM3 needs the intrinsics. Autofocus must be disabled before calibrating and before recording.

References: ORB-SLAM3 paper (Campos et al., IEEE Transactions on Robotics, 2021) and code at https://github.com/UZ-SLAMLab/ORB_SLAM3

Status: nothing is recorded yet. The phone is Android.

## 2. Environment

- Stage A: build and develop on this native Ubuntu machine.
- Stage B: move the whole project to a Windows laptop and run it inside WSL2.
- Target Ubuntu 22.04 on both machines so the build behaves the same. First run `lsb_release -a`, `nproc`, `free -h` and check whether a display is available. If this machine is not on 22.04, stop and tell me the implications before installing anything.
- Python 3 in a project virtual environment (`.venv`) for everything except ORB-SLAM3 itself.
- The WSL laptop must be able to rebuild everything from scripts in this repo. Never copy compiled binaries between machines.

## 3. How I want you to work

1. Work phase by phase (section 5). At the end of each phase, show me what was produced, the checks you ran and their numbers, then wait for my go-ahead.
2. Ask before any decision that changes the method or the results (alignment method, processing resolution, dropping frames, time offsets). Give the options, your recommendation and the reason.
3. Teach as you go. For every step, add to `docs/METHOD.md` the maths and the reasoning: equations, which coordinate frames are involved, the units, and why the step is needed. Add a figure where it helps. I will be examined orally on this material.
4. Keep the code simple and readable, because group members will maintain it. One numbered Python script per step, short functions, comments on non-obvious lines, all paths and parameters in one `config.yaml`. Use well-known libraries (OpenCV, NumPy, SciPy, pymap3d, evo, Matplotlib) rather than hand-written versions. The exception is the core alignment maths: implement Umeyama once in NumPy so I can explain it, then cross-check it against evo.
5. Do not modify ORB-SLAM3 source unless the build requires it. Keep any change as a patch file in `setup/` that the build script applies, and explain each change.
6. Verify, do not assume. Check ORB-SLAM3 behaviour in its source code (file formats, timestamp units, which map gets saved) instead of relying on memory. Never invent or estimate numbers that should come from a run. If something fails, find the cause before retrying.
7. Keep `docs/LOG.md` up to date: date, what was done, decisions and why, problems and fixes, key numbers.

## 4. Repository layout (propose changes if you see a better one)

```
vnav-orbslam3-gps/
  CLAUDE.md              this brief
  README.md              one-page end-to-end run instructions
  config.yaml            all paths and parameters
  requirements.txt
  setup/                 install_deps.sh, build_orbslam3.sh, patches, versions.txt
  third_party/           Pangolin and ORB_SLAM3 sources and builds (gitignored)
  calib/                 checkerboard PDF, calibration report, ORB-SLAM3 camera YAML
  data/raw/              videos, .srt files, GPS logs (gitignored)
  data/processed/        frames in EuRoC layout, frame_gps.csv (gitignored)
  scripts/               01_..., 02_..., numbered Python steps, run_orbslam3.sh
  results/               trajectories, plots, metrics.json
  docs/                  RECORDING_PROTOCOL.md, METHOD.md, LOG.md, PORTING_TO_WSL.md, VIVA_PREP.md
```

Gitignore videos, extracted frames, the ORB vocabulary and everything under `third_party/`. Code and docs go to a private GitHub repo so the laptop can clone them.

## 5. Phases

### Phase 1: Recording protocol and calibration target (do this first, the group needs it to start recording)

Write `docs/RECORDING_PROTOCOL.md` as a field checklist the group can follow on the phone. It must cover:

- App and mode: Open Camera on Android, with Camera API set to Camera2 (needed for manual focus). Use one video mode for both the calibration video and the trajectory video: same resolution, same frame rate (suggest 1280x720 or 1920x1080 at 30 fps), landscape, main 1x lens only, no zoom.
- Optics: focus set to locked or manual at a fixed distance, identical for calibration and trajectory. Video stabilization OFF, because digital stabilization crops and warps each frame and breaks the fixed intrinsics. HDR off. Exposure locked if the phone allows it.
- GPS: location on, high-accuracy mode, open sky, wait for a stable fix before recording. In Open Camera, enable "Store location data" and "Video subtitles". This writes an `.SRT` sidecar file with date/time and latitude/longitude. Run a separate GPS logger app (for example GPSLogger) at a 1 s interval at the same time as a backup with UTC timestamps.
- Test first: make a 10 s test recording and check that the `.SRT` file exists, has one entry per second, and has enough decimal places in the coordinates (5 decimals is about 1 m, 6 is about 0.1 m). If it is coarse, we rely on the backup logger.
- Route: outdoors, 45 to 60 s, steady walking pace, textured surroundings (buildings, trees, parked cars), camera facing forward and roughly level. Include at least one clear turn (L or U shape), because a straight-line walk leaves the rotation in the alignment poorly determined. Avoid turning on the spot, pointing at the sky or blank walls, and crowds or traffic filling the view. Start with 2 to 3 s of smooth translation so monocular initialization succeeds. Stand still for 2 to 3 s at the start and at the end.
- Calibration recording: generate a checkerboard PDF (for example 9x6 inner corners, sized for A4 or A3) into `calib/`. Print it at 100% scale, measure the printed square size with a ruler, and fix it to a flat rigid board. Record 30 to 60 s of video, moving the board slowly through all regions of the image (corners included) at different tilts and distances, with the same locked focus.
- Takes: record 2 to 3 trajectory takes so we can choose the best one.
- Handover: which files to copy from the phone and where to put them in `data/raw/`.

In `docs/METHOD.md`, explain why each rule matters: fixed intrinsics, rolling shutter, monocular initialization, alignment conditioning.

### Phase 2: Environment and ORB-SLAM3 build

- `setup/install_deps.sh` (apt packages) and `setup/build_orbslam3.sh` (clone Pangolin and ORB-SLAM3 at pinned tags or commits into `third_party/`, apply patches, build, extract the ORB vocabulary). Both scripts must be safe to re-run. Record the exact versions and commits in `setup/versions.txt`.
- Known Ubuntu 22.04 problems to check, not assume: ORB-SLAM3's CMakeLists requests C++11 and the usual fix is C++14. Compare the OpenCV version that CMakeLists requires with the apt OpenCV version. Pin Pangolin to a release tag that builds with ORB-SLAM3 (v0.8 is the common choice). Limit `make -j` if RAM is low.
- Show me the install plan and wait for approval before running any `sudo` command.
- Verify the build on a small public sequence before touching our data (for example TUM RGB-D fr1/xyz with `mono_tum`, or EuRoC MH_01 with `mono_euroc`). Report that it initializes, tracks, and writes a trajectory.
- Create `.venv` and `requirements.txt`.

### Phase 3: Camera calibration

- Extract frames from the calibration video. Drop blurry frames (for example by variance of the Laplacian) and near-duplicates. Keep about 30 to 60 well-spread views.
- Detect checkerboard corners with sub-pixel refinement and run `cv2.calibrateCamera` with the pinhole plus radial-tangential model (k1, k2, p1, p2, k3).
- Report: RMS reprojection error, per-view errors (remove outlier views and re-run), fx, fy, cx, cy, distortion coefficients, a plot of corner coverage across the image, and an undistortion check where straight edges look straight.
- Video files carry a rotation flag and ffmpeg auto-rotates on extraction. Handle this the same way for calibration frames and trajectory frames.
- Write the ORB-SLAM3 camera YAML by copying the structure of an existing monocular example YAML from the cloned repo. Do not guess key names. If SLAM runs on downscaled frames, scale fx, fy, cx, cy to match and explain why the distortion coefficients stay the same.
- `docs/METHOD.md`: the pinhole model, the distortion model, Zhang's method in brief, what reprojection error measures, and why the square size does not affect the intrinsics.

### Phase 4: Frames, timestamps and GPS synchronization

- Read per-frame presentation timestamps with ffprobe. Phone video can have a variable frame rate, so do not assume frame_index / fps. Use one time base for everything: seconds since video start.
- Write frames in the layout `mono_euroc` expects. Verify it in `Examples/Monocular/mono_euroc.cc` (images under `<seq>/mav0/cam0/data/<timestamp_ns>.png` plus a times file in nanoseconds). Use timestamps relative to the video start, and check that the trajectory ORB-SLAM3 writes keeps them at full precision.
- Inspect a real Open Camera `.SRT` file before writing the parser. Parse it into time since start, latitude and longitude. Detect repeated or stale fixes.
- If we fall back to the separate GPS logger, work out the offset between video time and UTC and explain the method. The SRT date/time and the MP4 `creation_time` are candidates, but `creation_time` is unreliable on some phones.
- Build `data/processed/frame_gps.csv` with: frame index, timestamp, image file, latitude, longitude, and a flag for measured or interpolated. Interpolate in the local metric frame from Phase 6 rather than in degrees, or explain the choice. Do not extrapolate beyond the GPS time span.
- Plot GPS sample times against frame times to show the synchronization.

### Phase 5: Run ORB-SLAM3

- Run `mono_euroc` unmodified on our sequence with our YAML. Keep `CameraTrajectory.txt` (every tracked frame), `KeyFrameTrajectory.txt` and the console log in `results/`.
- Confirm from `src/System.cc` the output format (timestamp scaling, whether the pose is Twc or Tcw, quaternion order). Also confirm which map gets saved when the Atlas holds several maps after a tracking loss.
- Report: tracked frames vs total frames, number of maps created, time to initialize. If tracking was lost and the saved map covers too little of the walk, tell me and recommend either re-recording or changing settings (for example `ORBextractor.nFeatures` or the processing resolution).
- Run 3 to 5 times, because ORB-SLAM3 is not deterministic, and report the spread.
- Provide a headless option (viewer off) for machines without a display.

### Phase 6: One frame of reference, one system of units

- GPS: convert WGS-84 latitude/longitude to local East-North-Up (ENU) metres with the origin at the first fix (`pymap3d.geodetic2enu`). Check one point against a hand calculation through ECEF. Phone altitude is noisy, so propose how to treat the vertical axis.
- ORB-SLAM3: use the camera centres from Twc. Its world frame is the camera frame at initialization (x right, y down, z forward) and its scale is arbitrary, because a single camera cannot observe absolute scale.
- Associate SLAM frames with GPS positions by timestamp.
- Estimate the similarity transform (scale s, rotation R, translation t) that maps SLAM positions onto ENU positions, using Umeyama's closed-form least-squares solution. Implement it in NumPy, then cross-check with evo (convert both trajectories to TUM format and run `evo_ape` with `--align --correct_scale`). Present the 2D (East-North plane) versus 3D choice and ask me before fixing it.
- Optional, ask first: estimate a small time offset between GPS and video by minimizing the error after alignment.
- `docs/METHOD.md`: geodetic to ECEF to ENU equations, monocular scale ambiguity, the Umeyama derivation (SVD and the reflection correction), and the physical meaning of each estimated parameter.

### Phase 7: Results

- Plots, saved as PNG and PDF, with axes in metres and equal aspect ratio:
  1. Top-down East-North overlay of GPS and aligned ORB-SLAM3, with start and end markers.
  2. Position error against time.
  3. Raw ORB-SLAM3 trajectory before alignment, to show the arbitrary frame and scale.
  4. Optional: the GPS track on a map background.
- Metrics in `results/metrics.json` and as a table in README: estimated scale factor, ATE RMSE, mean, median and max error in metres, path length from each source, and percentage of frames tracked.
- Second analysis: align using only the first part of the walk (for example the first 30%) and show how the error grows afterwards (drift), compared with aligning on the whole walk.
- Interpret honestly. Phone GPS error is typically a few metres, so part of the disagreement is GPS error rather than SLAM error. List the error sources: GPS noise and latency, scale drift, rolling shutter, calibration error, synchronization error.

### Phase 8: Port to Windows and WSL2

- `docs/PORTING_TO_WSL.md`:
  - Install the same Ubuntu release as a WSL distro (`wsl --install -d Ubuntu-22.04`).
  - Clone the repo inside the Linux filesystem (`~/`), not under `/mnt/c`, because builds and file access there are much slower.
  - Raise WSL's memory limit in `.wslconfig` if the build runs out of RAM.
  - Re-run the setup scripts and copy `data/raw/` across.
  - Use WSLg for the Pangolin viewer on Windows 11, or the headless option otherwise.
- Acceptance test on WSL: rebuild, run the public test sequence and our sequence, and compare the metrics with the Ubuntu results. Expect small differences from non-determinism.

### Phase 9: Viva preparation

- `docs/VIVA_PREP.md`: 25 to 30 likely questions with short answers. Examples: Why is scale unobservable in monocular SLAM? Why disable autofocus and stabilization? What problem does Umeyama solve? Why convert GPS to ENU? What do reprojection error and ATE measure? What would an IMU add? Why might the two trajectories disagree? What is the Atlas and what happens on tracking loss?
- A one-page summary of the ORB-SLAM3 pipeline: tracking, local mapping, loop closing and map merging, the Atlas, and DBoW2 place recognition.
- `README.md`: one-page end-to-end run instructions.

## 6. Start now

1. Save this brief verbatim as `CLAUDE.md` in the repo root.
2. Do Phase 1 (recording protocol and checkerboard PDF). It needs no system changes, and the group can record while the build runs.
3. Then start Phase 2: check the machine, propose the repo layout and the exact install steps, and wait for my approval before running any `sudo` command.

====================================================================
