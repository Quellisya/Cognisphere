"""R07 protection for the new D1 freshwater corridor only.

The atlas is shared with the renderer. A conservative all-seed envelope
protects the wet width, our allowed rerouting, terrain mesh and square lot
footprint. This is intentionally not a general guarantee of dry legacy
coastline, and never changes an existing plot or generates a learning record.
"""
from __future__ import annotations

import json
from math import hypot
from pathlib import Path

ATLAS = json.loads(Path(__file__).with_name("hydrology_atlas.json").read_text("utf-8"))
VERSION = ATLAS["version"]
PROTECTION = ATLAS["protection"]
FIRST = PROTECTION["firstCity"]
HALF = PROTECTION["plotHalfSize"]
# Bounded seed translation can be diagonal; a square lot's farthest corner
# is its diagonal. Clearance covers renderer's permitted reroute and apron.
MARGIN = hypot(PROTECTION["seedShift"], PROTECTION["seedShift"]) + hypot(HALF, HALF) + PROTECTION["clearance"]


def family(body):
    recipe = (body or {}).get("environmentRecipe")
    if not isinstance(recipe, dict) or recipe.get("version") != VERSION:
        return None
    return ATLAS["families"].get(recipe.get("visualType"))


def _first_city(x, z):
    # The entire footprint, not just its centre, fits the unchanged apron.
    return FIRST["minX"] < x - HALF and x + HALF < FIRST["maxX"] and FIRST["minZ"] < z - HALF and z + HALF < FIRST["maxZ"]


def _segment_distance(x, z, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    square = dx * dx + dz * dz
    t = min(1.0, max(0.0, ((x-a[0])*dx + (z-a[1])*dz) / square)) if square else 0.0
    return hypot(x-a[0]-dx*t, z-a[1]-dz*t)


def conflicts(body, x, z):
    """Whether a *new* placement enters the conservative new-water corridor."""
    atlas = family(body)
    if not atlas or _first_city(x, z):
        return False
    for flow in atlas["flows"]:
        for a, b in zip(flow["nodes"], flow["nodes"][1:]):
            if _segment_distance(x, z, a, b) <= max(a[3], b[3]) + MARGIN:
                return True
    for basin in atlas["basins"]:
        # Bounding circle conservatively covers the rotated chart footprint.
        if hypot(x-basin["x"], z-basin["z"]) <= max(basin["rx"], basin["rz"]) + MARGIN:
            return True
    return False
