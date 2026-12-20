"""Sample vertical columns and estimate grades from sampled positions only."""

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from pykrige.variogram_models import spherical_variogram_model


def drill(grid, spacing, offset):
    """Return the observation mask, collars and metres through the modelled spans."""
    if spacing < 40 or spacing % 20:
        raise ValueError("Use a multiple of 20 m, at least 40 m")
    sampled = np.all((grid[:, :2] - offset) % (spacing // 20) == 0, axis=1)
    holes = (
        pd.DataFrame(grid[sampled], columns=["x", "y", "z"])
        .groupby(["x", "y"])
        .z.agg(["max", "min", "size"])
        .reset_index()
    )
    holes["metres"] = (holes["max"] - holes["min"] + 1) * 15
    if len(holes) < 3:
        raise ValueError("Too few columns at this spacing")
    return sampled, holes


@dataclass(frozen=True)
class Variogram:
    psill: float
    horizontal: float
    vertical: float
    nugget: float

    def transform(self, xyz):
        return np.asarray(xyz) * [1.0, 1.0, self.horizontal / self.vertical]

    def gamma(self, d):
        # PyKrige uses partial sill. The nugget is a discontinuity at the origin.
        a = np.asarray(d, dtype=float)
        result = spherical_variogram_model(
            [self.psill, self.horizontal, self.nugget], a
        )
        return np.where(a == 0, 0.0, result)


def empirical(xyz, values):
    """Streaming pair bins. Use each pair once, never a full n × n × 3 tensor."""
    n = len(values)
    bins = (33, 20)
    totals = np.zeros((4, np.prod(bins)))
    for start in range(0, n, 128):
        stop = min(n, start + 128)
        a = xyz[start:stop]
        b = xyz[start:]
        h = cdist(a[:, :2], b[:, :2])
        v = np.abs(a[:, 2, None] - b[:, 2])
        i, j = np.where(np.triu((h <= 640) & (v <= 285), k=1))
        horizontal, vertical = h[i, j], v[i, j]
        key = np.ravel_multi_index(
            (np.rint(horizontal / 20).astype(int), np.rint(vertical / 15).astype(int)),
            bins,
        )
        squared = 0.5 * (values[start + i] - values[start + j]) ** 2
        for row, weight in zip(totals, (None, horizontal, vertical, squared)):
            row += np.bincount(key, weights=weight, minlength=row.size)
    count = totals[0]
    valid = count >= 10
    means = totals[1:, valid] / count[valid]
    return pd.DataFrame(
        dict(h_m=means[0], v_m=means[1], gamma=means[2], pairs=count[valid].astype(int))
    )


def fit(xyz, values):
    """Fit one geometrically anisotropic spherical model per campaign."""
    bins = empirical(xyz, values)
    var = np.var(values)
    if len(bins) < 6 or var < 1e-12:
        raise ValueError("Too few lag bins or constant observed grades")
    h, v = bins.h_m.to_numpy(), bins.v_m.to_numpy()
    # Limit domination by distant pairs. Give directional bins extra weight.
    weights = np.sqrt(np.minimum(bins.pairs.to_numpy(), 100) / 100) / (
        1 + h / 320 + v / 150
    )
    weights *= np.where((h == 0) | (v == 0), 2.0, 1.0)
    # Sparse grids do not reliably identify a free sill AND two ranges.
    # Anchor the total sill to observed variance. Keep long lags for diagnostics.
    bins["in_fit"] = (h <= 480) & (v <= 90)
    weights *= bins.in_fit.to_numpy()

    def unpack(params):
        return Variogram(var - params[2], *params)

    def model(params):
        variogram = unpack(params)
        return variogram.gamma(
            np.hypot(h, v * variogram.horizontal / variogram.vertical)
        )

    target = bins.gamma.to_numpy()
    result = least_squares(
        lambda x: (model(x) - target) * weights,
        [400, 100, 0.02 * var],
        bounds=([20, 15, 0], [1500, 400, var * 0.95]),
        x_scale="jac",
        loss="soft_l1",
        f_scale=var * 0.2,
    )
    if not result.success:
        raise RuntimeError(result.message)
    bins["fitted"] = model(result.x)
    return unpack(result.x), bins


def estimate(xyz, values, targets, model, k=24, batch=256):
    """Local ordinary kriging, IDW² and kriging variance. All coordinates in metres."""
    if not 2 <= k <= len(values) or len(xyz) != len(values):
        raise ValueError("Insufficient conditioning samples")
    points = model.transform(xyz)
    tree = cKDTree(points)
    out = np.zeros((len(targets), 3))
    for start in range(0, len(targets), batch):
        sl = slice(start, start + batch)
        dist, indices = tree.query(model.transform(targets[sl]), k=k)
        near = points[indices]
        diffs = near[:, :, None, :] - near[:, None, :, :]
        pair_dist = np.sqrt(np.einsum("bijk,bijk->bij", diffs, diffs))
        # [Gamma  1] [w ] = [gamma(target)]
        # [1.T    0] [mu]   [      1      ]
        matrix = np.ones((len(dist), k + 1, k + 1))
        matrix[:, :k, :k] = model.gamma(pair_dist)
        matrix[:, -1, -1] = 0
        rhs = np.ones((len(dist), k + 1))
        rhs[:, :k] = model.gamma(dist)
        solution = np.linalg.solve(matrix, rhs[..., None])[..., 0]
        weights = solution[:, :k]
        if not np.allclose(weights.sum(axis=1), 1, atol=1e-8):
            raise ArithmeticError("Kriging weights fail unbiasedness constraint")
        grades = values[indices]
        inv = 1 / np.maximum(dist, 1e-10) ** 2
        out[sl, 0] = (weights * grades).sum(axis=1)
        out[sl, 1] = (inv * grades).sum(axis=1) / inv.sum(axis=1)
        out[sl, 2] = (solution * rhs).sum(axis=1)
    if not np.isfinite(out).all() or (out[:, 2] < -1e-7).any():
        raise ArithmeticError("Nonfinite estimate or negative variance")
    out[:, 2] = np.maximum(out[:, 2], 0)
    return out.T
