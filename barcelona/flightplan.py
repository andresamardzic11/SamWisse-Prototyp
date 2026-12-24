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
AVENUE = np.array([diag(s + (3.0 if o > 0 else 0), o) for s in np.arange(438.0, 800.0, 12.0) for o in (-9.0, 9.0)])      # trees full of fairy lights on the way to the tower (plaza.py)

# Gran Via behind Placa de les Glories, where the motorway runs in a trench: s = metres along its axis (north-east), o = metres to the left.  Axis, width and the
# streets that cross it on bridges come from the map; the trench is deeper than the real one
GO, _g = np.array([1040.0, 1117.0]), np.radians(44.86)
GU = np.array([np.cos(_g), np.sin(_g)]); GN = np.array([-GU[1], GU[0]]); GV_ANGLE = float(_g)
TRENCH = (0.0, 1160.0, 11.0)                                                  # begin, end, half the width of the opening
BRIDGES = ((251.0, 5.0), (515.0, 9.0), (782.0, 7.0), (919.0, 9.0))            # Rambla del Poblenou, Carrer de Bilbao, Carrer d'Espronceda, Carrer de Bac de Roda: place, half the width

ROOFS = ((4, -79), (-52, -33), (-82, -136), (83, -48), (-74, -130))          # large flat roofs beside its begin that the camera skims over (trench.py puts machines and solar panels on them)


def gran(s, o):
    return GO + np.multiply.outer(s, GU) + np.multiply.outer(o, GN)


def to_gran(p):
    d = np.asarray(p) - GO
    return d @ GU, d @ GN


def trench_holes():
    """the openings in the ground: the trench without the bridges"""
    import shapely
    e = [TRENCH[0]] + [x for c, w in BRIDGES for x in (c - w, c + w)] + [TRENCH[1]]; w = TRENCH[2]; return [shapely.Polygon([gran(a, -w), gran(b, -w), gran(b, w), gran(a, w)]) for a, b in zip(e[::2], e[1::2])]

PLAN_LINE = [tuple(uv(-2350, 0)), tuple(uv(-330, 0)), tuple(uv(0, 0)), tuple(uv(560, -2)),
             (-160, 972), tuple(POND), tuple(SF), (-240, 915), (-76, 720), tuple(diag(90, 0)), tuple(diag(470, 0)), (812, 754), tuple(GLORIES), tuple(gran(-40, -40)), tuple(gran(60, 0)), tuple(gran(1120, 0))]
