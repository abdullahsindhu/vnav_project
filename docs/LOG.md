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

## 2026-12-22: first test recording checked (Phase 4 preparation)

Files received: `data/video/VID_20261222_134013.mp4` and
`data/gps/20261222.gpx` (GPSLogger 138, GPX 1.0). No `.srt` file.

Video (ffprobe): 1920 x 1080 H.264 High, 17.0 Mbit/s, AAC 48 kHz stereo,
128.93 s, 3838 frames. r_frame_rate 30/1 but average 29.767 fps: median frame
interval 33.32 ms, 31 intervals of about 66.7 ms (dropped frames), so variable
frame rate as in the calibration video. Encoder settings, bitrate and audio are
identical to `calib_both.mp4`, so same app and video mode. **Rotation flag
-90 (portrait)**; the calibration video has 0 (landscape). The stored pixels
are 1920 x 1080 in sensor orientation in both files, so the calibration still
applies if the frames are extracted without auto-rotation.

Timing: MP4 `creation_time` 08:42:23 UTC minus the duration gives a start of
08:40:14.07 UTC; the file name says 13:40:13 local time (UTC+5). On this phone
`creation_time` is therefore the **end** of the recording (one file checked).

GPS: 6 fixes in 3 track segments (GPSLogger was started 3 times), **one fix per
minute** (the app's default interval, not the 1 s from the protocol).
30 to 34 satellites and HDOP 0.5 while walking, so the fix quality itself was
good. Only 2 fixes fall inside the video (t = 49.9 s and 110.9 s, 44.7 m
apart); the previous one is 11 s before the start. Two points cannot determine
or check a similarity transform, so this take cannot be used for the GPS
comparison. GPSLogger's last fix (08:42:05) is before the video ended.

Fixes for the next test take: GPSLogger interval 1 s and keep it running until
after the video is stopped; Open Camera "Video subtitles" set to record
subtitles with Storage Access Framework on (and copy the `.srt`); landscape,
same way up as the calibration; 45 to 60 s. Files belong in `data/raw/test01/`
and `data/raw/gps/`; `data/gps/` is not gitignored and holds location data.

### Second test recording: two takes with SRT (2026-12-22)

Files: `data/video/VID_20261222_141842.{mp4,srt}` (take 1) and
`VID_20261222_142002.{mp4,srt}` (take 2); `data/gps/20261222.gpx` now has 99
points in 6 segments.

| | take 1 | take 2 |
|---|---|---|
| duration | 63.42 s | 71.85 s |
| frames, mean fps | 1891, 29.818 | 2141, 29.799 |
| dropped-frame gaps (66.7 ms) | 12 | 15 |
| rotation flag | -90 (portrait) | -90 (portrait) |
| video start to end (UTC) | 09:18:42.58 to 09:19:46 | 09:20:03.15 to 09:21:15 |
| SRT entries (1 s), repeated positions | 64, 1 | 73, 1 |
| GPX fixes inside the video | 37, every 2.0 s, t = 0.4 to 62.4 s | 40, every 2.0 s, t = 0.8 to 70.8 s |
| GPX HDOP, satellites | 0.4 to 0.5, 24 to 41 | 0.4 to 0.6, 22 to 38 |
| GPS path / net displacement (GPX) | 82.5 m / 41.0 m | 104.4 m / 42.8 m |

The SRT format (Open Camera, read from the real file): blocks of index line,
`HH:MM:SS,mmm --> HH:MM:SS,mmm`, `YYYY-MM-DD HH:MM:SS` (local phone time), and
`lat, lon, altitude m` with 5 decimals. First entry spans 0 to 0.116 s, then
whole seconds of the phone clock. GPSLogger logged every 2 s rather than 1 s,
and both takes are covered from start to end.

Portrait: frames extracted with `-noautorotate` are 1920 x 1080 and sideways
(sky on the left), i.e. the same sensor pixel grid as the calibration video
(rotation 0). Auto-rotated frames are 1080 x 1920 upright. Sample frames show
the camera pitched down (about half of each frame is asphalt), trees and houses
at the side, and the walker's own shadow in view in take 1.

## 2026-12-22: Phase 4 step 03 and first ORB-SLAM3 runs on the test takes (WSL)

Decisions (user, 2026-12-22): extract the portrait frames on the stored sensor
grid without applying the rotation flag (METHOD.md 4.2), and process at the
full 1920 x 1080 calibration resolution. Raw files moved from `data/video`,
`data/gps` to `data/raw/test01`, `data/raw/test02`, `data/raw/gps` (gitignored;
the `.srt` and `.gpx` hold location data). The first portrait test video
(13:40) was no longer on disk.

New: `scripts/03_extract_frames.py` (frames named by PTS in ns, EuRoC layout
for `mono_euroc`), `scripts/run_orbslam3.sh` (unmodified `mono_euroc`, viewer
off in its source, so headless), config sections `trajectory` and
`orbslam3.root/vocabulary/results_dir/runs`, METHOD.md section 4.

Step 03: test01 1891 frames, t = 0 to 63.384 s, 12 dropped-frame gaps, 7.3 GB
of PNG; test02 2141 frames, t = 0 to 71.815 s, 15 gaps, 8.4 GB. Frame interval
median 33.32 ms, max 66.8 ms. Output timestamps come back as exact integer ns
(e.g. `2266122222.000000`).

| take | run | distinct frames in saved map | maps | KFs | saved map covers (s) | local-map failures | wall time |
|---|---|---|---|---|---|---|---|
| test01 | 1 | 1823 / 1891 (96.4 %) | 1 | 630 | 2.27 to 63.38 | 0 | 441 s |
| test01 | 2 | 1823 / 1891 (96.4 %) | 1 | 588 | 2.27 to 63.38 | 0 | 393 s |
| test01 | 3 | 1823 / 1891 (96.4 %) | 1 | 611 | 2.27 to 63.38 | 0 | 444 s |
| test02 | 1 | 2018 / 2141 (94.3 %) | 1 | 909 | 1.40 to 69.11 | 82 | 381 s |
| test02 | 2 | 1453 / 2141 (67.9 %) | 2 | 659 | 20.29 to 69.11 | 172 | 381 s |
| test02 | 3 | 2018 / 2141 (94.3 %) | 1 | 943 | 1.40 to 69.11 | 82 | 422 s |

Initialisation: test01 at 2.27 s (frame 68, map with 174 points) in all runs;
test02 at 1.40 s (frame 42, 214 points). test01 tracked to the last frame.

Problem found: test02's `CameraTrajectory.txt` ends with 81 lines that repeat
the pose and timestamp of 69.114 s. Cause, verified in `src/Tracking.cc`
lines 2300 to 2318: while the state is RECENTLY_LOST (up to
`time_recently_lost` = 5 s; corrected later on 2026-12-22: 5 s is for the IMU modes,
camera-only gets 3 s, line 2003) a frame without a pose is stored as a copy of the
last pose and last timestamp, with the lost flag false, so the saver writes it.
The first summary counted lines (2099, 98.0 %); fixed `run_orbslam3.sh` to
count distinct timestamps and rewrote the summaries. Phase 6 must drop
repeated timestamps.

Causes of the failures, from the frames (upright contact sheet): at 67.5 to
71.3 s of test02 the camera swings from a gate to a bush at arm's length,
across the street, to a parked car: rotation on the spot with a close object
filling the view; this also matches the tangled end of the GPS track. Around
17 to 20 s (run 2 only): low sun ahead, hazy background, half the frame plain
asphalt; marginal texture, so the outcome differs between runs.

Raw trajectories (test01): extent x 1.9, y 10.7 to 11.2, z 8.1 to 8.5 SLAM
units: the walk lies in the camera y-z plane, as METHOD.md 4.2 predicts for a
portrait take (camera x roughly vertical). The three runs overlap closely.
Shape: a first leg, a turn, a longer second leg, as in the GPS track (about
31 m west, then about 45 m north-north-east); compared properly in Phase 6.

Speed on WSL: 381 to 444 s per run for 63 to 72 s of video, i.e. about 6 times
slower than real time at 1920 x 1080 with 2000 features. No frame is skipped
(mono_euroc waits for tracking); the local mapper keeps up, hence one keyframe
every 2 to 3 frames.

## 2026-12-22: Phase 4 step 04, frame-to-GPS synchronisation

Decision (user "continue" after the recommendation, 2026-12-22): GPSLogger's
GPX is the GPS source; the SRT gives the video start on the phone clock and
cross-checks the positions.

Verified in the app sources (cloned 2026-12-22: GPSLogger c5c5649, Open
Camera 9f586f3): GPX `<time>` is `loc.getTime()` in UTC with milliseconds
(`Gpx10FileLogger.write`, `Strings.getIsoDateTime`); a new `<trkseg>` per
logging start. Open Camera's SRT entry start = video time minus the clock's
milliseconds (`MyApplicationInterface.startVideoSubtitlesTask`), video time =
`System.currentTimeMillis() - video_start_time`, with `video_start_time` set
after `MediaRecorder.start()` (`Preview.java`). Details in METHOD.md 4.4.

New: `scripts/04_sync_gps.py`, config keys `trajectory.utc_offset_h` (5),
`gps_margin_s` (10), `max_gap_s` (5), `sync_dir`; METHOD.md 4.4 and 4.5.

| | test01 | test02 |
|---|---|---|
| video start UTC from SRT | 09:18:42.883 | 09:20:03.297 |
| spread over SRT entries | 0 ms (63) | 0 ms (72) |
| from MP4 creation_time - duration | 09:18:42.583 | 09:20:03.152 |
| SRT - MP4 (expected 0 to 1 s) | +0.300 s | +0.145 s |
| GPX fixes used (t range, s) | 45 (-7.61 to 69.12) | 47 (-4.72 to 77.70) |
| GPX interval median / max | 2.00 / 2.00 s | 2.00 / 2.42 s |
| repeated positions GPX / SRT | 0 / 1 | 0 / 1 |
| frames measured / interpolated / none | 35 / 1856 / 0 | 40 / 2101 / 0 |
| SRT vs GPX distance median / p90 / max | 0.42 / 0.62 / 0.84 m | 0.45 / 0.64 / 2.03 m |

The 0.42 m median equals the RMS of 5-decimal rounding (0.42 m at latitude
33.5 deg), so SRT and GPX agree up to rounding. test02's GPS track zigzags in
its last 15 s, where the video shows the camera swinging around (log entry
above); both sources show it.

Problem fixed: `Element.iter("{*}trkpt")` found no points (the `{*}`
namespace wildcard works only in path searches); now `findall(".//{*}trkpt")`.

Outputs: `data/processed/sequences/<take>/frame_gps.csv` (gitignored),
`results/sync/<take>/sync_info.json`, `sync_timeline.png`, `gps_track.png`.
Note: `sync_info.json` holds the ENU origin as latitude/longitude.

Open: the WSL clone holds uncommitted copies of config.yaml and scripts 03,
04, run_orbslam3.sh; after the next commit run `git checkout -- . && git pull`
there (untracked script files: remove them first).

## 2026-12-22: Phase 6, alignment of ORB-SLAM3 to GPS (step 05)

Decision (user, "yes go for the best", 2026-12-22): 3D similarity alignment
(Umeyama, 7 parameters) of the SLAM camera centres onto GPS (E, N, U = 0):
flat-ground target, phone altitude not used (config `alignment.vertical: zero`,
METHOD.md 6.3).

New: `scripts/05_align_trajectory.py` (own `umeyama()` in NumPy, exact
timestamp pairing, repeated-copy removal, evo cross-check), `enu_by_hand()`
check in step 04, config section `alignment`, METHOD.md sections 5 and 6.

Checks:
- ENU by hand through ECEF vs pymap3d on the fix farthest from the origin:
  test01 (-10.8941, 43.8497, 0.1973) m from both, test02 (-18.0901, -43.8242,
  -2.9903) m from both; max difference below 0.001 mm.
- `umeyama()` on synthetic data: exact recovery (|dR| 1.7e-16, |dt| 1.8e-15)
  for a 3D cloud and an almost planar set; scale 3.7043 for true 3.7 with
  0.5 m noise; det R = +1 on a mirrored input.
- evo_ape --align --correct_scale on the same pairs: scale, R and t agree to
  5e-9, RMSE identical on all six runs.
- Verified in `src/Tracking.cc` lines 2582 to 2608: the initial monocular map
  is scaled to median scene depth 1, so s = median depth at initialisation.

| take | run | pairs | scale (m/unit) | ATE RMSE 3D | RMSE horiz | median horiz | max horiz |
|---|---|---|---|---|---|---|---|
| test01 | 1 | 1823 | 3.708 | 0.796 m | 0.795 m | 0.602 m | 2.01 m |
| test01 | 2 | 1823 | 3.889 | 0.873 m | 0.873 m | 0.652 m | 2.22 m |
| test01 | 3 | 1823 | 3.844 | 0.844 m | 0.843 m | 0.626 m | 2.15 m |
| test02 | 1 | 2018 | 4.986 | 2.154 m | 2.153 m | 1.586 m | 6.73 m |
| test02 | 2 | 1453 | 2.020 | 2.080 m | 2.079 m | 1.527 m | 4.92 m |
| test02 | 3 | 2018 | 5.186 | 2.197 m | 2.197 m | 1.585 m | 7.01 m |

Readings: test01 matches GPS to 0.8 to 0.87 m RMSE over a 83 m walk; its
error is largest (about 2 m) in the first 5 s and 0.3 to 1.2 m afterwards.
test02 follows GPS to about 2 m until 50 s; after that the camera swings
around (frames 67 to 71 s) and the GPS zigzags, and the error rises to 5 to
7 m. test02 run 2 has its own scale (2.02 m/unit) because its saved map was
initialised at 20.3 s. Aligned SLAM axes (test01): x points down
(U component -0.98, portrait), z (forward at the first keyframe) points
west-south-west and 13 deg below the horizon.

Outputs: `results/alignment/<take>/run<k>/` (alignment.json, aligned.csv,
TUM files, evo_ape.txt), `summary.csv` and `overlay.png` per take.

## 2026-12-22: Phase 7 on test take 1, report figures, metrics, drift (step 06)

User: "yes start phase 7 on take 1". New: `scripts/06_results.py` (imports
`umeyama()` from step 05, no second implementation), config section `report`,
METHOD.md section 7, README.md with the results table. Run in WSL on test01;
outputs copied to the Windows checkout.

Outputs: `results/report/test01/fig1_overlay`, `fig2_error`, `fig3_raw_slam`,
`fig4_drift` (PNG and PDF), `results/metrics.json`.

Figures show the run with the median ATE RMSE (run 3). Whole-walk numbers
are identical to Phase 6.

| run | tracked | scale | ATE RMSE | mean | median | max | along / cross / vertical RMS | path GPS / SLAM |
|---|---|---|---|---|---|---|---|---|
| 1 | 96.4 % | 3.708 | 0.796 m | 0.708 | 0.603 | 2.01 | 0.66 / 0.44 / 0.04 m | 82.5 / 83.8 m |
| 2 | 96.4 % | 3.889 | 0.873 m | 0.777 | 0.653 | 2.22 | 0.73 / 0.47 / 0.04 m | 82.5 / 84.1 m |
| 3 | 96.4 % | 3.844 | 0.844 m | 0.749 | 0.626 | 2.15 | 0.70 / 0.47 / 0.04 m | 82.5 / 83.9 m |

Drift analysis (align on the first fraction of the tracked span, error after
it; run 3; runs 1 and 2 within 0.4 m of these errors):

| fraction | ends | d2/d1 | scale | rot. vs whole | RMSE after (3D / horiz.) | error at end | aligned height |
|---|---|---|---|---|---|---|---|
| 30 % | 20.6 s | 0.0004 | 3.579 | 12.4° | 5.91 / 3.26 m | 9.57 m | -8.0 .. +0.1 m |
| 50 % | 32.8 s | 0.110 | 3.578 | 2.1° | 3.01 / 3.01 m | 4.28 m | -0.1 .. +0.2 m |

Local scale, 10 s windows, run 3: 3.52, 3.52, 3.93, 4.06, 3.84, 3.77 m/unit
(runs 1 and 2: same pattern, 3.41 to 3.91 and 3.54 to 4.12).

Problem found while designing the drift analysis: the brief's example of
30 % ends at 20.6 s, before the turn (about 24 s; half of the 137 deg heading
change). The frames used lie on a line (d2/d1 = 0.0004), so the rotation
about the walking direction is set by noise: the fit tilts the second leg
8 m into the ground. That figure shows the conditioning problem of METHOD.md
1.5, not drift. Added 50 % (includes the turn) as the drift measurement; both
are in config `report.drift_fractions`. Which one is the headline: asked the
user.

Checks:
- evo_ape `--align --correct_scale --n_to_align N` (N = frames in the
  window) on runs 1 and 3, 30 % and 50 %: scale and RMSE over all frames
  agree with our umeyama() to every printed digit (e.g. run 3, 30 %: 3.579377,
  4.944060 m; 50 %: 3.578056, 2.139501 m).
- along^2 + cross^2 + vertical^2 = ATE^2: 0.702^2 + 0.467^2 + 0.038^2 =
  0.844^2 (run 3).
- Probe of a constant time shift (least-squares fit of along-track error
  to speed, scratch only, not applied): +0.19 s take 1, -0.31 s take 2, so
  no consistent offset. The largest along-track error (-1.6 m) is at the
  start, at the lowest speed, which points to scale drift and not to timing.

Not done: the time-offset estimation (optional); it needs the user's
go-ahead.

### Decisions, map figure and drift video (same day)

User: "yes use 50% as headline, do the map or can we show something like
drift in video".

- Headline drift result: the first 50 % (config `report.drift_fractions:
  [0.5, 0.3]`, the first entry is the headline). 30 % kept as the example of
  a badly conditioned alignment.
- Map: `fig5_map` in step 06, OpenStreetMap tiles (zoom 19) warped into a
  local transverse Mercator plane centred on the ENU origin. New dependency
  `contextily==1.7.1` (with rasterio 1.5.2), installed in the WSL `.venv`
  with pip, added to requirements.txt.
- Video: new `scripts/07_drift_video.py`, output
  `results/report/test01/drift_video.mp4` (1280 x 720, H.264, 608 drawn
  frames = every 3rd, 10.0 per second, 60.8 s, 16.8 MB). Step 06 now also
  writes `drift_track.csv` and `basemap.png` / `basemap.json` for it.

Problem: the first map came back as an "Access blocked" picture. The
OpenStreetMap tile server blocks contextily's default User-Agent
(`contextily-<random hex>`) and still answers with status 200 and a PNG, so
nothing in the code failed. Probe on one tile: default User-Agent gives 200,
6725 bytes, the blocked picture; a User-Agent that names the project gives
200, 1836 bytes, the real tile. Fix: `report.map.user_agent` in config,
passed to contextily. It names the project and contains nothing personal. A
blocked tile cannot be detected from the status code: look at fig5_map after
every download.

Checks:
- Local plane vs ENU on the GPS point farthest from the origin
  (-9.526, 41.07) m: 3.08 mm. Explained by the walk's height above the
  ellipsoid: 464 m / 6 355 km (meridian radius) = 7.3e-5, times 42.2 m =
  3.1 mm.
- Display rotation for the video: stored frame 300 rotated 90 deg clockwise
  equals ffmpeg's auto-rotated frame 300 exactly (mean |difference| 0.00;
  counter-clockwise: 57.2).
