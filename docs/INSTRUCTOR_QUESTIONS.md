# Questions the instructor asked

Questions the instructor asked other groups in the demonstration, each with
a short answer to say and a command that shows it. Numbers are from take 3a
(`test03a`), run 1. All commands are typed in the Ubuntu (WSL) terminal:

```bash
wsl -d Ubuntu-24.04
cd ~/vnav_project
```

More commands are in [COMMANDS.md](COMMANDS.md); the longer list of expected
questions is in [VIVA_PREP.md](VIVA_PREP.md).

| # | Question |
|---|---|
| 1 | How did you get the GPS coordinates? |
| 2 | In which form are the GPS coordinates? |
| 3 | How is GPS aligned with the video frames? |
| 4 | Print the covariance matrix. |
| 5 | Print the pose. |

## 1. How did you get the GPS coordinates?

**Say.**

- From the phone's own GPS receiver, on the same phone that recorded the
  video. The app **GPSLogger** ran in the background during the walk and
  wrote every fix to a file, `20261227.gpx`.
- We set it to log only true satellite fixes (not network or fused
  positions), with no distance or accuracy filter, so nothing is smoothed or
  dropped by the app.
- It gave one fix every 2 s. The file of that day has 101 fixes; the 44 that
  fall within the video of take 3a (plus 10 s before and after) are used.
- Quality as recorded in the file: 12 to 33 satellites, HDOP 0.5 to 0.7.
- A second source, as a check only: Open Camera wrote the location into the
  video's subtitle file (`.srt`) once per second. Its positions are coarser,
  so we use that file for the clock (question 3) and to cross-check the
  track: the two sources are 1.24 m apart (median).
- We copied the `.gpx` and `.srt` files from the phone into `data/raw/`.

**Show.**

```bash
head -c 330 data/raw/gps/20261227.gpx
grep -c "<trkpt" data/raw/gps/20261227.gpx
```

The first shows the file header with `creator="GPSLogger 138"`, the second
counts the fixes: 101.

## 2. In which form are the GPS coordinates?

**Say.** They go through three forms.

1. **As recorded: latitude and longitude in decimal degrees** on the WGS-84
   ellipsoid, with the height in metres and the time in UTC. The file is a
   GPX file, which is XML: one `<trkpt>` element per fix.
2. **Converted: East, North, Up in metres** in a local frame whose origin is
   the first fix used. Degrees are angles on a curved Earth, not distances,
   and one degree of longitude is shorter than one degree of latitude here,
   so we cannot compare degrees with a trajectory. The conversion goes from
   latitude, longitude, height to Earth-centred X, Y, Z (ECEF) and then
   rotates into East, North, Up at the origin. We use `pymap3d` and checked
   one point against our own formula: difference 0.000 mm.
3. **For the alignment: (East, North, 0).** The Up value is set to 0, because
   phone altitude is too noisy and the street is flat.

**Show.** One fix as recorded (line 20 of the file):

```bash
sed -n 20p data/raw/gps/20261227.gpx
```

```
<trkpt lat="33.52…" lon="73.07…"><ele>457.238525390625</ele>
<time>2026-12-27T11:18:01.000Z</time><course>254.1</course><speed>1.23</speed>
<geoidheight>-38.0</geoidheight><src>gps</src><sat>30</sat><hdop>0.6</hdop>
<vdop>0.6</vdop><pdop>0.9</pdop></trkpt>
```

(It is one line in the file; the coordinates are shortened here.)

| Field | Meaning |
|---|---|
| `lat`, `lon` | latitude and longitude in decimal degrees, 7 to 8 decimals |
| `ele` | height in metres |
| `time` | time of the fix in UTC (`Z`), with milliseconds |
| `speed`, `course` | speed in m/s and direction of travel in degrees |
| `src` | `gps`: a satellite fix |
| `sat` | number of satellites |
| `hdop` | horizontal dilution of precision; below 1 is good geometry |

Eight decimals of a degree is about 1 mm. That is the resolution of the
number, not the accuracy: a phone fix is accurate to a few metres.

