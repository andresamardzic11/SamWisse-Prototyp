# Richtet die virtuelle Umgebung unter Windows ein.
# Aufruf in PowerShell im Projektordner:
#   powershell -ExecutionPolicy Bypass -File setup_env.ps1
# Optional andere Python-Version:  -PyVersion 3.11
param([string]$PyVersion = "3.12")
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Erzeuge .venv mit Python $PyVersion ..."
    py -$PyVersion -m venv .venv
}
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
# PyTorch mit CUDA 12.6 (läuft mit jedem NVIDIA-Treiber ab ca. Version 560)
& $py -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
& $py -m pip install -r requirements.txt
& $py check_system.py
Write-Host ""
Write-Host "Fertig. Aktivieren mit:  .\.venv\Scripts\Activate.ps1"
