"""Schritte 3+5b: Positionen aufs Feld umrechnen und Teams per Trikotfarbe trennen.

Ausgaben im Run-Ordner:
    tracks.csv        frame, time_s, track_id, team, role, x, y   (Meter, Draufsicht)
    teams.json        Teamfarben + Zuordnung pro Track
    teams_crops.jpg   Spielerbilder sortiert nach Team (zur Kontrolle)
    teams_preview.mp4 Video mit Boxen in Teamfarben   (optional)
    board.png         Taktiktafel-Schnappschuss
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from .cleanup import stitch_tracks
from .mapper import load_mapper
from .pitch import Pitch
from .render import Board
from .utils import VideoSink, bgr_to_hex, lab_to_bgr, put_label, vivid
from .video import iter_frames

L_WEIGHT = 0.5      # Helligkeit schwächer gewichten (Schatten/Sonne im Panorama)
MIN_TRACK_ROWS = 5  # erst ab so vielen Erkennungen gilt ein Track als verlässlich

ROLE_COLORS = {"referee": (0, 208, 245), "unknown": (150, 150, 150)}  # BGR: Schiri gelb
FALLBACK_TEAM_COLORS = {"A": (40, 40, 220), "B": (220, 120, 30)}


def load_view_mappers(calib: dict) -> dict[int, tuple]:
    """{Linse: (Mapper, Bildausschnitt x0, y0)} – unterstützt altes Einzelformat und Mehrlinsen-Format."""
    if "views" not in calib:
        return {0: (load_mapper(calib), 0, 0)}
    out = {}
    for k, c in calib["views"].items():
        rect = c.get("rect", [0, 0, 0, 0])
        out[int(k)] = (load_mapper(c), rect[0], rect[1])
    return out


def dedupe_views(df: pd.DataFrame, dist_m: float = 1.5) -> pd.DataFrame:
    """Im Überlappungsbereich beider Linsen dieselbe Person nur einmal behalten.

    Von zwei Erkennungen aus verschiedenen Linsen, die näher als dist_m beieinander liegen,
    bleibt die mit der größeren Box (= näher an der Linsenmitte, schärfer).
    """
    if "view" not in df or df.view.nunique() < 2:
        return df
    drop: list[int] = []
    h = df.y2 - df.y1
    for _, g in df.groupby("frame"):
        a, b = g[g.view == 0], g[g.view == 1]
        if not len(a) or not len(b):
            continue
        d = np.linalg.norm(a[["x", "y"]].values[:, None] - b[["x", "y"]].values[None], axis=2)
        for i, j in zip(*np.where(d < dist_m)):
            ia, ib = a.index[i], b.index[j]
            drop.append(ib if h.loc[ia] >= h.loc[ib] else ia)
    print(f"Überlappung: {len(set(drop))} doppelte Erkennungen entfernt")
    return df.drop(index=list(set(drop)))


def project(df: pd.DataFrame, mappers: dict, pitch: Pitch, margin: float = 2.0) -> pd.DataFrame:
    feet = np.c_[(df.x1 + df.x2) / 2, df.y2]
    views = df["view"].values if "view" in df else np.zeros(len(df), int)
    xy = np.full((len(df), 2), np.nan)
    for v, (mapper, ox, oy) in mappers.items():
        sel = views == v
        if sel.any():
            xy[sel] = mapper.to_pitch(feet[sel] - [ox, oy])
    df = df.assign(x=xy[:, 0], y=xy[:, 1])
    inside = df.x.between(-margin, pitch.length + margin) & df.y.between(-margin, pitch.width + margin)
    # Tracks, die überwiegend außerhalb sind (Zuschauer, Bank, Betreuer), ganz entfernen
    share = inside.groupby(df.track_id).mean()
    good = share[share >= 0.6].index
    dropped = df.track_id.nunique() - len(good)
    df = df[df.track_id.isin(good) & inside].copy()
    print(f"Projektion: {dropped} Tracks außerhalb des Feldes verworfen, {df.track_id.nunique()} verbleiben")
    return df


def _features(df: pd.DataFrame) -> np.ndarray:
    return np.c_[df.L * L_WEIGHT, df.a, df.b]


def _outlier_roles(df: pd.DataFrame, per_track: pd.DataFrame, pitch: Pitch) -> dict[int, tuple[str, str]]:
    """Rolle der Farb-Ausreißer bestimmen: gleichfarbige Tracks gruppieren, dann je Gruppe entscheiden.

    Torwart = Gruppe, deren Erkennungen zusammen vor EINEM Tor bleiben.
    Schiedsrichter = Gruppe, die übers Feld läuft. Einzelne kurze Tracks -> "unknown".
    """
    out = per_track[per_track.outlier & (per_track.n >= MIN_TRACK_ROWS)].sort_values("n", ascending=False)
    has_vec = {"vx", "vy"} <= set(out.columns)
    groups: list[dict] = []
    for tid, r in out.iterrows():
        vec = np.array([r.vx, r.vy]) if has_vec else np.array([r.d, 0.0])
        for g in groups:
            if np.linalg.norm(g["vec"] - vec) < 0.25:
                g["ids"].append(int(tid))
                break
        else:
            groups.append(dict(vec=vec, ids=[int(tid)]))
    roles: dict[int, tuple[str, str]] = {}
    for g in groups:
        rows = df[df.track_id.isin(g["ids"])]
        mx, sx = rows.x.mean(), rows.x.std() if len(rows) > 1 else 0.0
        if mx < 25 and sx < 12:
            role = ("A", "goalkeeper")
        elif mx > pitch.length - 25 and sx < 12:
            role = ("B", "goalkeeper")
        else:
            role = ("", "referee")
        for tid in g["ids"]:
            roles[tid] = role
    return roles


def assign_teams(df: pd.DataFrame, pitch: Pitch, fps: float = 5.0) -> tuple[pd.DataFrame, dict]:
    valid = df[(df.color_frac >= 0.3) & df.L.notna()]
    med = valid.groupby("track_id")[["L", "a", "b"]].median()
    cnt = valid.groupby("track_id").size()
    reliable = cnt[cnt >= MIN_TRACK_ROWS].index
    X = _features(med.loc[reliable])
    km = KMeans(n_clusters=2, n_init=10, random_state=0).fit(X, sample_weight=cnt.loc[reliable].values)
    centers = km.cluster_centers_

    # Pro Erkennung: nächstes Teamzentrum; pro Track: Mehrheitsentscheid
    fv = _features(valid)
    dist = np.linalg.norm(fv[:, None, :] - centers[None], axis=2)
    valid = valid.assign(lbl=dist.argmin(1), d=dist.min(1))
    per_track = valid.groupby("track_id").agg(lbl=("lbl", lambda s: s.mode().iloc[0]),
                                              d=("d", "median"), n=("lbl", "size"))
    # Farb-Ausreißer = Kandidaten für Torwart / Schiedsrichter
    typical = per_track.loc[per_track.n >= MIN_TRACK_ROWS, "d"].median()
    thr = max(2.5 * typical, 12.0)
    per_track["outlier"] = per_track.d > thr

    # Zusätzlich: "kräftige Farbe" je Track (Anteil gesättigter Pixel als Vektor in Farbtonrichtung).
    # Ein türkiser Schiri unter lauter Weißen/Schwarzen fällt hier klar auf, auch wenn sein Median weißlich ist.
    if "sat" in valid:
        h = np.radians(valid.hue.fillna(0))
        vv = valid.assign(vx=valid.sat * np.cos(h), vy=valid.sat * np.sin(h))
        vt = vv.groupby("track_id")[["vx", "vy"]].mean()
        per_track = per_track.join(vt)
        rel = per_track[per_track.n >= MIN_TRACK_ROWS]
        vivid_out = pd.Series(False, index=per_track.index)
        for k in (0, 1):
            members = rel[rel.lbl == k]
            if len(members) < 3:
                continue
            c = members[["vx", "vy"]].median()
            dist_v = np.hypot(per_track.vx - c.vx, per_track.vy - c.vy)
            spread = 1.4826 * np.median(np.hypot(members.vx - c.vx, members.vy - c.vy))
            vivid_out |= (per_track.lbl == k) & (dist_v > max(0.25, 3 * spread))
        per_track["vivid_outlier"] = vivid_out
        per_track["outlier"] |= vivid_out
        print(f"Farb-Ausreißer (Schiri/Torwart-Kandidaten): {int(per_track.outlier.sum())} Tracks, "
              f"davon {int(vivid_out.sum())} über kräftige Farbe")

    # Spielrichtung: auf welcher Seite steht Team 0 im Mittel?
    pos = df.groupby("track_id")[["x", "y"]].agg(["mean", "std"])
    lbl_rows = df.track_id.map(per_track.lbl)
    is_out = df.track_id.map(per_track.outlier).fillna(True).astype(bool)
    team_x = {k: df.x[(lbl_rows == k) & ~is_out].mean() for k in (0, 1)}
    left_team = 0 if team_x[0] < team_x[1] else 1

    # Teams so benennen, dass A die linke Hälfte verteidigt (beim Anpfiff)
    names = {left_team: "A", 1 - left_team: "B"}
    group_role = _outlier_roles(df, per_track, pitch)
    labels: dict[int, dict] = {}
    for tid in df.track_id.unique():
        tid = int(tid)
        if tid not in per_track.index:
            labels[tid] = dict(team="", role="unknown")
            continue
        row = per_track.loc[tid]
        team, role = names[int(row.lbl)], "player"
        if row.outlier:
            team, role = group_role.get(tid, ("", "unknown"))
        labels[tid] = dict(team=team, role=role)

    df = df.assign(team=df.track_id.map(lambda t: labels[int(t)]["team"]),
                   role=df.track_id.map(lambda t: labels[int(t)]["role"]))

    # Feldspieler: Team gleitend über ~2 s je Track entscheiden (fängt ID-Tausch im Zweikampf ab)
    row_lbl = pd.Series(np.nan, index=df.index)
    row_lbl.loc[valid.index.intersection(df.index)] = valid.lbl
    track_lbl = df.track_id.map(per_track.lbl)
    row_lbl = row_lbl.fillna(track_lbl).astype(float)
    order = df.sort_values(["track_id", "frame"]).index
    win = max(3, int(round(2 * fps)) | 1)
    smooth_lbl = row_lbl.loc[order].groupby(df.track_id.loc[order]).transform(
        lambda s: s.rolling(win, center=True, min_periods=1).mean())
    players = (df.role == "player") & smooth_lbl.reindex(df.index).notna()
    flip = smooth_lbl.reindex(df.index)[players].round().astype(int)
    df.loc[players, "team"] = flip.map(names)
    changed = int((df.loc[players, "team"] != df.loc[players].track_id.map(lambda t: labels[int(t)]["team"])).sum())
    print(f"Team gleitend korrigiert: {changed} von {int(players.sum())} Erkennungen")

    colors = {names[k]: vivid(lab_to_bgr([centers[k][0] / L_WEIGHT, centers[k][1], centers[k][2]])) for k in (0, 1)}
    # Wenn die Trikotfarben zu ähnlich wirken, Ersatzfarben für die Darstellung nehmen
    if np.linalg.norm(np.subtract(colors["A"], colors["B"])) < 80:
        colors = dict(FALLBACK_TEAM_COLORS)
    info = dict(
        team_colors={k: bgr_to_hex(v) for k, v in colors.items()},
        jersey_lab={names[k]: [round(float(centers[k][0] / L_WEIGHT), 1), round(float(centers[k][1]), 1),
                               round(float(centers[k][2]), 1)] for k in (0, 1)},
        outlier_threshold=round(float(thr), 1),
        tracks={str(k): v for k, v in sorted(labels.items())},
    )
    counts = pd.Series([f"{v['team'] or '-'}/{v['role']}" for v in labels.values()]).value_counts()
    print("Teamzuordnung (Tracks):", {k: int(v) for k, v in counts.items()})
    return df, info


def smooth(df: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    df = df.sort_values(["track_id", "frame"]).copy()
    for c in ("x", "y"):
        df[c] = df.groupby("track_id")[c].transform(
            lambda s: s.rolling(window, center=True, min_periods=1).mean())
    return df


def display_color(team: str, role: str, team_colors: dict) -> tuple[int, int, int]:
    if role in ROLE_COLORS:
        return ROLE_COLORS[role]
    hexc = team_colors.get(team)
    if not hexc:
        return ROLE_COLORS["unknown"]
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return b, g, r


def crops_sheet(run_dir: Path, info: dict, per_row: int = 20) -> np.ndarray | None:
    groups: dict[str, list[np.ndarray]] = {}
    for tid, lab in info["tracks"].items():
        img = cv2.imread(str(run_dir / "crops" / f"{tid}.jpg"))
        if img is None:
            continue
        key = f"{lab['team'] or '-'} {lab['role']}"
        cv2.putText(img, tid, (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        groups.setdefault(key, []).append(cv2.resize(img, (48, 96)))
    rows = []
    for key in sorted(groups):
        imgs = groups[key]
        for i in range(0, len(imgs), per_row):
            chunk = imgs[i:i + per_row] + [np.zeros((96, 48, 3), np.uint8)] * (per_row - len(imgs[i:i + per_row]))
            line = np.hstack(chunk)
            head = np.zeros((22, line.shape[1], 3), np.uint8)
            if i == 0:
                cv2.putText(head, f"{key}  ({len(imgs)} Tracks)", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (255, 255, 255), 1)
            rows.append(np.vstack([head, line]))
    return np.vstack(rows) if rows else None


def board_snapshot(df: pd.DataFrame, pitch: Pitch, team_colors: dict, frame: int) -> np.ndarray:
    b = Board(pitch, px_per_m=10)
    img = b.blank()
    f = df[df.frame == frame]
    cols = [display_color(t, r, team_colors) for t, r in zip(f.team, f.role)]
    shapes = ["s" if r == "goalkeeper" else "o" for r in f.role]
    b.draw_players(img, f[["x", "y"]].values, cols, labels=f.track_id.astype(str).tolist(), shapes=shapes)
    t = f.time_s.iloc[0] if len(f) else 0
    cv2.putText(img, f"t = {int(t // 60):02d}:{t % 60:04.1f}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                (255, 255, 255), 2, cv2.LINE_AA)
    return img


def teams_video(run_dir: Path, meta: dict, raw: pd.DataFrame, labels: dict, team_colors: dict) -> None:
    sink = VideoSink(run_dir / "teams_preview.mp4", meta["fps"], (meta["width"], meta["height"]))
    by_frame = {k: g for k, g in raw.groupby("frame")}
    for i, _, t, frame in iter_frames(meta["video"], meta["fps"], meta["start"], meta["duration"]):
        g = by_frame.get(i)
        if g is not None:
            for r in g.itertuples():
                lab = labels.get(str(int(r.track_id)))
                if lab is None:
                    continue  # außerhalb des Feldes
                col = display_color(lab["team"], lab["role"], team_colors)
                p1, p2 = (int(r.x1), int(r.y1)), (int(r.x2), int(r.y2))
                cv2.rectangle(frame, p1, p2, col, 3)
                tag = {"goalkeeper": "TW", "referee": "SR"}.get(lab["role"], lab["team"])
                put_label(frame, f"{tag}{int(r.track_id)}", (p1[0], p1[1] - 4), col)
        sink.write(frame)
    sink.close()


def run(run_dir: str, preview: bool = True, snapshot_time: float | None = None) -> Path:
    out = Path(run_dir)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    calib = json.loads((out / "calibration.json").read_text(encoding="utf-8"))
    pitch = Pitch(calib["pitch"]["length"], calib["pitch"]["width"])
    mappers = load_view_mappers(calib)
    raw = pd.read_csv(out / "detections.csv")

    df = project(raw, mappers, pitch)
    df = dedupe_views(df)
    df, info = assign_teams(df, pitch, meta["fps"])
    n_before = df.track_id.nunique()
    df, joins = stitch_tracks(df, meta["fps"])
    print(f"Tracks zusammengefügt: {joins} Verbindungen, {n_before} -> {df.track_id.nunique()} Track-IDs")
    df = smooth(df)
    df["time_s"] = df.time_s.round(2)
    cols = ["frame", "time_s", "track_id", "team", "role", "x", "y"]
    df = df.sort_values(["frame", "track_id"])
    df[cols].round({"x": 2, "y": 2}).to_csv(out / "tracks.csv", index=False)
    info["pitch"] = calib["pitch"]
    info["fps"] = meta["fps"]
    (out / "teams.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")

    sheet = crops_sheet(out, info)
    if sheet is not None:
        cv2.imwrite(str(out / "teams_crops.jpg"), sheet)
    if snapshot_time is None:
        snap_frame = int(df.frame.median())
    else:
        snap_frame = int(round((snapshot_time - meta["start"]) * meta["fps"]))
    cv2.imwrite(str(out / "board.png"), board_snapshot(df, pitch, info["team_colors"], snap_frame))
    if preview:
        print("Erzeuge teams_preview.mp4 ...")
        teams_video(out, meta, raw, info["tracks"], info["team_colors"])
    print(f"Fertig -> {out / 'tracks.csv'}")
    return out