- Video frames at 12 s and 58 s viewed: upright, "aligned here" with
  0.24 m at t = 14.4 s, "SLAM on its own" with 4.03 m at t = 60.8 s.

Observation from the map (not a result): the second leg of both tracks is
within about 2 m of the mapped road centre line; the first leg runs about
5 m south of it (read off the figure). GPS offset, map offset or the side of
the road walked on: not known.

Note for committing: `fig5_map`, `basemap.png` and
`results/sync/*/sync_info.json` show or contain the location of the walk.
`drift_video.mp4` is gitignored (`*.mp4`).

## 2026-12-22: Phase 9 started, viva preparation on test take 1

User: "start the viva preparation on take 1". New: `docs/VIVA_PREP.md`:
ORB-SLAM3 on one page (features, three threads, tracking steps, local
mapping, loop closing and map merging, Atlas, DBoW2), a table of the numbers
of test take 1, and 30 questions with short answers that point to the
METHOD.md sections. To update when the final takes are processed: Part 2 and
the numbers inside the answers.

Verified in the ORB-SLAM3 source (commit 4452a3c) for the summary:
- Tracking states (`Tracking.h` 121): NOT_INITIALIZED, OK, RECENTLY_LOST, LOST.
- Initialisation (`Tracking.cc` MonocularInitialization, `TwoViewReconstruction.cc`
  114 to 127): more than 100 keypoints per frame, at least 100 matches, 200
  RANSAC iterations, homography chosen if RH = SH/(SH+SF) > 0.50, parallax
  above 1.0 deg, at least 50 triangulated points; 5 x nFeatures while
  initialising (`Tracking.cc` 601); global BA with 20 iterations, then median
  depth 1; reset if fewer than 50 tracked points.
