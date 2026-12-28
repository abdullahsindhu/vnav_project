#!/usr/bin/env bash
# Check the ORB-SLAM3 build on a public sequence (TUM RGB-D freiburg1_xyz,
# monocular: only the RGB images are used) before using it on our own data.
# Needs a display, because mono_tum always opens the viewer window.
#
#   bash setup/test_public_sequence.sh
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail

# The repository root, wherever the script is started from.
REPO=$(cd "$(dirname "$0")/.." && pwd)
ORB=$REPO/third_party/ORB_SLAM3
DATA=$REPO/data/public/tum
SEQ=$DATA/rgbd_dataset_freiburg1_xyz
OUT=$REPO/results/public_test
URL=https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_xyz.tgz

# 1. Download and unpack the sequence (448 MB) if it is not there yet.
mkdir -p "$DATA" "$OUT"
if [ ! -d "$SEQ" ]; then
  curl -L -C - -o "$DATA/rgbd_dataset_freiburg1_xyz.tgz" "$URL"
  tar -xzf "$DATA/rgbd_dataset_freiburg1_xyz.tgz" -C "$DATA" --no-same-owner
fi

# 2. Run ORB-SLAM3. mono_tum writes KeyFrameTrajectory.txt into the current folder.
#    Arguments: vocabulary, camera settings shipped with ORB-SLAM3, sequence folder.
cd "$OUT"
rm -f KeyFrameTrajectory.txt
status=0
"$ORB/Examples/Monocular/mono_tum" \
  "$ORB/Vocabulary/ORBvoc.txt" \
  "$ORB/Examples/Monocular/TUM1.yaml" \
  "$SEQ" > console.log 2>&1 || status=$?
cat console.log

# Known issue (docs/LOG.md, 2026-12-11): with the viewer on, ORB-SLAM3 crashes
# while the process exits, after the trajectory file is written and closed.
# Exit code 139 = segmentation fault. We accept it only if the save message is
# in the log and the file is not empty. Any other failure stops the script.
if [ "$status" -ne 0 ]; then
  if [ "$status" -eq 139 ] && grep -q "Saving keyframe trajectory" console.log \
     && [ -s KeyFrameTrajectory.txt ]; then
    echo "NOTE: mono_tum crashed on exit (code 139) after saving the trajectory. Continuing."
  else
    echo "ERROR: mono_tum failed with exit code $status"; exit 1
  fi
fi

# 3. Compare with the dataset's motion-capture ground truth.
#    Both files are in TUM format (time x y z qx qy qz qw). evo matches poses by
#    timestamp, aligns with a similarity transform (--align --correct_scale,
#    needed because monocular scale is arbitrary) and reports the position error.
"$REPO/.venv/bin/evo_ape" tum "$SEQ/groundtruth.txt" KeyFrameTrajectory.txt \
  --align --correct_scale | tee evo_ape.txt

echo
echo "images in sequence:   $(grep -vc '^#' "$SEQ/rgb.txt")"
echo "keyframes with pose:  $(wc -l < KeyFrameTrajectory.txt)"
