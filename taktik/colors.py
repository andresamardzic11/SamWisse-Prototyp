"""Trikotfarbe aus einer Spieler-Box schätzen."""
from __future__ import annotations

import cv2
import numpy as np


def jersey_color(frame: np.ndarray, box) -> tuple[float, float, float, float]:
    """Mittlere Lab-Farbe des Oberkörpers ohne Rasen-Pixel.

    Rückgabe: (L, a, b, Anteil verwertbarer Pixel). L/a/b in OpenCV-Skala (0..255).
    """
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    # Oberkörper: 15–50 % der Höhe, mittlere 50 % der Breite
    cx1, cx2 = int(x1 + 0.25 * w), int(x2 - 0.25 * w)
    cy1, cy2 = int(y1 + 0.15 * h), int(y1 + 0.50 * h)
    H, W = frame.shape[:2]
    cx1, cy1 = max(cx1, 0), max(cy1, 0)
    cx2, cy2 = min(max(cx2, cx1 + 1), W), min(max(cy2, cy1 + 1), H)
    crop = frame[cy1:cy2, cx1:cx2]
    if crop.size == 0:
        return float("nan"), float("nan"), float("nan"), 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    grass = (hsv[:, 0] >= 32) & (hsv[:, 0] <= 90) & (hsv[:, 1] > 50) & (hsv[:, 2] > 40)
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    keep = ~grass
    if keep.sum() < 3:
        return float("nan"), float("nan"), float("nan"), 0.0
    m = np.median(lab[keep], axis=0)
    return round(float(m[0]), 1), round(float(m[1]), 1), round(float(m[2]), 1), round(float(keep.mean()), 2)
