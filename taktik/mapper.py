"""Abbildung Bildkoordinaten <-> Spielfeld (Meter).

Basis ist eine Homographie. Weil das Veo-Panorama kein ideales Lochkamerabild ist
(Linien leicht gekrümmt), wird bei genügend Punkten zusätzlich eine glatte
Restfehler-Korrektur (Thin-Plate-Spline) angelernt. Welche Variante genutzt wird,
entscheidet eine Leave-one-out-Kreuzvalidierung.
"""
from __future__ import annotations

import cv2
import numpy as np
from scipy.interpolate import RBFInterpolator

SMOOTHING_CANDIDATES = (1e-4, 1e-3, 1e-2, 1e-1)


class _OneWay:
    """Eine Richtung (src -> dst): Homographie + optional TPS auf den Residuen."""

    def __init__(self, src: np.ndarray, dst: np.ndarray, norm: float, smoothing: float | None):
        self.norm = norm
        self.H, _ = cv2.findHomography(src, dst, 0)
        if self.H is None:
            raise ValueError("Homographie nicht berechenbar – Punkte liegen evtl. auf einer Linie.")
        self.rbf = None
        if smoothing is not None:
            resid = dst - self._homo(src)
            self.rbf = RBFInterpolator(src / norm, resid, kernel="thin_plate_spline",
                                       smoothing=smoothing)

    def _homo(self, pts: np.ndarray) -> np.ndarray:
        return cv2.perspectiveTransform(pts.reshape(-1, 1, 2).astype(np.float64), self.H).reshape(-1, 2)

    def __call__(self, pts: np.ndarray) -> np.ndarray:
        pts = np.asarray(pts, float).reshape(-1, 2)
        out = self._homo(pts)
        if self.rbf is not None and len(pts):
            out = out + self.rbf(pts / self.norm)
        return out


def _loo_errors(src: np.ndarray, dst: np.ndarray, norm: float, smoothing: float | None) -> np.ndarray:
    """Fehler je Punkt, wenn genau dieser Punkt beim Anpassen weggelassen wird."""
    errs = []
    for i in range(len(src)):
        m = np.arange(len(src)) != i
        try:
            f = _OneWay(src[m], dst[m], norm, smoothing)
        except Exception:
            errs.append(np.inf)
            continue
        errs.append(np.linalg.norm(f(src[i:i + 1])[0] - dst[i]))
    return np.asarray(errs)


def _loo_rmse(src: np.ndarray, dst: np.ndarray, norm: float, smoothing: float | None) -> float:
    return float(np.sqrt(np.mean(np.square(_loo_errors(src, dst, norm, smoothing)))))


class PitchMapper:
    def __init__(self, img_pts, pitch_pts, image_width: float, pitch_length: float = 105.0,
                 mode: str = "auto"):
        """mode: "homography", "tps" oder "auto" (Kreuzvalidierung, ab 7 Punkten)."""
        self.img = np.asarray(img_pts, float).reshape(-1, 2)
        self.pitch = np.asarray(pitch_pts, float).reshape(-1, 2)
        if len(self.img) < 4:
            raise ValueError("Mindestens 4 Punkte nötig.")
        self.iw, self.pl = float(image_width), float(pitch_length)
        self.report: dict = {"n_points": len(self.img)}

        smoothing: float | None = None
        if mode in ("auto", "tps") and len(self.img) >= 7:
            scores = {None: _loo_rmse(self.img, self.pitch, self.iw, None)}
            for s in SMOOTHING_CANDIDATES:
                scores[s] = _loo_rmse(self.img, self.pitch, self.iw, s)
            self.report["loo_rmse_homography_m"] = round(scores[None], 2)
            best = min((s for s in scores if s is not None), key=lambda s: scores[s])
            self.report["loo_rmse_tps_m"] = round(scores[best], 2)
            if mode == "tps" or scores[best] < 0.9 * scores[None]:
                smoothing = best
        elif len(self.img) >= 5:
            self.report["loo_rmse_homography_m"] = round(_loo_rmse(self.img, self.pitch, self.iw, None), 2)
        self.smoothing = smoothing
        self.report["method"] = "homography" if smoothing is None else f"homography+tps(s={smoothing:g})"

        self._fwd = _OneWay(self.img, self.pitch, self.iw, smoothing)
        self._inv = _OneWay(self.pitch, self.img, self.pl, smoothing)
        if len(self.img) >= 5:  # ehrliche Fehlerschätzung pro Punkt
            err = _loo_errors(self.img, self.pitch, self.iw, smoothing)
        else:                   # bei 4 Punkten passt die Homographie immer exakt
            err = np.linalg.norm(self._fwd(self.img) - self.pitch, axis=1)
        self.point_errors_m = err
        self.report["point_error_rmse_m"] = round(float(np.sqrt(np.mean(err**2))), 2)

    @property
    def H(self) -> np.ndarray:
        return self._fwd.H

    def to_pitch(self, pts) -> np.ndarray:
        return self._fwd(pts)

    def to_image(self, pts) -> np.ndarray:
        return self._inv(pts)

    @classmethod
    def from_calibration(cls, calib: dict) -> "PitchMapper":
        pts = calib["points"]
        return cls([p["image"] for p in pts], [p["pitch"] for p in pts], calib["image_size"][0],
                   calib["pitch"]["length"], calib.get("mode", "auto"))
