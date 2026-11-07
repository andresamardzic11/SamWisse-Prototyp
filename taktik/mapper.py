"""Abbildung Bildkoordinaten <-> Spielfeld (Meter).

Modelle (Auswahl automatisch per Leave-one-out-Kreuzvalidierung):
  homography   klassische Homographie – gut für normale Kamerabilder
  camera-cyl   Panorama-Kameramodell, zylindrische Projektion
  camera-equi  Panorama-Kameramodell, äquirektangulare Projektion
  ...+tps      zusätzlich glatte Restfehler-Korrektur (Thin-Plate-Spline)

Das Veo-Panorama ist KEIN Lochkamerabild: die horizontale Bildposition wächst linear
mit dem Blickwinkel. Gerade Feldlinien werden dadurch zu Kurven (die nahe Seitenlinie
erscheint als „V“). Das Kameramodell bildet das physikalisch nach:
Kameraposition (x, y, Höhe), Gier/Neigung/Rollwinkel, Brennweiten, Bildmitte –
optional auch die echte Feldgröße (Länge/Breite), weil Strafraum & Co. genormt sind.
"""
from __future__ import annotations

import numpy as np
import cv2
from scipy.interpolate import RBFInterpolator
from scipy.optimize import least_squares

from .pitch import Pitch

SMOOTHING_CANDIDATES = (1e-3, 1e-2, 1e-1)
_BASE = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, -1.0, 0]])  # Welt (X, Y, Z-hoch) -> Kamera (x rechts, y unten, z vorne)


def keypoint_xy(names, pitch: Pitch) -> np.ndarray:
    d = {n: (x, y) for n, x, y in pitch.keypoints()}
    return np.array([d[n] for n in names], float).reshape(-1, 2)


# ----------------------------------------------------------------------------- Homographie
class Homography:
    def __init__(self, img: np.ndarray, xy: np.ndarray, pitch: Pitch):
        self.pitch = pitch
        self.H, _ = cv2.findHomography(img, xy, 0)
        if self.H is None:
            raise ValueError("Homographie nicht berechenbar – Punkte liegen evtl. auf einer Linie.")
        self.Hi = np.linalg.inv(self.H)

    @staticmethod
    def _apply(H, pts):
        pts = np.asarray(pts, float).reshape(-1, 1, 2)
        return cv2.perspectiveTransform(pts, H).reshape(-1, 2) if len(pts) else pts.reshape(0, 2)

    def to_pitch(self, uv):
        return self._apply(self.H, uv)

    def to_image(self, xy):
        return self._apply(self.Hi, xy)


# ----------------------------------------------------------------------------- Panorama-Kamera
def _rot(yaw: float, tilt: float, roll: float) -> np.ndarray:
    cy, sy, ct, st, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(tilt), np.sin(tilt), np.cos(roll), np.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return Rz @ Rx @ Ry @ _BASE


