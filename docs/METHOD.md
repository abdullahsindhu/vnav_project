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
the phone showed them. The rule that matters is that the calibration frames
(Phase 3) and the trajectory frames (Phase 4) lie on the **same pixel grid**.
Otherwise $W$ and $H$, and $c_x$ and $c_y$, would be swapped between the
calibration and the SLAM run. The calibration video has flag 0, so for it the
stored grid and the upright grid are the same thing. The trajectory frames are
extracted without applying the flag (`-noautorotate`), so they are always on
the stored sensor grid, whichever way the phone was held; section 4.2 explains
why and what it changes. Steps 01 and 03 record the flag of each video in
`video_info.json`, and step 03 stops if the stored frame size differs from the
calibration image size.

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

## 4. Frames and timestamps

Step 03 (`scripts/03_extract_frames.py`) turns each trajectory video into the
image sequence ORB-SLAM3 reads, with one exact time per frame. Phase 4's GPS
synchronisation (step 04, to come) uses the same times.

### 4.1 One time per frame, from the video itself

Every frame in an MP4 carries a presentation timestamp (PTS): an integer
counted in ticks of the stream's time base $\tau$ (for these phone videos
$\tau = 1/90000$ s). The time of frame $i$ in seconds since the start of the
video is

$$
t_i = \mathrm{PTS}_i \cdot \tau , \qquad t_i^{\mathrm{ns}} = \mathrm{round}(10^9\, t_i) .
$$

The script does this conversion with exact fractions, so no rounding error
enters before the final integer nanoseconds.

Why not $t_i = i / 30$? The phone records at a *variable* frame rate: it aims
at 30 fps but drops a frame now and then, and then the next frame arrives
66.7 ms after the previous one instead of 33.3 ms. Test take 1 (2026-12-22)
has 1891 frames spanning 63.38 s, with 12 such gaps. Counting $i/30$ puts the
last frame at 63.00 s, 0.38 s too early. At a walking speed of about 1.4 m/s
that is about 0.5 m of position error when the frame is matched to a GPS fix,
and the error grows along the walk. The PTS has no such drift, because it is
the time at which the phone captured the frame.

"Start of the video" is the zero of the MP4 timeline. Open Camera's `.srt`
subtitle times count from the same zero, so video frames and SRT GPS entries
share one time base without any offset. The first frame's PTS is a fraction
of a millisecond after zero.

### 4.2 Portrait videos: why the frames are not rotated

The phone's sensor always delivers the same 1920 x 1080 pixel array. When the
phone is held in portrait, it does not rotate the pixels. It stores the same
array and sets the rotation flag to -90, which tells a player to turn the
picture 90 degrees clockwise for display. In the stored frames of the test
takes the sky is therefore on the left.

Step 03 extracts the stored frames, sideways, for three reasons:

1. **The calibration applies unchanged.** $f_x, f_y, c_x, c_y$ and the
   distortion coefficients were estimated on the stored grid of the
   calibration video (flag 0). An upright portrait frame is a different grid:
   turning it by 90 degrees clockwise maps a stored pixel $(u, v)$ to
   $(u', v') = (H-1-v,\; u)$, so the intrinsics would have to become
   $f_x' = f_y$, $f_y' = f_x$, $c_x' = H-1-c_y$, $c_y' = c_x$. In normalised
   coordinates the turn is $(x', y') = (-y, x)$; substituting it into the
   tangential terms gives $p_1' = p_2$ and $p_2' = -p_1$, while $k_1, k_2, k_3$
   stay (they depend only on $r^2$). That is correct but an avoidable source
   of mistakes.
2. **ORB-SLAM3 does not need "up".** ORB features are rotation invariant
   (each keypoint gets an orientation from its intensity centroid), and the
   monocular system makes no assumption about gravity in the image. Its
   world frame is simply the camera frame of the first keyframe.
3. **The physics is the same either way.** Rolling shutter, blur and
   exposure belong to the sensor, not to how the file is displayed. Rotating
   the image file would not change them.

What it does change is the meaning of the camera axes. ORB-SLAM3's camera
frame is $x$ right, $y$ down, $z$ forward **in the stored image**. In a
landscape take (flag 0) the world's vertical is roughly the camera $y$ axis.
In a portrait take with flag -90 it is roughly the camera $x$ axis (world up
is image left, $-x$). The raw SLAM trajectory of a walk on level ground
therefore lies roughly in the camera $y$-$z$ plane instead of the $x$-$z$
plane. The 3D similarity alignment of Phase 6 estimates the rotation anyway,
so the aligned result and the errors are not affected. Only two things must
take it into account: the axes of the raw trajectory plot, and a 2D
(East-North) alignment, which needs to know which SLAM axis is vertical.

### 4.3 The image sequence for `mono_euroc`, and what comes back

