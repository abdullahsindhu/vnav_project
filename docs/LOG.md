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