class PanoramaCamera:
    """Ortsfeste Kamera mit zylindrischer ("cyl") oder äquirektangularer ("equi") Projektion."""

    N_CAM = 9  # Cx, Cy, Cz, yaw, tilt, roll, f, fv, v0   (u0 fest = Bildmitte)

    def __init__(self, proj: str, params: np.ndarray, u0: float, pitch: Pitch):
        self.proj, self.p, self.u0, self.pitch = proj, np.asarray(params, float), u0, pitch
        Cx, Cy, Cz, yaw, tilt, roll, self.f, self.fv, self.v0 = self.p[:9]
        self.C = np.array([Cx, Cy, Cz])
        self.M = _rot(yaw, tilt, roll)

    # Welt -> Bild
    def to_image(self, xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        P = np.c_[xy, np.zeros(len(xy))] - self.C
        d = P @ self.M.T
        rho = np.hypot(d[:, 0], d[:, 2])
        u = self.u0 + self.f * np.arctan2(d[:, 0], d[:, 2])
        if self.proj == "cyl":
            v = self.v0 + self.fv * d[:, 1] / rho
        else:
            v = self.v0 + self.fv * np.arctan2(d[:, 1], rho)
        return np.c_[u, v]

    # Bild -> Welt (Schnitt des Sehstrahls mit dem Boden)
    def to_pitch(self, uv):
        uv = np.asarray(uv, float).reshape(-1, 2)
        th = (uv[:, 0] - self.u0) / self.f
        if self.proj == "cyl":
            s = (uv[:, 1] - self.v0) / self.fv
            d = np.c_[np.sin(th), s, np.cos(th)]
        else:
            ph = (uv[:, 1] - self.v0) / self.fv
            d = np.c_[np.cos(ph) * np.sin(th), np.sin(ph), np.cos(ph) * np.cos(th)]
        w = d @ self.M  # = M^T d
        with np.errstate(divide="ignore", invalid="ignore"):
            t = -self.C[2] / w[:, 2]
        t[t <= 0] = np.nan  # Strahl über dem Horizont
        return self.C[:2] + t[:, None] * w[:, :2]

    def describe(self) -> dict:
        Cx, Cy, Cz, yaw, tilt, roll = self.p[:6]
        r = lambda v, k=1: round(float(v), k)  # noqa: E731
        return dict(projection=self.proj, camera_x_m=r(Cx), camera_y_m=r(Cy), camera_height_m=r(Cz),
                    yaw_deg=r(np.degrees(yaw)), tilt_deg=r(np.degrees(tilt)), roll_deg=r(np.degrees(roll)),
                    hfov_deg=r(np.degrees(2 * self.u0 / self.f), 0))

    @classmethod
    def fit(cls, proj: str, names, img: np.ndarray, pitch: Pitch, image_size, fit_size: bool):
        iw, ih = image_size
        u0 = iw / 2

        def unpack(x):
            pt = Pitch(x[9], x[10]) if fit_size else pitch
            return cls(proj, x[:9], u0, pt), pt

        def resid(x):
            cam, pt = unpack(x)
            return (cam.to_image(keypoint_xy(names, pt)) - img).ravel()

        L, W = pitch.length, pitch.width
        lo = [-50, -40, 1, -np.pi, -1.2, -0.5, 30, 30, -2 * ih]
        hi = [L + 50, W + 60, 60, np.pi, 1.2, 0.5, 10 * iw, 10 * iw, 3 * ih]
        if fit_size:
            lo += [60, 35]
            hi += [125, 95]
        best = None
        for f0 in (iw / np.pi, iw / 4, iw / 2.2):
            for h0 in (6.0, 15.0):
                for cy0 in (W + 3, W + 15):
                    x0 = [L / 2, cy0, h0, 0.0, 0.25, 0.0, f0, f0, np.median(img[:, 1])]
                    if fit_size:
                        x0 += [L, W]
                    x0 = np.clip(x0, np.add(lo, 1e-6), np.subtract(hi, 1e-6))
                    try:
                        r = least_squares(resid, x0, bounds=(lo, hi), x_scale="jac", max_nfev=400)
                    except Exception:
                        continue
                    if best is None or r.cost < best.cost:
                        best = r
        if best is None:
            raise ValueError("Kameramodell nicht anpassbar")
        return unpack(best.x)[0]


# ----------------------------------------------------------------------------- Korrektur
class Corrected:
    """Basismodell + glatte Restfehler-Korrektur in beide Richtungen."""

    def __init__(self, base, img: np.ndarray, xy: np.ndarray, smoothing: float, iw: float):
        self.base, self.pitch, self.iw, self.pl = base, base.pitch, iw, base.pitch.length
        self.rf = RBFInterpolator(img / iw, xy - base.to_pitch(img), kernel="thin_plate_spline",
                                  smoothing=smoothing)
        self.ri = RBFInterpolator(xy / self.pl, img - base.to_image(xy), kernel="thin_plate_spline",
                                  smoothing=smoothing)

    def to_pitch(self, uv):
        uv = np.asarray(uv, float).reshape(-1, 2)
        return self.base.to_pitch(uv) + (self.rf(uv / self.iw) if len(uv) else 0)

    def to_image(self, xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        return self.base.to_image(xy) + (self.ri(xy / self.pl) if len(xy) else 0)


# ----------------------------------------------------------------------------- Auswahl
def build(method: str, names, img, pitch: Pitch, image_size, fit_size: bool = False):
    """method z. B. "homography", "camera-cyl", "camera-equi+tps(0.01)"."""
    img = np.asarray(img, float).reshape(-1, 2)
    base_name, _, tps = method.partition("+")
    if base_name == "homography":
        base = Homography(img, keypoint_xy(names, pitch), pitch)
    else:
        base = PanoramaCamera.fit(base_name.split("-")[1], names, img, pitch, image_size, fit_size)
    if tps:
        s = float(tps[tps.index("(") + 1:-1])
        return Corrected(base, img, keypoint_xy(names, base.pitch), s, image_size[0])
    return base


def loo_errors(method: str, names, img, pitch, image_size, fit_size) -> np.ndarray:
    """Fehler (m) je Punkt, wenn genau dieser Punkt beim Anpassen weggelassen wird."""
    names, img = list(names), np.asarray(img, float)
    errs = []
    for i in range(len(names)):
        m = np.arange(len(names)) != i
        try:
            model = build(method, [n for n, k in zip(names, m) if k], img[m], pitch, image_size, fit_size)
            pred = model.to_pitch(img[i:i + 1])[0]
            errs.append(float(np.linalg.norm(pred - keypoint_xy([names[i]], model.pitch)[0])))
        except Exception:
            errs.append(np.inf)
    e = np.asarray(errs)
    return np.where(np.isnan(e), np.inf, e)


def _rmse(e: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(e))))


