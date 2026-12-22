# Recording protocol (field checklist)

Follow this on the phone, in order. The reason behind each rule is in
[METHOD.md](METHOD.md), section 1. The Open Camera menu names below were checked
against the Open Camera source code (commit `9f586f34`, 1 Dec 2026), not written
from memory. Menus can differ slightly between app versions.

**The one rule that matters most:** the calibration video and every trajectory
video must be recorded with the *same* phone, lens, resolution, frame rate,
focus setting, phone orientation, and with stabilization off. If any of these
changes, the calibration no longer describes the camera and it must be redone.

---

## 1. Install (once)

- [ ] **Open Camera** (by Mark Harman) from Google Play or F-Droid.
- [ ] **GPSLogger** (by mendhak) from F-Droid or its GitHub releases page. It is
      no longer on Google Play. This is the backup GPS log, and probably the
      better of the two (see section 4).
- [ ] Print the checkerboard (section 5).

## 2. Open Camera settings (once, then do not change)

Open the settings with the gear icon.

| Where | Setting | Value |
|---|---|---|
| Settings (top level) | **Camera API** | **Camera2 API** (the app restarts). Needed for manual focus. |
| More camera controls… | **Storage Access Framework** | **On**, then pick a save folder. On Android 11+ the subtitle file is not written without this. |
| Video settings… | **Video resolution** | **1920x1080** (Full HD). Use 1280x720 only if 1080p at 30 fps is not offered. |
| Video settings… | **Video frame rate (approx)** | **30** |
| Video settings… | **Enable digital video stabilization** | **Off** |
| Video settings… | **Video subtitles** | **Record subtitles** |
| Location settings… | **Store location data (Geotagging)** | **On** (grant the location permission, "precise") |
| Location settings… | **Require location data** | **On** (recording will not start without a position) |
| Location settings… | **Store compass direction** | Off |
| Photo settings… → Photo Stamp | **Datestamp format** | **yyyy-mm-dd (ISO 8601)** |
| Photo settings… → Photo Stamp | **Timestamp format** | **24 hour** |
| Photo settings… → Photo Stamp | **GPS stamp format** | **Default**. Never "Degrees/minutes/seconds": that stores whole arc-seconds, which is about 30 m. |

The three "Photo Stamp" formats also control what is written into the video
subtitle file. "Stamp photos" itself can stay off.

On the camera screen:

- [ ] Switch to **video mode**.
- [ ] **Main rear camera, 1x.** No zoom, no wide or tele lens. Do not pinch the screen.
- [ ] **Focus: "Focus Infinity"** (focus icons in the popup menu). Fallback if
      distant objects look soft in the test video: "Focus Manual", move the
      slider until far objects are sharpest, then never touch it again.
      Do not use "Focus Locked": a tap on the screen refocuses it.
- [ ] HDR, night mode, filters, picture profiles: all off or default.
- [ ] **Exposure lock** (padlock icon): lock it while pointing at the scene, if
      the light along the route is even. If the route goes between deep shade
      and full sun, leave it unlocked.
