"""Video einlesen mit Frame-Sampling auf eine Ziel-Bildrate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import cv2
import numpy as np


@dataclass
class VideoInfo:
    path: str
    fps: float
    frame_count: int
    width: int
    height: int

    @property
    def duration(self) -> float:
        return self.frame_count / self.fps if self.fps else 0.0


def video_info(path: str) -> VideoInfo:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise FileNotFoundError(f"Video kann nicht geöffnet werden: {path}")
    info = VideoInfo(
        path=path,
        fps=cap.get(cv2.CAP_PROP_FPS) or 25.0,
        frame_count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    )
    cap.release()
    return info


def read_frame_at(path: str, t: float) -> np.ndarray:
    """Ein einzelnes Bild zum Zeitpunkt t (Sekunden)."""
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"Kein Bild bei t={t:.1f}s lesbar")
    return frame


def iter_frames(path: str, target_fps: float = 5.0, start: float = 0.0,
                duration: float | None = None) -> Iterator[tuple[int, int, float, np.ndarray]]:
    """Liefert (laufende Nr., Original-Framenummer, Zeit in s, Bild).

    Zwischenbilder werden nur mit grab() übersprungen (nicht dekodiert) -> schnell.
    """
    info = video_info(path)
    step = max(info.fps / target_fps, 1.0)
    first = int(round(start * info.fps))
    last = info.frame_count if duration is None else min(info.frame_count,
                                                         int(round((start + duration) * info.fps)))
    cap = cv2.VideoCapture(path)
    if first:
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
    idx, out_idx, next_take = first, 0, float(first)
    while idx < last:
        if idx >= round(next_take):
            ok, frame = cap.read()
            if not ok:
                break
            yield out_idx, idx, idx / info.fps, frame
            out_idx += 1
            next_take += step
        else:
            if not cap.grab():
                break
        idx += 1
    cap.release()
