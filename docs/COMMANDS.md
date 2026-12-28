# Commands for the demonstration

What to type when the instructor asks to see something run by hand, and one
or two sentences to say while it runs. Every command here was run on this
laptop on 2026-12-28; the times are from those runs.

The same things are behind the buttons of the demonstration window
(double-click `demo_gui.bat` in the project folder on Windows).

## 0. Open the terminal

In Windows, open PowerShell or Windows Terminal and type:

```bash
wsl -d Ubuntu-24.04
cd ~/vnav_project
```

All commands below are typed there, in that folder. ORB-SLAM3 is built only
inside Ubuntu (WSL2); Windows just shows the windows.

`ModuleNotFoundError: No module named 'yaml'` means the command was started
with the wrong Python: the Windows one, or plain `python` in Ubuntu. Start
every Python step with `.venv/bin/python`, in the WSL terminal.

Takes: `test03a` is the main result. `test03b`, `test01` and `test02` are
the other takes; put their name in place of `test03a` in any command.

## Quick list

| Asked to | Type |
|---|---|
| run SLAM and watch it | `bash scripts/run_orbslam3_viewer.sh test03a` |
| show the pose file | `head -3 results/orbslam3/test03a/run1/CameraTrajectory.txt` |
| show how much was tracked | `cat results/orbslam3/test03a/summary.txt` |
| show frames and their times | `head -3 data/processed/sequences/test03a/times.txt` |
| show GPS linked to the frames | `head -5 data/processed/sequences/test03a/frame_gps.csv` |
| run the GPS synchronisation | `.venv/bin/python scripts/04_sync_gps.py --take test03a` |
| run the alignment | `.venv/bin/python scripts/05_align_trajectory.py --take test03a` |
| check the alignment with evo | see section 6 |
| print the covariance matrix | see section 6 |
| make the figures and numbers | `.venv/bin/python scripts/06_results.py --take test03a` |
| open the figures | `explorer.exe "$(wslpath -w results/report/test03a)"` |
| show the calibration | `cat calib/phone_camera.yaml` |
| show the Umeyama code | `sed -n 47,65p scripts/05_align_trajectory.py` |
| undo everything a re-run changed | `git checkout -- results calib` |

## 1. Run ORB-SLAM3 and watch it

```bash
bash scripts/run_orbslam3_viewer.sh test03a
```

**What happens.** It loads the ORB vocabulary (about 10 s, nothing visible),
then two windows open: the current frame with green squares on the tracked
features, and the map with the camera (green), the keyframes (blue), all map
points (black) and the points tracking uses right now (red). The frames are
fed at the speed they were recorded.

**What to say.**

- This is the unmodified ORB-SLAM3 example `mono_tum`: one camera, no IMU,
  no GPS. Its three inputs are the vocabulary, our camera YAML from the
  calibration, and the folder of frames.
- The map appears only once the camera has moved enough to triangulate the
  first points; one camera cannot see depth from a single image. The log
  then has a line like "New Map created with 457 points".
- The map has no metres. Its unit is arbitrary, which is why we need GPS
  and the alignment afterwards.

**Rules.**

- Do **not** press "Stop" in the map window and do not close the windows:
  that ends tracking at once.
- To end the run early, press **Ctrl+C in the terminal**. Nothing is left
  running.
- Left to itself it runs through the whole video; expect about as long as a
  measured run (5 to 6 minutes for take 3a). We did not time a complete
  viewer run.
- At the end it prints "NOTE: mono_tum crashed on exit (code 139) after
  saving the trajectory, as known". That is ORB-SLAM3's viewer closing, after
  the file is written; it is not a failure of the run.
- This run is for watching. It writes to `data/processed/viewer_demo/` and
  never touches the measured results.

The log of that run, while it runs or after:

```bash
tail -5 data/processed/viewer_demo/test03a/console.log
```

## 2. The measured runs (do not start during the demonstration)

```bash
bash scripts/run_orbslam3.sh test03a 3
```

This is how the results were made: the example `mono_euroc`, viewer off, 3
runs, because ORB-SLAM3 does not give exactly the same result twice.

**Why not now:** it deletes `results/orbslam3/test03a/run1` to `run3` and
writes new ones. Each run took 308 to 356 s, and the new numbers would differ
slightly from the report. If it was started by mistake, press Ctrl+C and
restore the files with section 10.

