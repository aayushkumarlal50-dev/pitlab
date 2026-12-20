"""Copper economics, revenue shells, grade-tonnage curves and feasible scheduling."""

from dataclasses import dataclass, astuple
import numpy as np
import pandas as pd
from .closure import solve, violations


@dataclass(frozen=True)
class Economics:
    price: float
    recovery: float
    mining: float
    processing: float
    capex: float
    discount: float
    mine_limit: float
    mill_limit: float

    def __post_init__(self):
        if (
            not np.isfinite(astuple(self)).all()
            or min(astuple(self)) < 0
            or not 0 < self.recovery <= 1
            or min(self.price, self.mine_limit, self.mill_limit) <= 0
        ):
            raise ValueError("Check price, recovery, costs, discount and capacities")

    @property
    def cutoff(self):
        return 100 * self.processing / (self.price * self.recovery)

    def margin(self, grade, factor=1.0):
        """Incremental USD/t for milling instead of dumping an extracted block."""
        return grade / 100 * self.recovery * self.price * factor - self.processing

    def values(self, grade, tonnes, factor=1.0):
        return tonnes * (np.maximum(self.margin(grade, factor), 0) - self.mining)

    def score(self, grade, tonnes, pit, mill):
        """Score fixed decisions, including any realized losses from misrouting."""
        if (mill & ~pit).any():
            raise ValueError("Cannot mill unmined material")
        return float(
            np.dot(tonnes[mill], self.margin(grade[mill]))
            - self.mining * tonnes[pit].sum()
        )


def shells(mine, econ, factors):
    factors = sorted(set(factors))
    if 1.0 not in factors or factors[0] <= 0:
        raise ValueError("Include RF 1.0 and use positive revenue factors")
    g, t = mine.grade, mine.tonnes
    previous = np.zeros(len(g), bool)
    entry = np.full(len(g), np.inf)
    records = []
    for rf in factors:
        v = econ.values(g, t, rf)
        pit = solve(v, mine.arcs)
        if (previous & ~pit).any():
            raise RuntimeError("Shells are not nested")
        entry[pit & ~previous] = rf
        mill = pit & (econ.margin(g, rf) > 0)
        ore = t[mill].sum()
        waste = t[pit & ~mill].sum()
        records.append(
            dict(
                factor=rf,
                blocks=pit.sum(),
                ore_t=ore,
                waste_t=waste,
                strip=waste / ore if ore else np.nan,
                grade_pct=np.average(g[mill], weights=t[mill]) if ore else np.nan,
                at_factor_usd=v[pit].sum(),
                base_rescored_usd=econ.score(g, t, pit, mill),
                violations=violations(pit, mine.arcs),
            )
        )
        previous = pit
    return pd.DataFrame(records), entry


def grade_tonnage(grade, tonnes, pit, recovery):
    records = []
    for domain, mask in [("Model", np.ones(len(grade), bool)), ("Pit", pit)]:
        for cutoff in np.linspace(0, 2, 101).round(4):
            keep = mask & (grade >= cutoff)
            t = tonnes[keep].sum()
            metal = np.dot(grade[keep] / 100, tonnes[keep])
            records.append(
                (
                    domain,
                    cutoff,
                    t,
                    100 * metal / t if t else np.nan,
                    metal,
                    metal * recovery,
                )
            )
    return pd.DataFrame(
        records,
        columns=[
            "domain",
            "cutoff_pct",
            "tonnes",
            "mean_pct",
            "contained_t",
            "recovered_t",
        ],
    )


def schedule(mine, econ, entry):
    """Whole blocks, no stockpiles. Within-year order is part of the plan."""
    t, g = mine.tonnes, mine.grade
    pit = entry <= 1
    mill = pit & (econ.margin(g) > 0)
    if not pit.any():
        raise ValueError("Empty pit under these assumptions")
    if np.any(t[pit] > econ.mine_limit) or np.any(t[mill] > econ.mill_limit):
        raise ValueError("One block exceeds annual capacity")
    if violations(pit, mine.arcs):
        raise ValueError("Infeasible starting pit")
    # Earlier shells first. Upper benches first within each shell.
    ids = np.lexsort((np.arange(len(g)), -mine.grid[:, 2], entry))
    pending = ids[pit[ids]]
    pred = [[] for _ in t]
    for i, j in mine.arcs:
        if pit[i]:
            pred[i].append(j)
    years = np.zeros(len(t), int)
    order = np.full(len(t), -1, int)
    k = year = 0
    annual = []
    while len(pending):
        year += 1
        mined = ore = metal = 0.0
        deferred = []
        for i in pending:
            if (
                mined + t[i] > econ.mine_limit
                or (mill[i] and ore + t[i] > econ.mill_limit)
                or any(years[j] == 0 for j in pred[i])
            ):
                deferred.append(i)
                continue
            k += 1
            order[i] = k
            years[i] = year
            mined += t[i]
            if mill[i]:
                ore += t[i]
                metal += t[i] * g[i] / 100
        if not mined:
            raise RuntimeError("No feasible block available")
        annual.append(
            (year, mined, ore, mined - ore, metal, metal * 100 / ore if ore else np.nan)
        )
        pending = deferred
    a, b = mine.arcs.T
    if np.any(pit[a] & ((order[b] >= order[a]) | (order[b] < 0))):
        raise RuntimeError("Invalid extraction sequence")
    table = pd.DataFrame(
        annual, columns="year mined_t ore_t waste_t copper_t feed_pct".split()
    )
    blocks = mine.blocks[["id", "x", "y", "z", "tonnes", "cu_pct"]].copy()
    blocks["first_rf"] = np.where(np.isfinite(entry), entry, np.nan)
    blocks["pit"], blocks["mill"], blocks["year"], blocks["sequence"] = (
        pit,
        mill,
        years,
        order,
    )
    return blocks, table
