# Project log

Newest entry at the bottom. Each entry: what was done, decisions and why,
problems and fixes, key numbers.

---

## 2026-12-07: Project start, Phase 1, machine check

### Done

- Saved the project brief verbatim as `CLAUDE.md` (lines 11 to 158 of
  `VNAV_ORB-SLAM3_Claude_Code_Prompt.md`).
- Compared the brief with the handout PDF (`Semester Project VNAV 2026.pdf`).
  They agree. The handout's hard limits are: video of max 1 minute, visual-only
  ORB-SLAM3, camera calibrated with autofocus disabled.
- Created the folder layout, `.gitignore`, `config.yaml`, and ran `git init`
  (branch `main`, nothing committed yet).
- Phase 1 deliverables:
  - `docs/RECORDING_PROTOCOL.md`: field checklist.
  - `scripts/00_make_checkerboard.py` and two targets in `calib/`.
  - `docs/METHOD.md` section 1: why each recording rule matters.

### Checks and numbers

Checkerboard PDFs (9 x 6 inner corners, 10 x 7 squares):

| File | Page (pt) | Expected (pt) | Board | Margins |
|---|---|---|---|---|
| `checkerboard_9x6_25mm_A4.pdf` | 841.89 x 595.28 | 841.89 x 595.28 | 250 x 175 mm | 23.5 / 17.5 mm |
| `checkerboard_9x6_35mm_A3.pdf` | 1190.55 x 841.89 | 1190.55 x 841.89 | 350 x 245 mm | 35 / 26 mm |

The A4 page was also rendered to an image and looked at: 35 black squares,
board from x = 23.5 to 273.5 mm and y = 17.5 to 192.5 mm. Corner detection on a
printed sheet is not tested yet (OpenCV is not installed). It is tested in
Phase 3.

Machine (Stage A):

| Item | Value |
|---|---|
| OS | **Ubuntu 24.04.4 LTS (noble)**, not the 22.04 the brief targets |
| CPU threads | 28 |
| RAM | 31 GiB (25 GiB available), 8 GiB swap |
| Disk free | 63 GB |
| Display | X11, `DISPLAY=:1`, NVIDIA RTX 3090, OpenGL 4.6 |
| Compiler / CMake | GCC 13.3.0, CMake 3.28.3 |
| `python3` on PATH | Miniconda base, Python 3.13.0 |
| System Python | `/usr/bin/python3` 3.12.3 (`python3-venv` not installed) |
| Docker | 29.1.3 installed |
| Not installed | ffmpeg/ffprobe, libopencv-dev, libeigen3-dev, libboost, libepoxy-dev, `gh` |
| apt candidates | OpenCV 4.6.0, Eigen 3.4.0, Boost 1.83, FFmpeg 6.1.1 |

### Verified from source (not from memory)

ORB-SLAM3, `master` = commit `4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4`
(only `CMakeLists.txt` and `build.sh` downloaded so far):

- `CMakeLists.txt` lines 17 to 26 force `-std=c++11`.
- `find_package(OpenCV 4.4)`, `find_package(Eigen3 3.1.0 REQUIRED)`,
  `find_package(Pangolin REQUIRED)`; links `-lboost_serialization -lcrypto`.
- `build.sh` builds DBoW2, g2o and Sophus with an unlimited `make -j`, then
  ORB-SLAM3 with `make -j4`, and unpacks `Vocabulary/ORBvoc.txt.tar.gz`.
- The repository has no release tags, so we pin the commit hash.
- Pangolin tags available upstream: v0.8 and v0.9 to v0.9.6.

Open Camera, commit `9f586f341547e26444860fbbc3bd223ffd9b4796` (2026-12-01),
files `MyApplicationInterface.java`, `TextFormatter.java`, `LocationSupplier.java`,
`res/values/strings.xml`, `res/xml/preferences*.xml`:

- The subtitle writer is a timer that runs every 1000 ms. Each entry starts at
  `video_time - (milliseconds of the current clock second)` and lasts 999 ms, so
  entries are aligned to whole seconds of the phone clock. The first entry is
  clamped to start at 0.
- Each entry: one line with date and time (formats from the "Photo Stamp"
  settings), one line with the GPS string.
- GPS string, default format: `Location.convert(lat, FORMAT_DEGREES) + ", " +
  Location.convert(lon, FORMAT_DEGREES)`, then altitude if available.
  Android's `Location.convert` (checked in AOSP, android14-release) uses
  `DecimalFormat("###.#####")`: at most 5 decimals, trailing zeros dropped, and
  locale-dependent decimal separator and digits.
