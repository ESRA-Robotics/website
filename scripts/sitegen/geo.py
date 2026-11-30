"""
Map projection shared by the map builder and the page generator.

Both sides must project with exactly the same parameters, otherwise the club
pins land in the wrong place on the dots. The parameters are therefore stored
in content/europe-map.json by build-map.py, and the page generator reads them
back from there rather than keeping its own copy.

The projection is Lambert azimuthal equal-area on a sphere, the same family as
EPSG:3035, which the EU uses for pan-European maps. It keeps areas honest, so
Scandinavia does not balloon the way it does on a Mercator map.
"""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0


def laea(lon: float, lat: float, lon0: float, lat0: float) -> tuple[float, float]:
    """Project a longitude and latitude in degrees to x and y in kilometres."""
    lam, phi = math.radians(lon), math.radians(lat)
    lam0, phi0 = math.radians(lon0), math.radians(lat0)
    denom = 1 + math.sin(phi0) * math.sin(phi) + math.cos(phi0) * math.cos(phi) * math.cos(lam - lam0)
    k = math.sqrt(2 / denom)
    x = EARTH_RADIUS_KM * k * math.cos(phi) * math.sin(lam - lam0)
    y = EARTH_RADIUS_KM * k * (
        math.cos(phi0) * math.sin(phi) - math.sin(phi0) * math.cos(phi) * math.cos(lam - lam0)
    )
    return x, y


def laea_inverse(x: float, y: float, lon0: float, lat0: float) -> tuple[float, float]:
    """Back from kilometres to longitude and latitude in degrees."""
    rho = math.hypot(x, y)
    if rho == 0:
        return lon0, lat0
    c = 2 * math.asin(min(1.0, rho / (2 * EARTH_RADIUS_KM)))
    phi0, lam0 = math.radians(lat0), math.radians(lon0)
    phi = math.asin(math.cos(c) * math.sin(phi0) + y * math.sin(c) * math.cos(phi0) / rho)
    lam = lam0 + math.atan2(
        x * math.sin(c), rho * math.cos(phi0) * math.cos(c) - y * math.sin(phi0) * math.sin(c)
    )
    return math.degrees(lam), math.degrees(phi)


class MapFrame:
    """Turns longitude and latitude into SVG coordinates for one fixed frame."""

    def __init__(self, spec: dict):
        self.lon0 = spec["projection"]["lon0"]
        self.lat0 = spec["projection"]["lat0"]
        w = spec["window"]
        self.xmin, self.xmax, self.ymin, self.ymax = w["xmin"], w["xmax"], w["ymin"], w["ymax"]
        self.width, self.height = spec["viewBox"][2], spec["viewBox"][3]

    def to_svg(self, lon: float, lat: float) -> tuple[float, float]:
        x, y = laea(lon, lat, self.lon0, self.lat0)
        u = (x - self.xmin) / (self.xmax - self.xmin) * self.width
        v = (self.ymax - y) / (self.ymax - self.ymin) * self.height
        return u, v

    def to_percent(self, lon: float, lat: float) -> tuple[float, float]:
        """Position as a percentage of the map box, for HTML pins laid over it."""
        u, v = self.to_svg(lon, lat)
        return u / self.width * 100, v / self.height * 100
