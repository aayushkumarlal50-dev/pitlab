"""Paired infill study. One reference model, distinct horizontal grid phases."""

from dataclasses import asdict
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from .closure import solve
from .geology import drill, fit, estimate


def evaluate(m, e, predicted, oracle):
    """The planning stage sees estimates, tonnage and precedence only."""
    t = m.tonnes
    pit = solve(e.values(predicted, t), m.arcs)
    route = pit & (e.margin(predicted) > 0)
    predicted_usd = e.score(predicted, t, pit, route)
    # From here down the decisions are frozen. Only the evaluator sees reference grades.
    truth = m.grade
    actual = e.score(truth, t, pit, route)
    best_route = pit & (e.margin(truth) > 0)
    with_best_route = e.score(truth, t, pit, best_route)
    geometry = oracle - with_best_route
    routing = with_best_route - actual
    if min(geometry, routing) < -0.05:
        raise ArithmeticError("Decision scores exceed full-information bound")
    return (
        pit,
        route,
        dict(
            predicted_usd=predicted_usd,
            realized_usd=actual,
            regret_usd=oracle - actual,
            geometry_usd=geometry,
            routing_usd=routing,
            false_ore_t=t[route & ~best_route].sum(),
            lost_ore_t=t[best_route & ~route].sum(),
        ),
    )


def study(m, e, base_pit, settings, dest):
    if m.name != "kd":
        raise ValueError("Drilling geometry is specified for KD only")
    spacings = settings["spacing_m"]
    offsets = settings["offsets"]
    if len(spacings) < 2 or not offsets:
        raise ValueError("At least two drill grids and one origin are required")
    if any(x <= y or x % y for x, y in zip(spacings, spacings[1:])):
        raise ValueError("Use descending, nested spacings")
    g, t, xyz = m.grade, m.tonnes, m.xyz
    oracle = float(e.values(g, t)[base_pit].sum())
    results, variograms, collars = [], [], []
    archive = {}
    for phase, origin in enumerate(offsets):
        common = ~drill(m.grid, spacings[-1], origin)[0]
        previous = np.zeros(len(g), bool)
        for spacing in spacings:
            sampled, holes = drill(m.grid, spacing, origin)
            if np.any(previous & ~sampled) or np.any(sampled & common):
                raise AssertionError("Samples not nested or evaluation leakage")
            previous = sampled
            model, bins = fit(xyz[sampled], g[sampled])
            variograms.append(bins.assign(phase=phase, spacing_m=spacing))
            collars.append(holes.assign(phase=phase, spacing_m=spacing))
            unknown = ~sampled
            with threadpool_limits(limits=1, user_api="blas"):
                raw, idw, variance = estimate(
                    xyz[sampled], g[sampled], xyz[unknown], model, settings["neighbors"]
                )
            estimate_ok = np.empty(len(g))
            estimate_idw = np.empty(len(g))
            estimate_ok[sampled] = estimate_idw[sampled] = g[sampled]
            estimate_ok[unknown] = np.maximum(0, raw)
            estimate_idw[unknown] = idw
            label = f"p{phase}_s{spacing}"
            archive[label + "_sample"] = sampled
            var = np.zeros(len(g))
            var[unknown] = variance
            archive[label + "_var"] = var
            for method, pred in [("OK", estimate_ok), ("IDW", estimate_idw)]:
                pit, mill, values = evaluate(m, e, pred, oracle)
                diff = pred[common] - g[common]
                # Report class-specific errors only after the decisions are frozen.
                feed = e.margin(g[common]) > 0

                def rmse(errors):
                    return np.sqrt(np.mean(errors**2)) if len(errors) else np.nan

                rec = dict(
                    rmse_reference_feed=rmse(diff[feed]),
                    rmse_reference_waste=rmse(diff[~feed]),
                    phase=phase,
                    offset_x=origin[0],
                    offset_y=origin[1],
                    spacing_m=spacing,
                    method=method,
                    holes=len(holes),
                    samples=sampled.sum(),
                    metres=holes.metres.sum(),
                    held_out=common.sum(),
                    rmse=np.sqrt(np.mean(diff**2)),
                    mae=np.mean(abs(diff)),
                    bias=diff.mean(),
                    negative_clipped=(raw < 0).sum() if method == "OK" else 0,
                    pit_blocks=pit.sum(),
                    pit_changes=(pit ^ base_pit).sum(),
                    oracle_usd=oracle,
                    **values,
                    **asdict(model),
                )
                results.append(rec)
                for field, arr in [("grade", pred), ("pit", pit), ("mill", mill)]:
                    archive[f"{label}_{method}_{field}"] = arr
            print(f"  phase {phase} | {spacing} m | {len(holes)} holes", flush=True)
    pd.concat(variograms).to_csv(dest / "variograms.csv", index=False)
    pd.concat(collars).to_csv(dest / "collars.csv", index=False)
    np.savez_compressed(dest / "estimates.npz", **archive)
    return pd.DataFrame(results)


def increments(frame, cost):
    """Phase-matched, adjacent infill increments. No clipping of adverse outcomes."""
    d = frame.sort_values(
        ["method", "phase", "spacing_m"], ascending=[True, True, False]
    ).copy()
    paired = d.groupby(["method", "phase"])
    d["from_m"] = paired.spacing_m.shift()
    d["extra_m"] = paired.metres.diff()
    d["benefit_usd"] = paired.realized_usd.diff()
    d = d.dropna(subset=["from_m"]).copy()
    if (d.extra_m <= 0).any():
        raise ValueError("No additional metres")
    d["breakeven_usd_m"] = d.benefit_usd / d.extra_m
    d["net_usd"] = d.benefit_usd - cost * d.extra_m
    return d[
        [
            "method",
            "phase",
            "from_m",
            "spacing_m",
            "extra_m",
            "benefit_usd",
            "breakeven_usd_m",
            "net_usd",
        ]
    ]