Show the result of the measured runs instead:

```bash
cat results/orbslam3/test03a/summary.txt
```

Each line is one run: 1823 of 1839 frames tracked (99.1 %), 492 keyframes
(490 in run 3), 1 map, tracked from 0.57 s to the end. The 16 missing frames are the ones
before the map was initialised.

For a take where tracking was lost (take 3b, run 1):

```bash
cat results/orbslam3/test03b/summary.txt
grep -c "Fail to track local map" results/orbslam3/test03b/run1/console.log
```

## 3. The pose file

```bash
head -3 results/orbslam3/test03a/run1/CameraTrajectory.txt
wc -l   results/orbslam3/test03a/run1/CameraTrajectory.txt
```

One line per tracked frame, 1823 lines. The 8 numbers of a line are

```
time [ns]   x  y  z   qx  qy  qz  qw
```

- time: nanoseconds since the video start, the same number as the frame's
  file name.
- x, y, z: the camera centre in the SLAM world frame, in SLAM units (not
  metres).
- qx, qy, qz, qw: the camera's orientation as a quaternion.
- Together this is the 6-DoF pose, camera to world (Twc). The first line is
  almost (0, 0, 0) with quaternion (0, 0, 0, 1) because the world frame is
  the camera at the first keyframe.

## 4. Frames and timestamps

```bash
ls data/processed/sequences/test03a/mav0/cam0/data | head -3
head -3 data/processed/sequences/test03a/times.txt
ls data/processed/sequences/test03a/mav0/cam0/data | wc -l
```

1839 PNG frames. Each file is named by its presentation timestamp in
nanoseconds, read from the video with ffprobe, not computed as frame number
divided by 30. `times.txt` is the same list, which ORB-SLAM3 reads.

Re-making the frames (`scripts/03_extract_frames.py`) deletes and rewrites
that folder; it is not needed in the demonstration.

## 5. GPS for every frame

Show the result:

```bash
head -5 data/processed/sequences/test03a/frame_gps.csv
```

Columns: frame number, time, image file, a flag (`measured` when a GPS fix
falls on that frame, `interpolated` between two fixes), latitude, longitude,
height, and the same position in East, North, Up metres.

Run it again (2 s):

```bash
.venv/bin/python scripts/04_sync_gps.py --take test03a
```

What its output says:

- "video start (UTC) from SRT": the subtitle file gives the phone clock at each video
  second, so we know the video's start in UTC. The MP4 creation time agrees
  to 0.30 s.
- "GPX fixes used: 44": one fix every 2 s from the GPS logger.
- "ENU check": one point converted to metres by `pymap3d` and by our own
  formula through ECEF; difference 0.000 mm.
- "frames: 1839, measured 34, interpolated 1805, no GPS 0".

The two pictures of this step:

```bash
explorer.exe "$(wslpath -w results/sync/test03a)"
```

## 6. The alignment (one frame, one unit)

```bash
.venv/bin/python scripts/05_align_trajectory.py --take test03a
```

Takes 3 s. It finds the scale s, rotation R and translation t that put the
SLAM positions onto the GPS positions (Umeyama), for each of the 3 runs.

Reading one output line (run 1):

| Column | Value | Meaning |
|---|---|---|
| pairs | 1823 | frames that have both a SLAM pose and a GPS position |
| scale | 15.7157 | one SLAM unit is 15.7 m |
| RMSE 3D | 0.909 | the ATE: root mean square distance SLAM to GPS, in metres |
| median h, max h | 0.750, 2.225 | horizontal error in metres |
| evo scale, evo RMSE | 15.7157, 0.909 | the same from the evo program |
| \|dR\|max, \|dt\|max | 4e-09 | difference between our R, t and evo's |

The transform itself, and the function:

```bash
cat results/alignment/test03a/run1/alignment.json
sed -n 47,65p scripts/05_align_trajectory.py
```

The covariance matrix that Umeyama decomposes (`cov`, line 56 of the script),
printed for run 1. Paste the whole block:

```bash
.venv/bin/python -c "
import numpy as np
np.set_printoptions(precision=4, suppress=True)
x = np.loadtxt('results/alignment/test03a/run1/slam_tum.txt')[:, 1:4]
y = np.loadtxt('results/alignment/test03a/run1/gps_tum.txt')[:, 1:4]
xc, yc = x - x.mean(0), y - y.mean(0)
cov = yc.T @ xc / len(x)
print(cov)
print('singular values:', np.linalg.svd(cov)[1])
"
```

