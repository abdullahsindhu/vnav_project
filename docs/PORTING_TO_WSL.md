# Porting the project to Windows 11 with WSL2

This is how the project was moved from the Ubuntu PC to the Windows laptop and
rebuilt there. Nothing compiled is copied between machines: the laptop rebuilds
everything from the scripts in `setup/`.

## 1. The two checkouts on the laptop

| Where | Path | Used for |
|---|---|---|
| Windows | `C:\Users\<you>\Documents\AIAS-800 VNAV\Project` | editor (VS Code), reading reports |
| WSL2, Ubuntu 24.04 | `~/vnav_project` | everything that runs: ffmpeg, Python, ORB-SLAM3 |

Code moves between the two only through git (commit on one side, pull on the
other). Raw data (`data/raw/`) is gitignored and is copied by hand; see section 5.

Why a clone inside the Linux file system and not `/mnt/c/...`: file access
across the Windows/Linux boundary goes through a network-style file server
(9P) and is many times slower. A build or a frame extraction under `/mnt/c`
takes much longer and sometimes fails on file locking. `~/vnav_project` lives
on the ext4 disk image of the distro.

## 2. Install the distro

In PowerShell (administrator):

```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default Ubuntu-24.04
```

Ubuntu 24.04 is used on both machines (decided in Phase 2, see `docs/LOG.md`):
same apt versions of OpenCV 4.6.0, Eigen 3.4.0, Boost 1.83, GCC 13.3, CMake
3.28, ffmpeg 6.1.1. Check with `lsb_release -a` inside WSL.

## 3. Memory for the build

