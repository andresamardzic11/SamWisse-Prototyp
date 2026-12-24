#!/usr/bin/env bash
# Renders typical frames in final quality and tells what the whole film will cost on this machine.
#   bash barcelona/gpu/benchmark.sh PRICE_PER_HOUR [WIDTH HEIGHT SAMPLES]
set -uo pipefail
cd "$(dirname "$0")/.."; . gpu/common.sh
PRICE=${1:-0.45}; W=${2:-1920}; H=${3:-1080}; SPP=${4:-128}; DEV=${DEVICE:-AUTO}; OUT=../frames/benchmark_${W}x${H}_${SPP}; FR=${FRAMES:-60 330 520 700 860 1100 1350 1500 1700 1960 2130 2300 2480 2700}
rm -rf "$OUT"; mkdir -p "$OUT"; echo "$N card(s), $K process(es) per card. Loading the scene, first frame after about a minute ..."
for k in $(seq 1 "$K"); do
  L=$(for f in $FR; do echo -n "$((f + k - 1)),"; done)
  ../.venv/bin/python render.py ${BLEND:+--blend "$BLEND"} --out "$OUT/$k" --device "$DEV" --gpu 0 --res "$W" "$H" --spp "$SPP" --frames "${L%,}" 2>&1 | grep --line-buffered -v CUEW | grep --line-buffered -E "GPU:|^frame|^done|Error|missing|No graphics" &
done
wait
../.venv/bin/python - "$OUT" "$PRICE" "$N" <<'PY'
import json, sys, glob
rate = 0; w = 0
for f in glob.glob(sys.argv[1] + '/*/log_*.jsonl'):
    r = [json.loads(l)['sec'] for l in open(f)][1:]      # the first frame loads everything and does not count
    if r: rate += len(r) / sum(r); w += 1
if not rate: sys.exit('The benchmark did not finish, see the messages above.')
n = int(sys.argv[3]); open(sys.argv[1] + '/seconds', 'w').write(f'{1 / (rate * n):.3f}'); h = 2880 / (rate * n) / 3600; p = float(sys.argv[2])
print(f'\n  one card needs {1 / rate:.1f} s per frame ({w} process(es)), {n} card(s) in this machine\n  whole film, 2880 frames: {h:.1f} hours, about {h * p:.2f} $ at {p:.2f} $/hour   (plus about 20 minutes for set-up and download)\n')
PY
