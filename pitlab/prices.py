"""Optional recalibration. No price history needs to be distributed."""

import argparse
import numpy as np
import pandas as pd

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=PCOPPUSDM"


def annual_sigma(source=URL):
    frame = pd.read_csv(source, index_col=0, parse_dates=[0]).sort_index()
    dates = pd.date_range("2015-01-01", "2025-12-01", freq="MS")
    series = pd.to_numeric(frame["PCOPPUSDM"].reindex(dates))
    if series.isna().any() or (series <= 0).any():
        raise ValueError(
            "Expected 132 positive monthly observations, Jan 2015 – Dec 2025"
        )
    return float(np.log(series).diff().std(ddof=1) * np.sqrt(12))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=URL)
    print("price_sigma =", annual_sigma(parser.parse_args().csv))
