#!/usr/bin/env bash
# Create the project's Python environment in .venv and install requirements.txt.
# No sudo needed. Safe to re-run.
#
#   bash setup/create_venv.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Use the system Python explicitly. If conda is active, plain "python3" would be
# conda's Python, and the environment would differ between machines.
[ -d .venv ] || /usr/bin/python3 -m venv .venv

.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

.venv/bin/python --version
.venv/bin/python -c "import cv2, numpy, scipy, matplotlib, yaml, pymap3d, evo; print('Python packages import OK')"
