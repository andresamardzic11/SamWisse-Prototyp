"""Local metric projection used everywhere: x = east, y = north, z = up (metres)."""
import math
import numpy as np

LAT0, LON0 = 41.3960, 2.1780
_p = math.radians(LAT0)
M_LAT = 111132.954 - 559.822 * math.cos(2 * _p) + 1.175 * math.cos(4 * _p)
M_LON = 111412.84 * math.cos(_p) - 93.5 * math.cos(3 * _p) + 0.118 * math.cos(5 * _p)


def ll2xy(lon, lat):
    return (np.asarray(lon, float) - LON0) * M_LON, (np.asarray(lat, float) - LAT0) * M_LAT


def P(lat, lon):
    """(lat, lon) in Google-Maps order -> np.array([x, y])"""
    x, y = ll2xy(lon, lat)
    return np.array([float(x), float(y)])


def xy2ll(x, y):
    return x / M_LON + LON0, y / M_LAT + LAT0