- GPS string, "Degrees/minutes/seconds" format: integer arc-seconds (about 31 m).
- Position source: GPS provider first, then network provider, then a cached
  position up to 20 s old. Updates are requested every 1000 ms.
- Setting labels and their menu screens, as listed in the protocol. The
  "Video subtitles" summary states that on Android 11+ the option needs
  Storage Access Framework enabled.

GPSLogger (gpslogger.app documentation): removed from Google Play, available on
F-Droid and GitHub; logs GPX, KML, CSV, NMEA; has logging interval, distance
filter, accuracy filter, provider selection and "Keep GPS on between fixes".

### Decisions

- **Repo root is the existing folder** `vnav_project/` instead of a new
  `vnav-orbslam3-gps/` folder. The layout inside is as in the brief. Reason:
  the handout and the brief are already here and Claude Code loads `CLAUDE.md`
  from this folder.
- **Step numbering starts at 00** (`00_make_checkerboard.py`), so 01 onwards
  can follow the data flow.
- **Focus setting in the protocol: "Focus Infinity"**, not "Focus Locked".
  Reason: reproducible on another day, matches the distances seen while
  walking, and cannot be changed by an accidental tap. Trade-off: the
  checkerboard is slightly defocused at about 1 m. (Proposed; awaiting group
  confirmation.)
- **Two checkerboard sizes** (A4 with 25 mm squares, A3 with 35 mm). A3 is
  preferred because with far focus the board is held farther away.

### Problems and open points

- **This machine runs Ubuntu 24.04, the brief targets 22.04.** Per the brief,
  nothing was installed. Options were put to the user; Phase 2 waits for the
  answer.
- **The default `python3` is Miniconda (3.13).** The project `.venv` should be
  created from `/usr/bin/python3`, and the ORB-SLAM3 build should run with
  conda deactivated so CMake does not pick up conda's libraries.
- **The `.srt` is coarser than hoped**: about 1.1 m position grid, whole-second
  timing. GPSLogger is likely the better position source. To be decided in
  Phase 4 on real files.
- The Phase 1 checkerboard script was run with the conda Python (Matplotlib
  3.10.0, PyYAML 6.0.3) because `.venv` does not exist yet. To be re-run from
  `.venv` in Phase 2 as a check.
- The handout PDF and the original prompt file sit in the repo root, untracked
  and unmoved. To decide: commit them, move them to `docs/`, or ignore them.

---

## 2026-12-11: Phase 2 started (everything that needs no sudo)

### Decisions

- **Ubuntu 24.04 on both machines** (option 1 of the three put to the user on
  2026-12-07; the user said to go ahead with the installation). WSL will use
  `Ubuntu-24.04`, not 22.04 as the brief says. Reason: the goal is the same
  release on both machines, and this PC is already on 24.04.
- **Build here first, then rebuild on WSL.** The compiled C++ part (Pangolin,
  ORB-SLAM3) must be compiled again on WSL, but that is one script run with no
  manual work. Everything else moves through git. ORB-SLAM3 does not use the
  GPU for SLAM, so the RTX 3090 only draws the viewer. What makes this PC fast
  is its 28 CPU threads.
- **Pangolin is installed inside `third_party/pangolin-install/`**, not in
  `/usr/local`. Reason: no sudo for the build, and removing `third_party/`
  removes everything.
- **Sophus is not built separately.** ORB-SLAM3 only includes its headers; its
  own CMake build compiles Sophus' tests with `-Werror`. Skipping it is not a
  source change.
- **Public test sequence: TUM fr1/xyz with `mono_tum`**, not EuRoC MH_01. The
  EuRoC download URL on the ETH server did not answer. TUM fr1/xyz (448 MB)
  downloaded fine.
- **Python OpenCV pinned to 4.x** (`opencv-python-headless==4.14.0.94`). pip's
  default was 5.1. Reason: same major version as the system OpenCV 4.6 that
  ORB-SLAM3 uses.
- **Package list trimmed after reading the sources**: `libepoxy-dev` and the
  Wayland packages from the first plan are dropped. Pangolin v0.8 uses GLEW,
  not epoxy (no mention of epoxy in its CMake files), and we use X11.

### Done

- `setup/install_deps.sh` written. **Not run: sudo asks for a password.**
- `setup/build_orbslam3.sh` written. Only its `fetch` step has been run. The
  build steps are **untested** until the apt packages are installed.
- `setup/create_venv.sh`, `requirements.txt`, `.venv` created from
  `/usr/bin/python3`.
