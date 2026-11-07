"""Schritt 5: Spielfeld-Kalibrierung per Mausklick.

Bedienung im Fenster "Kalibrierung":
    Linksklick      aktuellen Feldpunkt (rot im Fenster "Feldpunkte") setzen -> weiter zum nächsten
    Leertaste / n   Punkt überspringen (nicht sichtbar)
    p               zurück zum vorherigen Punkt
    Entf / x        Klick des aktuellen Punkts löschen
    Enter / q       fertig (mindestens 4 Punkte, besser 8+)
    Esc             abbrechen
Eine Lupe oben links zeigt die Umgebung des Mauszeigers vergrößert.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from .mapper import PitchMapper
from .pitch import Pitch
from .render import Board
from .video import read_frame_at

WIN, WIN_PITCH = "Kalibrierung", "Feldpunkte"


def _click_points(frame: np.ndarray, pitch: Pitch, display_width: int,
                  initial: dict[str, tuple[float, float]] | None = None) -> dict[str, tuple[float, float]]:
    kps = pitch.keypoints()
    clicks: dict[str, tuple[float, float]] = dict(initial or {})
    H, W = frame.shape[:2]
    s = min(1.0, display_width / W)
    disp_base = cv2.resize(frame, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
    board = Board(pitch, px_per_m=7)
    state = {"cur": 0, "mouse": None}

    def on_mouse(event, x, y, flags, _):
        state["mouse"] = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN:
            name = kps[state["cur"]][0]
            clicks[name] = (x / s, y / s)
            state["cur"] = min(state["cur"] + 1, len(kps) - 1)

    cv2.namedWindow(WIN, cv2.WINDOW_AUTOSIZE)
    cv2.namedWindow(WIN_PITCH, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WIN, on_mouse)

    while True:
        cur_name = kps[state["cur"]][0]
        # --- Feldskizze
        pimg = board.blank()
        for name, x, y in kps:
            p = tuple(board.px([[x, y]])[0])
            col = (0, 220, 0) if name in clicks else (200, 200, 200)
            if name == cur_name:
                cv2.circle(pimg, p, 11, (0, 0, 255), 3, cv2.LINE_AA)
            cv2.circle(pimg, p, 5, col, -1, cv2.LINE_AA)
        cv2.putText(pimg, f"{state['cur'] + 1}/{len(kps)}: {cur_name}", (10, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(pimg, f"gesetzt: {len(clicks)}  (Enter=fertig, Leertaste=ueberspringen)",
                    (10, board.h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.imshow(WIN_PITCH, pimg)

        # --- Videobild mit Klicks + Lupe
        disp = disp_base.copy()
        for name, (u, v) in clicks.items():
            p = (int(u * s), int(v * s))
            cv2.drawMarker(disp, p, (0, 0, 255) if name == cur_name else (0, 255, 0),
                           cv2.MARKER_CROSS, 16, 2)
        if state["mouse"]:
            mx, my = state["mouse"]
            fx, fy = int(mx / s), int(my / s)
            r, zoom = 40, 4
            x0, y0 = max(fx - r, 0), max(fy - r, 0)
            patch = frame[y0:y0 + 2 * r, x0:x0 + 2 * r]
            if patch.size:
                patch = cv2.resize(patch, (patch.shape[1] * zoom, patch.shape[0] * zoom),
                                   interpolation=cv2.INTER_NEAREST)
                c = ((fx - x0) * zoom, (fy - y0) * zoom)
                cv2.drawMarker(patch, c, (0, 0, 255), cv2.MARKER_CROSS, 30, 1)
                ph, pw = patch.shape[:2]
                ox = 0 if mx > pw + 20 or my > ph + 20 else disp.shape[1] - pw
                disp[0:ph, ox:ox + pw] = patch
                cv2.rectangle(disp, (ox, 0), (ox + pw - 1, ph - 1), (255, 255, 255), 1)
        cv2.putText(disp, f"Klicke: {cur_name}", (10, disp.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(disp, f"Klicke: {cur_name}", (10, disp.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow(WIN, disp)

        key = cv2.waitKey(20) & 0xFF
        if key == 27:
            cv2.destroyAllWindows()
            raise SystemExit("Kalibrierung abgebrochen.")
        if key in (13, 10, ord("q")):
            if len(clicks) >= 4:
                break
            print("Mindestens 4 Punkte nötig!")
        elif key in (32, ord("n")):
            state["cur"] = (state["cur"] + 1) % len(kps)
        elif key == ord("p"):
            state["cur"] = (state["cur"] - 1) % len(kps)
        elif key in (ord("x"), 127, 8):
            clicks.pop(cur_name, None)
    cv2.destroyAllWindows()
    return clicks


def check_image(frame: np.ndarray, mapper: PitchMapper, pitch: Pitch, points: list[dict]) -> np.ndarray:
    """Videobild mit zurückprojizierten Feldlinien – zeigt, ob die Kalibrierung passt."""
    img = frame.copy()
    lw = max(2, frame.shape[1] // 1200)
    for seg in pitch.lines(arc_steps=64):
        # Linien fein unterteilen, damit Krümmungen der Korrektur sichtbar werden
        dense = np.concatenate([np.linspace(seg[i], seg[i + 1], 20, endpoint=False)
                                for i in range(len(seg) - 1)] + [seg[-1:]])
        pts = mapper.to_image(dense)
        cv2.polylines(img, [np.round(pts).astype(np.int32)], False, (0, 255, 255), lw, cv2.LINE_AA)
    for p, err in zip(points, mapper.point_errors_m):
        u, v = (int(round(c)) for c in p["image"])
        cv2.drawMarker(img, (u, v), (0, 0, 255), cv2.MARKER_CROSS, 6 * lw, lw)
        cv2.putText(img, f"{err:.1f}m", (u + 6, v - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5 * lw,
                    (0, 0, 255), lw, cv2.LINE_AA)
    return img


def run(run_dir: str, t: float | None = None, length: float = 105.0, width: float = 68.0,
        display_width: int = 1800, points_file: str | None = None, mode: str = "auto",
        edit: bool = False) -> Path:
    out = Path(run_dir)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    t = meta["start"] + 2.0 if t is None else t
    frame = read_frame_at(meta["video"], t)
    pitch = Pitch(length, width)
    kp = {n: (x, y) for n, x, y in pitch.keypoints()}
    calib_path = out / "calibration.json"

    if points_file:  # vorbereitete Klicks laden (ohne Fenster)
        clicks = {p["name"]: tuple(p["image"]) for p in json.loads(Path(points_file).read_text())["points"]}
    else:
        initial = None
        if edit and calib_path.exists():
            initial = {p["name"]: tuple(p["image"]) for p in json.loads(calib_path.read_text())["points"]}
        clicks = _click_points(frame, pitch, display_width, initial)

    points = [dict(name=n, image=[round(u, 1), round(v, 1)], pitch=list(kp[n]))
              for n, (u, v) in clicks.items() if n in kp]
    calib = dict(video=meta["video"], frame_time=t, image_size=[frame.shape[1], frame.shape[0]],
                 pitch=dict(length=length, width=width), mode=mode, points=points)
    mapper = PitchMapper.from_calibration(calib)
    calib["homography"] = mapper.H.tolist()
    calib["report"] = mapper.report
    calib_path.write_text(json.dumps(calib, indent=2, ensure_ascii=False), encoding="utf-8")

    cv2.imwrite(str(out / "calibration_check.jpg"), check_image(frame, mapper, pitch, points))
    print("Kalibrierung:", json.dumps(mapper.report, ensure_ascii=False))
    for p, e in sorted(zip(points, mapper.point_errors_m), key=lambda z: -z[1]):
        print(f"  {e:5.2f} m  {p['name']}")
    print("  (Fehler je Punkt = Abweichung, wenn dieser Punkt beim Anpassen weggelassen wird)")
    if mapper.report["point_error_rmse_m"] > 2.0 or len(points) < 8:
        print("Tipp: 8+ Punkte, verteilt über das ganze Feld (auch Ränder), machen die Abbildung genauer.")
    print(f"Gespeichert: {calib_path} und calibration_check.jpg (gelbe Linien müssen auf den Feldlinien liegen)")
    return calib_path
