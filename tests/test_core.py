from itertools import product
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from pitlab import config
from pitlab.closure import solve, violations, cone_arcs
from pitlab.data import load, read_arcs, verify_sources
from pitlab.pipeline import benchmark
from pitlab.planning import Economics, shells, schedule, grade_tonnage
from pitlab.finance import metrics, simulate, cashflow
from pitlab.prices import annual_sigma


@pytest.fixture(scope="module")
def case():
    m = load()
    e = Economics(**config()["economics"])
    s, entry = shells(m, e, config()["experiment"]["factors"])
    b, a = schedule(m, e, entry)
    return m, e, s, entry, b, a


def test_published():
    verify_sources()
    b = benchmark()
    assert (b.calculated.round() == b.published).all()
    assert not b.violations.any()
    assert not b.differing_ids.any()


def test_kd(case):
    m = case[0]
    np.testing.assert_allclose(m.profit, m.blocks.process_profit - 0.75 * m.tonnes)
    assert (m.grade == 0).sum() == 8068
    assert m.grid.shape == (14153, 3)
    assert (m.xyz == m.grid * [20, 20, 15]).all()


def test_file_reader(tmp_path):
    path = tmp_path / "test.prec"
    path.write_text("% test\n0: 1\t1\n1 0\n")
    assert read_arcs(path, 2).tolist() == [[0, 1]]
    for bad in ["0 1\n1 0", "0 1 2\n1 0", "0 0\n0 0", "0 2 1 1\n1 0", "0 0"]:
        path.write_text(bad)
        with pytest.raises(ValueError):
            read_arcs(path, 2)


def test_arcs_and_small_graphs():
    grid = np.array([[0, 0, 0], [0, 0, 1], [1, 0, 1], [-1, 0, 1], [1, 1, 1]])
    a = cone_arcs(grid, (10, 10, 10), 45)
    assert set(map(tuple, a)) == {(0, 1), (0, 2), (0, 3)}
    assert solve([8, -2, -1, -4, -5], a).tolist() == [True, True, True, True, False]
    assert not solve([6, -2, -1, -4, -5], a).any()
    assert solve([1, 0, 3], [[0, 1]]).all()
    assert not solve([-1, -2], []).any()
    with pytest.raises(ValueError):
        solve([1e20], [])
    with pytest.raises(ValueError):
        solve([np.nan], [])


def test_exhaustive_oracle():
    rng = np.random.default_rng(23)
    for n in range(2, 9):
        choices = np.array(list(product([False, True], repeat=n)))
        for _ in range(8):
            arcs = np.argwhere(np.triu(rng.random((n, n)) < 0.25, 1))
            v = rng.integers(-15, 16, size=n) / 10
            feasible = choices[
                ~(choices[:, arcs[:, 0]] & ~choices[:, arcs[:, 1]]).any(axis=1)
            ]
            selected = solve(v, arcs)
            assert not violations(selected, arcs)
            assert v[selected].sum() == pytest.approx((feasible @ v).max())


def test_economics(case):
    m, e, s, entry, b, a = case
    assert e.margin(e.cutoff) == pytest.approx(0)
    assert e.values(
        np.array([0.0, 1.0]), np.array([10.0, 10.0])
    ).tolist() == pytest.approx(
        [-10 * e.mining, 10 * (0.01 * e.price * e.recovery - e.processing - e.mining)]
    )
    assert (s.blocks.diff().dropna() >= 0).all() and not s.violations.any()
    assert (s.at_factor_usd.diff().dropna() >= -1e-4).all()
    assert (s.base_rescored_usd <= s[s.factor == 1].at_factor_usd.iloc[0] + 0.01).all()
    gt = grade_tonnage(m.grade, m.tonnes, entry <= 1, e.recovery)
    for _, d in gt.groupby("domain"):
        assert d.tonnes.is_monotonic_decreasing
        assert (d.mean_pct.diff().dropna() >= -1e-8).all()
    with pytest.raises(ValueError):
        replace(e, recovery=1.2)


def test_schedule_and_pv(case):
    m, e, s, entry, b, a = case
    i, j = m.arcs.T
    included = b.pit.to_numpy()[i]
    seq = b.sequence.to_numpy()
    assert np.all(seq[j[included]] > 0)
    assert np.all(seq[i[included]] > seq[j[included]])
    assert (a.ore_t <= e.mill_limit).all() and (a.mined_t <= e.mine_limit).all()
    assert b.loc[b.pit, "tonnes"].sum() == a.mined_t.sum()
    assert b.loc[b.mill, "tonnes"].sum() == a.ore_t.sum()
    value = s[s.factor == 1].at_factor_usd.iloc[0]
    assert cashflow(a, replace(e, discount=0)).cumulative_pv_usd.iloc[
        -1
    ] == pytest.approx(value - e.capex)
    assert (
        cashflow(a, e).cumulative_pv_usd.iloc[-1]
        < cashflow(a, replace(e, price=e.price * 1.1)).cumulative_pv_usd.iloc[-1]
    )
    with pytest.raises(ValueError):
        schedule(m, replace(e, mine_limit=1), entry)


def test_risk(case):
    m, e, s, entry, b, a = case
    fixed = simulate(
        a,
        e,
        draws=5,
        seed=1,
        price_sigma=0,
        mining_sigma=0,
        processing_sigma=0,
        recovery_sd=0,
    )
    np.testing.assert_allclose(fixed.npv_usd, cashflow(a, e).cumulative_pv_usd.iloc[-1])
    sims = simulate(a, e, **config()["risk"])
    pd.testing.assert_frame_equal(sims, simulate(a, e, **config()["risk"]))
    assert sims.recovery.between(0, 1).all()
    r = metrics(sims)
    assert r["tail_mean"] <= r["p10"] <= r["p50"] <= r["p90"]
    assert metrics(pd.DataFrame({"npv_usd": [-1, 0, 1, 2]}))["loss_probability"] == 0.25


def test_price_calibration(tmp_path):
    p = tmp_path / "p.csv"
    x = pd.DataFrame(
        {"PCOPPUSDM": np.exp(np.arange(132) / 100)},
        index=pd.date_range("2015-01", "2025-12", freq="MS"),
    )
    x.to_csv(p)
    assert annual_sigma(p) == pytest.approx(0.0, abs=1e-10)
    x.iloc[1:].to_csv(p)
    with pytest.raises(ValueError):
        annual_sigma(p)


def test_stress(case):
    from pitlab.finance import stress

    _, e, _, _, _, annual = case
    table = stress(annual, e)
    base = table[(table.cost_factor == 1) & (table.price_factor == 1)].iloc[0]
    assert base.npv_usd == pytest.approx(cashflow(annual, e).cumulative_pv_usd.iloc[-1])
    zero = replace(e, price=base.break_even_price)
    assert abs(cashflow(annual, zero).cumulative_pv_usd.iloc[-1]) < 0.01