- Sources fetched into `third_party/`.
- TUM fr1/xyz downloaded and extracted into `data/public/tum/` (gitignored).
- `scripts/00_make_checkerboard.py`: PDFs are now byte-identical between runs
  (no creation date). PDFs regenerated with the `.venv` Matplotlib; the printed
  geometry is unchanged.

### Checks and numbers

| Check | Result |
|---|---|
| ORB-SLAM3 checkout | `4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4` (dated 2022-02-10) |
| Pangolin checkout | v0.8, `aff6883c83f3fd7e8268a9715e84266c42e2efe3` |
| `.venv` Python | 3.12.3 |
| Python packages | numpy 2.5.5, scipy 1.18.1, matplotlib 3.11.2, PyYAML 6.0.4, opencv 4.14.0, pymap3d 3.2.0, evo 1.38.3 |
| Imports, `evo_ape --help` | OK |
| `pip install --dry-run -r requirements.txt` | nothing to change |
| TUM fr1/xyz | 798 RGB images, archive had no unsafe paths |
| Checkerboard detection (rendered at 100 dpi, `cv2.findChessboardCorners`) | A4: 54 of 54 corners, spacing 24.99 x 24.99 mm. A3: 54 of 54, spacing 34.99 x 35.00 mm |
| Checkerboard page sizes | unchanged (841.89 x 595.28 pt, 1190.55 x 841.89 pt) |

### Verified from source

- ORB-SLAM3 `Thirdparty/Sophus/CMakeLists.txt` line 23: `-Wall -Werror -Wextra -std=c++11`.
- DBoW2, g2o and ORB-SLAM3 all compile with `-O3 -march=native`.
- Pangolin v0.8 `CMakeLists.txt` lines 8 to 10: C++17 by default.
  `components/pango_opengl/CMakeLists.txt`: needs Eigen3, OpenGL, GLEW.
- `Examples/Monocular/mono_tum.cc`: usage is
  `mono_tum <vocabulary> <settings.yaml> <sequence folder>`; it reads
  `<sequence>/rgb.txt`; the viewer flag is hard-coded to `true` (line 51).
  This matters for the headless option in Phase 5.
- `Examples/Monocular/TUM1.yaml` exists and uses the `Camera1.fx ...` key style
  with `File.version: "1.0"`.

### Open points

- **Waiting for the user to run `bash setup/install_deps.sh`** (needs the sudo
  password). Then: first build, patches if the build needs them, test run.
- Whether Pangolin v0.8 and ORB-SLAM3 compile with GCC 13 is still unknown.
- "Focus Infinity" in the recording protocol is still unconfirmed by the group.

---

## 2026-12-11 (later): Phase 2 build and test

The user ran `bash setup/install_deps.sh` (sudo). Installed versions: OpenCV
4.6.0, Eigen 3.4.0, Boost 1.83.0, FFmpeg 6.1.1, GCC 13.3.0, CMake 3.28.3.

### Builds (logs in `third_party/build_0N.log`, not in git)

| Build | Change | Result |
|---|---|---|
| 1 | none (Pangolin v0.8, ORB-SLAM3 unpatched) | **Failed in Pangolin**: `packetstream_tags.h:7: error: 'uint32_t' does not name a type`, also in `image_io_jpg.cpp`. Cause: missing `#include <cstdint>`, which GCC 13 no longer provides indirectly. |
| 2 | Pangolin pinned to **v0.9.1** (`7364b59a`), which has the include and still uses GLEW | Pangolin, DBoW2, g2o built. **Failed in ORB-SLAM3**: 1250 errors, all in `sigslot/signal.hpp` (`std::decay_t`, `enable_if_t`, `remove_pointer_t` not found). Cause: ORB-SLAM3 forces `-std=c++11`, Pangolin's headers need C++14. |
| 3 | `setup/patches/orbslam3-01-cxx14.patch` (2 lines of `CMakeLists.txt`) | **Success**, 0 errors. `libORB_SLAM3.so`, `mono_tum`, `mono_euroc` built. |
| 4 | none (re-run) | 1 s, "already applied". The script is safe to re-run. |
| 5 | Pangolin `CMAKE_INSTALL_RPATH` set | Fixed `libpango_windowing.so => not found` in `ldd`: Pangolin's libraries load each other and are not in a system folder. After the fix `ldd` shows 0 missing libraries for `mono_tum` and `mono_euroc`, and 0 libraries from conda. |

