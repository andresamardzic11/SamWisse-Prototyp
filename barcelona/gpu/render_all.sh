#!/usr/bin/env bash
# Renders the film on all cards of this machine. Can be stopped (Ctrl+C) and started again at any time: finished frames are kept.
#   bash barcelona/gpu/render_all.sh [WIDTH HEIGHT SAMPLES]                 default 1920 1080 128
#   FORMAT=JPEG bash barcelona/gpu/render_all.sh                          smaller pictures when the disk is small
#   START=700 END=900 bash barcelona/gpu/render_all.sh                      only a part of the film (24 frames = 1 second)
set -uo pipefail
cd "$(dirname "$0")/.."; . gpu/common.sh
W=${1:-1920}; H=${2:-1080}; SPP=${3:-128}; DEV=${DEVICE:-AUTO}; START=${START:-1}; END=${END:-2880}; TOTAL=$((END - START + 1))
OUT=../frames/final_${W}x${H}; mkdir -p "$OUT"; rm -f "$OUT"/tmp_*
echo "$N card(s), $K process(es) per card, frames $START to $END, output in frames/final_${W}x${H}"
count() { for f in "$OUT"/[0-9]*.png "$OUT"/[0-9]*.jpg; do b=$(basename "${f%.*}"); [[ $b =~ ^[0-9]+$ ]] && ((10#$b >= START && 10#$b <= END)) && echo x; done | wc -l; }
trap 'kill $(jobs -p) 2>/dev/null; pkill -f "render.py --out $OUT" 2>/dev/null; echo stopped, finished frames are kept; exit 1' INT TERM
PIDS=()
for i in $(seq 0 $((N * K - 1))); do
  ( bad=0; while [ "$bad" -lt 5 ]; do
      ../.venv/bin/python render.py ${BLEND:+--blend "$BLEND"} --out "$OUT" --device "$DEV" --gpu "$((i % N))" --shard "$i/$((N * K))" --start "$START" --end "$END" --res "$W" "$H" --spp "$SPP" --format "${FORMAT:-PNG}" --recycle "${RECYCLE:-3}" >> "$OUT/worker$i.log" 2>&1; r=$?
      [ "$r" = 0 ] && exit 0; [ "$r" = 75 ] && continue          # 75: only wants a fresh start because its memory use has grown
      bad=$((bad + 1)); echo "process $i stopped, starting again ($bad), last message: $(tail -n 1 "$OUT/worker$i.log")"; sleep 5
    done; exit 1 ) &
  PIDS+=($!)
done
alive() { for p in "${PIDS[@]}"; do kill -0 "$p" 2>/dev/null && return 0; done; return 1; }
while alive; do sleep "${EVERY:-30}"; echo "$(date +%H:%M)  $(count) of $TOTAL frames   $(grep -h '^frame' "$OUT"/worker0.log | tail -n 1)"; done
wait; C=$(count); echo "$C of $TOTAL frames finished"
if [ "$C" -ge 2880 ]; then bash gpu/finish.sh "$W" "$H"; elif [ "$C" -lt "$TOTAL" ]; then echo "not complete: start the same command again, or look into $OUT/worker0.log"
else        # only a piece was asked for
  mkdir -p ../output; SOUND=barcelona_ton.m4a; [ -f "$SOUND" ] || { SOUND=../output/soundtrack.wav; ../.venv/bin/python soundtrack.py $SOUND > /dev/null; }
  ../.venv/bin/python encode.py "$OUT" "../output/piece_${START}-${END}_${W}x${H}.mp4" --start "$START" --count "$TOTAL" --audio "$SOUND" --crf 15 2> /dev/null
fi
