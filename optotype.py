"""
optotype.py - draws the "E" symbol and works out its size.
The E is built from whole-pixel units so its three prongs stay sharp and readable.
"""
import math

import config

_E = ["XXXXX",
      "X....",
      "XXXXX",
      "X....",
      "XXXXX"]


def _rotate(grid):
    return ["".join(row[i] for row in reversed(grid)) for i in range(len(grid[0]))]


def letter_px(dist_cm, px_per_mm, va):
    """Symbol height in pixels (multiple of 5) for acuity `va` at `dist_cm`.
    An E is 5 arcmin tall for acuity 1.0. Never thinner than MIN_E_UNIT_PX per stroke."""
    arcmin = 5.0 / va
    mm = dist_cm * 10.0 * math.tan(math.radians(arcmin / 60.0))
    unit = max(config.MIN_E_UNIT_PX, int(round(mm * px_per_mm / 5.0)))
    return unit * 5


def draw_e(canvas, cx, cy, size_px, orient=0, color="black"):
    """orient: 0..3 (each step = 90 degrees)."""
    unit = max(config.MIN_E_UNIT_PX, int(size_px // 5))
    size = unit * 5
    grid = _E
    for _ in range(orient % 4):
        grid = _rotate(grid)
    x0, y0 = int(cx - size / 2), int(cy - size / 2)
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "X":
                canvas.create_rectangle(x0 + c * unit, y0 + r * unit,
                                        x0 + (c + 1) * unit, y0 + (r + 1) * unit,
                                        fill=color, outline=color)