- Tracking: motion model, else reference keyframe by BoW; local map needs
  30 inliers (50 right after a relocalisation); new keyframe when below 90 %
  of the reference keyframe's points (monocular) and the mapper is idle or
  `fps` frames have passed.
- Loss (`Tracking.cc` 1955 to 2024): RECENTLY_LOST if the map has more than
  10 keyframes, relocalisation for up to 3.0 s (camera-only), then LOST: new
  map in the Atlas, or reset if fewer than 10 keyframes.
- Local mapping order (`LocalMapping.cc` Run): ProcessNewKeyFrame,
  MapPointCulling, CreateNewMapPoints, SearchInNeighbors,
  LocalBundleAdjustment, KeyFrameCulling (90 % of points seen by more than 3
  other keyframes).
- Loop closing (`LoopClosing.cc`): 3 best BoW candidates per keyframe for
  loop and for merge, 3 coincidences needed, Sim(3) with free scale for
  monocular (`System.cc` 213), essential-graph optimisation, global BA in a
  thread.
- Vocabulary `ORBvoc.txt`: header "10 6 0 0" (k = 10, L = 6, L1 score,
  TF-IDF weights), 1 082 072 nodes, 971 814 words, 32-byte descriptors.
- Our six console logs: no "Loop detected", no "Merge detected".

