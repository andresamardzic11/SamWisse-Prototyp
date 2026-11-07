"""Schritt 1+2: Video mit ~5 fps lesen, Personen per YOLO erkennen, mit ByteTrack verfolgen.

Ausgaben im Run-Ordner:
    meta.json            Video- und Laufparameter
    detections.csv       frame, src_frame, time_s, track_id, x1..y2, conf, Trikotfarbe (L,a,b)
    detect_preview.mp4   Video mit eingezeichneten Boxen + IDs
    crops/<id>.jpg       bestes Bild pro Track (zum Prüfen der Teamzuordnung)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from .colors import jersey_color
from .utils import VideoSink, id_color, put_label
from .video import iter_frames, video_info

PERSON = 0  # COCO-Klasse "person"


# ----------------------------------------------------------------------------- Kacheln
def make_tiles(w: int, h: int, tiles: str, imgsz: int, overlap: int) -> list[tuple[int, int, int, int]]:
    """Zerlegt das Bild in überlappende Kacheln (x0, y0, x1, y1).

    tiles: "auto" (Kacheln ~ imgsz groß, d. h. nahe Originalauflösung), "1x1" (keine)
           oder "SPALTENxZEILEN", z. B. "3x1".
    """
    if tiles == "auto":
        cols, rows = max(1, math.ceil(w / imgsz)), max(1, math.ceil(h / imgsz))
    else:
        cols, rows = (int(v) for v in tiles.lower().split("x"))
    tw = (w + (cols - 1) * overlap) / cols
    th = (h + (rows - 1) * overlap) / rows
    boxes = []
    for r in range(rows):
        for c in range(cols):
            x0 = int(round(c * (tw - overlap)))
            y0 = int(round(r * (th - overlap)))
            boxes.append((x0, y0, min(w, int(round(x0 + tw))), min(h, int(round(y0 + th)))))
    return boxes


def nms(xyxy: np.ndarray, conf: np.ndarray, iou_thr: float = 0.5, ios_thr: float = 0.8) -> np.ndarray:
    """Non-Maximum-Suppression; entfernt auch Teil-Boxen an Kachelrändern (IoS)."""
    order = np.argsort(-conf)
    keep: list[int] = []
    area = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])
    while order.size:
        i = order[0]
        keep.append(i)
        rest = order[1:]
        ix0 = np.maximum(xyxy[i, 0], xyxy[rest, 0])
        iy0 = np.maximum(xyxy[i, 1], xyxy[rest, 1])
        ix1 = np.minimum(xyxy[i, 2], xyxy[rest, 2])
        iy1 = np.minimum(xyxy[i, 3], xyxy[rest, 3])
        inter = np.clip(ix1 - ix0, 0, None) * np.clip(iy1 - iy0, 0, None)
        iou = inter / (area[i] + area[rest] - inter + 1e-9)
        ios = inter / (np.minimum(area[i], area[rest]) + 1e-9)
        order = rest[(iou < iou_thr) & (ios < ios_thr)]
    return np.array(keep, dtype=int)


class TiledDetector:
    def __init__(self, model: str, imgsz: int, conf: float, device, half: bool,
                 tiles: str, overlap: int, frame_wh: tuple[int, int]):
        from ultralytics import YOLO

        self.model = YOLO(model)
        self.imgsz, self.conf, self.device, self.half = imgsz, conf, device, half
        self.tiles = make_tiles(*frame_wh, tiles, imgsz, overlap)
        self.w, self.h = frame_wh

    def __call__(self, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        crops = [frame[y0:y1, x0:x1] for x0, y0, x1, y1 in self.tiles]
        extra = {"half": True} if self.half else {}  # nur setzen, wenn gewünscht (API-Änderungen)
        results = self.model.predict(crops, imgsz=self.imgsz, conf=self.conf, classes=[PERSON],
                                     device=self.device, verbose=False, **extra)
        all_xyxy, all_conf = [], []
        for (x0, y0, x1, y1), res in zip(self.tiles, results):
            b = res.boxes
            if b is None or len(b) == 0:
                continue
            xyxy = b.xyxy.cpu().numpy().astype(float)
            cf = b.conf.cpu().numpy().astype(float)
            # Boxen, die an einer INNEREN Kachelkante abgeschnitten sind, verwerfen –
            # die Nachbarkachel sieht die Person dank Überlappung vollständig.
            m = 3
            cut = np.zeros(len(xyxy), bool)
            if x0 > 0:
                cut |= xyxy[:, 0] < m
            if y0 > 0:
                cut |= xyxy[:, 1] < m
            if x1 < self.w:
                cut |= xyxy[:, 2] > (x1 - x0) - m
            if y1 < self.h:
                cut |= xyxy[:, 3] > (y1 - y0) - m
            xyxy, cf = xyxy[~cut], cf[~cut]
            xyxy += [x0, y0, x0, y0]
            all_xyxy.append(xyxy)
            all_conf.append(cf)
        if not all_xyxy:
            return np.zeros((0, 4)), np.zeros(0)
        xyxy, cf = np.concatenate(all_xyxy), np.concatenate(all_conf)
        keep = nms(xyxy, cf)
        return xyxy[keep], cf[keep]


# ----------------------------------------------------------------------------- Tracking
def make_tracker(fps: float, lost_seconds: float):
    """ByteTrack aus dem Paket `trackers` (Roboflow; früher Teil von supervision)."""
    from trackers import ByteTrackTracker

    # lost_track_buffer wird in "30-fps-Frames" angegeben.
    # Schwellen niedrig, weil weit entfernte Spieler im Panorama nur geringe Konfidenz bekommen;
    # niedrige IoU-Schwelle, weil sich Boxen bei 5 fps zwischen zwei Bildern kaum überlappen.
    return ByteTrackTracker(lost_track_buffer=int(lost_seconds * 30), frame_rate=fps,
                            track_activation_threshold=0.35, high_conf_det_threshold=0.4,
                            minimum_consecutive_frames=2, minimum_iou_threshold=0.1)


def scale_boxes(xyxy: np.ndarray, s: float) -> np.ndarray:
    c = (xyxy[:, :2] + xyxy[:, 2:]) / 2
    half = (xyxy[:, 2:] - xyxy[:, :2]) / 2 * s
    return np.c_[c - half, c + half]


def pick_device(device: str | None):
    if device not in (None, "", "auto"):
        return device
    try:
        import torch

        return 0 if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


# ----------------------------------------------------------------------------- Hauptablauf
def run(video: str, run_dir: str, fps: float = 5.0, start: float = 0.0, duration: float | None = None,
        model: str = "yolo11s.pt", imgsz: int = 1280, conf: float = 0.2, tiles: str = "auto",
        overlap: int = 160, device: str | None = None, half: bool = False,
        track_box_scale: float = 1.3, lost_seconds: float = 3.0, preview: bool = True) -> Path:
    import supervision as sv

    out = Path(run_dir)
    (out / "crops").mkdir(parents=True, exist_ok=True)
    info = video_info(video)
    dev = pick_device(device)
    print(f"Video: {info.width}x{info.height}, {info.fps:.2f} fps, {info.duration / 60:.1f} min | Gerät: {dev}")

    det = TiledDetector(model, imgsz, conf, dev, half, tiles, overlap, (info.width, info.height))
    print(f"Kacheln pro Bild: {len(det.tiles)} -> {det.tiles}")
    tracker = make_tracker(fps, lost_seconds)

    span = (duration if duration else info.duration - start)
    n_total = int(span * fps)
    sink = VideoSink(out / "detect_preview.mp4", fps, (info.width, info.height)) if preview else None

    rows: list[dict] = []
    best_crop: dict[int, tuple[float, np.ndarray]] = {}
    t0 = time.time()
    for i, src_idx, t, frame in iter_frames(video, fps, start, duration):
        xyxy, cf = det(frame)
        d = sv.Detections(xyxy=scale_boxes(xyxy, track_box_scale) if len(xyxy) else xyxy.reshape(0, 4),
                          confidence=cf, class_id=np.zeros(len(cf), int))
        d = tracker.update(d)
        d = d[d.tracker_id >= 0] if len(d) else d
        boxes = scale_boxes(d.xyxy, 1 / track_box_scale) if len(d) else d.xyxy
        for box, c, tid in zip(boxes, d.confidence, d.tracker_id):
            tid = int(tid)
            L, a, b, frac = jersey_color(frame, box)
            rows.append(dict(frame=i, src_frame=src_idx, time_s=round(t, 3), track_id=tid,
                             x1=round(box[0], 1), y1=round(box[1], 1), x2=round(box[2], 1),
                             y2=round(box[3], 1), conf=round(float(c), 3),
                             L=L, a=a, b=b, color_frac=frac))
            score = float(c) * (box[3] - box[1])
            if tid not in best_crop or score > best_crop[tid][0]:
                x1, y1, x2, y2 = (int(v) for v in box)
                crop = frame[max(y1, 0):y2, max(x1, 0):x2]
                if crop.size:
                    best_crop[tid] = (score, cv2.resize(crop, (max(8, int(crop.shape[1] * 96 / crop.shape[0])), 96)))
        if sink:
            vis = frame.copy()
            for box, tid in zip(boxes, d.tracker_id):
                x1, y1, x2, y2 = (int(v) for v in box)
                col = id_color(int(tid))
                cv2.rectangle(vis, (x1, y1), (x2, y2), col, 2)
                put_label(vis, str(int(tid)), (x1, y1 - 3), col)
            put_label(vis, f"t={t:6.1f}s  Personen: {len(d)}", (15, 40), (255, 255, 255), scale=1.2)
            sink.write(vis)
        if i % 25 == 0:
            el = time.time() - t0
            rate = (i + 1) / el if el else 0
            eta = (n_total - i - 1) / rate if rate else 0
            print(f"  Frame {i + 1}/{n_total}  ({rate:.1f} Bilder/s, Rest ~{eta / 60:.1f} min)", flush=True)

    if sink:
        sink.close()
    df = pd.DataFrame(rows)
    df.to_csv(out / "detections.csv", index=False)
    for tid, (_, crop) in best_crop.items():
        cv2.imwrite(str(out / "crops" / f"{tid}.jpg"), crop)
    meta = dict(video=str(Path(video).resolve()), width=info.width, height=info.height,
                src_fps=info.fps, fps=fps, start=start, duration=span, model=model, imgsz=imgsz,
                conf=conf, tiles=det.tiles, frames=int(df["frame"].max() + 1) if len(df) else 0)
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Fertig: {len(df)} Erkennungen, {df['track_id'].nunique() if len(df) else 0} Track-IDs "
          f"in {(time.time() - t0) / 60:.1f} min -> {out}")
    return out
