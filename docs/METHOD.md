# Method: the maths and the reasoning, step by step

This document grows with the project. Each phase adds a section that explains
what is done, in which coordinate frame and units, and why. Numbers that come
from our own data are added only after the run that produced them. Where an
example uses assumed values, it says so.

Contents so far:

1. [Why the recording rules matter](#1-why-the-recording-rules-matter) (Phase 1)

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
