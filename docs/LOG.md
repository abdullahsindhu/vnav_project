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
