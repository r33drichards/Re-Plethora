"""Build a fixture from local coordinates (forward, up, right)."""

from ..world import DIRECTIONS, HEADINGS


def fixture(blocks, items=(), *, facing="north", fuel=60, drops=(), fuel_chest=None):
    i = HEADINGS.index(facing)
    fx, _, fz = DIRECTIONS[i]
    rx, _, rz = DIRECTIONS[(i + 1) % 4]

    def absolute(row):
        f, y, r, *rest = row
        return [f * fx + r * rx, y, f * fz + r * rz, *rest]

    layout = [absolute(b) for b in blocks]
    assert len({tuple(b[:3]) for b in layout}) == len(layout), "overlapping blocks"
    out = dict(
        blocks=layout,
        items=[list(row) for row in items],
        facing=facing,
        fuel=fuel,
        drops=[absolute(d) for d in drops],
    )
    if fuel_chest is not None:
        out["fuelChest"] = absolute(fuel_chest)
    return out
