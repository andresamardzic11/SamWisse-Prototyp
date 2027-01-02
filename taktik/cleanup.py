"""Abgerissene Tracks auf dem Spielfeld wieder zusammenfügen.

Idee und Regeln übernommen aus pitch-replay (extract/cleanup.py, MIT-Lizenz,
Copyright (c) 2026 Sujar Henry, https://github.com/Sujar-Henry/pitch-replay):
Ein Track-Stück wird an ein früher endendes Stück angehängt, wenn
  - beide dieselbe Rolle haben (hier: Team + Rolle),
  - die Lücke höchstens max_gap_s lang ist und sich die Stücke zeitlich nicht überlappen,
  - die nötige Geschwindigkeit über die Lücke höchstens max_speed m/s beträgt.
Gibt es mehrere Kandidaten, gewinnt der räumlich nächste.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def stitch_tracks(df: pd.DataFrame, fps: float, max_gap_s: float = 1.5,
                  max_speed: float = 9.0) -> tuple[pd.DataFrame, int]:
    """df braucht frame, track_id, x, y, team, role. Rückgabe: (df mit neuen IDs, Anzahl Verbindungen)."""
    if df.empty:
        return df, 0
    team = df["team"].where(df["team"].notna(), "")
    label = (team + "/" + df["role"].astype(str)).groupby(df.track_id).agg(lambda s: s.mode().iloc[0])
    pieces = []
    for tid, g in df.groupby("track_id"):
        g = g.sort_values("frame")
        pieces.append((int(g.frame.iloc[0]), int(tid), g.iloc[0], g.iloc[-1]))
    pieces.sort()
    ends: dict[int, pd.Series] = {}
    remap: dict[int, int] = {}
    joins = 0
    for start, tid, first, last in pieces:
        best = None
        for target, end in ends.items():
            gap = (start - end.frame) / fps
            if not 0 < gap <= max_gap_s:
                continue
            if label[tid] != label[target] or label[tid].endswith("unknown"):
                continue
            dist = float(np.hypot(first.x - end.x, first.y - end.y))
            if dist / gap <= max_speed and (best is None or dist < best[0]):
                best = (dist, target)
        target = best[1] if best else tid
        joins += best is not None
        remap[tid] = target
        ends[target] = last
    out = df.copy()
    out["track_id"] = out.track_id.map(remap).astype(int)
    return out, joins