Why v0.9.1 and not a later Pangolin: v0.9.6 requires `libepoxy`, a package we
do not have installed. v0.9.1 needs nothing new.

### Test on TUM fr1/xyz (`bash setup/test_public_sequence.sh`)

798 images, 26.57 s. Monocular, settings file `Examples/Monocular/TUM1.yaml`
as shipped. Compared with the motion-capture ground truth using
`evo_ape tum ... --align --correct_scale`.

| Run | Maps | Init points | Keyframes | Lost/reset messages | ATE RMSE (m) | ATE max (m) | Median track time (s) |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 424 | 57 | 0 | 0.010485 | 0.031305 | 0.00911 |
| 2 | 1 | 424 | 53 | 0 | 0.009427 | 0.034176 | 0.00918 |
| 3 | 1 | 424 | 56 | 0 | 0.009512 | 0.033775 | 0.00919 |

It initialized at the first image (first keyframe time = first image time),
tracked to the end (last keyframe 0.07 s before the last image) and wrote
`KeyFrameTrajectory.txt`. Files of run 3 are kept in `results/public_test/`.

### Problem: segmentation fault when `mono_tum` exits

- **Symptom:** exit code 139, after the line "Saving keyframe trajectory to
  KeyFrameTrajectory.txt ...". Happened in every run.
- **Cause, from a gdb backtrace:** the crash is in the main thread, after
  `main()` has returned, inside
  `__cxa_finalize -> pangolin::PangolinGl::~PangolinGl -> pangolin::GlFont::~GlFont -> glDeleteTextures`.
  At process exit the main thread destroys Pangolin's window and calls OpenGL,
  but the OpenGL context was created by, and belongs to, the viewer thread.
  In `src/System.cc`, `System::Shutdown()` has the code that would stop the
  viewer thread commented out (lines 526 to 531), so the viewer never closes
  its own window.
- **Effect on results:** none. The trajectory file is written and closed
  before `main()` returns.
- **Decision:** not patched, because the build does not require it (brief,
  section 3.5). The test script accepts exit code 139 only if the save message
  is in the log and the file is not empty.
- **Relevance for our data:** `mono_euroc.cc` line 83 creates the system with
  the viewer flag `false`, so the program we use for our own sequence opens no
  window. To be confirmed in Phase 5.

### Verified from source

- `System::SaveKeyFrameTrajectoryTUM`: line format
  `timestamp tx ty tz qx qy qz qw`, pose is `Twc` (`GetPoseInverse()`),
  timestamp with 6 decimals, values with 7.
- `mono_euroc.cc`: usage is `mono_euroc <vocabulary> <settings> <sequence
  folder> <times file> [trajectory name]`; viewer off; saves
  `CameraTrajectory.txt` and a keyframe trajectory through
  `SaveTrajectoryEuRoC` / `SaveKeyFrameTrajectoryEuRoC`.

### State at the end of Phase 2

- `setup/versions.txt` written by the build script.
- Open: WSL rebuild test (recommended now rather than in Phase 8); "Focus
  Infinity" confirmation; whether to patch the exit crash (only matters if we
  want the viewer).

---

## 2026-12-11 (laptop): repo synced, WSL prepared, calibration videos in, Phase 3 scripts written

Work moved to the Windows laptop (16 GB RAM, 8 threads, WSL2 with Ubuntu-24.04).

### Done

- Pulled the Phase 2 commit (`abb8c71`) into the Windows checkout.
- WSL: cloned the repo to `~/vnav_project` (from the Windows checkout, origin
  set to GitHub), set the git identity, and pointed WSL git at the Windows Git
  Credential Manager so the private repo works without prompts. Fetched the
  ORB-SLAM3 and Pangolin sources with `bash setup/build_orbslam3.sh fetch`.
  Not built yet.
- Calibration videos received from the group: `A3.mp4` (56.4 s) and `A4.mp4`
  (44.0 s), both 1920 x 1080 at about 30 fps, one per printed board. Moved
  from `calib/` to `data/raw/calib/` (protocol, section 7) in both checkouts;
  md5 identical.
- Phase 3 code: `scripts/01_extract_calib_frames.py` (ffprobe info, every Nth
  frame with ffmpeg, Laplacian blur filter) and `scripts/02_calibrate_camera.py`
  (corner detection, view selection, `calibrateCameraExtended`, outlier
  removal, report, square-size check, ORB-SLAM3 YAML). `config.yaml` gained
  the `calibration` and `orbslam3` sections; the Phase 1 square-size
  placeholders moved into `calibration.takes`.
