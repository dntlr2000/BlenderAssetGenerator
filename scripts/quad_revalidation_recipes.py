"""Data-only experimental hypotheses; native/visual validation may reject these recipes.

The v004 hypotheses are retained for reproduction, not advertised as accepted assets.
Actual v005 replacement data and their authorship scripts live in the immutable run evidence.
"""

from __future__ import annotations

import math

from quad_reference_recipes import _finish


def _interpolate(value, knots):
    """Interpolate explicit section controls without periodic waves or hidden subdivisions."""
    for (a, va), (b, vb) in zip(knots, knots[1:], strict=False):
        if value <= b:
            return va + (vb - va) * max(0.0, (value - a) / (b - a))
    return knots[-1][1]


def _section_surface(stations, transverse, vertical, position):
    """Join longitudinal section strips and shared structured caps as one closed quad shell."""
    grids = (stations, transverse, vertical)
    counts = [len(g) - 1 for g in grids]
    vertices, faces, indices = [], [], {}
    for axis in range(3):
        axes = [i for i in range(3) if i != axis]
        for side in (0, counts[axis]):
            for i in range(counts[axes[0]]):
                for j in range(counts[axes[1]]):
                    face = []
                    for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        key = [0, 0, 0]
                        key[axis], key[axes[0]], key[axes[1]] = side, u, v
                        key = tuple(key)
                        if key not in indices:
                            indices[key] = len(vertices)
                            vertices.append(list(position(*(grids[k][key[k]] for k in range(3)))))
                        face.append(indices[key])
                    if (axis == 1 and side != 0) or (axis != 1 and side == 0):
                        face.reverse()
                    faces.append(face)
    return _finish(vertices, faces)


def wood(parameters):
    """Author a thick worn beam with nonuniform sections and deep connected end/top fractures."""
    length = parameters.get("length", 1.55)
    width = parameters.get("width", 0.47)
    height = parameters.get("height", 0.40)
    split = parameters.get("split_depth", 0.095)
    stations = [
        -1.0,
        -0.97,
        -0.90,
        -0.76,
        -0.58,
        -0.40,
        -0.20,
        0.0,
        0.20,
        0.40,
        0.60,
        0.78,
        0.9,
        0.97,
        1.0,
    ]
    across = [
        -1.0,
        -0.92,
        -0.75,
        -0.55,
        -0.40,
        -0.32,
        -0.26,
        -0.20,
        -0.12,
        0.08,
        0.30,
        0.50,
        0.68,
        0.86,
        0.95,
        1.0,
    ]
    levels = [-1.0, -0.93, -0.75, -0.55, -0.35, -0.20, -0.05, 0.10, 0.30, 0.50, 0.72, 0.90, 1.0]

    def position(x, y, z):
        """Use piecewise section outlines, longitudinal splits and inset branched end fissures."""
        rounded = max(abs(y), abs(z)) / (abs(y) ** 10 + abs(z) ** 10) ** 0.1 if y or z else 1.0
        section = _interpolate(
            x, [(-1.0, 0.94), (-0.76, 1.0), (-0.2, 0.98), (0.4, 1.02), (0.9, 0.97), (1.0, 0.91)]
        )
        yy, zz = y * width / 2 * rounded * section, z * height / 2 * rounded * section
        notch = _interpolate(
            y,
            [
                (-1.0, 0.0),
                (-0.40, 0.0),
                (-0.32, 0.18),
                (-0.26, 1.0),
                (-0.20, 0.75),
                (-0.12, 0.0),
                (1.0, 0.0),
            ],
        )
        extent = _interpolate(
            x, [(-1.0, 1.0), (-0.76, 0.8), (-0.2, 0.38), (0.4, 0.12), (0.78, 0.0), (1.0, 0.0)]
        )
        zz -= max(0.0, z) ** 6 * split * notch * extent
        # Narrow branched depressions occupy volume in the end, not a colour-only crack.
        end_crack = max(0.0, 1.0 - abs(y + 0.26 + 0.12 * z) / 0.105)
        branch = max(0.0, 1.0 - abs(z + 0.20 - 0.35 * y) / 0.11) * max(0.0, 0.45 - y)
        recess = 0.105 * max(end_crack, min(1.0, branch))
        chip = 0.022 * max(0.0, abs(y) + abs(z) - 1.55)
        end_shape = _interpolate(
            y,
            [
                (-1.0, 0.017),
                (-0.55, -0.008),
                (-0.26, 0.005),
                (0.08, -0.016),
                (0.50, 0.012),
                (1.0, -0.006),
            ],
        )
        front_weight = max(0.0, -x) ** 12
        back_weight = max(0.0, x) ** 12
        xx = length / 2 * x + front_weight * (recess + chip + end_shape)
        xx -= back_weight * (0.028 * max(0.0, 1.0 - abs(y - 0.40) / 0.17) + chip)
        yy += 0.008 * y * _interpolate(x, [(-1.0, -0.3), (-0.4, 0.6), (0.4, -0.4), (1.0, 0.2)])
        return xx, yy, height / 2 + 0.025 + zz

    return _section_surface(stations, across, levels, position)