Corrections that came out of this:
- METHOD.md 4.3, `run_orbslam3.sh` comment and the log entry above said
  tracking stays "recently lost" for up to 5 s. For a camera without IMU it
  is 3.0 s (`Tracking.cc` 2003); 5 s (`time_recently_lost`) is for the IMU
  modes. Test take 2's 81 copies cover 2.7 s, consistent with both.
- Run-to-run differences come from thread timing only: the initialisation
  RANSAC has a fixed seed (`TwoViewReconstruction.cc` 81) and all three runs
  of test01 report "New Map created with 174 points".

### Correction: test take 2 revisits a place, and no loop was closed

User: "the last video has loop closure it visited the same place again".
The first version of VIVA_PREP.md said no walk revisits a place. True for
test01 (L shape), wrong for test02. Checked on test02 run 1 (run 3 the same):

- GPS: heading east (about 75 deg) at 44 to 50 s, U-turn at about 51 to 53 s,
  back west at 54 to 57 s (opposite direction, 2 to 5 m from the first
  pass), second U-turn at 57 to 59 s, then east again at 60 to 64 s, 2.4 to
  3.9 m from the positions of 47 to 50 s. After 63 s the second pass goes
  straight on where the first turned north.
- Frames at 45/47/49 s and 60/62/64 s (turned upright): the same street,
  parked cars and trees.
