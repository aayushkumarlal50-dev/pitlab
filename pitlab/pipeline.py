"""Run the MineLib benchmarks and full KD study locally."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from . import ROOT, config
from .data import load, verify_sources, BENCHMARKS
from .closure import solve, violations
from .planning import Economics, shells, grade_tonnage, schedule
from .finance import cashflow, simulate, metrics, sensitivity, stress
from .experiment import study, increments


def benchmark():
    rows = []
    for name, target in BENCHMARKS.items():
        m = load(name)
        mask = solve(m.profit, m.arcs)
        value = m.profit[mask].sum()
        if (
            round(value) != target
            or round(m.profit[m.reference].sum()) != target
            or violations(m.reference, m.arcs)
        ):
            raise AssertionError(f"Benchmark mismatch for {name}")
        rows.append(
            dict(
                instance=name,
                blocks=len(mask),
                arcs=len(m.arcs),
                selected=mask.sum(),
                calculated=value,
                published=target,
                violations=violations(mask, m.arcs),
                differing_ids=(mask ^ m.reference).sum(),
            )
        )
    return pd.DataFrame(rows)


def run(settings, out, render=False):
    verify_sources()
    checks = benchmark()
    print(checks.to_string(index=False), flush=True)
    checks.to_csv(out / "benchmarks.csv", index=False)
    m = load()
    e = Economics(**settings["economics"])
    options = settings["experiment"]
    shell, entry = shells(m, e, options["factors"])
    pit = entry <= 1
    blocks, annual = schedule(m, e, entry)
    cf = cashflow(annual, e)
    scenarios = simulate(annual, e, **settings["risk"])
    risk = metrics(scenarios)
    reference = e.values(m.grade, m.tonnes)[pit].sum()
    if (
        not np.isclose(cf.flow_usd.sum(), reference, rtol=1e-10)
        or cf.mined_t.sum() != m.tonnes[pit].sum()
        or cf.mined_t.max() > e.mine_limit
        or cf.ore_t.max() > e.mill_limit
    ):
        raise RuntimeError("Production or cash-flow reconciliation failed")
    table = grade_tonnage(m.grade, m.tonnes, pit, e.recovery)
    for key, frame in [
        ("shells", shell),
        ("blocks", blocks),
        ("grade_tonnage", table),
        ("annual", cf),
        ("stress", stress(annual, e)),
        ("simulations", scenarios),
        ("sensitivity", sensitivity(scenarios)),
    ]:
        frame.to_csv(out / (key + ".csv"), index=False)
    trial = study(m, e, pit, options, out)
    trial.to_csv(out / "drilling.csv", index=False)
    inc = increments(trial, options["drill_usd_m"])
    inc.to_csv(out / "infill.csv", index=False)
    means = trial.groupby(["method", "spacing_m"], as_index=False)[
        [
            "holes",
            "metres",
            "rmse",
            "mae",
            "bias",
            "realized_usd",
            "regret_usd",
            "geometry_usd",
            "routing_usd",
            "false_ore_t",
            "lost_ore_t",
        ]
    ].mean()
    means.to_csv(out / "spacing_means.csv", index=False)
    print(means.round(4).to_string(index=False), flush=True)
    summary = dict(
        cutoff_pct=e.cutoff,
        reference_usd=reference,
        years=len(annual),
        npv_usd=cf.cumulative_pv_usd.iloc[-1],
        risk=risk,
        settings=settings,
    )
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    from .figures import make_figures

    make_figures(out)
    if render:
        from .render import render_3d

        render_3d(blocks, out / "figures")
    from .report import report

    report(out)
    print(f"Pre-tax NPV = {summary['npv_usd']:,.0f} USD")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--render",
        action="store_true",
        help="Also regenerate PyVista geometry and renders",
    )
    parser.add_argument(
        "--benchmarks",
        action="store_true",
        help="Verify all source files and solve the three official UPIT problems only",
    )
    args = parser.parse_args()
    if args.benchmarks:
        verify_sources()
        print(benchmark().to_string(index=False))
        return
    # Complete and validate a run before replacing any generated tables.
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        out = Path(tmp)
        run(config(), out, args.render)
        dest = ROOT / "results"
        if not args.render and dest.exists():
            for file in ("pit.png", "pit.vtp"):
                (dest / "figures" / file).unlink(missing_ok=True)
        shutil.copytree(out, dest, dirs_exist_ok=True)
    print(f"Results saved in {dest}")


if __name__ == "__main__":
    main()
