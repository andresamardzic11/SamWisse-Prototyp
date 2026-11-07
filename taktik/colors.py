"""Trikotfarbe aus einer Spieler-Box schätzen."""
from __future__ import annotations

import cv2
import numpy as np

NAN4 = (float("nan"), float("nan"), float("nan"), 0.0, float("nan"), float("nan"))
TURF_DIST = 22.0  # Lab-Abstand, ab dem ein Pixel nicht mehr als Rasen gilt


def jersey_color(frame: np.ndarray, box) -> tuple[float, float, float, float, float, float]:
    """Median-Lab-Farbe des Oberkörpers ohne Rasen-Pixel.

    Die Rasenfarbe wird LOKAL aus dem Rand der Box geschätzt (links/rechts neben dem Spieler
    ist fast immer Rasen). Das funktioniert auch bei Kunstrasen unter Flutlicht, wo der Rasen
    grau-grün statt kräftig grün aussieht.
    Rückgabe: (L, a, b, Anteil verwertbarer Pixel, Anteil kräftig gefärbter Pixel, deren Farbton in Grad).
    L/a/b in OpenCV-Skala (0..255). Weiße/schwarze Trikots haben kaum kräftige Pixel,
    farbige (Schiri türkis, Torwart rot) viele – das trennt besser als der Median allein.
    """
    H, W = frame.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in box)
    x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, W), min(y2, H)
    w, h = x2 - x1, y2 - y1
    if w < 3 or h < 6:
        return NAN4
    lab_box = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2LAB).astype(np.float32)

    # Rasenfarbe: äußere Spalten der unteren zwei Drittel (neben den Beinen)
    edge = max(1, w // 6)
    ring = np.concatenate([lab_box[h // 3:, :edge].reshape(-1, 3), lab_box[h // 3:, -edge:].reshape(-1, 3)])
    turf = np.median(ring, axis=0)

    # Oberkörper: 15–50 % der Höhe, mittlere 50 % der Breite
    ty0, ty1 = int(0.15 * h), max(int(0.5 * h), int(0.15 * h) + 1)
    tx0, tx1 = int(0.25 * w), max(int(0.75 * w), int(0.25 * w) + 1)
    torso = lab_box[ty0:ty1, tx0:tx1].reshape(-1, 3)
    if len(torso) == 0:
        return NAN4
    keep = np.linalg.norm(torso - turf, axis=1) > TURF_DIST
    if keep.sum() < 3:
        return NAN4
    m = np.median(torso[keep], axis=0)
    hsv = cv2.cvtColor(frame[y1:y2, x1:x2][ty0:ty1, tx0:tx1], cv2.COLOR_BGR2HSV).reshape(-1, 3)[keep]
    vivid = (hsv[:, 1] > 80) & (hsv[:, 2] > 60)
    sat = float(vivid.mean())
    if vivid.sum() >= 2:
        ang = hsv[vivid, 0].astype(float) * 2 * np.pi / 180  # OpenCV-Farbton 0..180 -> Bogenmaß
        hue = float(np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360)
    else:
        hue = float("nan")
    return (round(float(m[0]), 1), round(float(m[1]), 1), round(float(m[2]), 1), round(float(keep.mean()), 2),
            round(sat, 2), round(hue, 0) if hue == hue else hue)