- `docs/METHOD.md` section 3 (pinhole model, distortion, Zhang's method,
  reprojection error and parameter sigmas, square-size invariance, frame
  selection, rotation flag, resolution scaling, settings file).

### Checks and numbers (preliminary, Windows)

WSL has no ffmpeg yet, so step 01 could not run. To test step 02, every 10th
frame of each video was decoded with OpenCV on Windows (same sampling as step
01, but no blur filter) and step 02 was run on them with the pinned package
versions (OpenCV 4.14.0, NumPy 2.5.5) in a scratch venv. These numbers are
**not** the deliverable; the WSL run of steps 01 and 02 is.

| | A3 (35 mm nominal) | A4 (25 mm nominal) |
|---|---|---|
| Frames sampled / board found | 169 / 169 | 132 / 132 |
| Views after near-duplicate removal (40 px) | 42 | 44 |
| Outlier views removed (> 2 x RMS) | 1 | 1 |
| RMS reprojection error | 0.239 px | 0.319 px |
| fx, fy (1 sigma) | 1351.5 +- 3.2, 1356.4 +- 3.2 | 1445.6 +- 3.1, 1452.7 +- 3.2 |
| cx, cy (1 sigma) | 915.1 +- 1.0, 520.1 +- 1.0 | 928.2 +- 1.2, 538.0 +- 1.1 |
| k1, k2, k3 | 0.0328, 0.0411, -0.129 | 0.0779, -0.0165, -0.102 |
| p1, p2 | -0.0017, -0.0048 | -0.0001, -0.0031 |
| Horizontal FOV | 70.8 deg | 67.2 deg |
| Board tilt min / median / max | 1 / 5 / 22 deg | 1 / 4 / 29 deg |
| Corner coverage (8 x 6 cells) | 42 of 48 | 41 of 48 |
| Square-size check: max change in K | 3.9e-08 px | 1.1e-06 px |
| Square-size check: distance ratio | 35.0000 | 25.0000 |

Smoke-test details: 1 fps sampling (20 to 25 views) gave fx 1356.9 (A3) and
1453.1 (A4), within 6 px of the 3 fps result, so the numbers are stable
against the sampling.

### Findings

1. **The two recordings disagree on the focal length by 7 %** (94 px, about
   30 sigma). Each take is internally consistent (RMS 0.24 and 0.32 px), so
   the disagreement is not noise. Either the camera was in a different state
   (focus) in the two recordings, which were made 2.5 hours apart, or the
   geometry is too weak to determine f, or both.
2. **Too little tilt in both videos.** The median tilt is 4 to 5 degrees and
   only a few views exceed 20 degrees; the protocol asked for 20 to 45. The
   nearly fronto-parallel views are the degenerate case of METHOD.md 3.3, where
   focal length and distance trade off.
3. cx is 45 px (A3) and 32 px (A4) left of the image centre, consistent in
   sign between the takes.
4. **Within one take, fx depends on which views are used.** Subset check
   (same code, smoke frames): A3 all 42 views fx 1350.8, nearest half of the
   views 1306.6, farthest half 1377.8, the 6 views tilted 8 deg or more 1368.0.
   A4: all 44 views 1436.8, nearest half 1414.5, farthest half 1423.1, tilt
   >= 8 deg (14 views) 1477.3, tilt >= 12 deg (10 views) 1426.0. A spread of
   60 to 70 px between subsets, against a reported sigma of 3 px, means the
   sigma understates the real uncertainty: it assumes only random noise, not
   weak geometry. 90 % of the views are tilted less than 8 deg (A3) and
   19 deg (A4). The A3-A4 gap is of the same size as this within-take spread,
   so weak geometry alone can explain it; a focus difference is not excluded.
5. The square-size invariance holds to numerical precision in both takes.

### Decisions

- Corner detector `cv2.findChessboardCornersSB` with the ACCURACY flag; it
  returns sub-pixel corners directly and handled the slightly soft (focus at
  infinity) frames: 100 % detection in both videos.
- Blur threshold relative to the video's median Laplacian variance (0.6 x), not
  an absolute value.
- `cv2.calibrateCameraExtended` instead of `calibrateCamera`, to get the
  standard deviation of every parameter; it is needed to judge whether two
  calibrations differ significantly.