The same positions after the conversion, one row per frame:

```bash
head -3 data/processed/sequences/test03a/frame_gps.csv
```

The columns `lat, lon, alt_m` are form 1 and `e_m, n_m, u_m` are form 2.

The conversion check, printed by the script (line "ENU check"):

```bash
.venv/bin/python scripts/04_sync_gps.py --take test03a
```

## 3. How is GPS aligned with the video frames?

**Say.**

1. Every frame has its own time, read from the video file (its presentation
   timestamp), in seconds since the video start.
2. Open Camera's subtitle file gives the phone clock at each video second,
   so we know the video start in UTC. The MP4 creation time agrees to 0.30 s.
3. Each GPS fix has a UTC time. Fix time minus video start is the fix's time
   on the video's clock.
4. Fixes come every 2 s, frames every 33 ms. Each frame's position is
   interpolated linearly between the fix before and the fix after it, in
   East-North-Up metres.
5. No extrapolation outside the fixes, and no interpolation across a gap
   longer than 5 s. Take 3a: 34 frames coincide with a fix, 1805 are
   interpolated, none is without GPS.

**Show.**

```bash
sed -n 1,4p data/raw/test03/VID_20261227_161751.srt
head -5 data/processed/sequences/test03a/frame_gps.csv
explorer.exe "$(wslpath -w results/sync/test03a)"
```

The first is one subtitle entry: video time, phone clock, position. The
second is the result, with the flag `measured` or `interpolated` per frame.
The third opens the timeline picture (`sync_timeline.png`): GPS fixes and
frames on one time axis.

## 4. Print the covariance matrix

**Say.** It is the cross-covariance between the GPS positions and the SLAM
positions, after subtracting each set's mean. Umeyama's method takes its SVD
to get the rotation and the scale. It is `cov` on line 56 of
`scripts/05_align_trajectory.py`.

**Show.** Paste the whole block:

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

```
[[-1.8149  0.1267 -4.9214]
 [ 9.4071 -0.3544 -3.0875]
 [ 0.      0.      0.    ]]
singular values: [9.9098 5.2419 0.    ]
```

- Rows are GPS East, North, Up; columns are SLAM x, y, z; 1823 pairs.
- The Up row is zero because the GPS height is set to 0.
- Two singular values are not zero: the walk spreads in two directions (the
  L shape), which is enough to determine the rotation.
- Their sum divided by the variance of the SLAM points is the scale, 15.72 m
  per SLAM unit.
- If the question is about the uncertainty of a pose: ORB-SLAM3 writes no
  covariance of its poses; the pose file holds only the poses.

## 5. Print the pose

**Say.** ORB-SLAM3 wrote one line per tracked frame, 1823 lines. A line is
the 6-DoF pose of the camera in the SLAM world frame: 3 numbers for the
position and 4 for the orientation.

**Show.**

```bash
head -1 results/orbslam3/test03a/run1/CameraTrajectory.txt
sed -n 1000p results/orbslam3/test03a/run1/CameraTrajectory.txt
wc -l results/orbslam3/test03a/run1/CameraTrajectory.txt
```

```
568388889.000000 -0.002502445 0.000865450 0.000883846 0.008000973 0.004707881 -0.006966006 0.999932647
33920044444.000004 0.814365625 -0.047597125 1.930746794 -0.029920606 0.927860916 0.103074290 0.357148021
```

| Numbers | Meaning |
|---|---|
| 1st | time in nanoseconds since the video start (the frame's file name) |
| 2nd to 4th | x, y, z: the camera centre, in SLAM units (not metres) |
| 5th to 8th | qx, qy, qz, qw: the orientation as a quaternion |

- It is the pose camera to world (Twc), so x, y, z is directly where the
  camera is.
- First line, at 0.568 s: position almost (0, 0, 0) and quaternion almost
  (0, 0, 0, 1) = no rotation, because the world frame is the camera at the
  first keyframe.
- Line 1000, at 33.92 s: the camera is 1.93 units forward (z) and has
  turned.
