# Viva preparation

Three parts: ORB-SLAM3 on one page, the numbers to know, and 30 likely
questions with short answers. Each answer names the section of
[METHOD.md](METHOD.md) that has the full explanation; read that section if the
short answer is not enough to explain it in your own words.

The numbers are from **take 3a** (`test03a`, landscape, recorded 2026-12-27
with Focus Infinity), the take we present, unless another take is named.
Take 3b is the second recording of that day; test takes 1 and 2 are the
portrait test recordings of 2026-12-22. The statements about ORB-SLAM3 were
checked in its source code (commit `4452a3c`, `third_party/ORB_SLAM3`); file
names in brackets say where.

## Part 1. ORB-SLAM3 on one page

**What it is.** A feature-based visual SLAM system (Campos et al., IEEE
Transactions on Robotics, 2021). It finds the same corner points in many
images, and from them estimates the camera poses and the 3D positions of the
points at the same time. We use its simplest mode: one camera, no IMU
(`mono_euroc`, unmodified).

**ORB features.** A feature is a corner (FAST detector) with a 256-bit
description of the patch around it (rotated BRIEF, 32 bytes). Two features
are compared by counting differing bits, the Hamming distance. Features are
extracted on an image pyramid of 8 levels with a scale factor of 1.2, so a
point is found again when it is seen from nearer or farther. We extract 2000
per image (five times as many, 10 000, while initialising) [`Tracking.cc`
595 to 601].

**Three threads work in parallel** [`System.cc` 191 to 214]:

| Thread | Runs | What it does |
|---|---|---|
| Tracking | on every frame | Finds the pose of the current frame; decides when to make a keyframe |
| Local mapping | on every new keyframe | Creates new 3D points, refines the recent keyframes and points, removes redundant ones |
| Loop closing and map merging | on every new keyframe | Recognises a place seen before, corrects the accumulated drift, joins maps |

**Tracking, step by step** [`Tracking.cc`, `Track()`]:

1. *Initialisation* (once per map). Take two frames with more than 100
   features each and at least 100 matches. Fit a homography (flat scene) and a
   fundamental matrix (general scene) with RANSAC, 200 iterations each, and
   keep the model that explains the matches better. Recover the relative
   motion and triangulate the points. This is accepted only with a parallax
   above 1 degree and at least 50 points [`TwoViewReconstruction.cc` 114 to
   127]. Then one bundle adjustment of this small map, and the map is scaled
   so that the median depth is 1 [`Tracking.cc` 2582 to 2608].
2. *Predict the pose* from the last two frames (constant velocity) and match
   the last frame's points near where they should appear. If that fails,
   match against the reference keyframe by visual words.
3. *Track the local map:* project the points of the nearby keyframes into the
   frame, match, and optimise the pose alone. At least 30 matched points must
   survive [`TrackLocalMap()`].
4. *Decide on a keyframe:* when the frame sees fewer of the reference
   keyframe's points (below 90 %), and either the mapper is free or 30
   frames have passed since the last keyframe [`NeedNewKeyFrame()`].

**Local mapping** [`LocalMapping.cc`, `Run()`], in this order: add the
keyframe to the graph of keyframes that see common points; delete recent
points that turned out unreliable; triangulate new points with the
neighbouring keyframes; merge duplicate points; **local bundle adjustment**
(the keyframe, its neighbours and their points are optimised; keyframes
further away are held fixed); delete a keyframe when 90 % of its points are
seen by more than three others.

**Loop closing and map merging** [`LoopClosing.cc`]. For each keyframe, the
three most similar earlier keyframes are fetched from a database, in the
current map (a loop) and in the other maps (a merge). A candidate is accepted
only after a geometric check: a similarity transform between the two
keyframes, confirmed on three keyframes. For one camera this transform has 7
degrees of freedom, scale included, because the scale drifts [`System.cc`
213: scale is fixed only when the sensor is not monocular]. A loop is then
corrected by spreading the error over the keyframe graph, followed by a full
bundle adjustment in its own thread.

