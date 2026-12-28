#!/usr/bin/env bash
# Install the system packages the project needs (Ubuntu 24.04, native or WSL2).
# This is the only step that needs sudo. Safe to re-run: apt skips what is installed.
#
#   bash setup/install_deps.sh
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail

PACKAGES=(
  # Compiler and build tools
  build-essential cmake git pkg-config curl

  # ORB-SLAM3 dependencies (see third_party/ORB_SLAM3/CMakeLists.txt):
  libeigen3-dev               # linear algebra (find_package(Eigen3 3.1.0))
  libopencv-dev               # images and ORB features (find_package(OpenCV 4.4))
  libboost-serialization-dev  # map save/load (-lboost_serialization)
  libssl-dev                  # MD5 of the vocabulary file (-lcrypto)

  # Pangolin viewer dependencies (OpenGL window on X11)
  libgl1-mesa-dev libglew-dev libx11-dev

  # Video tools for our own pipeline: ffprobe (frame timestamps), ffmpeg (frame extraction)
  ffmpeg

  # Python virtual environment
  python3-venv python3-dev
)

# Refresh the package list, then install everything named above.
sudo apt-get update
sudo apt-get install -y "${PACKAGES[@]}"

echo
echo "Installed versions:"
dpkg-query -W -f='  ${Package} ${Version}\n' libopencv-dev libeigen3-dev \
  libboost-serialization-dev libglew-dev ffmpeg cmake g++
