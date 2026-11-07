"""Kleine Hilfsfunktionen: Video schreiben, Farben, Beschriftungen."""
from __future__ import annotations

import colorsys
from pathlib import Path

import cv2
import numpy as np


class VideoSink:
    """Schreibt ein MP4; verkleinert breite Panoramen auf max_width für handliche Dateien."""

    def __init__(self, path: Path | str, fps: float, size: tuple[int, int], max_width: int = 2560):
        w, h = size
        self.scale = min(1.0, max_width / w)
        self.size = (int(w * self.scale) // 2 * 2, int(h * self.scale) // 2 * 2)
        self.writer = None
        for codec in ("mp4v", "avc1"):  # mp4v läuft überall (VLC, Windows-Filme-App)
            wr = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), fps, self.size)
            if wr.isOpened():
                self.writer = wr
                break
        if self.writer is None:
            raise RuntimeError(f"Kann Video nicht schreiben: {path}")

    def write(self, frame: np.ndarray) -> None:
        if frame.shape[1] != self.size[0] or frame.shape[0] != self.size[1]:
            frame = cv2.resize(frame, self.size, interpolation=cv2.INTER_AREA)
        self.writer.write(frame)

    def close(self) -> None:
        self.writer.release()


def id_color(i: int) -> tuple[int, int, int]:
    """Gut unterscheidbare BGR-Farbe pro Track-ID."""
    h = (i * 0.618033988749895) % 1.0
    r, g, b = colorsys.hsv_to_rgb(h, 0.85, 1.0)
    return int(b * 255), int(g * 255), int(r * 255)


def put_label(img: np.ndarray, text: str, org: tuple[int, int], color, scale: float = 0.6) -> None:
    th = max(1, int(round(scale * 2)))
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), th + 2, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, th, cv2.LINE_AA)


def lab_to_bgr(lab) -> tuple[int, int, int]:
    """OpenCV-Lab (0..255 skaliert) -> BGR."""
    px = np.uint8([[np.clip(lab, 0, 255)]])
    b, g, r = cv2.cvtColor(px, cv2.COLOR_LAB2BGR)[0, 0]
    return int(b), int(g), int(r)


def vivid(bgr) -> tuple[int, int, int]:
    """Trikotfarbe für die Anzeige aufhellen/sättigen (Weiß/Grau/Schwarz bleiben neutral)."""
    hsv = cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2HSV)[0, 0].astype(int)
    if hsv[2] < 110:  # dunkel -> schwarz/dunkelgrau (nicht zu Lila aufsättigen)
        return 45, 45, 45
    if hsv[1] > 60:  # bunte Farbe
        hsv[1] = max(hsv[1], 190)
        hsv[2] = max(hsv[2], 210)
    elif hsv[2] > 150:  # hell -> fast weiß
        hsv[2] = 245
    b, g, r = cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0]
    return int(b), int(g), int(r)


def bgr_to_hex(bgr) -> str:
    b, g, r = bgr
    return f"#{r:02x}{g:02x}{b:02x}"