- Both calibration takes are processed; the YAML is written from
  `calibration.primary` (A3 for now, pending the group's answer on focus).
- `Camera.RGB: 0` in the settings file, because `cv::imread` returns BGR.

### Verified from source

- `src/Settings.cc` lines 188 to 219: keys `Camera.type`, `Camera1.fx/fy/cx/cy`,
  `Camera1.k1/k2/p1/p2`, optional `Camera1.k3`. Lines 359 to 401:
  `Camera.newWidth`/`newHeight` scale fx, cx by the column factor and fy, cy by
  the row factor; the distortion coefficients are not touched.
- `src/Frame.cc` line 766: keypoints are undistorted with `cv::undistortPoints`
  using `mDistCoef`; skipped when k1 == 0 (line 749). Images are never warped.
- `Examples/Monocular/TUM1.yaml`: layout and the `%YAML:1.0` header.

### Open points

- **sudo in WSL**: `bash setup/install_deps.sh` must install `ffmpeg` and
  `python3-venv` (all other packages are already present). Waiting for the user.
- Then in WSL: `bash setup/create_venv.sh`, steps 01 and 02 on both videos,
  check the rotation flag ffprobe reports, compare with the Windows numbers.
- **Questions for the group**: was focus set identically (Focus Infinity) in
  both recordings, and in which one was the setting the one that will be used
  for the trajectory takes? Which board was measured, and what is the square
  size in mm?
- **Recommendation**: record one more calibration video in the same session
  and with the same settings as the trajectory takes, with the board tilted
  20 to 45 degrees in most views and the board reaching the image corners.
  A calibration that disagrees by 7 % with another is not trustworthy for
  ORB-SLAM3, whatever its RMS.
- WSL build of ORB-SLAM3 (Phase 2 acceptance on WSL) still pending; with 7.7
  GiB visible to WSL the build script will use 3 jobs.

## 2026-12-12 (laptop): new calibration recording planned, step 01 time windows

### Done

- Answered the photos-vs-video question: photos are not usable, because the
  photo mode is a different camera (sensor crop, scaling, focus behaviour) from
  the 1080p video mode that ORB-SLAM3 will see. Pausing at each pose while
  recording video gives equally sharp views.
- Configuration proposed by the user and confirmed: A4 and A3 boards taped flat
  to a wall, far apart, one video with the A4 segment first and then A3, boards
  fixed, phone moves and tilts.
- `scripts/01_extract_calib_frames.py`: a take may cover a time window of its
  video (`start_s`, `end_s`; input-side `-ss`/`-t` in ffmpeg), so one video
  gives one take per board. Frame names count from the start of the window; the
  window is stored in `video_info.json`; frames.csv column renamed to
  `frame_index`. Compile-checked only: no ffmpeg on Windows or in WSL yet.
- `config.yaml`: `start_s`/`end_s` per take; removed the Phase 1 placeholders
  `printed_paper`/`measured_square_mm`, superseded by `square_mm` per take.
- `docs/RECORDING_PROTOCOL.md` section 5: duration per board, rolled views,
  two boards in one video.

### Decisions

- Boards fixed, camera moves. Calibration depends only on the relative pose of
  board and camera, so this is equivalent to moving the board, and a wall keeps
  the paper flat. The tilt must come from viewing the wall obliquely, 20 to 45
  degrees, from the left, right, above and below.
- Two boards in one recording as a cross-check: both see the same focus and
  exposure state, so if the two intrinsics still disagree the cause is the view
  geometry, not the camera. One board in view at a time: a board attributed to
  the wrong take would not change the intrinsics (square-size invariance,
  METHOD 3.5) but would falsify the reported distances.

### Open points

- Unchanged from 2026-12-11: sudo install in WSL (ffmpeg, python3-venv), then
  the official run of steps 01 and 02 on the new video with `start_s`/`end_s`
  set from the switch time; WSL ORB-SLAM3 build.

### Combined calibration video received (preliminary Windows run, OpenCV-decoded frames)

`data/raw/calib/calib_both.mp4` (renamed from "combine video.mp4", md5
46e2557bd3dedd8aceeaf7abfa1b686e): 1920x1080, 29.905 fps, 4953 frames, 165.6 s.
Every 10th frame decoded with OpenCV, board detected in 447 of 496 samples; no
board between 79.5 s and 91.6 s, so the takes are A4 = 0 to 85 s and A3 = 85 s
to the end (`config.yaml` updated). Same pipeline as on 2026-12-11 (blur filter,
`scripts/02_calibrate_camera.py`), scratch files only; the official run waits
for ffmpeg in WSL.

| take | views | RMS px | fx | fy | cx | cy | tilt 10/50/90 % | coverage |
|---|---|---|---|---|---|---|---|---|
| A4 (0-85 s) | 52 | 0.344 | 1453.3 +- 2.1 | 1459.8 +- 2.1 | 946.8 +- 1.5 | 547.6 +- 1.4 | 5/14/38 deg | 42/48 |
| A3 (85 s-end) | 56 | 0.482 | 1461.6 +- 1.5 | 1464.6 +- 1.5 | 915.6 +- 1.6 | 532.4 +- 1.2 | 4/20/43 deg | 48/48 |
| joint A4+A3 (unit squares) | 108 | 0.442 | 1458.2 +- 1.1 | 1463.4 +- 1.2 | 926.8 +- 1.2 | 533.6 +- 1.0 | | |

Findings:

- fx agrees between the boards to 0.6 % (was 7 % on 2026-12-11). Subsets with
  tilt >= 15 deg, nearest half and farthest half all give fx within 1 % of the
  full result (A4: 1442 to 1459; A3: 1459 to 1465). The views with tilt < 10 deg
  alone give fx 1572 (A4) and 1628 (A3): the same failure as the first videos,
  now isolated and outvoted.
- The principal point differs by 31 px in cx and 15 px in cy between the
  boards, many sigma apart, so the sigmas understate the real uncertainty of
  cx, cy. Once that constant shift is removed, the two models move an
  undistorted pixel by 3.4 px on average in the central 80 % of the image and
  up to 26 px in the extreme corners. A constant principal-point shift acts
  on ORB-SLAM3 like a small fixed rotation of the camera and is mostly
  absorbed in the poses.
- Higher RMS on A3 (0.48 vs 0.34 px): larger tilts and a larger taped sheet;
  per-view RMS max 0.86 px, no outliers removed.
- Old videos: A4.mp4 gave fx 1446 and A3.mp4 1351; the new fx 1453 to 1462
  agrees with the old A4 and with the old high-tilt subsets.

Decision (user, 2026-12-12): **joint calibration** on both boards with unit
squares is the primary. Reason: same camera state for both boards, square size
does not enter the intrinsics, 98 views in one fit, cx/cy land between the two
single-board values. Added to step 02 as take `joint` (`process_joint`,
`write_joint_report`); `primary: joint` in `config.yaml`; METHOD.md 3.5 explains it.

### Official run in WSL (Ubuntu-24.04, ffmpeg 6.1.1, Python 3.12.3, OpenCV 4.14.0)

`setup/install_deps.sh` run as root in WSL (user approval given): installed
ffmpeg and python3-venv, everything else was present. `setup/create_venv.sh`
created `.venv`. Steps 01 and 02 run in the WSL clone (`~/vnav_project`, with
the uncommitted Windows versions of config.yaml and the two scripts copied in);
results copied back to the Windows checkout: `calib/report/{A4,A3,joint}/`,
`calib/calibration_results.json`, `calib/phone_camera.yaml`.

Step 01: rotation flag 0 deg (frames stored upright); r_frame_rate 30/1 but
avg_frame_rate 74295000/2484367 = 29.905 fps, so the phone records variable
frame rate (matters in Phase 4). A4 window 0 to 85 s: 255 frames extracted,
198 kept, 57 blurry. A3 window 85 s to end: 241 extracted, 185 kept, 56 blurry.
Step 01 took 2 min 48 s, step 02 1 min 53 s.

| take | views | RMS px | fx | fy | cx | cy | k1 | k2 | p1 | p2 | k3 | tilt min/med/max | coverage |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A4 | 52 | 0.3441 | 1453.31 +- 2.06 | 1459.82 +- 2.07 | 946.82 +- 1.48 | 547.72 +- 1.40 | 0.09870 | -0.11255 | 0.00200 | 0.00159 | 0.05419 | 3/14/43 | 42/48 |
| A3 | 46 | 0.4451 | 1461.19 +- 1.71 | 1465.96 +- 1.70 | 911.38 +- 1.71 | 536.83 +- 1.27 | 0.06637 | 0.01380 | 0.00134 | -0.00751 | -0.11011 | 2/14/48 | |
| **joint** (primary) | 97 | 0.4030 | 1462.57 +- 1.23 | 1468.53 +- 1.23 | 922.22 +- 1.17 | 539.06 +- 0.96 | 0.08595 | -0.05376 | 0.00060 | -0.00423 | -0.01989 | 2/14/48 | 45/48 |

Checks: fy/fx = 1.00407; HFOV 66.6 deg, VFOV 40.4 deg; principal point 38 px
left and 1 px below the image centre (2 % of the width); square-size check
max |dK| < 1e-6 px and distance ratios 25.0000 / 35.0000; one outlier view
removed from the joint set; per-view RMS 0.15 to 0.69 px, the A3 views sit
higher (0.45 to 0.69 px) than the A4 views; `undistortion_check.png` shows
straight door edges. The Windows preliminary run (OpenCV-decoded frames) gave
fx 1457.7 for the joint fit, 0.3 % away; the A3 view set differs (56 vs 46
views) because the frame selection differs between the two decoders.

`calib/phone_camera.yaml` written from the joint take (Camera1.* keys, 1920 x
1080, fps 30, RGB 0, no resize block), read back with cv2.FileStorage.

Remaining caveats: the square size is still nominal (reported distances only);
the A4 and A3 principal points differ by 35 px in cx, more than the sigmas say,
see METHOD.md 3.4 check 5. Whether focus was Focus Infinity in this video is to
be confirmed by the group; the trajectory takes must use the same setting.

### Open points

- 2026-12-12: user go-ahead for Phase 3. The first calibration videos A3.mp4 and
  A4.mp4 deleted from both checkouts on the user's request (superseded by
  calib_both.mp4). Committed and pushed.
