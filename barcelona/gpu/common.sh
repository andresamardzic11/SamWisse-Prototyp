# shared by benchmark.sh and render_all.sh: how many cards, and how many render processes per card (two keep a big card busy while the other one prepares its next frame)
N=$(nvidia-smi -L 2>/dev/null | grep -c GPU || true); [ "${N:-0}" -ge 1 ] || { echo "No graphics card found (nvidia-smi shows none)."; exit 1; }
VRAM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | sort -n | head -n 1); RAM=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
[ -r /sys/fs/cgroup/memory.max ] && L=$(cat /sys/fs/cgroup/memory.max) && [ "$L" != max ] && [ $((L / 1073741824)) -lt "$RAM" ] && RAM=$((L / 1073741824))
NEEDV=20000; [ "${W:-1920}" -gt 2600 ] && NEEDV=40000          # two processes with 4K pictures would be too tight on a card with 24 GB
K=1; [ "$VRAM" -ge "$NEEDV" ] && [ $((RAM / N)) -ge 22 ] && [ $(($(nproc) / N)) -ge 6 ] && K=2
K=${WORKERS:-$K}
