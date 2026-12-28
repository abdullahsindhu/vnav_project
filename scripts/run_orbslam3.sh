#!/usr/bin/env bash
# Phase 5: run ORB-SLAM3 (monocular, the unmodified mono_euroc example) on one take.
#
#   bash scripts/run_orbslam3.sh <take> [runs]      e.g.  bash scripts/run_orbslam3.sh test01 3
#
# Input: the output of step 03 (data/processed/sequences/<take>/ with
# mav0/cam0/data/<t_ns>.png and times.txt) and the camera YAML from step 02.
#
# Headless: mono_euroc creates the SLAM system with the viewer switched OFF
# (Examples/Monocular/mono_euroc.cc, line 83: System(..., MONOCULAR, false)),
# so it needs no display and runs the same on Ubuntu and on WSL.
# It feeds the frames at their recorded pace: after tracking a frame it sleeps
# until the next frame's timestamp (mono_euroc.cc lines 157-170), so a run takes
# at least as long as the video.
#
# Output per run k: results/orbslam3/<take>/run<k>/
#   CameraTrajectory.txt    every tracked frame of the saved map
#   KeyFrameTrajectory.txt  the keyframes of the saved map
#   console.log             everything ORB-SLAM3 printed
# Both trajectory files: one line per pose, "t_ns x y z qx qy qz qw", the pose
# camera-to-world (Twc), written by System::SaveTrajectoryEuRoC /
# SaveKeyFrameTrajectoryEuRoC (src/System.cc). Only the map with the most
# keyframes is saved when the Atlas holds several maps.
# A one-line summary per run is appended to results/orbslam3/<take>/summary.txt.
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail

# The repository root, wherever the script is started from.
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO"
TAKE=${1:?usage: bash scripts/run_orbslam3.sh <take> [runs]}

# Paths and parameters from config.yaml (read with the project's Python).
cfg() { "$REPO/.venv/bin/python" -c "import yaml; c = yaml.safe_load(open('config.yaml')); print($1)"; }
RUNS=${2:-$(cfg "c['orbslam3']['runs']")}
ORB=$REPO/$(cfg "c['orbslam3']['root']")
VOC=$REPO/$(cfg "c['orbslam3']['vocabulary']")
CAM_YAML=$REPO/$(cfg "c['calibration']['camera_yaml']")
SEQ=$REPO/$(cfg "c['trajectory']['frames_dir']")/$TAKE
RESULTS=$REPO/$(cfg "c['orbslam3']['results_dir']")/$TAKE

[ -f "$SEQ/times.txt" ] || { echo "ERROR: $SEQ/times.txt missing, run scripts/03_extract_frames.py first"; exit 1; }
mkdir -p "$RESULTS"
N_FRAMES=$(wc -l < "$SEQ/times.txt")
echo "take $TAKE: $N_FRAMES frames, settings $CAM_YAML, $RUNS run(s)"

# One run after the other, each in its own folder.
for k in $(seq 1 "$RUNS"); do
  OUT=$RESULTS/run$k
  rm -rf "$OUT"; mkdir -p "$OUT"; cd "$OUT"     # mono_euroc writes its files into the current folder
  echo "--- run $k ($(date +%H:%M:%S))"
  start=$(date +%s); status=0
  # Arguments: vocabulary, camera settings, sequence folder, times file. All it prints goes to
  # console.log. "|| status=$?" keeps the exit code without stopping the script.
  "$ORB/Examples/Monocular/mono_euroc" "$VOC" "$CAM_YAML" "$SEQ" "$SEQ/times.txt" > console.log 2>&1 || status=$?
  wall=$(( $(date +%s) - start ))

  # A crash while the process exits, after both files were written, is accepted
  # (exit code 139, as with mono_tum, docs/LOG.md 2026-12-11). Anything else stops.
  if [ "$status" -ne 0 ]; then
    if grep -q "End of saving trajectory" console.log && [ -s CameraTrajectory.txt ]; then
      echo "NOTE: mono_euroc exited with code $status after saving the trajectory."
    else
      echo "ERROR: mono_euroc failed with exit code $status; last lines of console.log:"; tail -20 console.log; exit 1
    fi
  fi

  # Summary. "Creation of new map" is printed once per map (src/Atlas.cc), "New Map
  # created with" once per successful initialisation (src/Tracking.cc).
  # Tracking-loss messages are not printed: System.cc sets the verbosity to QUIET.
  maps=$(grep -c "Creation of new map with id" console.log || true)
  inits=$(grep -c "New Map created with" console.log || true)
  fails=$(grep -c "Fail to track local map" console.log || true)
  saved=$(grep "maps in the atlas" console.log | head -1 || true)
  # While tracking is "recently lost" (up to 3 s without IMU), a frame without a pose is stored
  # as a COPY of the last pose with the last timestamp (src/Tracking.cc, lines
  # 2311-2318). Those copies are not measurements: count distinct timestamps only.
  lines=$(wc -l < CameraTrajectory.txt)
  poses=$(cut -d' ' -f1 CameraTrajectory.txt | sort -u | wc -l)
  kfs=$(wc -l < KeyFrameTrajectory.txt)
  # awk is used here only to format the numbers into one summary line.
  line=$(awk -v run="$k" -v n="$N_FRAMES" -v p="$poses" -v c="$((lines - poses))" -v kf="$kfs" -v m="$maps" \
             -v i="$inits" -v f="$fails" -v w="$wall" -v first_img="$(head -1 "$SEQ/times.txt")" \
             -v last_img="$(tail -1 "$SEQ/times.txt")" \
             -v first_pose="$(head -1 CameraTrajectory.txt | cut -d' ' -f1)" \
             -v last_pose="$(cut -d' ' -f1 CameraTrajectory.txt | sort -g | tail -1)" \
    'BEGIN { printf "run %d: %d of %d frames in the saved map (%.1f %%) plus %d repeated copies, %d keyframes, %d map(s) created, %d initialisation(s), %d local-map failures; saved map covers t = %.2f to %.2f s of %.2f to %.2f s; wall time %d s",
             run, p, n, 100 * p / n, c, kf, m, i, f, first_pose / 1e9, last_pose / 1e9, first_img / 1e9, last_img / 1e9, w }')
  echo "$line"; echo "  $saved"
  echo "$line" >> "$RESULTS/summary.txt"
  cd "$REPO"
done