WSL sees half of the laptop's RAM by default (7.7 GiB of 16 GB here). The build
script picks the number of parallel compiler jobs as min(threads, RAM in GB /
2), which gives 3 jobs on this laptop. That is enough; the build just takes
longer. If a build is killed by the out-of-memory killer ("c++: fatal error:
Killed signal terminated program"), give WSL more memory with a file
`C:\Users\<you>\.wslconfig`:

```ini
[wsl2]
memory=12GB
```

then `wsl --shutdown` in PowerShell and start WSL again. Alternatively limit
the jobs: `JOBS=2 bash setup/build_orbslam3.sh`.

## 4. Clone and build

Inside WSL:

```bash
cd ~
git clone https://github.com/abdullahsindhu/vnav_project.git
cd vnav_project
sudo bash setup/install_deps.sh      # apt packages (asks for the sudo password)
bash setup/create_venv.sh            # Python .venv with requirements.txt
bash setup/build_orbslam3.sh         # Pangolin + ORB-SLAM3 into third_party/ (30 to 60 min)
```

Git credentials: WSL can reuse the Windows Git Credential Manager so that
`git pull` and `git push` to the private repository need no password:

```bash
git config --global credential.helper "/mnt/c/Program\ Files/Git/ucrt64/bin/git-credential-manager.exe"
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

(The path of `git-credential-manager.exe` depends on the Git for Windows
version; `mingw64/bin` on older installs.)

The build script overwrites `setup/versions.txt` with the versions it found.
After a WSL build, do not commit that file unless the versions changed; it
documents the reference build on the Ubuntu PC.

## 5. Copy the raw data

From PowerShell, the WSL file system is reachable as `\\wsl$\Ubuntu-24.04\home\<user>\`,
and from WSL the Windows disk is `/mnt/c/...`. Copying inside WSL:

```bash
mkdir -p ~/vnav_project/data/raw/calib
cp "/mnt/c/Users/<you>/Documents/AIAS-800 VNAV/Project/data/raw/calib/"*.mp4 ~/vnav_project/data/raw/calib/
md5sum ~/vnav_project/data/raw/calib/*.mp4     # compare with the source
```

Results that should go into git (`calib/`, `results/`) are produced in WSL and
committed from there, or copied back to the Windows checkout and committed
there. Do not keep two different versions.

## 6. Display: WSLg or headless

Windows 11 ships WSLg, so Linux windows (the Pangolin viewer) open on the
Windows desktop. In an interactive WSL terminal `DISPLAY` is set automatically.
From a non-interactive shell (scripts started from Windows) set `DISPLAY=:0`.

The viewer is fixed in the source of each example program, not a setting:

| Program | Viewer | Used by |
|---|---|---|
| `mono_euroc` | off (`mono_euroc.cc` line 83) | `scripts/run_orbslam3.sh`: the measured runs. Needs no display. |
| `mono_tum` | on (`mono_tum.cc` line 50) | `setup/test_public_sequence.sh`, and `scripts/run_orbslam3_viewer.sh <take>` to watch ORB-SLAM3 work on one of our own takes |

`scripts/run_orbslam3_viewer.sh` writes the frame list `mono_tum` reads
(`rgb.txt`) from our `times.txt` and starts it with the same vocabulary, camera
YAML and frames as the measured runs. It is for showing only: `mono_tum` saves
the keyframes, not every frame.

## 7. Acceptance test on WSL

Done on 2026-12-12 on the laptop (WSL2 Ubuntu 24.04.5, kernel
6.18.33.2-microsoft-standard-WSL2, 8 threads, 7.7 GiB visible to WSL).

### 7.1 Build

`bash setup/build_orbslam3.sh` ran with 3 jobs and took 14 min (12:41 to
12:55 UTC), exit status 0, only inlining warnings from g2o. It produced
`Examples/Monocular/mono_euroc`, `mono_tum`, `lib/libORB_SLAM3.so` and the
extracted `Vocabulary/ORBvoc.txt` (145 MB). `setup/versions.txt` reported the
same gcc 13.3.0, cmake 3.28.3, OpenCV 4.6.0, Eigen 3.4.0, Boost 1.83, ffmpeg
6.1.1, ORB_SLAM3 commit 4452a3c4 and Pangolin v0.9.1 as the Ubuntu PC; only the
kernel line and `build jobs: 3` differed, so the file was not committed.

### 7.2 Public sequence (TUM fr1/xyz, `bash setup/test_public_sequence.sh`)

The dataset archive (448 MB) had to be fetched in parallel ranged chunks
because the TUM server gave each connection only a few KB/s and reset it every
few MB; a plain `curl -C -` would have taken many hours. The archive passed
`gzip -t` and extracted to 798 RGB images. The test ran three times with the
Pangolin viewer on the WSLg display (`DISPLAY=:0`). The viewer window opened,
tracking started at the first image and ran to the end; one map, no tracking
loss; the known segmentation fault on exit (after the trajectory is saved,
see `docs/LOG.md`) also happens on WSL.

| Run | Maps | Init points | Keyframes | ATE RMSE (m) | ATE mean (m) | ATE max (m) | Median track time (s) |
|---|---|---|---|---|---|---|---|
| WSL 1 | n/k | n/k | 39 | 0.009350 | 0.007821 | 0.023442 | 0.0386 |
| WSL 2 | n/k | n/k | 38 | 0.008691 | 0.007290 | 0.021307 | 0.0352 |
| WSL 3 | 1 | 424 | 38 | 0.008877 | 0.007427 | 0.023282 | 0.0310 |
| Ubuntu PC 1 to 3 | 1 | 424 | 53 to 57 | 0.009427 to 0.010485 | 0.0077 (run 3) | 0.0313 to 0.0342 | 0.0091 |

n/k: the console logs of WSL runs 1 and 2 were overwritten by the next run;
only run 3's log was kept (`results/public_test/console_wsl_run3.log`). The
trajectories and evo outputs of all three WSL runs are in
`results/public_test/*_wsl_run{1,2,3}.*`; the Ubuntu PC files keep their
original names.

Reading of the numbers:

- The ATE RMSE against the motion-capture ground truth is below 1 cm on both
  machines and the spread between runs (about 1 mm) is the same as the run-to-run
  spread on one machine. The build on WSL behaves like the build on Ubuntu.
- WSL tracked about 3 to 4 times slower per frame (median 31 to 39 ms against 9
  ms) and kept fewer keyframes (38 to 39 against 53 to 57). `mono_tum` still
  processes every image, so nothing is dropped. In monocular mode ORB-SLAM3
  inserts a keyframe only while the local mapper accepts keyframes
  (`Tracking::NeedNewKeyFrame`, `src/Tracking.cc` lines 3191 to 3209: when the
  mapper is busy it returns false, the "fewer than 3 queued" exception is for
  stereo and RGB-D only). A slower machine keeps the mapper busy longer, so
  fewer keyframes are created. The
  trajectory accuracy did not suffer on this short sequence. On our own
  sequence (1920 x 1080, longer) this is a reason to watch the tracking time and,
  if needed, use `Camera.newWidth/newHeight` to process a smaller image.
- Non-determinism: the same binary gives different keyframe counts and ATE
  values on every run because the threads (tracking, local mapping, loop
  closing) interleave differently. Any single number must therefore be reported
  with its spread over several runs.

### 7.3 Our sequence

Not yet recorded (Phase 4 onwards). When it is, run Phases 4 to 7 on WSL and
add the metrics here next to the Ubuntu PC values from `results/metrics.json`.
