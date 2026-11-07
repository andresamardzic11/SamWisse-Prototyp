"""Zeichnen der 2D-Taktiktafel mit OpenCV (für PNG/MP4-Export und Kalibrier-Hilfe)."""
from __future__ import annotations

import cv2
import numpy as np

from .pitch import Pitch

GRASS = (60, 130, 60)
LINE = (235, 235, 235)


class Board:
    def __init__(self, pitch: Pitch, px_per_m: float = 10.0, margin_m: float = 4.0):
        self.pitch, self.s, self.m = pitch, px_per_m, margin_m
        self.w = int((pitch.length + 2 * margin_m) * px_per_m)
        self.h = int((pitch.width + 2 * margin_m) * px_per_m)
        self._base = self._draw_base()

    def px(self, xy) -> np.ndarray:
        xy = np.asarray(xy, float).reshape(-1, 2)
        return np.round((xy + self.m) * self.s).astype(int)

    def _draw_base(self) -> np.ndarray:
        img = np.full((self.h, self.w, 3), GRASS, np.uint8)
        band = self.pitch.length / 12
        for k in range(0, 12, 2):  # Mähstreifen
            x0 = self.px([[k * band, 0]])[0][0]
            x1 = self.px([[(k + 1) * band, 0]])[0][0]
            img[:, x0:x1] = (66, 140, 66)
        lw = max(1, int(round(self.s * 0.15)))
        for seg in self.pitch.lines():
            cv2.polylines(img, [self.px(seg)], False, LINE, lw, cv2.LINE_AA)
        for x in (11, self.pitch.length / 2, self.pitch.length - 11):
            cv2.circle(img, tuple(self.px([[x, self.pitch.cy]])[0]), max(2, lw), LINE, -1, cv2.LINE_AA)
        return img

    def blank(self) -> np.ndarray:
        return self._base.copy()

    def draw_players(self, img: np.ndarray, xy, colors, labels=None, shapes=None, r_m: float = 0.9):
        r = max(3, int(r_m * self.s))
        for i, p in enumerate(self.px(xy)):
            col = tuple(int(c) for c in colors[i])
            edge = (230, 230, 230) if sum(col) < 200 else (20, 20, 20)  # dunkle Trikots: heller Rand
            shape = shapes[i] if shapes is not None else "o"
            if shape == "s":
                cv2.rectangle(img, tuple(p - r), tuple(p + r), col, -1)
                cv2.rectangle(img, tuple(p - r), tuple(p + r), edge, 2)
            else:
                cv2.circle(img, tuple(p), r, col, -1, cv2.LINE_AA)
                cv2.circle(img, tuple(p), r, edge, 2, cv2.LINE_AA)
            if labels is not None and labels[i] != "":
                cv2.putText(img, str(labels[i]), (p[0] - r, p[1] - r - 3), cv2.FONT_HERSHEY_SIMPLEX,
                            0.4 * self.s / 10, (255, 255, 255), 1, cv2.LINE_AA)
        return img
