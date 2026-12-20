import numpy as np
import pandas as pd
import pytest
from pykrige.ok3d import OrdinaryKriging3D
from pitlab import config, ROOT
from pitlab.data import load
from pitlab.geology import Variogram, drill, estimate, fit, empirical
from pitlab.experiment import increments, evaluate
from pitlab.planning import Economics
from pitlab.closure import solve, violations


def test_against_pykrige():
    rng = np.random.default_rng(50)
    pos = rng.random((20, 3)) * 300
    value = rng.random(20)
    targets = rng.random((10, 3)) * 300
    model = Variogram(0.2, 300, 120, 0.015)
    reference = OrdinaryKriging3D(
        *model.transform(pos).T,
        value,
        variogram_model="spherical",
        variogram_parameters=dict(psill=0.2, range=300, nugget=0.015),
    )
    prediction, variance = reference.execute("points", *model.transform(targets).T)
    ok, idw, var = estimate(pos, value, targets, model, k=len(value))
    np.testing.assert_allclose(ok, prediction, atol=1e-9)
    np.testing.assert_allclose(var, variance, atol=1e-9)
    np.testing.assert_allclose(
        estimate(pos, value, pos, model, k=10)[0], value, atol=1e-9
    )
    np.testing.assert_allclose(estimate(pos, np.ones(20), targets, model, k=8)[0], 1.0)


def test_nested_drilling_and_fit():
    m = load()
    for origin in config()["experiment"]["offsets"]:
        prev = np.zeros(len(m.grade), bool)
        for s in [160, 80, 40]:
            mask, holes = drill(m.grid, s, origin)
            assert (mask[prev]).all()
            assert holes["size"].sum() == mask.sum()
            assert holes.metres.sum() >= mask.sum() * 15
            prev = mask
    sample = drill(m.grid, 160, (0, 0))[0]
    model, bins = fit(m.xyz[sample], m.grade[sample])
    assert model.psill > 0 and model.horizontal > 0 and model.vertical > 0
    assert model.nugget >= 0 and (bins.pairs >= 10).all()
    assert model.psill + model.nugget == pytest.approx(m.grade[sample].var())


def test_pairs_counted_once():
    coords = np.c_[np.zeros((180, 2)), np.arange(180) * 15.0]
    bins = empirical(coords, np.arange(180.0))
    assert (bins.pairs == 180 - bins.v_m / 15).all()
    np.testing.assert_allclose(bins.gamma, 0.5 * (bins.v_m / 15) ** 2)


def test_no_leakage_and_regret():
    m = load()
    e = Economics(**config()["economics"])
    mask = drill(m.grid, 160, (0, 0))[0]

    def predict(values):
        model, _ = fit(m.xyz[mask], values[mask])
        return estimate(m.xyz[mask], values[mask], m.xyz[~mask][:30], model, k=8)[0]

    changed = m.grade.copy()
    changed[~mask] = 100
    np.testing.assert_allclose(predict(changed), predict(m.grade))
    v = e.values(m.grade, m.tonnes)
    oracle = v[solve(v, m.arcs)].sum()
    assert evaluate(m, e, m.grade, oracle)[2]["regret_usd"] == pytest.approx(
        0.0, abs=0.01
    )
    assert evaluate(m, e, np.zeros(len(v)), oracle)[2]["regret_usd"] == pytest.approx(
        oracle
    )
    _, _, d = evaluate(m, e, np.full(len(v), 1.0), oracle)
    assert d["routing_usd"] > 0
    assert d["geometry_usd"] + d["routing_usd"] == pytest.approx(d["regret_usd"])


def test_shipped_campaigns():
    directory = ROOT / "results"
    trials = pd.read_csv(directory / "drilling.csv")
    m = load()
    with np.load(directory / "estimates.npz") as store:
        for row in trials.itertuples():
            prefix = f"p{row.phase}_s{row.spacing_m}"
            sample = store[prefix + "_sample"]
            grade = store[f"{prefix}_{row.method}_grade"]
            pit = store[f"{prefix}_{row.method}_pit"]
            mill = store[f"{prefix}_{row.method}_mill"]
            assert np.array_equal(grade[sample], m.grade[sample])
            assert not violations(pit, m.arcs)
            assert not (mill & ~pit).any()
            assert row.regret_usd >= -0.05
            assert row.routing_usd + row.geometry_usd == pytest.approx(row.regret_usd)
    paired = increments(trials, 150)
    assert (paired.extra_m > 0).all()
    np.testing.assert_allclose(
        paired.net_usd, paired.benefit_usd - 150 * paired.extra_m
    )
