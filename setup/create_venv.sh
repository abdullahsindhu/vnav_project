#!/usr/bin/env bash
# Create the project's Python environment in .venv and install requirements.txt.
# No sudo needed. Safe to re-run.
#
#   bash setup/create_venv.sh
# Stop at the first error (-e), at an unset variable (-u), and when any part of a pipe fails (pipefail).
set -euo pipefail
cd "$(dirname "$0")/.."

# Use the system Python explicitly. If conda is active, plain "python3" would be
# conda's Python, and the environment would differ between machines.
[ -d .venv ] || /usr/bin/python3 -m venv .venv

# Install by calling the environment's own Python, so nothing depends on it being activated.
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

.venv/bin/python --version
# Check that every package can be imported.
.venv/bin/python -c "import cv2, numpy, scipy, matplotlib, yaml, pymap3d, evo; print('Python packages import OK')"
