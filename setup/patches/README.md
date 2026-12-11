# Patches to third-party sources

`setup/build_orbslam3.sh` applies every `*.patch` file in this folder before
building. File names are `<target>-<nn>-<what>.patch`, where the target is
`orbslam3` or `pangolin`.

Rule (CLAUDE.md, section 3.5): we change third-party source only when the build
requires it, one patch per problem, and each patch is explained here with the
error it fixes.

## Current patches

### `orbslam3-01-cxx14.patch`: compile ORB-SLAM3 as C++14 instead of C++11

- **File changed:** `CMakeLists.txt`, 2 lines (the compiler flag and the status message).
- **Error without it** (build 2, 2026-12-11): 1250 errors, all in one Pangolin header, for example
  `pangolin-install/include/sigslot/signal.hpp:109: error: 'decay_t' is not a member of 'std'`
  and the same for `enable_if_t` and `remove_pointer_t`.
- **Cause:** ORB-SLAM3's `CMakeLists.txt` adds `-std=c++11` to the compiler flags.
  ORB-SLAM3's viewer code includes Pangolin's headers, and those use
  `std::decay_t`, `std::enable_if_t` and `std::remove_pointer_t`, which were
  added to the C++ standard library in C++14.
- **Why a patch and not a build option:** the file appends `-std=c++11` *after*
  any flags we pass in, and the last `-std=` on the command line wins.
- **Effect on results:** none expected. C++14 is a superset of C++11 for this
  code; no ORB-SLAM3 source file is changed.

## Problems solved without a patch

- **Pangolin v0.8 does not compile with GCC 13** (build 1):
  `packetstream_tags.h:7: error: 'uint32_t' does not name a type`. The file uses
  `uint32_t` without `#include <cstdint>`; older GCC versions pulled that header
  in indirectly, GCC 13 does not. Pangolin fixed this upstream, so we pin the
  unmodified release **v0.9.1** instead of patching v0.8.
- **Sophus' own build uses `-Werror`**: skipped, because ORB-SLAM3 only needs
  Sophus' headers.

## Known issue left unpatched

- **Crash at exit when the viewer is on** (`mono_tum`, exit code 139). It
  happens after the trajectory is saved. Explained in docs/LOG.md, 2026-12-11.
  `mono_euroc`, which we use for our own data, runs with the viewer off.
