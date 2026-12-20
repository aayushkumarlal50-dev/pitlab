"""Fixed-plan, unlevered pre-tax cash flow in constant USD."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def cashflow(annual, e):
    cf = annual.copy()
    cf["recovered_t"] = cf.copper_t * e.recovery
    cf["sales_usd"] = cf.recovered_t * e.price
    cf["mining_usd"] = cf.mined_t * e.mining
    cf["processing_usd"] = cf.ore_t * e.processing
    cf["flow_usd"] = cf.sales_usd - cf.mining_usd - cf.processing_usd
    cf["pv_usd"] = cf.flow_usd / (1 + e.discount) ** cf.year
    cf["cumulative_pv_usd"] = cf.pv_usd.cumsum() - e.capex
    return cf


def simulate(
    annual, e, *, draws, seed, price_sigma, mining_sigma, processing_sigma, recovery_sd
):
    """Independent persistent shocks. Use PV-weighted production to avoid a paths × blocks array."""
    if draws < 1 or min(price_sigma, mining_sigma, processing_sigma, recovery_sd) < 0:
        raise ValueError("Invalid uncertainty settings")
    rng = np.random.default_rng(seed)

    def lognormal(mean, sigma):
        return mean * rng.lognormal(-0.5 * sigma**2, sigma, draws)

    price = lognormal(e.price, price_sigma)
    mining = lognormal(e.mining, mining_sigma)
    processing = lognormal(e.processing, processing_sigma)
    if recovery_sd == 0:
        recovery = np.full(draws, e.recovery)
    else:
        concentration = e.recovery * (1 - e.recovery) / recovery_sd**2 - 1
        if concentration <= 0:
            raise ValueError("Recovery variance incompatible with beta distribution")
        recovery = rng.beta(
            e.recovery * concentration, (1 - e.recovery) * concentration, draws
        )
    pv = (1 + e.discount) ** (-annual.year.to_numpy(float))
    npv = (
        price * recovery * (pv @ annual.copper_t)
        - mining * (pv @ annual.mined_t)
        - processing * (pv @ annual.ore_t)
        - e.capex
    )
    return pd.DataFrame(
        dict(
            price=price,
            mining=mining,
            processing=processing,
            recovery=recovery,
            npv_usd=npv,
        )
    )


def metrics(draws):
    v = draws.npv_usd.to_numpy()
    p10, median, p90 = np.quantile(v, [0.1, 0.5, 0.9])
    return dict(
        mean=v.mean(),
        sd=v.std(ddof=1) if len(v) > 1 else 0.0,
        p10=p10,
        p50=median,
        p90=p90,
        loss_probability=(v < 0).mean(),
        tail_mean=np.sort(v)[: int(np.ceil(len(v) * 0.05))].mean(),
    )


def sensitivity(draws):
    return pd.DataFrame(
        [
            dict(
                driver=col,
                rho=spearmanr(draws[col], draws.npv_usd).statistic
                if draws[col].nunique() > 1 and draws.npv_usd.nunique() > 1
                else 0.0,
            )
            for col in ("price", "mining", "processing", "recovery")
        ]
    )


def stress(annual, e):
    """PV under persistent price/cost shocks with the original decisions held fixed."""
    pv = (1 + e.discount) ** (-annual.year.to_numpy(float))
    recovered = pv @ annual.copper_t * e.recovery
    cost = (pv @ annual.mined_t) * e.mining + (pv @ annual.ore_t) * e.processing
    rows = []
    for factor in (1.0, 1.25, 1.5):
        capital_and_cost = e.capex + cost * factor
        for multiplier in (0.25, 0.50, 0.75, 1.0, 1.25):
            price = e.price * multiplier
            rows.append(
                dict(
                    cost_factor=factor,
                    price_factor=multiplier,
                    price=price,
                    break_even_price=capital_and_cost / recovered,
                    npv_usd=price * recovered - capital_and_cost,
                )
            )
    return pd.DataFrame(rows)