def rock(parameters):
    """Author an asymmetric angular block with broad planar top and localized fracture ledges."""
    height = parameters.get("height", 0.43)
    ledge = parameters.get("ledge", 0.075)
    xs = [-1.0, -0.88, -0.68, -0.42, -0.18, -0.08, 0.02, 0.16, 0.34, 0.50, 0.70, 0.9, 1.0]
    ys = [-1.0, -0.9, -0.72, -0.5, -0.3, -0.12, 0.02, 0.18, 0.4, 0.65, 0.86, 1.0]
    zs = [0.0, 0.06, 0.18, 0.30, 0.34, 0.38, 0.51, 0.65, 0.68, 0.72, 0.88, 1.0]

    def position(x, y, t):
        """Join coarse planar masses; fracture offsets vary along a face instead of whole rings."""
        chamfer = min(1.0, 1.70 / max(1.0, abs(x) + abs(y)))
        taper = _interpolate(t, [(0.0, 1.0), (0.18, 1.04), (0.51, 0.96), (0.88, 0.91), (1.0, 0.87)])
        xx = 0.55 * x * chamfer * taper + 0.045 * t
        yy = 0.44 * y * chamfer * taper + 0.010 * x
        front = max(0.0, -y) ** 5
        left_fracture = _interpolate(
            t, [(0.0, 0.0), (0.30, 0.0), (0.34, 1.0), (0.38, 0.2), (0.51, 0.0), (1.0, 0.0)]
        )
        right_fracture = _interpolate(
            t, [(0.0, 0.0), (0.65, 0.0), (0.68, 0.85), (0.72, 0.1), (0.88, 0.0), (1.0, 0.0)]
        )
        front_depth = left_fracture * max(0.1, (1.0 - x) / 2) + right_fracture * max(
            0.08, (x + 0.7) / 1.7
        )
        yy += front * ledge * front_depth
        xx -= max(0.0, x) ** 6 * ledge * right_fracture * max(0.0, 0.4 - y)
        xx += max(0.0, -x) ** 6 * 0.035 * left_fracture * max(0.0, y + 0.4)
        # Two large non-periodic top planes meet at a shallow angular fracture.
        top = 0.015 * x - 0.015 * y + 0.016 * max(0.0, x + 0.25)
        top -= 0.018 * max(0.0, 1.0 - abs(x + 0.08) / 0.10) * max(0.0, 1.0 - 0.3 * y)
        zz = 0.025 + height * t + t * top
        zz += 0.012 * x * max(0.0, -y) * (1.0 - t)
        return xx, yy, zz

    return _section_surface(xs, ys, zs, position)


def make_revalidation_recipe(asset, parameters):
    """Accept only bounded data parameters for the two approved replacement representations."""
    allowed = {"wood": {"length", "width", "height", "split_depth"}, "rock": {"height", "ledge"}}
    if asset not in allowed or set(parameters) - allowed[asset]:
        raise ValueError("unknown revalidation recipe or parameter")
    if any(
        type(v) not in (int, float) or not math.isfinite(v) or not 0.001 <= v <= 2.0
        for v in parameters.values()
    ):
        raise ValueError("recipe parameter is outside the finite data domain")
    return {"wood": wood, "rock": rock}[asset](parameters)
