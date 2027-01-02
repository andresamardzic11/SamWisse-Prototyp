"""Export ins Tracking-Format von pitch-replay (https://github.com/Sujar-Henry/pitch-replay, MIT).

Damit laufen deren Viewer (Laufwege, Heatmaps, Raumkontrolle, Abwehrlinien, Tempo/Distanz),
`stats` und der MP4-Export (auch Video | Taktiktafel nebeneinander) auf unseren Veo-Daten.

Ausgabe (Format-Version 1, siehe docs/tracking-format.md dort):
    match.json      Metadaten: fps, Feldgröße, Teams + Farben, Spielrichtung
    frames.parquet  frame, t, track_id, role, x, y, observed, confidence
    view.parquet    sichtbarer Feldbereich je Frame (Veo: feste Kamera -> ganzes Feld)
    boxes.parquet   Bild-Boxen je Track (für das Nebeneinander-Video)

Unterschiede der Koordinaten:
    taktik:        Ursprung Ecke oben links, x 0..L, y 0..B (y=0 ferne Seitenlinie)
    pitch-replay:  Ursprung Anstoßpunkt, x -L/2..L/2, y -B/2..B/2 (+y = nahe Seitenlinie)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROLE_MAP = {"A": "home", "B": "away"}
DEFAULT_COLOURS = {"A": "#E63946", "B": "#2A6FDB"}


def _role(team, role) -> str:
    if role == "referee":
        return "referee"
    if role in ("player", "goalkeeper") and team in ROLE_MAP:
        return ROLE_MAP[team]
    return "unknown"


def build_frames(tracks: pd.DataFrame, length: float, width: float, start: float,
                 conf: pd.Series | None = None) -> pd.DataFrame:
    df = tracks.copy()
    team = df["team"].where(df["team"].notna(), "")
    out = pd.DataFrame({
        "frame": df["frame"].astype("int32"),
        "t": (df["time_s"] - start).round(4).astype("float64"),
        "track_id": df["track_id"].astype("int32"),
        "role": [_role(t, r) for t, r in zip(team, df["role"])],
        "x": (df["x"] - length / 2).astype("float32"),
        "y": (df["y"] - width / 2).astype("float32"),
        "observed": True,
        "confidence": np.float32(1.0),
    })
    if conf is not None:
        key = pd.MultiIndex.from_arrays([out.frame, out.track_id])
        c = conf.reindex(key).to_numpy()
        out["confidence"] = np.where(np.isfinite(c), c, 1.0).astype("float32")
    # Feldgrenzen einhalten (kleine Überstände bei Einwürfen etc. sind erlaubt, aber endlich)
    out = out[np.isfinite(out.x) & np.isfinite(out.y)]
    out = out.drop_duplicates(["frame", "track_id"]).sort_values(["frame", "track_id"])
    return out.reset_index(drop=True)


def run(run_dir: str, out_dir: str | None = None, home_attacks: str = "auto",
        home_name: str = "Team A", away_name: str = "Team B") -> Path:
    run_p = Path(run_dir)
    out = Path(out_dir) if out_dir else run_p / "pitch_replay"
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((run_p / "meta.json").read_text(encoding="utf-8"))
    teams = json.loads((run_p / "teams.json").read_text(encoding="utf-8"))
    tracks = pd.read_csv(run_p / "tracks.csv")
    L, W = float(teams["pitch"]["length"]), float(teams["pitch"]["width"])
    start = float(meta.get("start", 0.0))

    det_path = run_p / "detections.csv"
    dets = pd.read_csv(det_path) if det_path.exists() else None
    conf = None
    if dets is not None and "conf" in dets:
        conf = dets.groupby(["frame", "track_id"])["conf"].max()

    frames = build_frames(tracks, L, W, start, conf)
    n_frames = int(max(meta.get("frames", 0), frames.frame.max() + 1 if len(frames) else 0))

    # Team A ist per Definition das Team, das beim Anpfiff links verteidigt -> greift nach rechts an.
    # Gilt nur bis zum Seitenwechsel; für ein ganzes Spiel die Halbzeiten getrennt exportieren.
    if home_attacks == "auto":
        home_attacks = "right" if meta.get("duration", 0) <= 50 * 60 else None
    elif home_attacks == "none":
        home_attacks = None

    colours = {k: teams.get("team_colors", {}).get(k, DEFAULT_COLOURS[k]) for k in ("A", "B")}
    match = {
        "format_version": 1,
        "fps": float(meta["fps"]),
        "n_frames": n_frames,
        "source": "taktik (Veo-Panorama)",
        "home": {"name": home_name, "colour": colours["A"].upper()},
        "away": {"name": away_name, "colour": colours["B"].upper()},
        "pitch_length": L,
        "pitch_width": W,
        "segments": [],
        "home_attacks": home_attacks,
        "source_video": meta.get("video"),
        "video_start_s": start,
    }
    (out / "match.json").write_text(json.dumps(match, indent=2, ensure_ascii=False), encoding="utf-8")
    frames.to_parquet(out / "frames.parquet", index=False)

    # Veo = feste Kamera über das ganze Feld: sichtbarer Bereich ist in jedem Frame das ganze Feld.
    poly = [-L / 2, -W / 2, L / 2, -W / 2, L / 2, W / 2, -L / 2, W / 2]
    view = pd.DataFrame({"frame": np.arange(n_frames, dtype="int32"),
                         "polygon": [np.array(poly, dtype="float32")] * n_frames})
    view.to_parquet(out / "view.parquet", index=False)

    if dets is not None:
        keep = frames[["frame", "track_id"]]
        boxes = dets.merge(keep, on=["frame", "track_id"])[["frame", "track_id", "x1", "y1", "x2", "y2"]]
        boxes = boxes.drop_duplicates(["frame", "track_id"]).astype(
            {"frame": "int32", "track_id": "int32", "x1": "float32", "y1": "float32",
             "x2": "float32", "y2": "float32"})
        boxes.to_parquet(out / "boxes.parquet", index=False)

    roles = frames.groupby("role").track_id.nunique().to_dict()
    print(f"pitch-replay-Export: {len(frames)} Zeilen, {n_frames} Frames, Tracks je Rolle {roles}")
    print(f"  -> {out}")
    print(f"  Ansehen:   pitch-replay view {out} --trails --control --lines --labels speed")
    print(f"  Statistik: pitch-replay stats {out}")
    return out