- [ ] **Landscape**, and decide which way up (for example "USB port on the
      right"). Use the same way up for every recording, calibration included.
- [ ] Clean the lens.

Phone settings:

- [ ] Location **on**, with the most accurate mode the phone offers.
- [ ] Date and time set to **automatic** (network time).
- [ ] Battery saver **off**.

## 3. GPSLogger settings (once)

Menu labels below are from the GPSLogger source (v138). Open the menu with the
three-line icon at the top left. Most settings are on the **Performance**
screen ("Timings, filters and listeners").

| Where | Setting | Value |
|---|---|---|
| Android app settings for GPSLogger | Location permission | **Allow all the time** (it logs in the background while Open Camera is on screen) |
| Android app settings for GPSLogger | Battery | **Unrestricted** (no battery optimisation) |
| Logging details | Log formats | **GPX** and **CSV** on |
| Performance | **Logging interval** | **1** (seconds; the default is 60, which gives one point per minute) |
| Performance | **Keep GPS on between fixes** | **On** |
| Performance | Distance filter | 0 |
| Performance | **Accuracy Filter** | **0** (the default is 40 m; we want every fix and filter later ourselves) |
| Performance | Log GPS/GNSS locations | **On** |
| Performance | Log network locations | **Off** |
| Performance | Log fused locations | **Off** (on by default) |
| Performance | Log passive locations | Off |

Start GPSLogger about a minute before recording and stop it only after the
video has stopped. Each start and stop creates a new track segment.

## 4. Test recording (do this before the real takes)

- [ ] Go outside, start GPSLogger, open Open Camera, record **10 s** while walking.
- [ ] In the save folder there is a video and an `.srt` file with the same name.
- [ ] Open the `.srt` in a text viewer and check:
  - one entry per second;
  - each entry has a date and time line, and a line with latitude and longitude;
  - coordinates use a **dot** as decimal separator and Western digits. If not,
    switch the phone language to English and repeat;
  - coordinates change from entry to entry while you walk.
- [ ] GPSLogger wrote a `.gpx` and a `.csv` with about one point per second.
- [ ] Play the video: distant objects are sharp, and the picture does not
      "float" or crop when you shake the phone slightly (that would mean
      stabilization is still on).

What to expect from the `.srt` (from the Open Camera source): coordinates have
**at most 5 decimals**, which is about 1.1 m, and trailing zeros are dropped, so
a value with 4 decimals now and then is normal. Entries are snapped to whole
seconds of the phone clock, and the position in an entry can be up to 1 s old.
GPSLogger keeps full precision and the time of each fix, which is why it runs
every time. Which of the two we use for the final result is decided when we see
real files.

## 5. Checkerboard and calibration video

Print:

- [ ] `calib/checkerboard_9x6_35mm_A3.pdf` on A3 (preferred), or
      `calib/checkerboard_9x6_25mm_A4.pdf` on A4. Matte paper, not glossy.
- [ ] Print at **100 % / actual size**. "Fit to page" must be off.
- [ ] Measure with a ruler: the bar in the margin should be 100 mm. Then measure
      across 5 squares and divide by 5. **Write the square size down** to 0.1 mm.
- [ ] Glue or tape it flat onto something rigid (board, hardback, glass).
      A bent or wavy sheet ruins the calibration.

Record (same Open Camera settings, same focus, same way up, good even light):

- [ ] Fix the board to a wall or table and move the **phone**, slowly.
- [ ] **30 to 60 s** of video per board.
- [ ] Distance: the board should fill between a quarter and a half of the
      picture. With focus at infinity it will look slightly soft. That is fine.
- [ ] Put the board in **every region of the picture**: centre, all four edges,
      all four corners. The corners matter most for lens distortion.
- [ ] **Tilt** the phone relative to the board, about 20 to 45 degrees, left,
      right, up and down. Straight-on views alone are not enough.
- [ ] Vary the distance a little (nearer and farther).
- [ ] Move slowly and pause for a moment at each position. The whole board must
      be visible in the views we use.
- [ ] No shadows of the phone or your hand on the board, no glare.
- [ ] Add a few views with the phone **rolled** 30 to 45 degrees about the
      viewing direction (board diagonal in the picture).
- [ ] Two boards in one video is fine: **one board in view at a time**. Finish
      all poses of the first board, point the phone at the floor for 3 s, then
      do the second board. Note the approximate switch time for `config.yaml`.

## 6. Trajectory takes

Before each take:

- [ ] Open sky, away from tall buildings and trees if possible.
- [ ] GPSLogger is logging and has shown a position for **at least a minute**;
      its reported accuracy has stopped improving (a few metres is typical).
- [ ] Open Camera: video mode, 1x, Focus Infinity, same way up. Check again,
      settings can reset when the app restarts.

Route:

- [ ] **45 to 60 s**, never more than 60 s (handout limit).
- [ ] **L or U shape** with at least one clear 90 degree turn. Walk the turn as
      a curve over a few steps. Do not spin on the spot.
- [ ] Legs as long as the time allows (20 m or more each).
- [ ] Textured surroundings: buildings, trees, parked cars, paving. Not blank
      walls, not open sky, not a crowd or traffic filling the view.
- [ ] Daylight.

The take:

1. Hold the phone in both hands at chest height, camera facing forward, level.
2. Press record and **stand still for 3 s**.
3. Start walking **straight ahead, smoothly, for at least 3 s** before any turn.
4. Walk at a steady normal pace. No fast pans, no looking around with the phone.
5. At the end **stand still for 3 s**, then stop the recording.
6. Stop GPSLogger only after the last take.

- [ ] Record **3 takes**. Start and end at spots you can find on a satellite
      map (a corner, a lamp post) and note them.

## 7. Handover

Copy the **original files** by USB cable or a cloud drive. Do not send them
through WhatsApp, Telegram or similar: they re-encode the video and drop the
metadata.

Put them in the repo like this (the folder is ignored by git):

```
data/raw/
  calib/     the calibration video
  take01/    video + its .srt
  take02/    video + its .srt
  take03/    video + its .srt
  gps/       all GPSLogger .gpx and .csv files of that day
  notes.txt
```

`notes.txt` must contain:

- phone model, Android version, Open Camera version;
- resolution, frame rate, focus mode used, exposure locked or not;
- which way up the phone was held;
- which checkerboard was printed (A3 or A4) and the **measured square size in mm**;
- date and **time zone** of the recording (the `.srt` uses local time, GPSLogger uses UTC);
- for each take: start and end landmarks, and anything that went wrong.