Verified in `Examples/Monocular/mono_euroc.cc`:

- `LoadImages` (lines 206 to 228) reads a times file line by line. For each
  line $s$ it opens the image `<sequence>/mav0/cam0/data/` + $s$ + `.png` and
  uses $s \cdot 10^{-9}$ as the frame time in seconds. Step 03 therefore names
  every frame `<t_ns>.png` and writes the same integers, one per line, into
  `times.txt`.
- The SLAM system is created with the viewer off (line 83), so the program
  needs no display. This is our headless mode, on Ubuntu and on WSL alike.
- After each frame it sleeps until the next frame's time (lines 157 to 170).
  The video is fed at its recorded pace and no frame is skipped. If tracking a
  frame takes longer than the frame interval, the run simply takes longer.

Verified in `src/System.cc`, `SaveTrajectoryEuRoC` (lines 662 to 779) and
`SaveKeyFrameTrajectoryEuRoC` (from line 1057):

- One line per pose: `t x y z qx qy qz qw`. The time is written as
  $10^9 t$ with 6 decimals, so our integer nanoseconds come back exactly. A
  double holds integers exactly up to $2^{53} \approx 9 \cdot 10^{15}$, far
  above the $7 \cdot 10^{10}$ ns of a 70 s video.
- The pose is $T_{wc}$, camera to world: $(x, y, z)$ is the camera centre in
  the world frame, and the quaternion is written in the order $q_x, q_y,
  q_z, q_w$ (Hamilton convention, Eigen).
- The world frame of the file is the camera frame of the **first keyframe of
  the saved map** (the pose of every frame is multiplied by the inverse pose
  of that keyframe).
- If tracking was lost and the Atlas holds several maps, only the map with
  the most keyframes is saved. Frames that were lost, or that belong to
  another map, are left out. `CameraTrajectory.txt` can therefore have fewer
  lines than there are images.
- Careful: while tracking is "recently lost" (up to 3 s for a camera without
  IMU: `Tracking.cc` line 2003; the 5 s of `time_recently_lost` is for the
  IMU modes), a frame without a pose is stored as a **copy** of the last pose
  with the last timestamp (`src/Tracking.cc`, lines 2300 to 2318). Test take 2
  ends with 81 such copies, the last 2.7 s of the video. The fraction of the walk covered is therefore the number of
  **distinct** timestamps over the number of images, and the copies must be
  dropped before any comparison with GPS.

### 4.4 Putting GPS and video on one clock

Two clocks are involved. The frames carry video time $t$ (seconds since the
video start, section 4.1). GPSLogger stamps each fix with its UTC time, the
fix time of the satellite solution (`Gpx10FileLogger.write`: `loc.getTime()`,
formatted as UTC with milliseconds). To use a fix we need its video time,

$$
t_{\mathrm{fix}} = T_{\mathrm{fix}}^{\mathrm{UTC}} - T_0^{\mathrm{UTC}} ,
$$

so the one unknown is $T_0^{\mathrm{UTC}}$, the UTC time of the video start.

