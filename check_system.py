"""System-Check für das Taktiktafel-Tool.

Läuft nur mit der Python-Standardbibliothek, kann also VOR dem Einrichten
der virtuellen Umgebung gestartet werden:

    python check_system.py

Schreibt zusätzlich einen Bericht nach system_report.txt.
"""
from __future__ import annotations

import importlib
import os
import platform
import shutil
import subprocess
import sys

LINES: list[str] = []


def out(msg: str = "") -> None:
    print(msg)
    LINES.append(msg)


def run(cmd: list[str]) -> str | None:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (res.stdout or res.stderr).strip()
    except Exception:
        return None


def section(title: str) -> None:
    out()
    out(f"=== {title} ===")


def check_os() -> None:
    section("Betriebssystem")
    out(f"System:      {platform.system()} {platform.release()} ({platform.version()})")
    out(f"Architektur: {platform.machine()}")
    out(f"CPU-Kerne:   {os.cpu_count()}")
    total, _, free = shutil.disk_usage(os.getcwd())
    out(f"Festplatte:  {free / 1e9:.0f} GB frei von {total / 1e9:.0f} GB (aktuelles Laufwerk)")


def check_python() -> None:
    section("Python")
    out(f"Version:     {sys.version.split()[0]}")
    out(f"Pfad:        {sys.executable}")
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    out(f"In venv:     {'ja (' + sys.prefix + ')' if in_venv else 'nein'}")
    major, minor = sys.version_info[:2]
    if (major, minor) < (3, 10):
        out("WARNUNG: Python >= 3.10 wird benötigt (empfohlen 3.11 oder 3.12).")
    elif (major, minor) >= (3, 14):
        out("HINWEIS: Python 3.14 ist sehr neu – falls PyTorch nicht installierbar ist, Python 3.12 nutzen.")
    if platform.system() == "Windows":
        launcher = run(["py", "--list"])
        if launcher:
            out("Installierte Python-Versionen (py --list):")
            for line in launcher.splitlines():
                out(f"   {line.strip()}")


def check_gpu() -> None:
    section("NVIDIA-GPU / Treiber")
    smi = shutil.which("nvidia-smi")
    if not smi:
        out("nvidia-smi nicht gefunden -> NVIDIA-Treiber fehlt oder ist nicht im PATH.")
        return
    query = run([smi, "--query-gpu=name,memory.total,driver_version,compute_cap",
                 "--format=csv,noheader"])
    out(f"GPU:         {query}")
    header = run([smi])
    if header:
        for line in header.splitlines():
            if "CUDA Version" in line:
                out(f"Treiber:     {line.strip(' |')}")
                break
    nvcc = run(["nvcc", "--version"])
    if nvcc:
        out(f"CUDA-Toolkit (nvcc): {nvcc.splitlines()[-1]}")
    else:
        out("CUDA-Toolkit (nvcc): nicht installiert – wird NICHT benötigt, PyTorch bringt CUDA mit.")


def check_tools() -> None:
    section("Werkzeuge")
    for tool in ("ffmpeg", "git"):
        path = shutil.which(tool)
        out(f"{tool:<12} {path or 'nicht gefunden'}")


def check_packages() -> None:
    section("Python-Pakete (in diesem Interpreter)")
    for name in ("torch", "torchvision", "ultralytics", "supervision", "cv2",
                 "numpy", "pandas", "sklearn", "scipy", "matplotlib"):
        try:
            mod = importlib.import_module(name)
            out(f"{name:<12} {getattr(mod, '__version__', '?')}")
        except Exception:
            out(f"{name:<12} -")
    try:
        import torch  # type: ignore

        out(f"torch CUDA build:  {torch.version.cuda}")
        out(f"CUDA verfügbar:    {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            out(f"GPU (torch):       {props.name}, {props.total_memory / 1024**3:.1f} GB VRAM")
            x = torch.randn(512, 512, device="cuda")
            out(f"GPU-Rechentest:    ok ({float((x @ x).sum()):.1f})")
    except Exception as exc:  # noqa: BLE001
        out(f"torch-Test übersprungen: {exc.__class__.__name__}")
    try:
        import cv2  # type: ignore

        gui = "ja" if any(k in cv2.getBuildInformation() for k in ("Win32 UI", "GTK", "QT", "Cocoa")) else "nein"
        out(f"OpenCV mit Fenster-Support (für Kalibrierung): {gui}")
    except Exception:
        pass


def main() -> None:
    out("Taktiktafel-Tool – System-Check")
    check_os()
    check_python()
    check_gpu()
    check_tools()
    check_packages()
    with open("system_report.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(LINES) + "\n")
    out()
    out("Bericht gespeichert: system_report.txt")


if __name__ == "__main__":
    main()
