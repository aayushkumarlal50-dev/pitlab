"""Maximum weight closure via an s-t min-cut. The source side is the pit."""

import numpy as np
from ortools.graph.python.max_flow import SimpleMaxFlow


def violations(pit, arcs):
    return int(np.count_nonzero(pit[arcs[:, 0]] & ~pit[arcs[:, 1]]))


def solve(profit, arcs, scale=1_000_000):
    """Return a boolean mask. Integer capacities are rounded at 1/scale."""
    v = np.asarray(profit, dtype=float)
    n = len(v)
    arcs = np.asarray(arcs, dtype=np.int32).reshape(-1, 2)
    if (
        v.ndim != 1
        or not np.isfinite(v).all()
        or scale <= 0
        or np.sum(abs(v)) * scale + n >= 2**62
    ):
        raise ValueError("Check capacity scale, overflow or nonfinite profits")
    if arcs.size and (arcs.min() < 0 or arcs.max() >= n):
        raise ValueError("Invalid graph indices")
    w = np.rint(v * scale).astype(np.int64)
    pos = np.flatnonzero(w > 0).astype(np.int32)
    neg = np.flatnonzero(w < 0).astype(np.int32)
    pit = np.zeros(n, dtype=bool)
    if not len(pos):
        return pit
    source, sink = n, n + 1
    graph = SimpleMaxFlow()
    total = int(w[pos].sum())
    graph.add_arcs_with_capacity(np.full_like(pos, source), pos, w[pos])
    graph.add_arcs_with_capacity(neg, np.full_like(neg, sink), -w[neg])
    # Cutting a precedence would cost more than selecting the empty pit.
    graph.add_arcs_with_capacity(
        arcs[:, 0], arcs[:, 1], np.full(len(arcs), total + 1, dtype=np.int64)
    )
    graph.add_arc_with_capacity(source, sink, 0)  # register sink even with no losses
    if graph.solve(source, sink) != graph.OPTIMAL:
        raise RuntimeError("Max-flow solver failed")
    selected = np.asarray(graph.get_source_side_min_cut(), dtype=int)
    pit[selected[selected < n]] = True
    if violations(pit, arcs) or w[pit].sum() != total - graph.optimal_flow():
        raise RuntimeError("Invalid closure or flow certificate")
    return pit


def cone_arcs(grid, dimensions, angle_deg, levels=1):
    """Illustrative centre-based cone. Angle from horizontal. Use .prec for benchmarks."""
    dx, dy, dz = dimensions
    if not (0 < angle_deg <= 90 and min(dimensions) > 0 and levels >= 1):
        raise ValueError("Invalid slope inputs")
    index = {tuple(row): i for i, row in enumerate(grid)}
    result = []
    for h in range(1, levels + 1):
        radius = h * dz / np.tan(np.radians(angle_deg))
        nx, ny = int(np.ceil(radius / dx)), int(np.ceil(radius / dy))
        offsets = [
            (u, v)
            for u in range(-nx, nx + 1)
            for v in range(-ny, ny + 1)
            if np.hypot(u * dx, v * dy) <= radius + 1e-8
        ]
        for i, (x, y, z) in enumerate(grid):
            for u, v in offsets:
                j = index.get((x + u, y + v, z + h))
                if j is not None:
                    result.append((i, j))
    return np.asarray(result, dtype=np.int32).reshape(-1, 2)
