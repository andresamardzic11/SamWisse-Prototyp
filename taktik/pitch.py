"""Spielfeld-Geometrie in Metern.

Koordinatensystem der Draufsicht:
    x: 0 .. length  (von linker zu rechter Torlinie, so wie die Kamera das Feld sieht)
    y: 0 .. width   (von der Seitenlinie WEIT WEG von der Kamera (oben im Bild)
                     zur Seitenlinie NAHE an der Kamera (unten im Bild))
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# Feste Maße nach FIFA-Regeln (unabhängig von der Feldgröße)
PENALTY_DEPTH = 16.5
PENALTY_HALF_WIDTH = 20.16
GOAL_AREA_DEPTH = 5.5
GOAL_AREA_HALF_WIDTH = 9.16
PENALTY_SPOT = 11.0
CIRCLE_R = 9.15
GOAL_HALF_WIDTH = 3.66


@dataclass(frozen=True)
class Pitch:
    length: float = 105.0
    width: float = 68.0

    @property
    def cy(self) -> float:
        return self.width / 2

    def keypoints(self) -> list[tuple[str, float, float]]:
        """Benannte, gut erkennbare Punkte für die Kalibrierung (Name, x, y)."""
        L, W, cy = self.length, self.width, self.cy
        d = float(np.sqrt(CIRCLE_R**2 - (PENALTY_DEPTH - PENALTY_SPOT) ** 2))
        pts = [
            ("Ecke oben links", 0, 0),
            ("Mittellinie oben (Seitenlinie)", L / 2, 0),
            ("Ecke oben rechts", L, 0),
            ("Ecke unten links", 0, W),
            ("Mittellinie unten (Seitenlinie)", L / 2, W),
            ("Ecke unten rechts", L, W),
            ("Anstoßpunkt", L / 2, cy),
            ("Mittelkreis oben (auf Mittellinie)", L / 2, cy - CIRCLE_R),
            ("Mittelkreis unten (auf Mittellinie)", L / 2, cy + CIRCLE_R),
            ("Mittelkreis links (äußerster Punkt)", L / 2 - CIRCLE_R, cy),
            ("Mittelkreis rechts (äußerster Punkt)", L / 2 + CIRCLE_R, cy),
        ]
        for side, x0, sgn in (("links", 0.0, 1), ("rechts", L, -1)):
            px = x0 + sgn * PENALTY_DEPTH
            gx = x0 + sgn * GOAL_AREA_DEPTH
            pts += [
                (f"Strafraum {side}: Torlinie oben", x0, cy - PENALTY_HALF_WIDTH),
                (f"Strafraum {side}: Ecke oben", px, cy - PENALTY_HALF_WIDTH),
                (f"Strafraum {side}: Ecke unten", px, cy + PENALTY_HALF_WIDTH),
                (f"Strafraum {side}: Torlinie unten", x0, cy + PENALTY_HALF_WIDTH),
                (f"Torraum {side}: Torlinie oben", x0, cy - GOAL_AREA_HALF_WIDTH),
                (f"Torraum {side}: Ecke oben", gx, cy - GOAL_AREA_HALF_WIDTH),
                (f"Torraum {side}: Ecke unten", gx, cy + GOAL_AREA_HALF_WIDTH),
                (f"Torraum {side}: Torlinie unten", x0, cy + GOAL_AREA_HALF_WIDTH),
                (f"Elfmeterpunkt {side}", x0 + sgn * PENALTY_SPOT, cy),
                (f"Strafraum-Bogen {side}: oben", px, cy - d),
                (f"Strafraum-Bogen {side}: unten", px, cy + d),
            ]
        return [(n, float(x), float(y)) for n, x, y in pts]

    def lines(self, arc_steps: int = 48) -> list[np.ndarray]:
        """Alle Feldlinien als Polylinien (Liste von Nx2-Arrays in Metern)."""
        L, W, cy = self.length, self.width, self.cy
        segs: list[np.ndarray] = [
            np.array([[0, 0], [L, 0], [L, W], [0, W], [0, 0]], float),
            np.array([[L / 2, 0], [L / 2, W]], float),
        ]
        t = np.linspace(0, 2 * np.pi, arc_steps * 2)
        segs.append(np.c_[L / 2 + CIRCLE_R * np.cos(t), cy + CIRCLE_R * np.sin(t)])
        a = float(np.arccos((PENALTY_DEPTH - PENALTY_SPOT) / CIRCLE_R))
        for x0, sgn in ((0.0, 1), (L, -1)):
            px, gx = x0 + sgn * PENALTY_DEPTH, x0 + sgn * GOAL_AREA_DEPTH
            segs.append(np.array([[x0, cy - PENALTY_HALF_WIDTH], [px, cy - PENALTY_HALF_WIDTH],
                                  [px, cy + PENALTY_HALF_WIDTH], [x0, cy + PENALTY_HALF_WIDTH]]))
            segs.append(np.array([[x0, cy - GOAL_AREA_HALF_WIDTH], [gx, cy - GOAL_AREA_HALF_WIDTH],
                                  [gx, cy + GOAL_AREA_HALF_WIDTH], [x0, cy + GOAL_AREA_HALF_WIDTH]]))
            ang = np.linspace(-a, a, arc_steps)
            sx = x0 + sgn * PENALTY_SPOT
            segs.append(np.c_[sx + sgn * CIRCLE_R * np.cos(ang), cy + CIRCLE_R * np.sin(ang)])
        return segs