- The WSL clone holds uncommitted copies of config.yaml and the two scripts;
  after the commit, `git checkout -- . && git pull` there.
- WSL build of ORB-SLAM3 (Phase 2 acceptance on WSL): done, see the next
  section.
- Phase 4 next: the video is variable frame rate (29.905 fps average), so
  per-frame timestamps must come from ffprobe as planned.

### WSL: ORB-SLAM3 build and public test (Phase 2 acceptance on WSL, Phase 8)

`bash setup/build_orbslam3.sh` in the WSL clone: 3 jobs (min(8 threads,
7.7 GiB / 2)), 14 min (12:41 to 12:55 UTC), exit 0, only g2o inlining warnings.
`setup/versions.txt` identical to the Ubuntu PC file except the kernel line and
`build jobs: 3`; restored with `git checkout`, not committed. WSLg display
checked with `xdpyinfo` on `DISPLAY=:0` (login shells get it set, scripts run
through `wsl -- bash` must export it).

Problem: downloading TUM fr1/xyz (448 MB) from cvg.cit.tum.de. Each connection
got a few KB/s and was reset every few MB (`curl: (56) Recv failure`), from WSL
and from Windows alike, while a GitHub download ran at 2 MB/s. After an hour
the sequential `curl -C -` downloads had 98 MB and 35 MB. Fix: 24 ranged
connections in parallel, each appending its chunk and resuming after every
reset (about 140 KB/s in total, 55 min), then `gzip -t` and concatenation; 798
RGB images extracted. Not part of the repo scripts; a one-off for this server.

