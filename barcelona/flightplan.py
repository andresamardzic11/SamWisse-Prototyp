"""Geometry of the flight corridor, shared by every module.

(u, v) frame: origin = centre of the Arc de Triomf, u = up the boulevard (north-west), v = to the right (north-east).
"""
import numpy as np

ARC = np.array([221.2, -550.7])
_a = np.radians(134.7)
U = np.array([np.cos(_a), np.sin(_a)])
V = np.array([np.sin(_a), -np.cos(_a)])


def uv(u, v):
    return ARC + np.multiply.outer(u, U) + np.multiply.outer(v, V)


def to_uv(p):
    d = np.asarray(p) - ARC
    return d @ U, d @ V


# Sagrada Familia: crossing (centre of the Jesus tower) and the axis of the nave (towards the Glory facade, SE)
SF = np.array([-305.5, 843.5])
SF_ANGLE = np.radians(-45.3)        # direction apse -> Glory facade
POND = np.array([-212.0, 930.0])

# rough 2D line of the flight, used to choose the level of detail around it
# Avinguda Diagonal: s = metres along the avenue (east-north-east), o = metres to the left of its axis
DA, DU = np.array([40., 588.]), np.array([.94823, .31758])
DV = np.array([-DU[1], DU[0]])


def diag(s, o):
    return DA + np.multiply.outer(s, DU) + np.multiply.outer(o, DV)


def to_diag(p):
    d = np.asarray(p) - DA
    return d @ DU, d @ DV


GLORIES = np.array([968.4, 835.2])

PLAN_LINE = [tuple(uv(-2350, 0)), tuple(uv(-330, 0)), tuple(uv(0, 0)), tuple(uv(560, -2)),
             (-160, 972), tuple(POND), tuple(SF), (-240, 915), (-76, 720), tuple(diag(90, 0)), tuple(diag(470, 0)), (812, 754), tuple(GLORIES), (1122, 828)]
