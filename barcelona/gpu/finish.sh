#!/usr/bin/env bash
# Frames -> film with sound.   bash barcelona/gpu/finish.sh [WIDTH HEIGHT]     SMOOTH=0 leaves the frames as they are
set -euo pipefail
cd "$(dirname "$0")/.."
W=${1:-1920}; H=${2:-1080}; mkdir -p ../output; F=../frames/final_${W}x${H}; PY=../.venv/bin/python
SOUND=barcelona_ton.m4a; [ -f "$SOUND" ] || { echo "making the soundtrack ..."; SOUND=../output/soundtrack.wav; [ -f "$SOUND" ] || $PY soundtrack.py "$SOUND"; }
if [ "${SMOOTH:-1}" = 1 ]; then echo "calming the picture ..."; $PY smooth.py "$F" "${F}_smooth" && F=${F}_smooth; fi
echo "making the film ..."; $PY encode.py "$F" ../output/barcelona_${W}x${H}.mp4 --audio "$SOUND" --crf 15
ls -lh ../output; echo "Download output/barcelona_${W}x${H}.mp4, then DELETE the rented machine, otherwise it keeps costing money."
