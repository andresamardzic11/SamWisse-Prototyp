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
    """Ortsfeste Kamera mit Weitwinkel-Projektion.

    proj: "cyl"  zylindrisch      (u ∝ Azimut,  v ∝ tan(Elevation))  – Veo-Panorama im Player
          "equi" äquirektangular  (u ∝ Azimut,  v ∝ Elevation)
          "fish" Fischauge        (r = f·(θ + k1·θ³), θ = Winkel zur optischen Achse) – eine Veo-Linse
    Parameter: Cx, Cy, Cz, yaw, tilt, roll, f, p7, u0, v0   (p7 = fv bei cyl/equi, k1 bei fish)
    """

    N_CAM = 10

    def __init__(self, proj: str, params, pitch: Pitch, x_full=None):
        self.proj, self.p, self.pitch = proj, np.asarray(params, float)[:10], pitch
        self.x = np.asarray(x_full if x_full is not None else params, float)  # für Warmstarts
        Cx, Cy, Cz, yaw, tilt, roll, self.f, self.p7, self.u0, self.v0 = self.p
        self.C = np.array([Cx, Cy, Cz])
        self.M = _rot(yaw, tilt, roll)

    # Welt -> Bild
    def to_image(self, xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        d = (np.c_[xy, np.zeros(len(xy))] - self.C) @ self.M.T
        if self.proj == "fish":
            th = np.arctan2(np.hypot(d[:, 0], d[:, 1]), d[:, 2])
            ph = np.arctan2(d[:, 1], d[:, 0])
            r = self.f * (th + self.p7 * th**3)
            return np.c_[self.u0 + r * np.cos(ph), self.v0 + r * np.sin(ph)]
        rho = np.hypot(d[:, 0], d[:, 2])
        u = self.u0 + self.f * np.arctan2(d[:, 0], d[:, 2])
        if self.proj == "cyl":
            v = self.v0 + self.p7 * d[:, 1] / rho
        else:
            v = self.v0 + self.p7 * np.arctan2(d[:, 1], rho)
        return np.c_[u, v]

    # Bild -> Welt (Schnitt des Sehstrahls mit dem Boden)
    def to_pitch(self, uv):
        uv = np.asarray(uv, float).reshape(-1, 2)
        if self.proj == "fish":
            du, dv = uv[:, 0] - self.u0, uv[:, 1] - self.v0
            rn = np.hypot(du, dv) / self.f
            th = rn.copy()
            for _ in range(20):  # Newton: th + k1 th^3 = rn
                th -= (th + self.p7 * th**3 - rn) / (1 + 3 * self.p7 * th**2)
            ph = np.arctan2(dv, du)
            d = np.c_[np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)]
        else:
            th = (uv[:, 0] - self.u0) / self.f
            if self.proj == "cyl":
                s = (uv[:, 1] - self.v0) / self.p7
                d = np.c_[np.sin(th), s, np.cos(th)]
            else:
                ph = (uv[:, 1] - self.v0) / self.p7
                d = np.c_[np.cos(ph) * np.sin(th), np.sin(ph), np.cos(ph) * np.cos(th)]
        w = d @ self.M  # = M^T d
        with np.errstate(divide="ignore", invalid="ignore"):
            t = -self.C[2] / w[:, 2]
        t[~(t > 0)] = np.nan  # Strahl über dem Horizont
        return self.C[:2] + t[:, None] * w[:, :2]

    def describe(self) -> dict:
        Cx, Cy, Cz, yaw, tilt, roll = self.p[:6]
        r = lambda v, k=1: round(float(v), k)  # noqa: E731
        out = dict(projection=self.proj, camera_x_m=r(Cx), camera_y_m=r(Cy), camera_height_m=r(Cz),
                   yaw_deg=r(np.degrees(yaw)), tilt_deg=r(np.degrees(tilt)), roll_deg=r(np.degrees(roll)),
                   focal_px=r(self.f, 0))
        if self.proj == "fish":
            out["k1"] = r(self.p7, 3)
        return out

    @classmethod
    def fit(cls, proj: str, names, img: np.ndarray, pitch: Pitch, image_size, fit_size: bool, x0=None):
        iw, ih = image_size
        L, W = pitch.length, pitch.width

        def unpack(x):
            pt = Pitch(x[10], x[11]) if fit_size else pitch
            return cls(proj, x[:10], pt, x)

        def resid(x):
            cam = unpack(x)
            r = cam.to_image(keypoint_xy(names, cam.pitch)) - img
            return np.nan_to_num(r, nan=1e4).ravel()

        p7_lo, p7_hi = (-0.3, 0.3) if proj == "fish" else (30, 10 * iw)
        lo = [-60, -60, 0.5, -np.pi, -1.4, -0.6, 30, p7_lo, 0.3 * iw, -2 * ih]
        hi = [L + 60, W + 60, 60, np.pi, 1.4, 0.6, 10 * iw, p7_hi, 0.7 * iw, 3 * ih]
        if fit_size:
            lo += [60, 35]
            hi += [125, 95]
        lo_a, hi_a = np.array(lo, float), np.array(hi, float)

        def run(start):
            start = np.clip(np.asarray(start, float)[:len(lo)], lo_a + 1e-6, hi_a - 1e-6)
            return least_squares(resid, start, bounds=(lo_a, hi_a), x_scale="jac", max_nfev=400)

        if x0 is not None and len(x0) >= len(lo):  # Warmstart (Kreuzvalidierung)
            return unpack(run(x0).x)

        best = None
        if proj == "fish":
            f0s, yaws = (iw / 2.6, iw / 2.0, iw / 3.2), (-0.8, 0.0, 0.8)
        else:
            f0s, yaws = (iw / np.pi, iw / 4, iw / 2.2), (0.0,)
        for f0 in f0s:
            for yaw0 in yaws:
                for h0 in (6.0, 15.0):
                    for cy0 in (W + 3, W + 15):
                        p70 = 0.0 if proj == "fish" else f0
                        start = [L / 2, cy0, h0, yaw0, 0.3, 0.0, f0, p70, iw / 2,
                                 ih / 2 if proj == "fish" else np.median(img[:, 1])]
                        if fit_size:
                            start += [L, W]
                        try:
                            r = run(start)
                        except Exception:
                            continue
                        if best is None or r.cost < best.cost:
                            best = r
        if best is None:
            raise ValueError("Kameramodell nicht anpassbar")
        return unpack(best.x)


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
def build(method: str, names, img, pitch: Pitch, image_size, fit_size: bool = False, x0=None):
    """method z. B. "homography", "camera-fish", "camera-cyl+tps(0.01)". x0 = Warmstart."""
    img = np.asarray(img, float).reshape(-1, 2)
    base_name, _, tps = method.partition("+")
    if base_name == "homography":
        base = Homography(img, keypoint_xy(names, pitch), pitch)
    else:
        base = PanoramaCamera.fit(base_name.split("-")[1], names, img, pitch, image_size, fit_size, x0)
    if tps:
        s = float(tps[tps.index("(") + 1:-1])
        return Corrected(base, img, keypoint_xy(names, base.pitch), s, image_size[0])
    return base


def loo_errors(method: str, names, img, pitch, image_size, fit_size) -> np.ndarray:
    """Fehler (m) je Punkt, wenn genau dieser Punkt beim Anpassen weggelassen wird."""
    names, img = list(names), np.asarray(img, float)
    x0 = None
    if not method.startswith("homography"):  # Vollmodell einmal mit Mehrfachstart, Folds mit Warmstart
        x0 = build(method.split("+")[0], names, img, pitch, image_size, fit_size).x
    errs = []
    for i in range(len(names)):
        m = np.arange(len(names)) != i
        try:
            model = build(method, [n for n, k in zip(names, m) if k], img[m], pitch, image_size, fit_size, x0)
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
            cands += ["camera-cyl", "camera-equi", "camera-fish"]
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
