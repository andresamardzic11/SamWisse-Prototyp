"""Ground elevation. The flight corridor is kept perfectly level (z = 0); the city climbs towards Collserola and Montjuic."""
import numpy as np, os
from scipy.ndimage import map_coordinates

_t = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'terrain.npz'))
_x, _y, _z = _t['x'], _t['y'], _t['z']
STEP = float(_x[1] - _x[0])
_a = np.maximum(_z - 40.0, 0.0)
_e = _a * _a / (_a + 15.0)


def zeff(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); s = x.shape
    r = map_coordinates(_e, [(y.ravel() - _y[0]) / STEP, (x.ravel() - _x[0]) / STEP], order=1, mode='nearest')
    return r.reshape(s) if s else float(r[0])


def grid_xyz():
    gx, gy = np.meshgrid(_x, _y); return gx, gy, _e
