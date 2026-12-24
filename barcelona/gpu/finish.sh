#!/usr/bin/env bash
# Frames -> film with sound, title and credits
set -euo pipefail
cd "$(dirname "$0")/.."
W=${1:-1920}; H=${2:-1080}; mkdir -p ../output
[ -f ../output/soundtrack.wav ] || ../.venv/bin/python soundtrack.py ../output/soundtrack.wav
../.venv/bin/python encode.py ../frames/final_${W}x${H} ../output/barcelona_${W}x${H}.mp4 --audio ../output/soundtrack.wav --crf 15
ls -lh ../output; echo "Download output/barcelona_${W}x${H}.mp4, then DELETE the rented machine, otherwise it keeps costing money."
