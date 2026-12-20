"""Readers for the three included MineLib instances. Use block IDs as indices."""

from dataclasses import dataclass
from hashlib import sha256
import re
import numpy as np
import pandas as pd
from . import ROOT

SCHEMA = {
    "kd": "tonnes blockvalue destination cu_pct process_profit",
    "newman1": "rock grade tonnes min_caf extraction processed prior",
    "marvin": "tonnes au_ppm cu_pct process_profit",
}
BENCHMARKS = {"newman1": 26086899, "kd": 652195037, "marvin": 1415655436}
COUNTS = {"newman1": (1060, 3922), "kd": (14153, 219778), "marvin": (53271, 650631)}


@dataclass
class Mine:
    name: str
    blocks: pd.DataFrame
    arcs: np.ndarray  # each row is (block, required predecessor)
    profit: np.ndarray
    reference: np.ndarray

    @property
    def grid(self):
        return self.blocks[["x", "y", "z"]].to_numpy(dtype=int)

    @property
    def xyz(self):
        if self.name == "newman1":
            raise ValueError("Newman1 has no documented physical dimensions")
        return self.grid * ([20, 20, 15] if self.name == "kd" else [30] * 3)

    @property
    def tonnes(self):
        return self.blocks.tonnes.to_numpy(float)

    @property
    def grade(self):
        return self.blocks.cu_pct.to_numpy(float)


def verify_sources():
    for row in pd.read_csv(ROOT / "sources.csv").itertuples():
        data = (ROOT / row.path).read_bytes()
        if len(data) != row.bytes or sha256(data).hexdigest() != row.sha256:
            raise ValueError(f"Source changed: {row.path}")


def rows(path):
    with path.open(encoding="ascii") as stream:
        for line in stream:
            text = line.partition("%")[0].strip(" \t\n\r:")
            if text and text != "EOF":
                yield re.split(r"[\s:]+", text)


def read_arcs(path, n):
    seen = set()
    edges = []
    for fields in rows(path):
        i, k, *pred = map(int, fields)
        if i in seen or i < 0 or i >= n or len(pred) != k or len(set(pred)) != k:
            raise ValueError(f"Bad predecessor row for {i}")
        if any(j < 0 or j >= n or i == j for j in pred):
            raise ValueError(f"Bad predecessor ID for {i}")
        seen.add(i)
        edges.extend((i, j) for j in pred)
    if len(seen) != n:
        raise ValueError("Missing predecessor rows")
    return np.asarray(edges, dtype=np.int32).reshape(-1, 2)


def load(name="kd"):
    if name not in SCHEMA:
        raise ValueError(f"Unknown MineLib instance {name}")
    base = (
        ROOT / "data" / "raw" / name if name != "marvin" else ROOT / "optional" / name
    )
    ref = ROOT / "data" / "reference" if name != "marvin" else base
    cols = ("id x y z " + SCHEMA[name]).split()
    blocks = pd.DataFrame(rows(base / f"{name}.blocks"), columns=cols)
    for col in cols:
        if col != "rock":
            blocks[col] = pd.to_numeric(blocks[col], errors="raise")
    blocks = blocks.sort_values("id").reset_index(drop=True)
    n = len(blocks)
    if (
        not np.array_equal(blocks.id, np.arange(n))
        or blocks[["x", "y", "z"]].duplicated().any()
        or not np.isfinite(blocks.select_dtypes("number")).all().all()
        or (blocks.tonnes <= 0).any()
    ):
        raise ValueError("Invalid blocks, IDs or missing data")
    arcs = read_arcs(base / f"{name}.prec", n)
    height = blocks.z.to_numpy()
    if COUNTS[name] != (n, len(arcs)) or np.any(
        height[arcs[:, 1]] <= height[arcs[:, 0]]
    ):
        raise ValueError("Check instance dimensions and precedence direction")
    lines = iter(rows(base / f"{name}.upit"))
    header = {}
    for key, *value in lines:
        if key == "OBJECTIVE_FUNCTION":
            break
        header[key] = value[0]
    if header["TYPE"] != "UPIT" or int(header["NBLOCKS"]) != n:
        raise ValueError("Bad UPIT header")
    profits = np.full(n, np.nan)
    for ident, p in lines:
        i = int(ident)
        if not 0 <= i < n or not np.isnan(profits[i]):
            raise ValueError("Invalid or repeated profit ID")
        profits[i] = float(p)
    if not np.isfinite(profits).all():
        raise ValueError("Missing or invalid block values")
    ids = np.loadtxt(ref / f"{name}_upit.sol", dtype=int, ndmin=1)
    if np.any((ids < 0) | (ids >= n)) or len(np.unique(ids)) != len(ids):
        raise ValueError("Bad reference IDs")
    reference = np.zeros(n, bool)
    reference[ids] = True
    return Mine(name, blocks, arcs, profits, reference)
