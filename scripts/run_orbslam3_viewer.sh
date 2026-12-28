#!/usr/bin/env bash
# Demonstration run: ORB-SLAM3 on one take WITH the viewer window (map points,
# keyframes, camera, and the current frame with its features).
#
#   bash scripts/run_orbslam3_viewer.sh <take>      e.g.  bash scripts/run_orbslam3_viewer.sh test03a
#
# The numbers in the report come from scripts/run_orbslam3.sh (mono_euroc, which
# has the viewer switched off in its source and saves every tracked frame).
# This script is for watching only. It uses the other unmodified example,
# mono_tum, which switches the viewer ON (Examples/Monocular/mono_tum.cc,
# line 50: System(..., MONOCULAR, true)). Same vocabulary, same camera YAML,
# same frames, same timestamps in seconds.
#
# mono_tum reads the frame list from <sequence>/rgb.txt: it skips the first
# three lines, then each line is "<time in s> <file relative to the sequence>"
# (mono_tum.cc, LoadImages, lines 157 to 184). We write that file from the
# times.txt of step 03.
#
# Needs a display: WSLg on Windows 11, or a desktop on Ubuntu. It runs at the
# speed of scripts/run_orbslam3.sh (see the wall time in summary.txt).
# Output (not a result, gitignored): data/processed/viewer_demo/<take>/
# with console.log and KeyFrameTrajectory.txt (keyframes only).
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail

# The repository root, wherever the script is started from.
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO"
TAKE=${1:?usage: bash scripts/run_orbslam3_viewer.sh <take>}

# Paths from config.yaml (read with the project's Python), as in scripts/run_orbslam3.sh.
cfg() { "$REPO/.venv/bin/python" -c "import yaml; c = yaml.safe_load(open('config.yaml')); print($1)"; }
ORB=$REPO/$(cfg "c['orbslam3']['root']")
VOC=$REPO/$(cfg "c['orbslam3']['vocabulary']")
CAM_YAML=$REPO/$(cfg "c['calibration']['camera_yaml']")
SEQ=$REPO/$(cfg "c['trajectory']['frames_dir']")/$TAKE
OUT=$REPO/data/processed/viewer_demo/$TAKE

[ -f "$SEQ/times.txt" ] || { echo "ERROR: $SEQ/times.txt missing, run scripts/03_extract_frames.py first"; exit 1; }

# A script started through "wsl -- bash" has no DISPLAY; WSLg's X server is :0.
export DISPLAY=${DISPLAY:-:0}

# Frame list in the format mono_tum reads. t_ns -> seconds with 9 decimals.
{
  echo "# frame list for mono_tum, written by scripts/run_orbslam3_viewer.sh"
  echo "# take: $TAKE"
  echo "# time_s file"
  awk '{ printf "%.9f mav0/cam0/data/%s.png\n", $1 / 1e9, $1 }' "$SEQ/times.txt"
} > "$SEQ/rgb.txt"

mkdir -p "$OUT"; cd "$OUT"                  # mono_tum writes its file into the current folder
rm -f KeyFrameTrajectory.txt
echo "take $TAKE: $(wc -l < "$SEQ/times.txt") frames, viewer on DISPLAY=$DISPLAY"
echo "Two windows open after the vocabulary is loaded (about 10 s). Console output: $OUT/console.log"
status=0
# Arguments: vocabulary, camera settings, sequence folder (mono_tum looks for rgb.txt in it).
"$ORB/Examples/Monocular/mono_tum" "$VOC" "$CAM_YAML" "$SEQ" > console.log 2>&1 || status=$?

# With the viewer on, ORB-SLAM3 crashes while the process exits, after the file
# is written (exit code 139, docs/LOG.md 2026-12-11). Accepted in that case only.
if [ "$status" -ne 0 ]; then
  if [ "$status" -eq 139 ] && grep -q "Saving keyframe trajectory" console.log && [ -s KeyFrameTrajectory.txt ]; then
    echo "NOTE: mono_tum crashed on exit (code 139) after saving the trajectory, as known."
  else
    echo "ERROR: mono_tum failed with exit code $status; last lines of console.log:"; tail -20 console.log; exit 1
  fi
fi
# Show the lines of the log that matter: initialisation, loops, merges, timing.
grep -E "New Map created|Loop detected|Merge detected|tracking time" console.log || true
echo "keyframes: $(wc -l < KeyFrameTrajectory.txt)"
