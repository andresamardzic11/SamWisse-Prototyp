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

from .mapper import fit_mapper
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


def check_image(frame: np.ndarray, mapper, pitch: Pitch, points: list[dict], errors) -> np.ndarray:
    """Videobild mit zurückprojizierten Feldlinien – zeigt, ob die Kalibrierung passt."""
    img = frame.copy()
    lw = max(2, frame.shape[1] // 1200)
    for seg in pitch.lines(arc_steps=64):
        # Linien fein unterteilen, damit Krümmungen der Korrektur sichtbar werden
        dense = np.concatenate([np.linspace(seg[i], seg[i + 1], 20, endpoint=False)
                                for i in range(len(seg) - 1)] + [seg[-1:]])
        pts = mapper.to_image(dense)
        # nur Abschnitte zeichnen, die im Bild liegen (Fischauge: Rest kann wild umklappen)
        h, w = frame.shape[:2]
        ok = np.isfinite(pts).all(1) & (pts[:, 0] > -w * 0.2) & (pts[:, 0] < w * 1.2) & \
            (pts[:, 1] > -h * 0.2) & (pts[:, 1] < h * 1.2)
        if mapper.__class__.__name__ != "Homography":
            back = mapper.to_pitch(pts)  # Rücktest: Punkt muss wieder auf sich selbst fallen
            ok &= np.linalg.norm(np.nan_to_num(back, nan=1e9) - dense, axis=1) < 2.0
        run_pts: list = []
        for q, good in zip(pts, ok):
            if good:
                run_pts.append(q)
            elif run_pts:
                cv2.polylines(img, [np.round(run_pts).astype(np.int32)], False, (0, 255, 255), lw, cv2.LINE_AA)
                run_pts = []
        if len(run_pts) > 1:
            cv2.polylines(img, [np.round(run_pts).astype(np.int32)], False, (0, 255, 255), lw, cv2.LINE_AA)
    for p, err in zip(points, errors):
        u, v = (int(round(c)) for c in p["image"])
        cv2.drawMarker(img, (u, v), (0, 0, 255), cv2.MARKER_CROSS, 6 * lw, lw)
        cv2.putText(img, f"{err:.1f}m", (u + 6, v - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5 * lw,
                    (0, 0, 255), lw, cv2.LINE_AA)
    return img


def run(run_dir: str, t: float | None = None, length: float = 105.0, width: float = 68.0,
        display_width: int = 1800, points_file: str | None = None, mode: str = "auto",
        edit: bool = False, fit_size: bool = True, image: str | None = None,
        view: int | None = None) -> Path:
    out = Path(run_dir)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    t = meta["start"] + 2.0 if t is None else t
    full = cv2.imread(image) if image else read_frame_at(meta["video"], t)
    views = meta.get("views") or [[0, 0, full.shape[1], full.shape[0]]]
    if len(views) > 1 and view is None:
        raise SystemExit(f"Video hat {len(views)} Linsenbilder: bitte --view 0 (oben/links) "
                         f"und danach --view 1 (unten/rechts) kalibrieren.")
    v = view or 0
    x0, y0, x1, y1 = views[v]
    frame = full[y0:y1, x0:x1]
    pitch = Pitch(length, width)
    kp = {n: (x, y) for n, x, y in pitch.keypoints()}
    calib_path = out / "calibration.json"
    store = json.loads(calib_path.read_text(encoding="utf-8")) if calib_path.exists() else {}
    if "views" not in store:  # altes Einzelformat oder neu
        store = {"video": meta["video"], "views": {}}

    if points_file:  # vorbereitete Klicks laden (ohne Fenster)
        data = json.loads(Path(points_file).read_text(encoding="utf-8"))
        pts = data["views"][str(v)]["points"] if "views" in data else data["points"]
        clicks = {p["name"]: tuple(p["image"]) for p in pts}
    else:
        initial = None
        if edit and str(v) in store["views"]:
            initial = {p["name"]: tuple(p["image"]) for p in store["views"][str(v)]["points"]}
        clicks = _click_points(frame, pitch, display_width, initial)

    names = [n for n in clicks if n in kp]
    img_pts = [clicks[n] for n in names]
    print(f"Passe Modelle an ({len(names)} Punkte, Kreuzvalidierung – dauert ein paar Sekunden) ...")
    mapper, report, errors = fit_mapper(names, img_pts, pitch, (frame.shape[1], frame.shape[0]),
                                        mode=mode, fit_size=fit_size)
    fitted = mapper.pitch
    points = [dict(name=n, image=[round(u, 1), round(v, 1)], pitch=[round(c, 2) for c in
              {k: (x, y) for k, x, y in fitted.keypoints()}[n]]) for n, (u, v) in zip(names, img_pts)]
    calib = dict(frame_time=t, rect=list(views[v]), image_size=[frame.shape[1], frame.shape[0]],
                 pitch=dict(length=round(fitted.length, 2), width=round(fitted.width, 2)),
                 points=points, report=report)
    store["views"][str(v)] = calib
    store["pitch"] = calib["pitch"]
    others = [c["pitch"] for k, c in store["views"].items() if k != str(v)]
    if any(abs(o["length"] - calib["pitch"]["length"]) > 1 or abs(o["width"] - calib["pitch"]["width"]) > 1
           for o in others):
        print("WARNUNG: Die Linsen haben unterschiedliche Feldgrößen – mit --length/--width --fixed-size "
              "beide Linsen gleich kalibrieren.")
    calib_path.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")

    check_name = "calibration_check.jpg" if len(views) == 1 else f"calibration_check_view{v}.jpg"
    cv2.imwrite(str(out / check_name), check_image(frame, mapper, fitted, points, errors))
    print("Modellvergleich (Fehler in m, kleiner = besser):", report["loo_rmse_m"])
    print(f"Gewählt: {report['method']}  ->  mittlerer Fehler {report['point_error_rmse_m']} m")
    if "camera" in report:
        print("Kamera:", report["camera"])
    if fit_size and fitted.length != length:
        print(f"Geschätzte Feldgröße: {fitted.length:.1f} x {fitted.width:.1f} m "
              f"(feste Größe erzwingen: --length L --width B --fixed-size)")
    for p, e in sorted(zip(points, errors), key=lambda z: -z[1]):
        print(f"  {e:5.2f} m  {p['name']}")
    print("  (Fehler je Punkt = Abweichung, wenn dieser Punkt beim Anpassen weggelassen wird)")
    if report["point_error_rmse_m"] > 2.0 or len(points) < 8:
        print("Tipp: 8+ Punkte, verteilt über das ganze Feld (auch Ränder), machen die Abbildung genauer.")
    print(f"Gespeichert: {calib_path} und {check_name} (gelbe Linien müssen auf den Feldlinien liegen)")
    return calib_path
