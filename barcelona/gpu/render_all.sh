#!/usr/bin/env bash
# Renders the film on all cards of this machine. Can be stopped (Ctrl+C) and started again at any time: finished frames are kept.
#   bash barcelona/gpu/render_all.sh [WIDTH HEIGHT SAMPLES]          default 1920 1080 64
set -uo pipefail
cd "$(dirname "$0")/.."
W=${1:-1920}; H=${2:-1080}; SPP=${3:-64}; DEV=${DEVICE:-OPTIX}; OUT=../frames/final_${W}x${H}; mkdir -p "$OUT"; rm -f "$OUT"/tmp_*
N=$(nvidia-smi -L | wc -l); echo "$N card(s), output in frames/final_${W}x${H}"
trap 'kill $(jobs -p) 2>/dev/null; exit 1' INT TERM
for i in $(seq 0 $((N - 1))); do
  ( for try in 1 2 3 4 5; do ../.venv/bin/python render.py --out "$OUT" --device "$DEV" --gpu "$i" --shard "$i/$N" --res "$W" "$H" --spp "$SPP" >> "$OUT/gpu$i.log" 2>&1 && break; echo "card $i stopped, starting again ($try)"; sleep 5; done ) &
done
while [ -n "$(jobs -rp)" ]; do sleep 30; echo "$(date +%H:%M)  $(ls "$OUT" | grep -cE '^[0-9]+\.png$') of 2880 frames   $(grep -h '^frame' "$OUT"/gpu0.log | tail -n 1)"; done
C=$(ls "$OUT" | grep -cE '^[0-9]+\.png$'); echo "$C of 2880 frames finished"; [ "$C" -ge 2880 ] && bash gpu/finish.sh "$W" "$H"