**From the SRT file (used).** Open Camera writes one subtitle entry per
second from a timer (`MyApplicationInterface.java`, `startVideoSubtitlesTask`).
At each tick it reads its video time $v$ and the phone clock, and starts the
entry at $v$ minus the clock's milliseconds, i.e. at the video time when the
clock's second began. Each entry $k$ is therefore one matching pair: the phone
clock showed exactly $C_k$ (the whole second in the entry) at video time
$f_k$ (the entry's start). Hence

$$
T_0^{\mathrm{phone}} = C_k - f_k , \qquad T_0^{\mathrm{UTC}} = T_0^{\mathrm{phone}} - 5\,\mathrm{h},
$$

for every entry after the first (the first entry is clamped to start at 0).
The step takes the median over all entries; on the test takes all 63 and 72
entries give the same value to the millisecond.

What limits it:

1. Open Camera's video time starts from the phone clock read just after the
   recorder has started (`Preview.java`: `video_start_time =
   System.currentTimeMillis()` after `MediaRecorder.start()`), while video
   time 0 in the file is the first encoded frame. The two can differ by a
   constant of the order of 0.1 s.
2. The phone clock against GPS time: the phone sets its clock automatically
   from the network, usually to well within a second; we have not measured it.
3. The UTC offset (`trajectory.utc_offset_h`), here +5 h without daylight
   saving. A wrong offset would show up as a disagreement of hours.

**From the MP4 metadata (cross-check).** The MP4 `creation_time` is in UTC
but only to whole seconds. On this phone it is written when recording stops:
the file name (the start time) plus the duration gives the `creation_time`.
So $T_0 \approx$ `creation_time` $-$ duration. Because the seconds are cut
off, this estimate is up to 1 s early, and we expect SRT minus MP4 between 0
and 1 s. Measured: +0.300 s (take 1) and +0.145 s (take 2). The script stops
if the two differ by more than 2 s.

**How much a timing error matters.** An error $\Delta t$ moves every GPS
position along the path by $v\,\Delta t$. At walking speed,
$1.4\ \mathrm{m/s} \times 0.3\ \mathrm{s} \approx 0.4$ m, well below the few
metres of phone GPS error. A remaining constant offset could be estimated
from the data in Phase 6 (optional).

**Cross-check of the positions.** Open Camera's SRT positions come from the
same GPS chip but are rounded to 5 decimals. At latitude 33.5 degrees one
step is $1.11$ m in latitude and $1.11 \cos 33.5^\circ = 0.93$ m in
longitude. Rounding errors are uniform over one step, so their RMS is
$\sqrt{1.11^2 + 0.93^2}/\sqrt{12} \approx 0.42$ m. The measured median
distance between the SRT positions and the GPX track at the SRT times is
0.42 m (take 1) and 0.45 m (take 2): the two sources agree up to rounding,
and no extra time shift between them is visible.

### 4.5 One position per frame

GPSLogger gives a fix every 1 to 2 s, the video 30 frames per second. Each
frame time $t$ that lies between two fixes $i$ and $i+1$ gets the linear
interpolation

$$
\mathbf{p}(t) = (1-w)\,\mathbf{p}_i + w\,\mathbf{p}_{i+1}, \qquad
w = \frac{t - t_i}{t_{i+1} - t_i} \in [0, 1] ,
$$

of the fix positions $\mathbf{p} = (E, N, U)$ in local East-North-Up metres
(origin: the first fix used; the conversion is explained with Phase 6). This
assumes constant velocity over 1 to 2 s of walking.

- **Why in metres and not in degrees.** A degree of longitude is shorter
  than a degree of latitude by $\cos\varphi$, so averaging angles mixes two
  units. Over 2 to 3 m the numbers would hardly differ, but metres is the
  frame everything after this step works in, so the interpolation happens
  there. Latitude and longitude in `frame_gps.csv` are converted back from
  the interpolated metres.
- **No extrapolation.** A frame before the first fix, after the last fix, or
  between two fixes more than `max_gap_s` (5 s) apart gets no position (flag
  `none`). Fixes up to 10 s before and after the video are read so that the
  first and last frames lie between two fixes.
- **Flag `measured`.** A frame within half a frame interval (16.7 ms) of a fix
  is marked `measured`; all other frames with a position are `interpolated`.
  The time mismatch of a measured frame moves it by at most
  $1.4 \times 0.0167 \approx 0.02$ m.
- **Altitude** is interpolated like the other two coordinates, but phone
  altitude is noisy; section 6.3 explains how the vertical is treated.

## 5. Running ORB-SLAM3

`scripts/run_orbslam3.sh <take> [runs]` runs the unmodified `mono_euroc` on
the frames of step 03 with `calib/phone_camera.yaml`, three times per take.

**What sets the scale.** A single camera measures directions, not
distances: if the whole scene and the camera path are enlarged by the same
factor, every image stays the same (section 6.2). ORB-SLAM3 therefore picks a
unit when it creates the first map from two frames: it scales the map so that
the median depth of the points seen by the first keyframe is 1
(`src/Tracking.cc`, `CreateInitialMapMonocular`, lines 2582 to 2608:
`invMedianDepth = 1.0f/medianDepth`, then every point and the second pose are
multiplied by it). One SLAM unit is therefore "the median distance to the
scene at initialisation", a few metres outdoors. It differs from run to run
and from map to map.

**Maps and the Atlas.** When tracking is lost for good, ORB-SLAM3 starts a
new map in its Atlas, with its own origin and its own scale. Maps are merged
only if a later place recognition links them. The saved trajectory contains
only the map with the most keyframes (section 4.3). Run 2 of test take 2 lost
tracking near 20 s: its first map (0 to about 20 s) was dropped, and the saved
map starts at 20.3 s with a different scale.

**Why three runs.** Tracking, local mapping and loop closing are separate
threads. Which keyframes are created, and when local bundle adjustment runs,
depends on thread timing, so two runs on the same frames differ. A marginal
stretch of video can be tracked in one run and lost in another (test take 2,
17 to 20 s). Every number is reported with its spread over the runs.

**Speed.** On the WSL laptop a run takes about 6 times the video length
(1920 x 1080, 2000 features). `mono_euroc` waits for each frame to be
tracked, so no frame is skipped; the local mapper keeps up, which is why one
frame in 2 to 3 becomes a keyframe.

## 6. One frame of reference, one system of units

Step 05 (`scripts/05_align_trajectory.py`) maps each ORB-SLAM3 trajectory onto
the GPS track and measures how far apart they are.

### 6.1 From latitude and longitude to metres: geodetic, ECEF, ENU

GPS gives latitude $\varphi$, longitude $\lambda$ and ellipsoidal height $h$ on
the WGS-84 ellipsoid (semi-major axis $a = 6\,378\,137$ m, flattening
$f = 1/298.257223563$, $e^2 = f(2-f)$). Two steps turn them into metres in a
local frame:

1. **Geodetic to ECEF** (Earth-Centred, Earth-Fixed: origin at the Earth's
   centre, $z$ through the North pole, $x$ through longitude 0):

   $$
   N(\varphi) = \frac{a}{\sqrt{1 - e^2 \sin^2\varphi}}, \quad
   \begin{aligned}
   X &= (N + h)\cos\varphi\cos\lambda \\
   Y &= (N + h)\cos\varphi\sin\lambda \\
   Z &= \big(N(1-e^2) + h\big)\sin\varphi
   \end{aligned}
   $$

   $N$ is the radius of curvature of the ellipsoid perpendicular to the
   meridian.
2. **ECEF to ENU** at a reference point $(\varphi_0, \lambda_0, h_0)$, the
   first GPS fix used: subtract the reference point's ECEF position and turn
   the axes so that they point East, North and Up there:

   $$
   \begin{pmatrix} E \\ N \\ U \end{pmatrix} =
   \begin{pmatrix}
   -\sin\lambda_0 & \cos\lambda_0 & 0 \\
   -\sin\varphi_0\cos\lambda_0 & -\sin\varphi_0\sin\lambda_0 & \cos\varphi_0 \\
   \cos\varphi_0\cos\lambda_0 & \cos\varphi_0\sin\lambda_0 & \sin\varphi_0
   \end{pmatrix}
   \begin{pmatrix} X - X_0 \\ Y - Y_0 \\ Z - Z_0 \end{pmatrix}
   $$

Over a walk of 100 m, ENU is a flat, metric, right-handed frame. That is what
the comparison needs: GPS degrees are neither metres nor equal in both
directions. Step 04 uses `pymap3d.geodetic2enu` and checks it on the fix
farthest from the origin against these formulas written out by hand
(`enu_by_hand`): they agree to well below a millimetre (test01: E = -10.8941 m,
N = 43.8497 m, U = 0.1973 m from both).

### 6.2 Why a single camera cannot see scale

A world point $\mathbf{X}$ seen from a camera with rotation $R$ and
translation $\mathbf{t}$ projects to $\mathbf{u} \sim K(R\mathbf{X} +
\mathbf{t})$. Multiply the scene and the translation by any $\lambda > 0$:

$$
K(R\,\lambda\mathbf{X} + \lambda\mathbf{t}) = \lambda\,K(R\mathbf{X} + \mathbf{t})
\;\sim\; K(R\mathbf{X} + \mathbf{t}) ,
$$

the same image point, because the projection divides by depth. A small scene
close to the camera and a large scene far away give identical images, so no
number of images from one camera fixes $\lambda$. ORB-SLAM3 sets it by
convention (median depth 1 at initialisation, section 5). Stereo (a known
baseline), an IMU (gravity and accelerations in m/s²) or GPS supply it. Here
GPS does, through the scale factor $s$ below.

### 6.3 What is compared with what

- **SLAM positions $\mathbf{x}_i$:** the camera centres, the translation part
  of $T_{wc}$ on each line of `CameraTrajectory.txt`, in SLAM units, in the
  frame of the first keyframe of the saved map ($x$ right, $y$ down, $z$
  forward in the stored image). Repeated timestamps (copies written while
  tracking was "recently lost", section 4.3) are dropped.
- **GPS positions $\mathbf{y}_i$:** the frame's interpolated $(E, N)$ from
  step 04, with $U = 0$. **Decision (2026-12-22):** the target height is set
  to zero (flat ground) instead of the phone's altitude, which is noisy by
  several metres and would tilt the fitted rotation. The walk is on level
  streets, so the true height change is small. The rotation stays a full 3D
  rotation, so no assumption about which SLAM axis is vertical is needed,
  which matters for portrait takes (section 4.2). SLAM's own vertical motion
  then counts as error; on the test takes it adds almost nothing (3D and
  horizontal RMSE differ by about 1 mm).
- **Pairs:** a SLAM pose and a GPS position belong together when they carry
  the same frame time $t$ in nanoseconds. Both come from the same
  `times.txt`, so the match is exact, with no nearest-neighbour search.

### 6.4 Umeyama's method: the best similarity transform

We look for the scale $s$, rotation $R$ ($R^\top R = I$, $\det R = +1$) and
translation $\mathbf{t}$ that minimise the mean squared distance

$$
e^2(s, R, \mathbf{t}) = \frac{1}{n}\sum_{i=1}^{n}
\big\lVert \mathbf{y}_i - (s R \mathbf{x}_i + \mathbf{t}) \big\rVert^2 .
$$

Umeyama (1991) gives the exact minimum in closed form. The derivation, in four
steps:

1. **Translation.** Setting $\partial e^2/\partial\mathbf{t} = 0$ gives
   $\mathbf{t} = \boldsymbol{\mu}_y - sR\boldsymbol{\mu}_x$ with the centroids
   $\boldsymbol{\mu}_x = \frac1n\sum\mathbf{x}_i$,
   $\boldsymbol{\mu}_y = \frac1n\sum\mathbf{y}_i$: the best transform maps
   centroid onto centroid. With centred points
   $\mathbf{x}_i' = \mathbf{x}_i - \boldsymbol{\mu}_x$,
   $\mathbf{y}_i' = \mathbf{y}_i - \boldsymbol{\mu}_y$ the problem becomes
   $e^2 = \frac1n\sum\lVert\mathbf{y}_i' - sR\mathbf{x}_i'\rVert^2$.
2. **Expand.** With $\sigma_x^2 = \frac1n\sum\lVert\mathbf{x}_i'\rVert^2$,
   $\sigma_y^2 = \frac1n\sum\lVert\mathbf{y}_i'\rVert^2$ and the
   cross-covariance $\Sigma_{xy} = \frac1n\sum\mathbf{y}_i'\mathbf{x}_i'^\top$
   (a 3 x 3 matrix),

   $$
   e^2 = \sigma_y^2 - 2s\,\mathrm{tr}(R^\top\Sigma_{xy}) + s^2\sigma_x^2 ,
   $$

   using $\mathbf{y}^\top R\mathbf{x} = \mathrm{tr}(R^\top\mathbf{y}\mathbf{x}^\top)$
   and $\lVert R\mathbf{x}\rVert = \lVert\mathbf{x}\rVert$.
3. **Rotation.** For any $s > 0$ we must maximise
   $\mathrm{tr}(R^\top\Sigma_{xy})$. Take the singular value decomposition
   $\Sigma_{xy} = UDV^\top$, $D = \mathrm{diag}(d_1, d_2, d_3)$,
   $d_1 \ge d_2 \ge d_3 \ge 0$. Then
   $\mathrm{tr}(R^\top UDV^\top) = \mathrm{tr}(ZD) = \sum_k z_{kk} d_k$ with
   $Z = V^\top R^\top U$ orthogonal, so $|z_{kk}| \le 1$. The maximum
   $\sum d_k$ is reached at $Z = I$, i.e. $R = UV^\top$.
   **Reflection correction:** $UV^\top$ is orthogonal but may have
   determinant $-1$, a mirror image, which no physical rotation produces.
   Then the best proper rotation is $Z = S = \mathrm{diag}(1, 1, -1)$: it
   gives up the smallest singular value, $\sum d_k - 2d_3$ instead of
   $\sum d_k$. In general

   $$
   R = U S V^\top, \qquad S = \mathrm{diag}\big(1, 1, \det(U)\det(V)\big) .
   $$

   A nearly planar walk has $d_3 \approx 0$, which is exactly when a mirror
   solution can sneak in; the correction then costs almost nothing.
4. **Scale.** $\partial e^2/\partial s = 0$ with this $R$ gives

   $$
   s = \frac{\mathrm{tr}(R^\top\Sigma_{xy})}{\sigma_x^2}
     = \frac{\mathrm{tr}(DS)}{\sigma_x^2}, \qquad
   \mathbf{t} = \boldsymbol{\mu}_y - sR\boldsymbol{\mu}_x .
   $$

The function `umeyama()` in step 05 is these lines. It was tested on
synthetic data: a known $s$, $R$, $\mathbf{t}$ is recovered to $10^{-15}$
(exact data) and to 0.1 % in scale with 0.5 m noise on an almost planar point
set, and a mirrored point set still gives $\det R = +1$.

**Cross-check with evo.** Step 05 writes both point sets in TUM format and
runs `evo_ape tum gps_tum.txt slam_tum.txt --align --correct_scale -v`, which
solves the same problem with its own code. On all six runs the scale,
rotation and translation agree to about $10^{-9}$, and so does the RMSE.

### 6.5 What the estimated numbers mean

- **$s$, metres per SLAM unit.** Since one SLAM unit is the median scene
  depth at initialisation (section 5), $s$ is that depth in metres: 3.7 to
  3.9 m on test take 1. It is a property of each run's map, not of the camera.
- **$R$, the orientation of the SLAM world frame in ENU.** Its columns are
  the SLAM axes written in East-North-Up, i.e. the camera axes at the first
  keyframe. Test take 1: the forward axis $z$ points to
  $(-0.94, -0.26, -0.22)$, west-south-west and $13^\circ$ below the horizon
  (the camera was pitched down); $x$ points to $(0.21, 0.06, -0.98)$, almost
  straight down, as section 4.2 predicts for a portrait video.
- **$\mathbf{t}$, metres.** The ENU position of the SLAM origin (the camera
  centre at the first keyframe) relative to the GPS origin (the first fix).
- **The residuals** $\mathbf{y}_i - (sR\mathbf{x}_i + \mathbf{t})$ are what a
  single similarity transform cannot explain: GPS error, SLAM drift (scale
  and heading change along the walk), synchronisation error. Their RMS is the
  absolute trajectory error (ATE RMSE). Aligning on the whole walk spreads
  drift over the whole walk and makes it look small; Phase 7 also aligns on
  the first part only to show how the error grows (section 7.3).

## 7. Results: what the numbers and figures say

Step 06 (`scripts/06_results.py`) reads the outputs of steps 03 to 05 and
writes four figures per take (`results/report/<take>/`, PNG and PDF) and
`results/metrics.json`. It does no new alignment maths of its own: it imports
`umeyama()` from step 05. The figures show one run per take: the one with the
**median** ATE RMSE, neither the best nor the worst; every number is given for
all runs.

### 7.1 The metrics

- **Position error of frame $i$:**
  $e_i = \lVert \mathbf{y}_i - (sR\mathbf{x}_i + \mathbf{t}) \rVert$ in metres,
  after the whole-walk alignment of section 6.4.
- **ATE RMSE** (absolute trajectory error) $= \sqrt{\frac1n\sum e_i^2}$, with
  the mean, median and maximum of $e_i$ beside it. The RMSE weighs large
  errors more than the mean does; the median says what a typical frame sees.
  It is the quantity the alignment minimises, so it is the smallest RMS error
  any similarity transform can give.
- **Frames tracked** = distinct timestamps in `CameraTrajectory.txt` divided
  by the frames of the video. The frames before initialisation are missing
  by design (section 1.3).
- **Path length** $L = \sum_i \lVert \mathbf{p}_{i+1} - \mathbf{p}_i \rVert$ in
  the East-North plane over the paired frames. It is **not** an independent
  check of the scale, because $s$ was fitted to make the two tracks the same
  size. The small remaining difference comes from sampling: the GPS polyline
  through fixes 2 s apart cuts corners (shorter), GPS noise adds zigzag
  (longer), and SLAM at 30 frames per second also records the side-to-side
  sway of walking (longer). Test take 1: GPS 82.5 m, SLAM 83.8 to 84.1 m.

### 7.2 Splitting the error: along-track, cross-track, vertical

A single error distance does not say *why* the tracks disagree. Step 06
splits the error vector $\mathbf{d}_i = (sR\mathbf{x}_i + \mathbf{t}) -
\mathbf{y}_i$ along three perpendicular directions:

- $\mathbf{u}_i$, the walking direction: the unit vector of the GPS
  displacement from 1 s before to 1 s after frame $i$, in the East-North
  plane (left undefined below 0.3 m/s, standing still);
- $\mathbf{n}_i = (u_N, -u_E)$, the horizontal direction to the right of it;
- Up.

$$
\text{along}_i = \mathbf{d}_i\cdot\mathbf{u}_i, \qquad
\text{cross}_i = \mathbf{d}_i\cdot\mathbf{n}_i, \qquad
\text{vertical}_i = d_{U,i}, \qquad
e_i^2 = \text{along}_i^2 + \text{cross}_i^2 + \text{vertical}_i^2 .
$$

Positive along-track means SLAM is ahead of GPS on the path. Each error source
leaves its own signature:

- A **time offset** $\delta$ between video and GPS puts the GPS position
  $v\,\delta$ ahead of or behind the true one: along-track error proportional
  to the walking speed $v$, the same sign throughout.
- A **scale error** of one part of the map makes that part too long or too
  short: along-track error that grows with distance along that part.
- A **heading error** (rotation drift) moves the track sideways:
  cross-track error that grows with distance.
- **Vertical** error is SLAM's own height, since the GPS target height is 0
  (section 6.3).

Test take 1, run 3: along-track RMS 0.70 m, cross-track 0.47 m, vertical
0.04 m, and $\sqrt{0.70^2 + 0.47^2 + 0.04^2} = 0.84$ m, the ATE RMSE. The
aligned SLAM track is flat to 4 cm, as level streets should be. The largest
along-track error, $-1.6$ m, is at the very start, where the walking speed is
lowest (1.1 m/s): a time offset would do the opposite. It is the scale
drift of section 7.3: the first leg of the map is stretched.

### 7.3 Drift: aligning on the first part of the walk only

**Method.** Fit $s, R, \mathbf{t}$ with `umeyama()` on the frames in the first
fraction $f$ of the tracked time span only, $t_i \le t_0 + f\,(t_1 - t_0)$,
then apply that transform to every frame. Inside the window the error is small
by construction. After it, nothing pulls SLAM back onto GPS, so the error shows
how far SLAM drifts on its own. This is what would happen if GPS stopped
after the window and SLAM had to continue alone. evo gives the same numbers:
`evo_ape ... --align --correct_scale --n_to_align N`, with $N$ the frames
in the window, agrees to all printed digits (scale and RMSE, runs 1 and 3).

**Conditioning comes first.** Section 1.5 showed that the rotation is
unique only if the points used do not lie on one line. Step 06 reports the
ratio $d_2/d_1$ of the two largest singular values of $\Sigma_{xy}$ for the
frames used. A ratio near 0 means "a line", and the rotation about that line is
then decided by noise. ($d_3$ is always 0 here, because the GPS target is
flat, $U = 0$; a rank-2 $\Sigma_{xy}$ still fixes $R$ uniquely.)

Test take 1 (L-shaped: about 32 m west-south-west, turn at about 24 s, about
50 m north-north-east), run 3:

| frames used | ends at | $d_2/d_1$ | scale | rotation vs whole walk | RMSE after the window | error at the last frame |
|---|---|---|---|---|---|---|
| first 30 % | 20.6 s, before the turn | 0.0004 | 3.58 | 12.4° | 5.9 m (horizontal 3.3 m) | 9.6 m |
| first 50 % | 32.8 s, after the turn | 0.11 | 3.58 | 2.1° | 3.0 m (horizontal 3.0 m) | 4.3 m |
| whole walk | 63.4 s | 0.28 | 3.84 | 0 | | 0.6 m |

**Decision (2026-12-22):** the first 50 % is the headline drift result (it is
the first entry of `report.drift_fractions` and the one in the drift video).
The first 30 % is kept as the example of a badly conditioned alignment.

- **30 %** is the brief's example, but on this walk it holds only the
  straight first leg. The fit is free to roll about that leg, and it does:
  the second leg comes out tilted down to $-8$ m below the ground. Top-down
  (figure 4a) this barely shows; in the 3D error (figure 4b, solid versus
  dotted) it is most of the error. This is a demonstration of section 1.5,
  not a measurement of drift.
- **50 %** includes the turn. The rotation agrees with the whole-walk fit to
  2°, the height stays within 0.2 m, and the error after the window is all
  horizontal. It grows to 4.3 m at the end of the 50 m second leg. This is
  SLAM's drift.

**Scale drift, measured directly.** Step 06 also fits $s$ on each 10 s window
alone (figure 4c). Scale, unlike rotation, is well determined even on a
straight piece: it compares lengths along the line, which is $d_1$. Run 3:

| window [s] | 2-12 | 12-22 | 22-32 | 32-42 | 42-52 | 52-62 |
|---|---|---|---|---|---|---|
| $s$ [m per SLAM unit] | 3.52 | 3.52 | 3.93 | 4.06 | 3.84 | 3.77 |

The SLAM unit is worth 15 % more metres in 32 to 42 s than on the first leg:
after the turn, ORB-SLAM3 measures the same distance as fewer units. This is the
classic weakness of a single camera. The scale is fixed once, at
initialisation (section 5), and then handed from keyframe to keyframe through
triangulated points. Every new point inherits the small error of the poses it
was triangulated from. At a turn the view changes quickly, few old points stay
visible, and the error grows fastest. That matches the jump between 22 and
32 s, which contains the turn. Two caveats: a GPS error that changes by
0.5 m over a 13 m window changes that window's $s$ by about 4 %, so part of
the variation may be GPS; and the 50 % fit inherits the first leg's scale
(3.58), which is why its second leg comes out too short.

**Why the whole-walk fit hides this.** One $s$ for the whole walk (3.84) is a
compromise: the first leg, really 3.52, comes out 9 % too long. The SLAM start
point is pushed back along the path, giving the $-1.6$ m along-track error at
the start (figure 2). This error is spread over the walk instead of growing
at the end.

### 7.4 Error sources and what our data says about each

| Source | How it shows | What take 1 says |
|---|---|---|
| GPS noise and bias | metres; slowly varying, so neighbouring fixes are wrong in the same direction | A constant offset is absorbed by $\mathbf{t}$, and a slowly turning one partly by $R$. The ATE (0.84 m) is smaller than typical phone GPS error (a few m): it measures how well the two **shapes** agree, not absolute accuracy. HDOP 0.4 to 0.6 (good sky view). |
| GPS fix rate and filtering | corners cut, positions late | Fixes every 2 s, interpolated linearly: a chord across the turn. The error rises from 0.3 to 1.2 m around the turn (20 to 25 s). |
| Scale drift (monocular) | along-track error growing along a leg | The main effect: local $s$ 3.52 to 4.06 (15 %); 4.3 m at the end when aligned on the first half. |
| Rotation (heading) drift | cross-track error growing with distance | Cross-track RMS 0.47 m over 83 m; the 50 % fit agrees with the whole walk to 2°. |
| Rolling shutter | errors during fast rotation (section 1.2) | Not measured: the readout time of this phone is unknown. Slow turns kept it small. |
| Calibration error | wrong angles, bent lines, partly absorbed into $s$ | Reprojection RMS 0.40 px (joint calibration). Not separated from the other sources. |
| Synchronisation | along-track error $\approx v\,\delta$ (section 7.2) | The two estimates of the video start differ by 0.30 s, which is 0.4 m at 1.35 m/s. No along-track error proportional to speed is visible. |

### 7.5 The map background (figure 5)

Figure 5 is figure 1 drawn on OpenStreetMap, in the same East-North metres.

**Tiles and Web Mercator.** Web maps are served as 256 x 256 pixel tiles in
the Web Mercator projection, with $R = 6\,378\,137$ m:

$$
x = R\,\lambda, \qquad y = R \ln\tan\!\Big(\frac{\pi}{4} + \frac{\varphi}{2}\Big) .
$$

At zoom level $z$ the world is $2^z \times 2^z$ tiles, so one pixel covers
$2\pi R\cos\varphi / (256 \cdot 2^z)$ metres on the ground: 0.25 m at zoom 19
and our latitude. Web Mercator is **not metric**: it stretches every length by
$1/\cos\varphi = 1.20$ here, so a 100 m walk is 120 "Mercator metres".

**Bringing the map into our frame.** Step 06 therefore resamples ("warps")
the tiles into a local plane: a transverse Mercator projection centred on the
ENU origin with scale 1 there. Over a few hundred metres its $(x, y)$ are the
$(E, N)$ of our ENU frame, so the tracks are plotted as they are. The check,
on the GPS point farthest from the origin (42.2 m): plane and ENU differ by
3.1 mm. That difference is the height of the walk: ENU measures distances
where we walked, 464 m above the ellipsoid, and the map projection measures
them on the ellipsoid surface, which is smaller by
$h/M = 464 / 6\,355\,000 = 7.3\times10^{-5}$ ($M$: the Earth's radius of
curvature along the meridian here), and $7.3\times10^{-5} \times 42.2$ m
$= 3.1$ mm.

**The tile server's rules.** OpenStreetMap's servers are run by volunteers
and require every program to name itself in the HTTP `User-Agent` header. A
library's default name is answered with an "Access blocked" picture, sent
with status 200 as if it were a map, so the only way to notice is to look at
the figure. `config.yaml` sets a `user_agent` that names this project and
nothing personal. The tiles are downloaded once per run of step 06 and saved
as `basemap.png`; step 07 reuses that file.

**What the map can tell us.** It is not ground truth: the roads were traced
by volunteers and are good to a few metres, and a road is drawn with a
symbolic width, so only its centre line is geometry. On take 1 the second leg
of both tracks lies within about 2 m of the mapped centre line. On the first
leg both run about 5 m south of it (read off the figure). We cannot tell
from this whether the GPS was offset there, the map is, or the walk was along
the southern edge. It does show the limit of the whole comparison: the
aligned SLAM track takes its absolute position from GPS (through
$\mathbf{t}$), so an offset common to both is invisible in the ATE.

### 7.6 The drift video

`scripts/07_drift_video.py` shows section 7.3 as a film
(`results/report/<take>/drift_video.mp4`):

- **Left:** the phone video. The frames are stored sideways for SLAM
  (section 4.2); for display only they are turned upright, 90° clockwise for
  a rotation flag of $-90$. Checked against ffmpeg's own auto-rotation: the
  pixels are identical.
- **Middle:** the map with the GPS track (grey), the GPS position now
  (black dot), the ORB-SLAM3 position now (blue dot, with its trail) and a red
  line joining the two. ORB-SLAM3 is aligned on the first 50 % only; the red
  cross marks where that part ends.
- **Bottom:** the error against time, drawn as the film runs. Green marks the
  frames used for the alignment; the grey curve is the whole-walk alignment
  for comparison.

Every third frame is drawn and played at a third of the frame rate, so the
film runs at the recorded speed. It starts at ORB-SLAM3's first pose (2.3 s
on take 1), because there is no SLAM position before initialisation.

How to read it: inside the green part the two dots stay together, because the
transform was fitted there. After the red cross nothing ties SLAM to GPS. The
blue dot falls behind on the second leg, because the first leg's scale is too
small for it (section 7.3), and the error grows to 4.3 m at the end.

