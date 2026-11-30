#!/usr/bin/env python3
"""
Draw the dotted map of Europe used on the member clubs page.

    python3 scripts/build-map.py

Writes content/europe-map.json: the dot grid as compact SVG path data, plus the
projection and frame that the page generator needs to place club pins on it.
You only need to run this when the map itself should change. Adding or moving
clubs does not need it.

The country outlines come from Natural Earth (public domain,
https://www.naturalearthdata.com), downloaded once into scripts/.cache/, which
is gitignored. Visitors never fetch any of it: the finished map is plain SVG
committed to this repository, so the page makes no request to any map service.
That matters, because a tile service would send every visitor's IP address to a
third party and make the privacy notice untrue.

Style follows the dotted map already on the home page: squarish dots, a few
sizes, a sprinkle of loose dots in the sea, Iceland and Turkey included, North
Africa left out, Russia cut off by the frame.
"""

from __future__ import annotations

import json
import math
import random
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sitegen.geo import laea, laea_inverse  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "scripts" / ".cache" / "ne_50m_admin_0_countries.geojson"
SOURCE = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    "master/geojson/ne_50m_admin_0_countries.geojson"
)
OUT = ROOT / "content" / "europe-map.json"

# Centre of the projection: roughly the middle of the frame.
LON0, LAT0 = 12.0, 54.0

# Points that must fit inside the frame. Iceland in the north-west, the North
# Cape, the Turkish border in the south-east, Crete and southern Spain.
FRAME_POINTS = [
    (-24.5, 65.0), (-22.0, 63.4), (-10.5, 52.0), (-9.5, 38.7), (-6.0, 36.0),
    (25.8, 71.2), (31.0, 70.0), (44.8, 39.5), (36.0, 36.2), (25.0, 34.8),
    (14.0, 36.5), (40.0, 47.0),
]
MARGIN = 0.02            # fraction of the frame kept free around the edges
VIEW_WIDTH = 1000        # SVG user units across
DOTS_ACROSS = 72         # grid density; the home page map has roughly this many

# Natural Earth files Turkey and Cyprus under Asia. They belong on this map.
EXTRA_COUNTRIES = {"Turkey", "Cyprus"}

# Russia would otherwise fill the whole top-right corner. The home page map
# stops it at roughly this meridian, so this one does too.
RUSSIA_EAST_LIMIT = 33.0


def load_countries() -> list[dict]:
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading Natural Earth outlines to {CACHE.relative_to(ROOT)}")
        urllib.request.urlretrieve(SOURCE, CACHE)
    features = json.loads(CACHE.read_text())["features"]
    return [
        f for f in features
        if f["properties"].get("CONTINENT") == "Europe"
        or f["properties"].get("NAME") in EXTRA_COUNTRIES
    ]


def polygons(feature: dict):
    geom = feature["geometry"]
    if geom["type"] == "Polygon":
        yield geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        yield from geom["coordinates"]


def inside(px: float, py: float, rings: list[list[tuple[float, float]]]) -> bool:
    """Even-odd ray casting across every ring, so holes come out right."""
    hit = False
    for ring in rings:
        n = len(ring)
        j = n - 1
        for i in range(n):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
    return hit


def main() -> None:
    # Frame, in projected kilometres.
    xs, ys = zip(*(laea(lon, lat, LON0, LAT0) for lon, lat in FRAME_POINTS))
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    dx, dy = (xmax - xmin) * MARGIN, (ymax - ymin) * MARGIN
    xmin, xmax, ymin, ymax = xmin - dx, xmax + dx, ymin - dy, ymax + dy

    width = VIEW_WIDTH
    height = round(width * (ymax - ymin) / (xmax - xmin))
    to_u = lambda x: (x - xmin) / (xmax - xmin) * width        # noqa: E731
    to_v = lambda y: (ymax - y) / (ymax - ymin) * height        # noqa: E731

    # Project every land polygon once, keeping its bounding box for a quick
    # rejection test before the expensive point-in-polygon check.
    shapes = []
    for feature in load_countries():
        name = feature["properties"].get("NAME")
        for poly in polygons(feature):
            rings = [[laea(lon, lat, LON0, LAT0) for lon, lat in ring] for ring in poly]
            outer = rings[0]
            bx = [p[0] for p in outer]
            by = [p[1] for p in outer]
            if max(bx) < xmin or min(bx) > xmax or max(by) < ymin or min(by) > ymax:
                continue
            shapes.append(((min(bx), max(bx), min(by), max(by)), rings, name))

    step = (xmax - xmin) / DOTS_ACROSS
    rng = random.Random(1907)  # fixed seed: the map must not change between runs
    sizes = {"s": [], "m": [], "l": []}
    land = set()

    gy = ymax - step / 2
    row = 0
    while gy > ymin:
        gx = xmin + step / 2
        col = 0
        while gx < xmax:
            for (bx0, bx1, by0, by1), rings, name in shapes:
                if bx0 <= gx <= bx1 and by0 <= gy <= by1 and inside(gx, gy, rings):
                    if name == "Russia" and laea_inverse(gx, gy, LON0, LAT0)[0] > RUSSIA_EAST_LIMIT:
                        break
                    # Mostly medium dots, some smaller and larger, like the
                    # halftone texture of the home page map.
                    r = rng.random()
                    key = "s" if r < 0.12 else ("l" if r > 0.88 else "m")
                    sizes[key].append((to_u(gx), to_v(gy)))
                    land.add((row, col))
                    break
            gx += step
            col += 1
        gy -= step
        row += 1

    # A sparse scatter of loose dots in the sea, away from the coast.
    noise = []
    rows, cols = row, col
    for _ in range(400):
        if len(noise) >= 38:
            break
        r, c = rng.randrange(rows), rng.randrange(cols)
        if any((r + a, c + b) in land for a in (-1, 0, 1) for b in (-1, 0, 1)):
            continue
        u = (c + 0.5 + rng.uniform(-0.3, 0.3)) * width / cols
        v = (r + 0.5 + rng.uniform(-0.3, 0.3)) * height / rows
        noise.append((u, v))

    def path(points) -> str:
        # Zero-length segments with square line caps draw one square each,
        # which keeps several thousand dots down to a few tens of kilobytes.
        return "".join(f"M{u:.1f} {v:.1f}h0" for u, v in points)

    unit = width / DOTS_ACROSS
    spec = {
        "about": "Generated by scripts/build-map.py from Natural Earth (public domain). Do not edit by hand.",
        "projection": {"type": "laea", "lon0": LON0, "lat0": LAT0},
        "window": {"xmin": xmin, "xmax": xmax, "ymin": ymin, "ymax": ymax},
        "viewBox": [0, 0, width, height],
        "dotStroke": {"s": round(unit * 0.48, 2), "m": round(unit * 0.6, 2), "l": round(unit * 0.68, 2)},
        "dots": {k: path(v) for k, v in sizes.items()},
        "noise": path(noise),
        "noiseStroke": round(unit * 0.22, 2),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(spec, separators=(",", ":")))
    total = sum(len(v) for v in sizes.values())
    print(f"wrote {OUT.relative_to(ROOT)}: {total} land dots, {len(noise)} sea dots, "
          f"viewBox {width}x{height}, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