It prints

```
[[-1.8149  0.1267 -4.9214]
 [ 9.4071 -0.3544 -3.0875]
 [ 0.      0.      0.    ]]
singular values: [9.9098 5.2419 0.    ]
```

- It is the cross-covariance of the 1823 paired positions, centred on their
  means: rows are GPS East, North, Up; columns are SLAM x, y, z. `x` and `y`
  are the two files the script wrote for evo, the same pairs it aligned.
- The Up row is zero because the GPS height is set to 0 (phone altitude is
  too noisy).
- Two singular values are not zero: the walk spreads in two directions (the
  L shape), which is enough to determine the rotation.
- The scale comes from them: their sum divided by the variance of the SLAM
  points is 15.72 m per SLAM unit.
- ORB-SLAM3 itself writes no covariance (uncertainty) of its poses; the pose
  file holds only the poses.

evo by hand, to show the cross-check is independent of our code:

```bash
.venv/bin/evo_ape tum results/alignment/test03a/run1/gps_tum.txt \
    results/alignment/test03a/run1/slam_tum.txt --align --correct_scale -v
```

It prints its own rotation, translation, "Scale correction:
15.715687483862713" and "rmse 0.908671".

## 7. Figures and numbers

```bash
.venv/bin/python scripts/06_results.py --take test03a
```

Takes 7 s. It writes the five figures and `results/metrics.json`, and prints
the table that is in the README (scale, ATE, path lengths).

Open the figures in Windows:

```bash
explorer.exe "$(wslpath -w results/report/test03a)"
```

| File | Shows |
|---|---|
| `fig1_overlay.png` | GPS and aligned ORB-SLAM3 from above, in metres |
| `fig2_error.png` | error against time, all runs; along, across, vertical |
| `fig3_raw_slam.png` | the SLAM trajectory before alignment: own frame, own unit |
| `fig4_drift.png` | aligned on the first 50 % and 30 % only: the error grows |
| `fig5_map.png` | both tracks on the street map |
| `drift_video.mp4` | the walk, the map and the growing error together |

The drift video is made by `.venv/bin/python scripts/07_drift_video.py
--take test03a`. It overwrites the video; we did not time it today, so play
the existing one.

## 8. Calibration

```bash
cat calib/phone_camera.yaml
cat calib/report/joint/calibration_report.md
explorer.exe "$(wslpath -w calib/report/joint)"
```

The YAML is what ORB-SLAM3 reads: fx 1462.57, fy 1468.53, cx 922.22, cy
539.06 pixels at 1920 x 1080, and the five distortion coefficients. The
report: 97 views of the two boards, RMS reprojection error 0.40 px. The
folder has the corner coverage, the per-view error and the undistortion
check.

The calibration itself is `scripts/01_extract_calib_frames.py` then
`scripts/02_calibrate_camera.py` (no arguments). They read the calibration
videos again and take longer; not timed today, so show the report.

## 9. Build, settings, code

```bash
cat setup/versions.txt
ls third_party/ORB_SLAM3/Examples/Monocular/
cat config.yaml
```

- `versions.txt`: the ORB-SLAM3 and Pangolin commits and the one patch
  (C++14, needed to compile). ORB-SLAM3 itself is not changed.
- `config.yaml`: every path and parameter of the project.

Each step is one script in `scripts/`, with comments. To show a function:

```bash
grep -n "^def " scripts/04_sync_gps.py
sed -n 135,148p scripts/04_sync_gps.py
```

The first lists the functions with their line numbers, the second prints the
lines you choose (here `interpolate_at`).

The build check on a public sequence (TUM fr1/xyz, opens the viewer; not
timed today):

```bash
bash setup/test_public_sequence.sh
```

## 10. If a re-run changed something

Steps 04 to 06 give the same numbers every time. After them `git status`
still lists some CSV and PDF files as modified: the CSVs differ in line
endings only and the PDFs in their creation date only. To go back to the
committed files:

```bash
git status --short
git checkout -- results calib
```

This also brings back the measured runs if `run_orbslam3.sh` was started by
mistake. It does not touch the scripts or the documents.