- ORB-SLAM3: no loop. `LoopClosing.cc` 229 prints "*Loop detected" at
  VERBOSITY_QUIET, the level we run at (`System.h` 64: printed if level <=
  threshold); none of the three test02 logs has it (nor "*Merge detected").
- Consequence: SLAM heading on the second pass 87 to 91 deg against 74 to
  78 deg on the first (61 to 62 s), about 13 deg apart on the same street;
  distance between SLAM's two passes 2.7 m at 61 s, 5.4 m at 63 s, GPS 3.9
  and 3.8 m. 108 keyframes in 58 to 67 s, so keyframes were not lacking.
- Why it was missed: not established. Loop-closing diagnostics are commented
  out or above our verbosity; finding out needs a patch to ORB-SLAM3 (not
  done, needs the user's decision). Requirements read from
  `DetectCommonRegionsFromBoW`: nBoWMatches 20, nBoWInliers 15, nSim3Inliers
  20, nProjMatches 50, nProjOptMatches 80, candidates not connected to the
  current keyframe, 3 coincidences.

This also revises the reading of test02 in the Phase 6 entry: its error
rises from about 50 s, where the two U-turns (turning almost on the spot)
begin, not only from the camera swing at 67 to 71 s.

---

## 2026-12-27: takes 3a and 3b (landscape), handout check before the demonstration

User: "new videos and gps file is placed in folders test 03 and gps
20261227.gpx". Demonstration and viva: 2026-12-28.

### Confirmed by the group (closes open points)

- **Focus.** The calibration video `calib_both.mp4` and today's walks were
  recorded with Open Camera's Focus Infinity (user: "Yes both at infinity").
  Closes the open point of 2026-12-11 and 2026-12-12. Not asked: the test
  takes of 2026-12-22.
- **Checkerboard squares.** Measured with a ruler, equal to the nominal sizes
  (user: "printed checkerboard square was measured with scale and was
  accurate"). `square_measured: true` for A4 and A3 in config.yaml. Step 02
  re-run in WSL only to remove the "NOMINAL" label from the reports:
  `calib/phone_camera.yaml` is identical except its date line (same 97 views,
  RMS 0.4030 px, same parameter lines); `calibration_results.json` changed in
  the flag and in digits beyond 1e-7 px (A4 fx 1453.3061287217638 ->
  1453.3061287720673). Today's ORB-SLAM3 runs used the file of 2026-12-12.
- **Video length.** The handout says "max 1 min"; the takes are 61.5 s and
  76.1 s (the test takes 63.4 s and longer). User: "no issue for video
  length". Nothing was cut.

### Steps 03 and 04 (WSL)

Files: `data/raw/test03/VID_20261227_161751.{mp4,srt}` (take `test03a`),
`VID_20261227_161903.{mp4,srt}` (`test03b`), `data/raw/gps/20261227.gpx` (101
fixes, one segment, 11:17:25 to 11:20:32 UTC, HDOP 0.5 to 0.7).

| | test03a | test03b |
|---|---|---|
| Stored size, rotation flag | 1920 x 1080, 0 (landscape) | 1920 x 1080, 0 (landscape) |
| Duration, frames | 61.5 s, 1839 | 76.1 s, 2281 |
| Dropped-frame gaps | 7 | 3 |
| Video start UTC from the SRT | 11:17:52.752 | 11:19:04.017 |
| SRT start minus MP4 start | +0.302 s | +0.132 s |
| GPX fixes used (every 2 s) | 44 | 51 |
| Frames measured / interpolated / none | 34 / 1805 / 0 | 41 / 2240 / 0 |
| SRT vs GPX position, median / p90 / max | 1.24 / 1.70 / 1.91 m | 0.41 / 0.59 / 0.91 m |
| ENU hand check, difference | 4e-10 m | 7e-15 m |
| SRT repeated positions | 6 | 1 |

ffmpeg printed two "non monotonically increasing dts" warnings while
extracting test03b; the frame count still equals ffprobe's. Open: test03a's
SRT positions lie 1.2 m (median) from the GPX track, more than on the other
takes; not looked into (the SRT is only a cross-check).

Routes (GPS): test03a an L, east leg then north leg, 76 m. test03b the same
L walked the other way, then a short out-and-back to the east, 95 m.

### ORB-SLAM3 (`run_orbslam3.sh`, 3 runs each, calibration file of 2026-12-12)

| Take | Run | Frames in the saved map | Copies | Keyframes | Maps | Saved map covers | Wall time |
|---|---|---|---|---|---|---|---|
| test03a | 1 | 1823 of 1839 (99.1 %) | 0 | 492 | 1 | 0.57 to 61.52 s | 353 s |
| test03a | 2 | 1823 (99.1 %) | 0 | 492 | 1 | 0.57 to 61.52 s | 356 s |
| test03a | 3 | 1823 (99.1 %) | 0 | 490 | 1 | 0.57 to 61.52 s | 308 s |
| test03b | 1 | 1640 of 2281 (71.9 %) | 90 | 461 | 3 | 3.03 to 57.75 s | 332 s |
| test03b | 2 | 848 (37.2 %) | 88 | 256 | 4 | 3.03 to 31.29 s | 306 s |
| test03b | 3 | 2190 (96.0 %) | 0 | 675 | 1 | 3.03 to 76.08 s | 304 s |

First map: "New Map created with 457 points" in all runs of test03a, "137
points" in all runs of test03b (fixed RANSAC seed, as on test01).

test03b, from the console logs. Each loss shows as `Fail to track local
map!` printed 90 to 92 times (the 3 s of "recently lost" at 30 fps), then
`Creation of new map`. Run 1: map 0 until 57.75 s (461 keyframes), then two
more maps (map 1: 62 keyframes), one `SYSTEM-> Reseting active map in
monocular case`. Run 2: map 0 until 31.29 s (256 keyframes), then three more
maps, one reset, one `Relocalized!!`. Run 3: no failure message at all. Both
runs with losses print the failure line 275 times (three losses each). No
"Loop detected" or "Merge detected" in any of the six logs. Why run 2 failed
at 31 s where runs 1 and 3 did not: not established; the difference between
runs is thread timing only.

Load during the runs: steps 05 and 06 of test03a were run in the first
minutes of test03b run 1. Runs 2 and 3 had the machine to themselves and gave
the smallest and the largest coverage, so that extra load does not explain
the spread.

### Step 05, alignment (whole walk, vertical = zero)

| Take | Run | Pairs | Scale [m/unit] | Angle [deg] | RMSE 3D [m] | Median h [m] | Max h [m] | evo: \|dR\|, \|dt\| max |
|---|---|---|---|---|---|---|---|---|
| test03a | 1 | 1823 | 15.7157 | 133.2 | 0.909 | 0.750 | 2.225 | 4.4e-09, 3.6e-09 |
| test03a | 2 | 1823 | 15.6516 | 133.1 | 0.961 | 0.794 | 2.367 | 4.3e-09, 4.6e-09 |
| test03a | 3 | 1823 | 15.7972 | 133.3 | 0.855 | 0.701 | 2.115 | 4.7e-09, 3.1e-09 |
| test03b | 1 | 1640 | 7.1132 | 160.1 | 0.966 | 0.885 | 2.249 | 5.0e-09, 4.9e-09 |
| test03b | 2 | 848 | 7.0476 | 157.9 | 0.300 | 0.270 | 0.567 | 4.8e-09, 2.0e-09 |
| test03b | 3 | 2190 | 7.2326 | 161.6 | 1.719 | 1.558 | 3.606 | 4.7e-09, 4.9e-09 |

evo's scale and RMSE equal ours to the digits printed. The rows of test03b
cover different parts of the walk and are not comparable. The scale is 15.7
on test03a, 7.1 on test03b and 3.8 on test01: one unit is the median depth of
the first map of that take.

### Step 06, figures and metrics

Representative run (median ATE RMSE): test03a run 1, test03b run 1. For
test03b this rule picks a run that covers 72 % of the walk; the complete run
is run 3. The rule compares runs of different coverage; left as it is, to
decide if test03b is to be shown.

test03a run 1: error parts RMS along 0.779, cross 0.466, vertical 0.043 m;
path GPS 76.1 m, SLAM 78.5 m. Whole-walk fit d2/d1 0.53, error at the last
frame 1.78 m.

| test03a run 1, aligned on | Ends | d2/d1 | Scale | Rotation vs whole walk | RMSE after (3D / horizontal) | Error at the end | Lowest height |
|---|---|---|---|---|---|---|---|
| first 50 % | 31.0 s | 0.024 | 14.855 | 3.0 deg | 2.47 / 2.45 m | 4.64 m | -0.1 m |
| first 30 % | 18.8 s | 0.0002 | 14.841 | 24.1 deg | 8.54 / 3.59 m | 14.87 m | -13.2 m |

Local scale, 10 s windows (run 1): 14.28, 15.39, 14.77, 15.70, 17.32, 17.34
(ratio 1.21). The 50 % window ends inside the turn on this take.

Map: OpenStreetMap tiles downloaded for both takes and looked at (real map,
not the "Access blocked" picture); plane vs ENU 2.55 mm and 3.16 mm. Both
legs of test03a lie on the mapped roads. Step 07: `drift_video.mp4` for both
(608 and 547 frames); one frame of test03a's checked: the landscape frame is
shown as stored.

### New: viewer run for the demonstration

Our measured runs use `mono_euroc`, whose source switches the viewer off, so
a live run shows only a console. `scripts/run_orbslam3_viewer.sh <take>`
runs the other unmodified example, `mono_tum` (viewer on, `mono_tum.cc` line
50), on the same frames, vocabulary and camera YAML. Read in `mono_tum.cc`:
the frame list is `<sequence>/rgb.txt`, three lines skipped, then `<time in
s> <file relative to the sequence folder>` (lines 157 to 184); frames are
loaded with IMREAD_UNCHANGED and fed at their recorded pace, as in
`mono_euroc`. The script writes `rgb.txt` from `times.txt`. `mono_tum` saves
keyframes only, so this run is for showing, not for numbers; its output goes
to `data/processed/viewer_demo/` (gitignored).

Test on WSLg (`DISPLAY=:0`), test03a, stopped after 100 s: the log shows
"Starting the Viewer", then "New Map created with 457 points", the same first
map as the measured runs.

Later the same day the user ran it from the terminal and reported the two
windows working. Two runs started from here did not complete: in the first
the WSL machine stopped about 3 min in (no error in the Windows logs; the
user was closing windows at the time), in the second the viewer's "Stop"
action fired at 3.8 s of video (`Viewer.cc` 357 to 368: it calls
`System::Shutdown()` and saves the trajectory), after which
`TrackMonocular` returns at once (`System.cc` 404) and the run ends with 21
keyframes. So: do not press "Stop" or close the windows during a run. The
exit crash (code 139, after the file is saved) happens here as well.

### Handout check ("Semester Project VNAV 2026.pdf", read again)

| Handout | State |
|---|---|
| Video while moving, max 1 min | 61.5 s and 76.1 s; accepted by the user |
| GPS at a good frequency | GPX every 2 s (source), SRT every 1 s (cross-check) |
| Frames linked to GPS | every frame has a position, flagged measured or interpolated |
| ORB-SLAM3 visual only, pose file | `CameraTrajectory.txt`, one 6-DoF pose per tracked frame |
| Both trajectories in one frame and unit | figures 1 to 5 per take, metres, East-North |
| Calibration with autofocus off | done, Focus Infinity confirmed |

### Documents

README results rewritten for the three takes; VIVA_PREP Part 2 and the
numbers inside the answers moved to take 3a, with take 3b as the example of
a tracking loss; PORTING_TO_WSL section 6 corrected (it said `mono_euroc`
takes the viewer setting from the settings file or command line; it is fixed
in the source of each example). METHOD.md section 7 still uses test take 1
as its worked example.

### Open points

- Nothing of today is committed yet.
- Which take to show: test03a recommended (three consistent runs).
- Not approved, not done: time-offset estimation; a debug patch to see why
  no loop closed on test02.

### Study guide (PDF)

`docs/STUDY_GUIDE.pdf`, 44 pages, for the viva: the project and figures
explained on take 3a (new text), VIVA_PREP.md, a walkthrough of the main
functions of each script (new text, excerpts copied from the scripts), and
METHOD.md with its equations. It is a snapshot of today: later changes to
the documents or scripts do not appear in it. No result changed.

## 2026-12-28: demonstration window, comments in all scripts

### Demonstration window

`demo_gui.bat` (repository root) starts `scripts/08_demo_gui.py`, which
serves one page, `scripts/demo_gui.html`, to a browser window on this
computer only (127.0.0.1, random port). Purpose: answer the examiner's
questions with a click instead of a typed command.

- 27 views in four groups. Results: both trajectories, map, error, raw
  trajectory, drift, drift video, all runs, numbers. Data: pose file,
  frame-GPS pairs, timeline, GPS track, the transform, tracking per run, the
  checks against evo and the hand calculation. Calibration: intrinsics,
  coverage, per-view error, undistortion, the ORB-SLAM3 YAML. Code: the main
  functions, cut out of the scripts by name with their real line numbers.
- "Run ORB-SLAM3" starts `scripts/run_orbslam3_viewer.sh <take>` in WSL
  (viewer on, output in `data/processed/viewer_demo/`, never in
  `results/orbslam3/`). "Recompute alignment" runs step 05. "Stop" ends the
  job that the window started and nothing else (the job runs in its own
  process group).
- Decisions: Python standard library only, so that it runs with the Windows
  Python without a virtual environment. For that reason it does not read
  `config.yaml` (no PyYAML): the WSL distro, the path of the clone in WSL and
  the take names are constants at the top of the script. It shows files and
  computes nothing, so it cannot change a result.
- Problem and fix: the first version waited for a separate browser process
  to exit and did not notice the window closing. Now the page reports when
  it closes, and the program ends 3 s later (or after 180 s without any
  request).
- Checks: every view for every take answers (test02 has no report; its
  result views say so in plain words); a file outside `results/` and
  `calib/` is refused (404); a request with a wrong host name or without the
  page's token is refused (403); video seeking works (206). "Recompute
  alignment" on test03a: 9 s, scale 15.7157 / 15.6516 / 15.7972, RMSE 0.909 /
  0.961 / 0.855 m, equal to evo. "Run ORB-SLAM3": viewer started, map
  created with 457 points, Stop ended it and no `mono_tum` process was left.
- Known: "Recompute alignment" rewrites `results/alignment/<take>/` in the
  WSL clone. The numbers are the same, but git then lists the CSV files as
  modified (line endings only; `git checkout -- results/alignment` undoes
  it). Playback of the drift video inside the window was not watched; the
  file is served correctly.

### Comments

172 explaining comments added to the scripts in `scripts/` and `setup/`
(Python and bash), each above the line it explains. No code line changed:
for every Python file the parsed program (`ast.dump`) is identical before
and after, and for the bash files the non-comment lines are identical and
`bash -n` passes. `docs/STUDY_GUIDE.pdf` rebuilt, because its code excerpts
carry the scripts' line numbers; it also names the demonstration window now.

### Commands file

`docs/COMMANDS.md`: what to type when asked to run something by hand, with a
short explanation of each command and its output. Every command in it was
run in the WSL clone today (after `git pull` there, now at the same commit
as the Windows checkout). Measured: step 04 2 s, step 05 3 s, step 06 7 s on
test03a, all with the same numbers as before. After these re-runs git lists
the CSV files (line endings only) and the figure PDFs (6 bytes, the creation
date) as modified; the PNGs, `metrics.json` and the sync files are
byte-identical. Ctrl+C in the terminal ends a viewer run and leaves no
`mono_tum` process (tested by sending the same signal after 30 s). Not timed:
a complete viewer run, step 07, the calibration steps, the public test.

### Instructor questions

`docs/INSTRUCTOR_QUESTIONS.md`: questions the instructor asked other groups
today, each with a short answer and a command that shows it. So far: how the
GPS coordinates were obtained, their form, how GPS is linked to the frames,
print the covariance matrix, print the pose. Read from the raw file for it:
`20261227.gpx` is GPX 1.0 from GPSLogger 138, 101 fixes, latitude and
longitude with 7 to 8 decimals, 12 to 33 satellites, HDOP 0.5 to 0.7. The
cross-covariance of run 1 of test03a (rows E, N, U; columns SLAM x, y, z):
(-1.8149, 0.1267, -4.9214), (9.4071, -0.3544, -3.0875), (0, 0, 0); singular
values 9.9098, 5.2419, 0. `docs/COMMANDS.md` got the covariance command and a
note on the "No module named 'yaml'" error (wrong Python).
