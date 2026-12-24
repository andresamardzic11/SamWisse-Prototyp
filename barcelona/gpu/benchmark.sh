#!/usr/bin/env bash
# Renders 10 typical frames in final quality and tells what the whole film will cost.
#   bash barcelona/gpu/benchmark.sh PRICE_PER_HOUR [WIDTH HEIGHT SAMPLES]
set -euo pipefail
cd "$(dirname "$0")/.."
PRICE=${1:-0.45}; W=${2:-1920}; H=${3:-1080}; SPP=${4:-64}; DEV=${DEVICE:-OPTIX}; OUT=../frames/benchmark_${W}x${H}_${SPP}
rm -rf "$OUT"
../.venv/bin/python render.py --out "$OUT" --device "$DEV" --gpu 0 --res "$W" "$H" --spp "$SPP" --frames 60,240,520,760,1040,1300,1480,1600,1900,2300,2700 | grep -E "GPU|^frame|done|rror"
../.venv/bin/python - "$OUT" "$PRICE" <<'PY'
import json, sys, glob, subprocess
r = [json.loads(l) for f in glob.glob(sys.argv[1] + '/log_*.jsonl') for l in open(f)][1:]      # the first frame loads everything and does not count
s = sum(x['sec'] for x in r) / len(r); n = max(1, len(subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout.strip().splitlines())); h = 2880 * s / 3600 / n; p = float(sys.argv[2])
print(f'\n  {s:.1f} s per frame on one card, {n} card(s) in this machine\n  whole film (2880 frames): {h:.1f} h, about {h * p:.2f} $ at {p:.2f} $/h   (plus about 20 minutes for set-up and download)\n')
PY
