#!/usr/bin/env bash
# Prepares a rented GPU machine (Ubuntu, NVIDIA driver present) for rendering.   bash barcelona/gpu/setup.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
SUDO=""; [ "$(id -u)" = 0 ] || SUDO=sudo
echo "== system libraries"
$SUDO apt-get update -qq
$SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates ffmpeg fonts-dejavu-core libegl1 libgl1 libegl-mesa0 libgl1-mesa-dri libvulkan1 mesa-vulkan-drivers libxkbcommon0 libsm6 libxi6 libxrender1 libxext6 libxxf86vm1 libxfixes3 > /dev/null
echo "== python 3.13 and blender as a python module"
export PATH="$HOME/.local/bin:$PATH"
command -v uv > /dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh; } || python3 -m pip install -q --user --break-system-packages uv
[ -d .venv ] || uv venv -q --python 3.13 .venv
uv pip install -q --python .venv/bin/python -r barcelona/requirements.txt
echo "== graphics cards"
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader
echo "== building the scene (3 to 6 minutes)"
cd barcelona && ../.venv/bin/python build.py > ../build.log 2>&1 || { tail -n 20 ../build.log; echo "Building the scene failed, see the lines above (whole text in build.log)."; exit 1; }
ls -lh ../cache/master.blend
echo "== ready. Next:  bash barcelona/gpu/benchmark.sh 0.45      (0.45 = price per hour of the machine in dollars)"
