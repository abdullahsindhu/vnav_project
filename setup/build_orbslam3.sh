#!/usr/bin/env bash
# Fetch and build Pangolin and ORB-SLAM3 inside third_party/. No sudo needed.
# Run setup/install_deps.sh first. Safe to re-run: finished steps are skipped
# or simply rebuilt incrementally by make.
#
#   bash setup/build_orbslam3.sh            # fetch, patch, build everything
#   bash setup/build_orbslam3.sh fetch      # only download the sources
#   JOBS=4 bash setup/build_orbslam3.sh     # limit parallel compile jobs
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail

# ---------------------------------------------------------------- pinned versions
ORBSLAM3_URL=https://github.com/UZ-SLAMLab/ORB_SLAM3.git
ORBSLAM3_COMMIT=4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4   # master on 2026-12-07 (repo has no tags)
PANGOLIN_URL=https://github.com/stevenlovegrove/Pangolin.git
PANGOLIN_TAG=v0.9.1    # v0.8 does not compile with GCC 13 (missing #include <cstdint>); fixed upstream in v0.9.1
PANGOLIN_COMMIT=7364b59a58045d1c429b146e44f6f088fd1cc518

# The repository root, wherever the script is started from.
REPO=$(cd "$(dirname "$0")/.." && pwd)
TP=$REPO/third_party
PATCHES=$REPO/setup/patches
PANGOLIN_PREFIX=$TP/pangolin-install        # Pangolin is installed here, not in /usr/local

# ---------------------------------------------------------------- clean environment
# If conda is active, CMake can find conda's own copies of libraries (OpenSSL,
# libstdc++, ...) instead of the system ones. Remove conda from this script's
# environment so both machines build against the same apt packages.
PATH=$(echo "$PATH" | tr ':' '\n' | grep -vi conda | paste -sd:)
export PATH
unset CONDA_PREFIX CMAKE_PREFIX_PATH LD_LIBRARY_PATH || true

# Parallel jobs: one per CPU thread, but at most one per 2 GB of RAM, because
# compiling ORB-SLAM3's large files needs roughly that much memory per job.
if [ -z "${JOBS:-}" ]; then
  mem_gb=$(awk '/MemTotal/ {print int($2/1024/1024)}' /proc/meminfo)
  JOBS=$(( $(nproc) < mem_gb/2 ? $(nproc) : mem_gb/2 ))
  [ "$JOBS" -ge 1 ] || JOBS=1
fi

# Print a headline for each step.
step() { echo; echo "=== $* ==="; }

# ---------------------------------------------------------------- fetch
fetch_sources() {
  mkdir -p "$TP"
  if [ ! -d "$TP/ORB_SLAM3/.git" ]; then
    step "Fetching ORB-SLAM3 $ORBSLAM3_COMMIT"
    git init -q "$TP/ORB_SLAM3"
    git -C "$TP/ORB_SLAM3" remote add origin "$ORBSLAM3_URL"
    git -C "$TP/ORB_SLAM3" fetch -q --depth 1 origin "$ORBSLAM3_COMMIT"   # only this one commit
    git -C "$TP/ORB_SLAM3" checkout -q FETCH_HEAD
  fi
  if [ ! -d "$TP/Pangolin/.git" ]; then
    step "Fetching Pangolin $PANGOLIN_TAG"
    git clone -q --depth 1 --branch "$PANGOLIN_TAG" "$PANGOLIN_URL" "$TP/Pangolin"
  fi
  # If Pangolin is at a different version than the pinned one (the pin was
  # changed), switch to the pinned tag and throw away the old build.
  if [ "$(git -C "$TP/Pangolin" rev-parse HEAD)" != "$PANGOLIN_COMMIT" ]; then
    step "Switching Pangolin to $PANGOLIN_TAG"
    git -C "$TP/Pangolin" fetch -q --depth 1 origin tag "$PANGOLIN_TAG"
    git -C "$TP/Pangolin" checkout -q "$PANGOLIN_TAG"
    rm -rf "$TP/Pangolin/build" "$PANGOLIN_PREFIX"
  fi
  # Stop if the checked-out sources are not the pinned ones.
  [ "$(git -C "$TP/ORB_SLAM3" rev-parse HEAD)" = "$ORBSLAM3_COMMIT" ] \
    || { echo "ERROR: third_party/ORB_SLAM3 is not at the pinned commit"; exit 1; }
  [ "$(git -C "$TP/Pangolin" rev-parse HEAD)" = "$PANGOLIN_COMMIT" ] \
    || { echo "ERROR: third_party/Pangolin is not at the pinned commit"; exit 1; }
}

# ---------------------------------------------------------------- patches
# Patch files are named <target>-<nn>-<what>.patch, with target "orbslam3" or
# "pangolin". Each one is explained in setup/patches/README.md.
apply_patches() {
  local target=$1 dir=$2 p
  for p in "$PATCHES/$target"-*.patch; do
    [ -e "$p" ] || continue
    # If the patch could be taken out again, it is already in: do not apply it twice.
    if git -C "$dir" apply --reverse --check "$p" 2>/dev/null; then
      echo "already applied: $(basename "$p")"
    else
      git -C "$dir" apply "$p"
      echo "applied:         $(basename "$p")"
    fi
  done
}