def fit_mapper(names, img, pitch: Pitch, image_size, mode: str = "auto", fit_size: bool = True):
    """Passt alle sinnvollen Modelle an und wählt das mit dem kleinsten Kreuzvalidierungsfehler.

    Rückgabe: (Modell, Bericht, Fehler je Punkt)
    """
    n = len(names)
    if n < 4:
        raise ValueError("Mindestens 4 Punkte nötig.")
    if mode == "auto":
        cands = ["homography"]
        if n >= 8:
            cands += ["camera-cyl", "camera-equi"]
    else:
        cands = [mode]
    fit_size = fit_size and n >= 10
    report: dict = {"n_points": n, "loo_rmse_m": {}}
    scores: dict[str, tuple[float, np.ndarray]] = {}
    if n >= 5:
        for c in cands:
            e = loo_errors(c, names, img, pitch, image_size, fit_size and c != "homography")
            scores[c] = (_rmse(e), e)
        if n >= 8:  # Restfehler-Korrektur auf den besten Basismodellen probieren
            for c in sorted(scores, key=lambda k: scores[k][0])[:2]:
                for s in SMOOTHING_CANDIDATES:
                    m = f"{c}+tps({s:g})"
                    e = loo_errors(m, names, img, pitch, image_size, fit_size and c != "homography")
                    scores[m] = (_rmse(e), e)
        report["loo_rmse_m"] = {k: round(v[0], 2) for k, v in sorted(scores.items(), key=lambda kv: kv[1][0])}
        best = min(scores, key=lambda k: scores[k][0])
        # einfacheres Modell bevorzugen, wenn es fast gleich gut ist
        simple = best.split("+")[0]
        if simple in scores and scores[simple][0] <= 1.05 * scores[best][0]:
            best = simple
        errors = scores[best][1]
    else:
        best, errors = cands[0], np.zeros(n)
    model = build(best, names, img, pitch, image_size, fit_size and not best.startswith("homography"))
    report["method"] = best
    report["point_error_rmse_m"] = round(_rmse(errors), 2)
    report["pitch_m"] = [round(model.pitch.length, 1), round(model.pitch.width, 1)]
    cam = model.base if isinstance(model, Corrected) else model
    if isinstance(cam, PanoramaCamera):
        report["camera"] = cam.describe()
    return model, report, errors


def load_mapper(calib: dict):
    """Modell aus calibration.json wiederherstellen (ohne erneute Modellauswahl)."""
    pts = calib["points"]
    pitch = Pitch(calib["pitch"]["length"], calib["pitch"]["width"])
    method = calib.get("report", {}).get("method", "homography")
    return build(method, [p["name"] for p in pts], [p["image"] for p in pts], pitch, calib["image_size"])
