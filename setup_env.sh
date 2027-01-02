#!/usr/bin/env bash
# Richtet die virtuelle Umgebung unter Linux ein:  bash setup_env.sh [python3.12]
set -euo pipefail
PY="${1:-python3}"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_system.py
echo "Fertig. Aktivieren mit:  source .venv/bin/activate"