# ---------------------------------------------------------------- build steps
build_pangolin() {
  step "Building Pangolin $PANGOLIN_TAG (viewer library)"
  # Optional parts we do not use are switched off, so the result does not depend
  # on which extra libraries happen to be installed on the machine.
  # INSTALL_RPATH: Pangolin is several .so files that load each other. Because
  # they are not in a system folder, each one must be told where the others are.
  cmake -S "$TP/Pangolin" -B "$TP/Pangolin/build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$PANGOLIN_PREFIX" \
    -DCMAKE_INSTALL_RPATH="$PANGOLIN_PREFIX/lib" \
    -DBUILD_EXAMPLES=OFF -DBUILD_TOOLS=OFF -DBUILD_TESTS=OFF \
    -DBUILD_PANGOLIN_PYTHON=OFF -DBUILD_PANGOLIN_FFMPEG=OFF \
    -DBUILD_PANGOLIN_LIBDC1394=OFF -DBUILD_PANGOLIN_V4L=OFF \
    -DBUILD_PANGOLIN_REALSENSE=OFF -DBUILD_PANGOLIN_REALSENSE2=OFF \
    -DBUILD_PANGOLIN_OPENNI=OFF -DBUILD_PANGOLIN_OPENNI2=OFF -DBUILD_PANGOLIN_LIBUVC=OFF \
    -DBUILD_PANGOLIN_LIBTIFF=OFF -DBUILD_PANGOLIN_LIBOPENEXR=OFF -DBUILD_PANGOLIN_LIBRAW=OFF \
    -DBUILD_PANGOLIN_LZ4=OFF -DBUILD_PANGOLIN_ZSTD=OFF
  cmake --build "$TP/Pangolin/build" -j "$JOBS"
  cmake --install "$TP/Pangolin/build" > /dev/null
}

# DBoW2 (place recognition) and g2o (graph optimisation) are bundled with
# ORB-SLAM3 and built first, exactly as ORB-SLAM3's own build.sh does.
# Sophus (Lie groups) is header-only for ORB-SLAM3: its own build would only
# compile Sophus' tests, so it is skipped.
build_bundled_lib() {
  local name=$1
  step "Building bundled $name"
  cmake -S "$TP/ORB_SLAM3/Thirdparty/$name" -B "$TP/ORB_SLAM3/Thirdparty/$name/build" \
    -DCMAKE_BUILD_TYPE=Release
  cmake --build "$TP/ORB_SLAM3/Thirdparty/$name/build" -j "$JOBS"
}

extract_vocabulary() {
  if [ ! -f "$TP/ORB_SLAM3/Vocabulary/ORBvoc.txt" ]; then
    step "Extracting the ORB vocabulary"
    tar -xf "$TP/ORB_SLAM3/Vocabulary/ORBvoc.txt.tar.gz" -C "$TP/ORB_SLAM3/Vocabulary"
  fi
}

build_orbslam3() {
  step "Building ORB-SLAM3 ($JOBS jobs)"
  cmake -S "$TP/ORB_SLAM3" -B "$TP/ORB_SLAM3/build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH="$PANGOLIN_PREFIX"      # where to find our Pangolin
  cmake --build "$TP/ORB_SLAM3/build" -j "$JOBS"
}

write_versions() {
  {
    echo "# Written by setup/build_orbslam3.sh on $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "os:            $(lsb_release -ds)"
    echo "kernel:        $(uname -r)"
    echo "gcc:           $(g++ -dumpfullversion)"
    echo "cmake:         $(cmake --version | head -1 | awk '{print $3}')"
    echo "opencv (apt):  $(pkg-config --modversion opencv4)"
    echo "eigen (apt):   $(pkg-config --modversion eigen3)"
    echo "boost (apt):   $(dpkg-query -W -f='${Version}' libboost-serialization-dev)"
    echo "ffmpeg (apt):  $(dpkg-query -W -f='${Version}' ffmpeg)"
    echo "ORB_SLAM3:     $(git -C "$TP/ORB_SLAM3" rev-parse HEAD)"
    echo "Pangolin:      $PANGOLIN_TAG $(git -C "$TP/Pangolin" rev-parse HEAD)"
    echo "patches:       $(cd "$PATCHES" 2>/dev/null && ls *.patch 2>/dev/null | paste -sd' ' || true)"
    echo "build jobs:    $JOBS"
  } > "$REPO/setup/versions.txt"
  step "Wrote setup/versions.txt"
  cat "$REPO/setup/versions.txt"
}

# ---------------------------------------------------------------- main
# Download first. With the argument "fetch" the script stops after that.
fetch_sources
[ "${1:-}" = "fetch" ] && exit 0

# Stop early, with a clear message, if a system package is missing.
for pkg in libeigen3-dev libopencv-dev libboost-serialization-dev libglew-dev; do
  dpkg -s "$pkg" > /dev/null 2>&1 || { echo "ERROR: $pkg is missing. Run: bash setup/install_deps.sh"; exit 1; }
done

apply_patches pangolin "$TP/Pangolin"
apply_patches orbslam3 "$TP/ORB_SLAM3"
build_pangolin
build_bundled_lib DBoW2
build_bundled_lib g2o
extract_vocabulary
build_orbslam3
write_versions

step "Done"
ls -l "$TP/ORB_SLAM3/lib/libORB_SLAM3.so" "$TP/ORB_SLAM3/Examples/Monocular/mono_euroc" \
      "$TP/ORB_SLAM3/Examples/Monocular/mono_tum"