**The Atlas** is the set of all maps. One map is active. When tracking fails,
ORB-SLAM3 first tries for up to 3 s to relocalise in the active map. If that
fails, it starts a **new map** with its own origin and its own scale (or
resets the map if it has fewer than 10 keyframes) [`Tracking.cc` 1955 to
2024]. Maps are joined only if a merge is detected later. The saved
trajectory contains only the map with the most keyframes.

**DBoW2 place recognition.** A vocabulary, trained offline, sorts ORB
descriptors into "visual words" with a tree of 10 branches and 6 levels:
971 814 words (`ORBvoc.txt`). An image becomes a list of the words it
contains, weighted so that rare words count more. Comparing two images is
then comparing two short lists, and a database indexed by word returns
candidates without looking at every keyframe. It serves three purposes:
relocalisation, loop detection and map merging.

**What happened in our runs.** Take 3a: one map, no tracking loss, 490 to 492
keyframes for 1823 frames. Its L-shaped walk never returns to a place it has
seen, so there was no loop to close and nothing corrected the drift.

Take 3b shows a tracking loss and the Atlas at work. The same video gave
three different outcomes. Run 3 tracked the whole walk in one map. Run 2 lost
tracking at 31.3 s and run 1 at 57.8 s: the log prints `Fail to track local
map!` for about 90 frames (the 3 s of "recently lost"), then `Creation of new
map`. Run 1 ended with 3 maps in the Atlas (461 and 62 keyframes in the first
two) and run 2 with 4. The saved trajectory holds only the map with the most
keyframes, the first one, so run 2 covers 37 % of the frames and run 1 72 %.

Test take 2 does return. After two U-turns it walks the stretch of 45 to
49 s again at 60 to 64 s, in the same direction, and the frames show the same
street view. ORB-SLAM3 still closed **no loop** in any of its three runs: it
prints `*Loop detected` when it does [`LoopClosing.cc` 229], and our logs do
not contain it. The effect is visible: on that street its second pass points
about 13° away from its first, and the two passes drift apart to 5.4 m while
GPS keeps them 3.8 m apart. We have not established why the loop was missed.
What the code requires: a candidate that is not already a neighbour of the
current keyframe, found again on three keyframes, with at least 20 matching
features and at least 80 matched map points after the geometric check
[`LoopClosing.cc`, `DetectCommonRegionsFromBoW`]. The overlap lasted only
about 4 s, right after a turn on the spot.

## Part 2. Numbers to know (take 3a)

| Quantity | Value |
|---|---|
| Video | 61.5 s, 1839 frames, 1920 x 1080, landscape (no rotation flag), 7 dropped frames |
| Focus | Focus Infinity for the calibration video and for the walk |
| Calibration | fx 1462.6, fy 1468.5, cx 922.2, cy 539.1 px; reprojection RMS 0.40 px from 97 views |
| Distortion (k1, k2, p1, p2, k3) | 0.086, -0.054, 0.0006, -0.0042, -0.020 |
| Field of view | 66.6 deg horizontal, 40.4 deg vertical (from fx, fy and the image size) |
| GPS | GPSLogger fixes every 2 s, 44 used; 34 frames coincide with a fix, the rest interpolated |
| Video start, two methods | differ by 0.30 s |
| ORB-SLAM3 | initialised at 0.57 s with 457 points; 1823 of 1839 frames tracked (99.1 %); 1 map; 3 runs |
| Scale s | 15.65 to 15.80 m per SLAM unit over the 3 runs |
| ATE RMSE | 0.86 to 0.96 m (median 0.70 to 0.79 m, maximum 2.1 to 2.4 m) |
| Path length | 76.1 m (GPS), 78.0 to 79.0 m (SLAM) |
| Our Umeyama vs evo | agree to about 5e-9 |
| Drift, aligned on the first 50 % | 2.5 m RMSE afterwards, 4.6 m at the end (run 1) |
| Scale along the walk | 14.3 to 17.3 m per unit, about 21 % (run 1) |

The other takes, for comparison:

| Take | Video | Frames tracked (3 runs) | Scale s [m/unit] | ATE RMSE [m] |
|---|---|---|---|---|
| 3b | 76.1 s, landscape, 95 m | 72 %, 37 %, 96 % (tracking lost in runs 1 and 2) | 7.05 to 7.23 | 0.97, 0.30, 1.72 (different parts of the walk) |
| test take 1 | 63.4 s, portrait, 83 m | 96.4 % in all | 3.71 to 3.89 | 0.80 to 0.87 |

## Part 3. Questions and short answers

### Recording and calibration

**1. Why did you disable autofocus and video stabilisation?**
Calibration gives one set of intrinsics (fx, fy, cx, cy, distortion), and
ORB-SLAM3 assumes they hold for every frame. Autofocus moves the lens, which
changes the focal length. Digital stabilisation crops and warps each frame
differently, which moves the principal point and removes exactly the motion
SLAM wants to measure. (METHOD 1.1)

**2. What does camera calibration estimate, and how?**
The intrinsics: focal lengths and principal point in pixels, and five
distortion coefficients. We film a checkerboard from many angles. Each view
of a flat board gives a homography, and each homography gives two constraints
on the intrinsics (Zhang's method). That gives a starting value, which is then
refined by minimising the reprojection error over all views.
`cv2.calibrateCamera` does both. (METHOD 3.1 to 3.3)

**3. What does the reprojection error measure? What is yours?**
Project the known board corners into the image with the estimated
parameters and measure the distance to the detected corners, in pixels. Ours
is 0.40 px RMS over 97 views. It says how well the model fits the views used.
It does not prove the intrinsics are right: views that are too similar can
fit well with wrong parameters, which is why the board must be tilted and
reach the image corners. (METHOD 3.4)

**4. Why does the printed square size not affect the intrinsics?**
A board twice as big at twice the distance gives the same image. The square
size only sets the unit of the board-to-camera distance. The intrinsics
relate pixels to directions, which do not depend on it. (METHOD 3.5)

**5. What do the distortion coefficients describe?**
k1, k2, k3: radial distortion, straight lines bending more towards the image
edge. p1, p2: tangential distortion, from a lens not exactly parallel to the
sensor. They act on normalised coordinates (after dividing by the focal
length), so they stay the same when the image is resized; only fx, fy, cx, cy
scale. (METHOD 3.2, 3.7)

**6. The test videos were filmed in portrait. What did you do, and why?**
A phone stores the pixels as the sensor sees them, sideways, plus a flag that
tells the player to rotate. We extract the frames without applying the flag,
so they are on the same pixel grid as the calibration video. Rotating them
would need a rotated camera model (fx and fy swapped, a new principal point,
p1 and p2 changed). The effect on the result is only that the SLAM x axis
points down instead of right; the alignment finds that by itself. Takes 3a
and 3b are in landscape, like the calibration video: their flag is 0 and the
same extraction applies. (METHOD 4.2)

### Time and GPS

**7. How did you synchronise the video with GPS?**
Each frame has its own timestamp in the video file, in seconds since the
video start. Open Camera's subtitle file pairs video time with the phone's
clock once per second, which gives the video start in UTC. The GPS fixes have
UTC times, so every fix gets a time on the video's clock. A second estimate,
the MP4 creation time minus the duration, agrees to 0.30 s. (METHOD 4.4)

**8. Why not compute a frame's time as frame number divided by 30?**
Phone video has a variable frame rate. Take 3a has 7 dropped frames, so that
formula would be 0.22 s off by the end, about 0.3 m at walking speed. We read
each frame's presentation timestamp with ffprobe. (METHOD 4.1)

**9. Why convert GPS to ENU, and how?**
Latitude and longitude are angles, not metres, and a degree of longitude is
shorter than a degree of latitude. ENU is a flat frame in metres at a chosen
origin (our first fix), with axes East, North, Up. Two steps: geodetic to
ECEF (Earth-centred Cartesian coordinates on the WGS-84 ellipsoid), then
subtract the origin and rotate the axes. We use `pymap3d` and checked one
point by hand: equal to below 1 mm. (METHOD 6.1)

**10. GPS comes every 2 s but there are 30 frames per second. What position
does a frame get?**
Linear interpolation between the fix before and the fix after, done in ENU
metres. We do not extrapolate beyond the first and last fix or across a gap
longer than 5 s. Each frame is flagged as measured or interpolated. The cost:
between fixes the GPS track is a straight chord, so it cuts corners.
(METHOD 4.5)

**11. How accurate is phone GPS, and what does that mean for your result?**
Typically a few metres, and the error changes slowly, so neighbouring fixes
are wrong in the same direction. A constant offset is absorbed by the
translation of the alignment, so our error of 0.9 m is not absolute accuracy.
It says how well the two shapes agree. GPS is our reference, not ground
truth. (METHOD 1.4, 7.4)

### ORB-SLAM3

**12. What is an ORB feature, and why is it used?**
A FAST corner with a 256-bit binary descriptor (rotated BRIEF). It is fast to
compute and to compare (count differing bits), and tolerant to rotation and,
through the image pyramid, to scale. The same features serve tracking,
mapping and place recognition. (Part 1)

**13. How does monocular initialisation work? Why can it fail?**
It needs two frames from different positions. It matches features, estimates
the relative motion (homography or fundamental matrix, whichever fits
better) and triangulates. Triangulation needs parallax, so standing still or
turning on the spot gives nothing. That is why no pose exists before 0.57 s
in take 3a (3.03 s in take 3b). (METHOD 1.3, Part 1)

**14. Why can a single camera not observe scale?**
Enlarge the scene and the camera motion by the same factor and every image
stays the same, because projection divides by depth. So no number of images
fixes the factor. Something metric must supply it: a stereo baseline, an IMU,
or, as here, GPS. (METHOD 6.2)

**15. Then what is one ORB-SLAM3 unit, and what does your scale factor mean?**
ORB-SLAM3 scales the first map so that the median depth of its points is 1.
So one unit is the median distance to the scene at initialisation, and our
s = 15.7 to 15.8 m per unit says the first map points were about 16 m away.
It differs per take, per run and per map: 7.0 to 7.2 in take 3b, 3.7 to 3.9
in test take 1. (METHOD 5, 6.5)

**16. What are the three threads of ORB-SLAM3?**
Tracking (pose of every frame), local mapping (new points and local bundle
adjustment on every keyframe) and loop closing with map merging (place
recognition and drift correction). (Part 1)

**17. What is a keyframe, and what is bundle adjustment?**
A keyframe is a frame kept in the map; most frames are only tracked and then
dropped. Bundle adjustment refines camera poses and 3D points together by
minimising the reprojection error of all observations. Running it on every
frame would be too slow, so it runs on keyframes: locally after each new
keyframe, globally after a loop. Take 3a kept about one frame in four.
(Part 1)

**18. What is the Atlas, and what happens when tracking is lost?**
The Atlas holds several maps. On a failure ORB-SLAM3 tries to relocalise for
up to 3 s. If that fails it starts a new map with a new origin and a new
scale. The saved trajectory holds only the largest map. Take 3b shows it:
run 2 lost tracking at 31.3 s and run 1 at 57.8 s, each started new maps,
and the saved file ends where the first map ends. Run 3 of the same video
lost nothing. (METHOD 5, Part 1)

**19. What is DBoW2? Did a loop close in your walk?**
A bag-of-visual-words method: descriptors are sorted into words by a
vocabulary tree, an image becomes a list of words, and similar images share
words. ORB-SLAM3 uses it to recognise a place seen before. No loop closed in
our runs. Take 3a is L-shaped and never revisits a place, so nothing
corrected the drift, which is why we can measure it. Test take 2 does walk
one stretch twice in the same direction, but ORB-SLAM3 did not detect it (no
`*Loop detected` in the logs), and its two passes drift apart. Walking a
place in the opposite direction can never be recognised this way: the camera
sees a different view. (Part 1)

**20. Why do three runs on the same video give different numbers?**
The threads run in parallel, so which keyframes are made and when the
optimisations run depends on timing. It is not randomness in the algorithm:
the RANSAC of the initialisation uses a fixed seed
[`TwoViewReconstruction.cc` 81], and all three runs of take 3a start from the
same 457-point map. They then diverge: 492, 492 and 490 keyframes. We
therefore run three times and report the spread: ATE 0.86 to 0.96 m. Take 3b
shows how far apart runs can end: 37 %, 72 % and 96 % of the frames tracked.
(METHOD 5)

**21. What exactly is in the trajectory file?**
One line per tracked frame: timestamp, position tx ty tz, orientation as a
quaternion qx qy qz qw. The pose is Twc, camera to world, so the position is
the camera centre. The world frame is the camera frame at the first keyframe
of the saved map (x right, y down, z forward in the stored image).
(METHOD 4.3)

### Alignment and results

**22. What problem does Umeyama's method solve?**
Given paired points x (SLAM) and y (GPS), find the scale s, rotation R and
translation t that minimise the mean squared distance between y and
s R x + t. It is solved in closed form: centre both sets, take the SVD of
their cross-covariance, R = U S Vᵀ, s = tr(D S) / variance of x,
t = mean(y) − s R mean(x). (METHOD 6.4)

**23. Why the SVD, and what is the reflection correction?**
The best rotation maximises tr(Rᵀ Σ), and the SVD gives that maximum
directly. But U Vᵀ can have determinant −1, a mirror image, which no camera
motion produces. S = diag(1, 1, det(U) det(V)) flips the weakest axis and
gives a proper rotation. It matters for us because a walk on flat ground is
nearly planar. (METHOD 6.4)

**24. Why a 3D alignment with the GPS height set to zero, and not simply 2D?**
The SLAM frame is the camera at its first keyframe: tilted, and turned on
its side in the portrait test takes. We do not know in advance which SLAM
directions are horizontal, so no axis can simply be dropped. A full 3D rotation finds the
ground plane itself. Phone altitude is too noisy to use, so the target height
is 0. (METHOD 6.3)

**25. What is ATE, and what does it not tell you?**
The absolute trajectory error: after alignment, the distance between the SLAM
position and the GPS position of the same frame; we report its RMSE, mean,
median and maximum. It does not show errors common to both tracks (a GPS
offset), and aligning on the whole walk spreads drift over the walk and
makes it look small. (METHOD 7.1, 7.3)

**26. Why do the two trajectories disagree?**
GPS noise and slow bias; GPS fixes only every 2 s, so corners are cut; scale
drift of a single camera (the largest effect here, about 21 %); heading
drift; rolling shutter; calibration error; synchronisation error (0.3 s is
0.4 m at walking speed). (METHOD 7.4)

**27. What is drift, and how did you show it?**
Small errors accumulate because each new pose builds on the previous ones.
We align on the first 50 % of the walk only and apply that transform to
everything: the error grows to 4.6 m by the end. We also fit the scale on
10 s windows: it changes from 14.3 to 17.3 m per unit. (METHOD 7.3)

**28. The brief suggests the first 30 %. Why did you use 50 %?**
On this walk the first 30 % is a straight line, and points on a line cannot
fix the rotation about that line. The fit tilted the second leg 13 m into the
ground: an artefact of the alignment, not drift. 50 % reaches into the turn,
which is enough to fix the rotation: it ends 3 deg from the whole-walk fit,
against 24 deg for the 30 % fit. The same reason is behind the rule that the
route needs a turn. (METHOD 1.5, 7.3)

**29. What would an IMU or a second camera add?**
An accelerometer measures in m/s², which makes the scale observable, and it
senses gravity, which gives the vertical direction. A gyroscope bridges fast
rotations and short losses of visual tracking. A stereo camera has a known
baseline, which also gives metric scale. ORB-SLAM3 supports both modes.
(METHOD 6.2)

**30. How do you know your own code is right?**
Each step has an independent check. ENU: a hand calculation through ECEF
against `pymap3d`. Umeyama: synthetic data with a known answer, then evo on
our real data (agreement to about 5e-9). Timestamps: ORB-SLAM3 returns them
unchanged. The ORB-SLAM3 build: a public sequence before our data. Facts about
ORB-SLAM3 were read in its source, not assumed. (METHOD 2.3, 6.1, 6.4)
