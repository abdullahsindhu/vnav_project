# Method: the maths and the reasoning, step by step

This document grows with the project. Each phase adds a section that explains
what is done, in which coordinate frame and units, and why. Numbers that come
from our own data are added only after the run that produced them. Where an
example uses assumed values, it says so.

Contents so far:

1. [Why the recording rules matter](#1-why-the-recording-rules-matter) (Phase 1)
2. [The software we build, and how we know it works](#2-the-software-we-build-and-how-we-know-it-works) (Phase 2)
3. [Camera calibration](#3-camera-calibration) (Phase 3)

---

## 1. Why the recording rules matter

The field checklist is [RECORDING_PROTOCOL.md](RECORDING_PROTOCOL.md). Every
rule in it protects one of four things: the camera model stays fixed, each image
is geometrically consistent, ORB-SLAM3 can start, and the final comparison with
GPS is well determined.

### 1.1 Fixed intrinsics

**The model.** ORB-SLAM3 treats the camera as a pinhole with lens distortion.
A 3D point $(X, Y, Z)$ in the camera frame (x right, y down, z forward, metres)
is projected to pixel $(u, v)$ by

$$
u = f_x \frac{X}{Z} + c_x, \qquad v = f_y \frac{Y}{Z} + c_y
$$

- $f_x, f_y$: focal length in **pixels** (focal length in mm divided by the pixel size in mm).
- $c_x, c_y$: principal point in pixels, the place where the optical axis meets the image.
- Distortion coefficients $k_1, k_2, p_1, p_2, k_3$ bend the ideal ray slightly (Phase 3).

These numbers are the *intrinsics*. We measure them once with the checkerboard
and give them to ORB-SLAM3 in a YAML file. ORB-SLAM3 then assumes they hold for
**every frame** of the video. It converts each pixel into a viewing ray using
them, and all of its geometry (triangulation, pose estimation, bundle
adjustment) is built on those rays. If the real camera differs from the YAML,
every ray is slightly wrong and the error shows up as drift, scale drift, or
lost tracking.

So everything that changes the mapping from rays to pixels must be frozen:

| Rule | What would change otherwise |
|---|---|
| Autofocus off | Focusing moves the lens, which changes $f_x, f_y$ (below). |
| Same lens, no zoom | A different lens is a different camera. Digital zoom crops and rescales, which changes $f$ and $c$. |
| Same resolution and frame rate mode | Video modes can use different sensor crops and scalings, so $f$ and $c$ differ between modes. |
| Stabilization off | See below. |
| Same way up | Turning the phone by 180 degrees turns the image about its centre, so $c_x \to W - c_x$, $c_y \to H - c_y$, and the tangential distortion flips sign. |
| HDR and filters off | They may merge or warp frames, and add processing delay. |

**Why focus changes the focal length.** For a thin lens of focal length $f$
focused on an object at distance $d$, the sensor sits at the image distance $i$:

$$
\frac{1}{f} = \frac{1}{d} + \frac{1}{i}
\quad\Rightarrow\quad
i = \frac{f\,d}{d - f} = f\left(1 + \frac{f}{d - f}\right)
$$

The pinhole focal length that calibration measures is this distance $i$ (in
pixels), not $f$ itself. Focused at infinity, $i = f$. Focused closer, $i$
grows. Illustration with an assumed lens of $f = 5$ mm (a typical order of
magnitude for a phone main camera; our phone's real value comes from Phase 3):

| Focus distance $d$ | Change in $f_x$ relative to infinity focus |
|---|---|
| 0.1 m | +5.3 % |
| 0.3 m | +1.7 % |
| 0.5 m | +1.0 % |
| 1 m | +0.5 % |
| 3 m | +0.17 % |
| infinity | 0 |

A 1 % error in $f_x$ moves a point that is 800 px from the image centre by
8 px. Feature matching in ORB-SLAM3 works at the level of about one pixel, so
this is a large error. With autofocus running, the error would also change from
frame to frame.

This is the reason for calibrating and recording with the **same** focus
setting, and the reason the protocol picks *infinity*: the walk looks at things
metres away, and "infinity" is a setting we can reproduce exactly on another
day. The price is that the checkerboard, held at about a metre, is slightly out
of focus. That is acceptable: defocus blur is symmetric, so it smears a corner
without shifting it, and the sub-pixel corner finder locates the centre of the
symmetric pattern.

**Why stabilization must be off.** Electronic image stabilization (EIS) crops a
window out of the sensor image and moves and warps that window in every frame
to cancel hand shake. In terms of the model, $c_x, c_y$ (and with warping, the
whole mapping) become different for each frame and unknown to us. The shake
that EIS hides is exactly the motion ORB-SLAM3 is trying to measure. Optical
stabilization (OIS) moves the lens or sensor physically and has a similar, but
smaller, effect on the principal point. Open Camera can only switch off the
digital part. If the phone has OIS that cannot be disabled, we note it as an
error source.

### 1.2 Rolling shutter

Phone sensors do not expose the whole image at one instant. They read it row by
row from top to bottom, over a readout time $t_r$ of the order of 10 to 30 ms
(an assumed typical range, not measured for our phone). ORB-SLAM3 assumes a
*global* shutter: one pose per image.

If the camera rotates with angular rate $\omega$ during the readout, the bottom
row sees the scene rotated by $\omega\, t_r$ relative to the top row, and the
image is sheared by about

$$
\Delta u \approx f_x \,\omega\, t_r \quad \text{(pixels, with } \omega \text{ in rad/s)}
$$

Example with assumed values $f_x = 1400$ px, $t_r = 20$ ms:

| Motion | $\omega$ | Shear between top and bottom row |
|---|---|---|
| Fast pan | 90 deg/s | about 44 px |
| Slow turn while walking | 20 deg/s | about 10 px |
| Steady walking, small wobble | 5 deg/s | about 2 px |

Translation matters much less at walking speed: at 1.4 m/s the camera moves
28 mm in 20 ms, which shifts a point 5 m away by about 8 px at most, and far
points by almost nothing.

Hence the rules: no fast pans, walk turns as a wide curve, hold the phone with
both hands. The same motion also causes **motion blur** during the exposure
time, which is why we record in daylight (short exposure) and why a locked
exposure is useful only when the light is even.

### 1.3 Monocular initialization

One image gives directions to points, not distances. ORB-SLAM3 can only create
its first 3D map from **two views taken from different positions**: it matches
ORB features between them, estimates the relative motion (the ORB-SLAM papers
describe fitting a homography and a fundamental matrix and choosing the better
model), and triangulates the matched points.

Triangulation needs **parallax**: the two rays to a point must meet at a
non-zero angle. That angle is roughly

$$
\alpha \approx \frac{b_\perp}{Z}
$$

where $b_\perp$ is the camera displacement perpendicular to the ray and $Z$ the
distance of the point.

- **Pure rotation** (turning on the spot, or standing still and panning) has
  $b = 0$: no parallax, no depth, no initialization. If it happens later in the
  walk, tracking can be lost for the same reason.
- **Forward walking** gives parallax for points off to the sides and none for
  the point straight ahead, so nearby textured structure at the sides helps.
- **Far-away scenes** (open field, distant skyline) give little parallax for
  the same baseline.

Hence: after pressing record we stand still (section 1.4 explains why), then
walk straight and smoothly for a few seconds past textured, fairly close
objects before making any turn. ORB-SLAM3 will not produce poses for the frames
before it has initialized. That is expected, and Phase 5 reports how many frames
were tracked. The exact conditions in the code (minimum parallax, number of
points) will be read from the ORB-SLAM3 source in Phase 5 and added here.

The first map also fixes two arbitrary choices that Phase 6 has to undo:

- the **world frame** is wherever the camera was at initialization;
- the **scale** is arbitrary, because scaling the whole scene and the camera
  motion by the same factor produces exactly the same images.

### 1.4 What the phone's GPS gives us, and how it is stored

A phone GNSS receiver reports latitude and longitude (degrees, WGS-84), usually
once per second, with a typical error of a few metres under open sky. The error
is larger near buildings and trees (reflected signals) and in the first minute
after switching on. The error is also *correlated in time*: consecutive fixes
tend to be wrong in the same direction.

Rules that follow: open sky, wait for the fix to settle, and stand still for a
few seconds at the start and at the end. The still periods give several fixes
of the same place (their average is a better start and end point), and the
moment we start walking is visible in both the GPS track and the video, which
lets us check the time synchronization later.

**What Open Camera writes** (read from its source code, see LOG.md):

- A subtitle (`.srt`) file next to the video, one entry per second. Each entry
  holds the phone's date and time and the latest position.
- Coordinates are formatted with Android's `Location.convert(..., FORMAT_DEGREES)`,
  which uses the pattern `###.#####`: **at most 5 decimals**.
  One degree of latitude is about 111 km, so $10^{-5}$ degrees is about 1.1 m.
  Longitude is finer by the factor $\cos(\text{latitude})$. Rounding to this
  grid adds up to about half a step of error per axis and makes a slow walk
  look like a staircase.
- Entry times are snapped to whole seconds of the phone clock, and the position
  is the last one received, so it can be up to 1 s old. At walking speed that is
  up to about 1.4 m along the path.
- If the GPS has no fix, Open Camera falls back to the network position (Wi-Fi
  and cell towers), which can be wrong by tens of metres, without marking it.
- With the option "Degrees/minutes/seconds" the position is stored in whole
  arc-seconds, about 31 m. That option must never be used.

**Why a second logger runs in parallel.** GPSLogger stores each fix with full
precision and its own UTC time, and can be limited to true GPS fixes. The `.srt`
is still valuable even if we use GPSLogger for positions: each of its entries
pairs a video time with a clock time, which is the link between the video
timeline and UTC. Which source is used for positions is decided in Phase 4 with
real files in hand.

### 1.5 Alignment conditioning: why the route needs a turn and some length

In Phase 6 we estimate one similarity transform (scale $s$, rotation $R$,
translation $t$) that maps ORB-SLAM3 positions $x_i$ onto GPS positions $y_i$
in metres:

$$
y_i \approx s\,R\,x_i + t
$$

How well $s$, $R$, $t$ can be estimated depends on the *shape* and *size* of
the path, which we choose now.

**Shape.** The rotation is found from the covariance between the two centred
point sets,

$$
\Sigma_{xy} = \frac{1}{N}\sum_{i=1}^{N} (y_i - \bar{y})(x_i - \bar{x})^{\mathsf T}
$$

Umeyama's solution is unique only if this $3\times 3$ matrix has rank 2 or 3.
For a perfectly **straight** walk all points lie on one line, the rank is 1,
and any rotation *about that line* fits equally well. Physically: a straight
line tells us which way is "forward", but not which way is "up" or "left". With
real, noisy data the alignment would then pick that rotation from noise. A path
with a **turn** (L or U shape) spans a plane, the rank is 2, and the rotation
is fully determined.

**Size.** GPS noise does not shrink when the path shrinks. Let $\sigma$ be the
GPS error per axis and $\rho$ the RMS distance of the path points from their
centroid (the "spread" of the path). For $N$ independent points, the least
squares estimates have approximately

$$
\frac{\sigma_s}{s} \approx \frac{\sigma}{\rho\sqrt{N}}, \qquad
\sigma_\theta \approx \frac{\sigma}{\rho\sqrt{N}} \ \text{rad}
$$

Because GPS errors are correlated in time, the effective $N$ is much smaller
than the number of fixes. Illustration with assumed values $\sigma = 3$ m,
$\rho = 20$ m and an effective $N = 10$: about 5 % uncertainty in scale and
about 3 degrees in heading. Halving the size of the route doubles both. So we
use the full minute the handout allows and make both legs of the L long.

### 1.6 The calibration target

- **9 x 6 inner corners** (10 x 7 squares): one count odd, one even, so the
  board is not the same after a 180 degree turn and the corner order is always
  unambiguous.
- **Flat and rigid**: calibration assumes all corners lie in one plane ($Z = 0$
  in the board frame). A bent sheet breaks that assumption and the error goes
  straight into the distortion coefficients.
- **Whole image covered, corners included**: lens distortion grows with the
  distance from the image centre, so it can only be measured where there are
  points.
- **Tilted views**: with only straight-on views, a larger focal length and a
  larger distance to the board produce nearly the same image, so $f$ is poorly
  determined. Tilt creates perspective foreshortening, which separates them.
- **Measured square size**: it sets the unit of the board coordinates, and
  therefore of the estimated board-to-camera distances. The intrinsics do not
  depend on it (shown in Phase 3). We still record it, to keep the calibration
  report in true millimetres.

---

## 2. The software we build, and how we know it works

### 2.1 What gets compiled

ORB-SLAM3 is a C++ program built from source. `setup/build_orbslam3.sh` builds
these pieces, in this order:

| Piece | Where it comes from | What ORB-SLAM3 uses it for |
|---|---|---|
| Eigen 3.4 | apt | Vectors, matrices, quaternions. Header-only. |
| OpenCV 4.6 | apt | Reading images, FAST corner detection, image pyramids, undistortion. |
| Boost serialization | apt | Saving and loading maps. |
| Pangolin v0.9.1 | built by us | The 3D viewer window (OpenGL). Not needed for the SLAM maths. |
| DBoW2 | bundled with ORB-SLAM3 | Bag-of-words place recognition: relocalization and loop detection. |
| g2o | bundled | Graph optimization: bundle adjustment and pose-graph optimization. |
| Sophus | bundled, headers only | Rigid-body transforms as the Lie groups SO(3), SE(3), Sim(3). |
| ORB vocabulary | bundled, 145 MB text file | The "dictionary" of visual words that DBoW2 uses. Trained offline by the authors, loaded at every start. |
| `libORB_SLAM3.so` | built by us | The SLAM system itself. |
| `mono_tum`, `mono_euroc` | built by us | Small example programs that feed images to the library and save the trajectory. |

Everything is built inside `third_party/`. Nothing is installed into system
folders, so deleting `third_party/` removes it all, and the same script
rebuilds it on another machine. Compiled files are never copied between
machines: they are built with `-march=native`, which means "use every
instruction this CPU has", so they may not even run on a different CPU.

### 2.2 The one change to ORB-SLAM3

We change two lines of ORB-SLAM3's `CMakeLists.txt` so that it compiles as
C++14 instead of C++11 (`setup/patches/orbslam3-01-cxx14.patch`). The reason is
a version mismatch between two pieces of software written years apart:
ORB-SLAM3's viewer includes Pangolin's header files, and current Pangolin
headers use small library helpers (`std::decay_t`, `std::enable_if_t`) that
only exist from C++14 on. No ORB-SLAM3 algorithm code is touched. The exact
error and the alternatives are in `setup/patches/README.md`.

### 2.3 The test on a public sequence

Before trusting the build with our own video, we run it on a sequence where
the true camera motion is known: **TUM RGB-D freiburg1_xyz**. A handheld camera
is moved along the x, y and z axes over a desk for 26.6 s (798 images,
640 x 480, 30 fps). The dataset includes a ground-truth trajectory measured by
a motion-capture system. We use only the colour images, so this is the same
monocular mode as our project.

**The output file.** `mono_tum` saves `KeyFrameTrajectory.txt`. From
`System::SaveKeyFrameTrajectoryTUM` in `src/System.cc`, each line is

```
timestamp  tx ty tz  qx qy qz qw
```

- `timestamp`: the image time in seconds, as given in the input (6 decimals).
- `tx ty tz`: position of the camera centre in the SLAM world frame. The code
  writes `Twc`, the camera-to-world transform (`pKF->GetPoseInverse()`), so
  the translation part is directly the camera position.
- `qx qy qz qw`: orientation as a unit quaternion, with the scalar part last.
- One line per **keyframe**, not per image. Keyframes are the frames ORB-SLAM3
  decides to keep in its map. (For our own data we use `mono_euroc`, which also
  saves a pose for every tracked frame. Its format is checked in Phase 5.)

**The comparison.** The SLAM positions are in an arbitrary frame and at an
arbitrary scale (section 1.3), so they cannot be subtracted from the ground
truth directly. `evo_ape --align --correct_scale` does what we will do
ourselves with GPS in Phase 6:

1. match each SLAM pose with the ground-truth pose of the same timestamp;
2. find the scale $s$, rotation $R$ and translation $t$ that best map SLAM
   positions onto ground-truth positions (Umeyama's method);
3. report the remaining position error. This is the **absolute trajectory
   error (ATE)**; evo calls it APE. Its RMSE is

$$
\text{RMSE} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} \left\lVert\, y_i - (s\,R\,x_i + t) \,\right\rVert^2}
$$

with $x_i$ the SLAM positions and $y_i$ the ground-truth positions in metres.

**Result** (three runs, 2026-12-11, numbers from `results/public_test/` and LOG.md):

| Run | Maps created | Points in first map | Keyframes | Tracking lost | ATE RMSE | ATE max |
|---|---|---|---|---|---|---|
| 1 | 1 | 424 | 57 | no | 1.05 cm | 3.1 cm |
| 2 | 1 | 424 | 53 | no | 0.94 cm | 3.4 cm |
| 3 | 1 | 424 | 56 | no | 0.95 cm | 3.4 cm |

An error of about 1 cm over a 26 s handheld sequence means the build works.
The three runs differ slightly even though the input is identical. ORB-SLAM3
runs tracking, mapping and loop closing in separate threads, and their timing
relative to each other changes from run to run, which changes which frames
become keyframes. This is why Phase 5 repeats every run several times and
reports the spread.

**Median tracking time** was 9 ms per frame, against 33 ms between frames at
30 fps, so this machine tracks faster than real time. ORB-SLAM3 does all of
this on the CPU. The graphics card only draws the viewer.

---

## 3. Camera calibration

Scripts: `scripts/01_extract_calib_frames.py` (video to frames) and
`scripts/02_calibrate_camera.py` (frames to intrinsics, report and ORB-SLAM3
settings file). Parameters: the `calibration` and `orbslam3` sections of
`config.yaml`. Results: `calib/report/<take>/`, `calib/calibration_results.json`,
`calib/phone_camera.yaml`.

### 3.1 The pinhole model, written out

Three frames are involved:

| Frame | Axes | Units |
|---|---|---|
| Board | $X$ along the columns of squares, $Y$ along the rows, $Z$ out of the board. All corners have $Z = 0$. | mm (the printed square size) |
| Camera | $x$ right, $y$ down, $z$ forward along the optical axis | mm, as the board |
| Image | $u$ right, $v$ down. The centre of the top-left pixel is $(0, 0)$, so the centre of a 1920 x 1080 image is $(959.5, 539.5)$. | pixels |

Inner corner $j$ in column $i$ and row $k$ has board coordinates
$\mathbf{P}_j = (i\,s,\; k\,s,\; 0)$ for square size $s$. In view $n$ the board
is moved into the camera frame by a rotation $R_n$ and a translation
$\mathbf{t}_n$ (the position of the board origin seen from the camera):

$$
(X, Y, Z)^T = R_n \mathbf{P}_j + \mathbf{t}_n .
$$

Dividing by the depth gives the **normalised image coordinates**
$x = X / Z$, $y = Y / Z$: the point where the viewing ray crosses the plane
$Z = 1$. They are dimensionless and do not depend on the sensor at all. The
sensor then turns them into pixels:

$$
u = f_x\, x + c_x, \qquad v = f_y\, y + c_y ,
$$

which is the matrix form $\lambda\,(u, v, 1)^T = K\,(X, Y, Z)^T$ with
$\lambda = Z$ and $K$ the 3 x 3 matrix with rows $(f_x, 0, c_x)$,
$(0, f_y, c_y)$, $(0, 0, 1)$. $f_x$ and $f_y$ are the focal length measured in
pixel widths and pixel heights; for square pixels $f_y / f_x = 1$. A useful
derived number is the horizontal field of view,
$\mathrm{HFOV} = 2 \arctan\big(W / (2 f_x)\big)$.

### 3.2 Lens distortion

A real lens bends the rays, so the measured pixel is displaced from the
pinhole prediction. OpenCV's model (Brown-Conrady) applies the displacement in
normalised coordinates, before $K$. With $r^2 = x^2 + y^2$:

$$
x_d = x\,(1 + k_1 r^2 + k_2 r^4 + k_3 r^6) + 2 p_1 x y + p_2 (r^2 + 2 x^2)
$$

$$
y_d = y\,(1 + k_1 r^2 + k_2 r^4 + k_3 r^6) + p_1 (r^2 + 2 y^2) + 2 p_2 x y
$$

and then $u = f_x x_d + c_x$, $v = f_y y_d + c_y$.

- $k_1, k_2, k_3$: **radial** distortion, symmetric about the principal point.
  $k_1 < 0$ pulls the corners inwards (barrel), $k_1 > 0$ pushes them out
  (pincushion). It grows with $r$, which is why corners of the image must be
  covered during calibration: distortion can only be measured where there are
  points.
- $p_1, p_2$: **tangential** distortion, from a lens that is not exactly
  parallel to the sensor. Small for phone cameras.
- Because the model works on normalised coordinates, the coefficients are
  dimensionless. Changing the image resolution changes $f$ and $c$ (section
  3.7) but not $k$ and $p$.
- $k_2$ and $k_3$ are both estimated from the few points far from the centre,
  so they trade off against each other. Their individual values can differ
  between two calibrations of the same camera while the total radial factor
  $1 + k_1 r^2 + k_2 r^4 + k_3 r^6$ over the observed range of $r$ stays the same.
  Compare calibrations by that curve, or by the undistorted image, not by $k_3$ alone.

**How ORB-SLAM3 uses the coefficients.** It never warps the images. After
detecting ORB keypoints in the raw frame, `Frame::UndistortKeyPoints`
(`src/Frame.cc`, line 766) calls `cv::undistortPoints` with `mK` and
`mDistCoef`, so every later step (matching geometry, triangulation, bundle
adjustment) works with undistorted pixel positions. The step is skipped when
$k_1 = 0$ (line 749). The settings file must therefore carry exactly the OpenCV
model and coefficient order ($k_1, k_2, p_1, p_2, k_3$) that `calibrateCamera`
returned.

### 3.3 What calibration solves: Zhang's method in brief

Unknowns: 4 intrinsics, 5 distortion coefficients, and 6 pose parameters per
view ($R_n$ as 3 angles, $\mathbf{t}_n$). Observations: 2 coordinates for each
of the 54 corners in each view. With 40 views that is 4320 equations for 249
unknowns, a well over-determined least-squares problem.

**Step 1: one homography per view.** Because all corners have $Z = 0$, the
third column of $R_n$ drops out of the projection and each view maps board
points to image points by a 3 x 3 homography,

$$
\lambda\,(u, v, 1)^T = H_n\,(i s,\; k s,\; 1)^T, \qquad H_n = K\,[\mathbf{r}_1 \;\; \mathbf{r}_2 \;\; \mathbf{t}_n],
$$

where $\mathbf{r}_1, \mathbf{r}_2$ are the first two columns of $R_n$. $H_n$
has 8 degrees of freedom and is estimated linearly from the 54 corners of the
view (direct linear transform).

**Step 2: constraints on $K$.** $\mathbf{r}_1$ and $\mathbf{r}_2$ are
orthonormal. Writing $\mathbf{h}_1, \mathbf{h}_2$ for the first two columns of
$H_n$ and $B = K^{-T} K^{-1}$ (symmetric, 6 unknowns), orthonormality becomes
two equations that are **linear in the entries of $B$**:

$$
\mathbf{h}_1^T B\, \mathbf{h}_2 = 0, \qquad \mathbf{h}_1^T B\, \mathbf{h}_1 = \mathbf{h}_2^T B\, \mathbf{h}_2 .
$$

Each view contributes two equations, so three or more views in general
position determine $B$; $K$ follows from $B$ by a Cholesky decomposition, and
then $R_n, \mathbf{t}_n$ of every view from $K^{-1} H_n$.

*Why tilted views are required.* For a board parallel to the image plane,
$\mathbf{r}_1$ and $\mathbf{r}_2$ lie in the image plane and the two equations
become dependent: such a view says nothing about $f$, because moving the board
farther away and increasing $f$ produce the same picture. Only perspective
foreshortening, which appears when the board is tilted, separates the focal
length from the distance.

**Step 3: refinement.** Steps 1 and 2 ignore distortion and treat every
equation as equally important. All unknowns are therefore refined together by
non-linear least squares (Levenberg-Marquardt), starting from the closed-form
solution with distortion set to zero, minimising the **reprojection error**

$$
E = \sum_{n} \sum_{j} \big\| \mathbf{m}_{nj} - \pi(K, \mathbf{d}, R_n, \mathbf{t}_n, \mathbf{P}_j) \big\|^2 ,
$$

where $\mathbf{m}_{nj}$ is the detected corner and $\pi$ is the full
projection of sections 3.1 and 3.2 with distortion vector $\mathbf{d}$.
`cv2.calibrateCamera` performs steps 1 to 3 and returns $K$, $\mathbf{d}$, all
$R_n, \mathbf{t}_n$ and the overall RMS error.

### 3.4 What the reprojection error measures

$$
\mathrm{RMS} = \sqrt{E / N_{\text{points}}} \quad \text{(pixels)} .
$$

It is the typical distance between where a corner was detected and where the
fitted model says it should be. It measures how **consistently** the model
explains the detections, not the absolute correctness of $K$: a model with
enough parameters can fit biased data well, and a systematic problem (a bent
board, the camera moving while a frame was exposed) does not necessarily show
up. With a printed board at 1920 x 1080, values of about 0.2 to 0.5 px are
normal.

The **per-view error** is the same quantity restricted to one view. A view
whose error is far above the others has a problem of its own: motion blur, a
mis-detected corner, the board bent, or rolling-shutter skew because the phone
was moving. Step 02 removes views above `outlier_factor` times the overall RMS
and calibrates again. The number of removed views is reported and must stay
small; if many views are outliers the recording itself is the problem.

**Uncertainty of each parameter.** `cv2.calibrateCameraExtended` also returns
a standard deviation for every intrinsic parameter. At the solution, the
least-squares problem is linearised with its Jacobian $J$; the covariance of
the parameters is $\sigma_0^2 (J^T J)^{-1}$, with $\sigma_0^2$ the residual
variance, and the square roots of its diagonal are the reported sigmas. A
large sigma for $f$ together with a small RMS is the signature of poor
conditioning: the data are fitted well but do not pin the parameter down. Two
calibrations disagree significantly only when their difference is several
sigmas.

**Tilt of each view.** The angle between the board normal (third column of
$R_n$) and the optical axis. A set of views whose tilts are all below about
15 degrees is close to the degenerate fronto-parallel case of section 3.3, and
$f$ will have a large sigma.

Checks that are more demanding than the RMS:

1. **Two independent recordings agree.** We calibrate from the A3 board and
   from the A4 board separately. The same camera must give the same
   $f_x, f_y, c_x, c_y$ to within about 1 %. A larger gap means at least one
   calibration is poorly conditioned (too little tilt, too little coverage) or
   the camera was not in the same state (focus) in the two recordings.
2. **Straight edges are straight** in the undistorted image (`undistortion_check.png`).
3. $c_x, c_y$ lie near the image centre (a few percent of the width at most).
4. $f_y / f_x \approx 1$ (square pixels).
5. **Subsets agree.** Calibrate again on the nearest half of the views, on the
   farthest half and on the views with tilt of at least 15 degrees. If $f$
   moves by more than about 1 % between subsets, the full result is decided
   by which views happen to be present, not by the camera. The sigmas of
   $(J^T J)^{-1}$ cannot show this: they assume the model is exact and the
   corner noise random, while the real errors (a slightly bent sheet, a
   detector bias on oblique views, a focus that is not quite fixed) are
   systematic and shared by many views. That is also why $c_x, c_y$ from two
   boards can differ by many sigmas while $f$ agrees: the principal point is
   coupled to the tangential terms and to the board poses, and absorbs those
   systematic errors first.

### 3.5 Why the square size does not affect the intrinsics

Scale every board point by $\lambda$: $\mathbf{P}_j \to \lambda \mathbf{P}_j$.
If the translation is scaled the same way, $\mathbf{t}_n \to \lambda \mathbf{t}_n$,
then

$$
R_n (\lambda \mathbf{P}_j) + \lambda \mathbf{t}_n = \lambda\,(R_n \mathbf{P}_j + \mathbf{t}_n),
$$

and the projection divides by $Z$, so the common factor $\lambda$ cancels and
the predicted pixel is identical. The minimum of $E$ is therefore reached at
the same $K$ and $\mathbf{d}$; only the translations change, by the factor
$\lambda$. The square size fixes the **unit** of the board-to-camera
distances in the report and nothing else. Step 02 checks this numerically: it
calibrates a second time with unit squares and reports the largest change in
$K$ (expected: rounding noise) and the ratio of the translation norms
(expected: $s$).

This is the same fact that makes scale unobservable for a single camera in
Phase 6: a picture cannot tell a large scene far away from a small scene close by.

**Pooling boards of different sizes (the "joint" calibration).** Because
$\lambda$ cancels view by view, views of an A4 board (25 mm squares) and of an
A3 board (35 mm squares) can be put into one calibration by giving every board
unit squares: each view keeps its own translation $\mathbf{t}_n$, which absorbs
its own scale, and $K$ and $\mathbf{d}$ are shared. Step 02 does this as the
take `joint` whenever `config.yaml` lists several takes, and the settings file
is written from it when `primary: joint`. The condition is that all takes come
from the same camera state (same video mode, same locked focus), which is why
both boards are recorded in one video without touching a setting. The benefit
is more views and more geometry in one fit, which mostly tightens $c_x, c_y$
and the distortion terms. Distances are not reported for the joint take
because their unit would differ from view to view.

### 3.6 Choosing the frames

- **Every 10th frame** (3 per second). Consecutive frames at 30 fps are
  nearly identical; they add computation, not information.
- **Blur: variance of the Laplacian.** The Laplacian $\nabla^2 I$ is the second
  spatial derivative of the grey image; blur removes high spatial frequencies,
  which is exactly what the second derivative responds to, so the variance of
  $\nabla^2 I$ drops. A blurred corner is detected at a biased position. The
  threshold is relative (0.6 x the median of the same video) because the
  absolute value depends on the scene and the light.
- **Near-duplicates.** A view whose corners moved less than 40 px on average
  relative to every kept view is dropped: the phone was paused. Repeated views
  give one pose many copies of the same equations and over-weight it in $E$.
- **At most 60 views.** Beyond that the precision gain is marginal and the
  refinement gets slow.
- **Coverage** is counted on an 8 x 6 grid of the image. In cells without
  corners the distortion is extrapolated, not measured.
- **Corner detector.** `cv2.findChessboardCornersSB` (Duda and Frese, 2018)
  fits a model of the corner to the image intensities and returns sub-pixel
  positions directly. It tolerates the slight defocus of focus-at-infinity
  better than the classic `findChessboardCorners` followed by `cornerSubPix`.

### 3.7 The rotation flag and the processing resolution

**Rotation flag.** Phones store the frames the way the sensor delivers them
and add a rotation flag (a display matrix) to the MP4. ffmpeg and OpenCV apply
this flag when decoding, by default, so extracted frames come out upright, as
the phone showed them. The calibration frames (Phase 3) and the trajectory
frames (Phase 4) must be extracted the same way, with the same tool and the
same default. Otherwise $W$ and $H$, and $c_x$ and $c_y$, would be swapped
between the calibration and the SLAM run. Step 01 records the flag of each
video in `video_info.json`.

**Resolution.** If ORB-SLAM3 is to process smaller frames, we do not
calibrate again. Resizing by $s_x = W'/W$ and $s_y = H'/H$ gives

$$
f_x' = s_x f_x, \quad c_x' = s_x c_x, \quad f_y' = s_y f_y, \quad c_y' = s_y c_y ,
$$

while the distortion coefficients stay as they are, because they act on
normalised coordinates, which do not know about the pixel grid. ORB-SLAM3 does
this itself when `Camera.newWidth` and `Camera.newHeight` are set
(`src/Settings.cc`, lines 359 to 401: $f_x, c_x$ by the column factor,
$f_y, c_y$ by the row factor, distortion untouched). Strictly, with pixel
centres at integer coordinates the principal point scales as
$c' = s\,(c + 0.5) - 0.5$; the difference (0.25 px at half size) is far below
the calibration uncertainty.

### 3.8 The ORB-SLAM3 settings file

Step 02 writes `calib/phone_camera.yaml` from the primary take. The key names
were verified in `src/Settings.cc` (lines 188 to 219: `Camera.type: "PinHole"`,
`Camera1.fx` to `Camera1.cy`, `Camera1.k1` to `Camera1.k3`, with `k3` optional
and used when present) and the layout follows `Examples/Monocular/TUM1.yaml`.
The file must start with `%YAML:1.0` because ORB-SLAM3 reads it with OpenCV's
`cv::FileStorage`, not a general YAML parser; the script reads the file back
with the same class as a check. `Camera.RGB` is 0 because `cv::imread` returns
BGR images (the flag is ignored for grayscale images). The ORB extractor and
viewer parameters are placeholders until Phase 5.