`bash setup/test_public_sequence.sh` three times, viewer on WSLg:

| Run | Keyframes | ATE RMSE (m) | ATE mean (m) | ATE max (m) | Median / mean track time (s) |
|---|---|---|---|---|---|
| 1 | 39 | 0.009350 | 0.007821 | 0.023442 | 0.0386 / 0.0451 |
| 2 | 38 | 0.008691 | 0.007290 | 0.021307 | 0.0352 / 0.0423 |
| 3 | 38 | 0.008877 | 0.007427 | 0.023282 | 0.0310 / 0.0333 |

Run 3 console log: one map, "New Map created with 424 points", no lost
messages, first keyframe at the first image (1305031102.175), last keyframe
0.07 s before the last image; exit code 139 after saving, as on Ubuntu. Console
logs of runs 1 and 2 were overwritten by the next run (the test script writes
a fixed `console.log`); their trajectories and evo outputs were kept. Files:
`results/public_test/*_wsl_run{1,2,3}.*` and `console_wsl_run3.log`; the
Ubuntu PC files keep their names.

Comparison with the Ubuntu PC (ATE RMSE 0.0094 to 0.0105 m, 53 to 57
keyframes, median track time 0.0091 s): same accuracy within the run-to-run
spread; 3 to 4 times slower tracking and about 30 % fewer keyframes. Verified
in `src/Tracking.cc` (`NeedNewKeyFrame`, lines 3191 to 3209) that monocular
tracking inserts a keyframe only while the local mapper accepts keyframes, so a
slower machine gives fewer keyframes without dropping any frame. Consequence
for our 1920 x 1080 sequence: watch the tracking time on WSL and consider
`Camera.newWidth/newHeight` if it exceeds the frame interval. Details in
`docs/PORTING_TO_WSL.md` section 7.
