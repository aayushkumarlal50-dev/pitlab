"""Reproducible static figures for the report and repository."""

import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

INK, TEAL, COPPER, PALE, MUTED = "#173745", "#00776e", "#c4612e", "#add4d0", "#58737a"
COPPER_MAP = LinearSegmentedColormap.from_list(
    "grade", ["#e5eeea", "#a0cdc7", "#157b7a", "#1a4555", "#ca652c", "#ffbe6b"]
)


def panel(title1, title2):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.05))
    fig.subplots_adjust(left=0.074, right=0.98, top=0.84, bottom=0.19, wspace=0.27)
    for ax, title in zip(axes, [title1, title2]):
        ax.set_title(title, loc="left", weight="bold", fontsize=13, pad=16)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dfe8e7")
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#c2d1ce")
        ax.tick_params(length=0, pad=6)
    return fig, axes


def make_figures(out):
    dest = out / "figures"
    dest.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.labelpad": 7,
            "legend.frameon": False,
            "legend.fontsize": 9,
        }
    )

    def save(fig, name):
        fig.savefig(dest / (name + ".png"), dpi=175, facecolor="white")
        plt.close(fig)

    def read(name):
        return pd.read_csv(out / (name + ".csv"))

    summary = json.loads((out / "summary.json").read_text())
    options = summary["settings"]["experiment"]
    spacing = options["spacing_m"]
    mid = spacing[len(spacing) // 2]
    blocks = read("blocks")
    drill = read("drilling")
    ok = drill[drill.method == "OK"]
    means = read("spacing_means")
    fig, (a, b) = panel(
        "Grade error on common holdouts", "Loss against full information"
    )
    loc = np.arange(len(spacing))
    for method, color, label in [
        ("IDW", COPPER, "IDW²"),
        ("OK", TEAL, "Ordinary kriging"),
    ]:
        frame = means[means.method == method].set_index("spacing_m").loc[spacing]
        a.plot(loc, frame.rmse, "o-", lw=2.5, label=label, color=color)
        for x, y in zip(loc, frame.rmse):
            a.annotate(
                f"{y:.3f}",
                (x, y),
                xytext=(0, 10 if method == "IDW" else -17),
                textcoords="offset points",
                ha="center",
                color=color,
                weight="bold",
            )
    a.set_ylim(0, max(means.rmse) * 1.28)
    a.set_xlim(-0.3, len(loc) - 0.7)
    a.set_ylabel("RMSE  /  Cu percentage points")
    a.legend(loc="lower left", ncol=2)
    b.bar(loc, frame.routing_usd / 1e6, width=0.5, color=TEAL, label="Routing")
    b.bar(
        loc,
        frame.geometry_usd / 1e6,
        bottom=frame.routing_usd / 1e6,
        width=0.5,
        color=INK,
        label="Pit boundary",
    )
    for i, s in enumerate(spacing):
        v = ok[ok.spacing_m == s].regret_usd / 1e6
        b.plot(np.full(len(v), i + 0.31), v, "o", ms=4, color=COPPER)
        b.text(
            i,
            v.mean() + ok.regret_usd.mean() / 1e6 * 0.05,
            f"${v.mean():.1f}m",
            ha="center",
            weight="bold",
        )
    b.set_ylabel("Undiscounted USD millions")
    b.set_ylim(0, ok.regret_usd.max() / 1e6 * 1.2)
    b.legend(loc="upper right")
    for ax in [a, b]:
        ax.set_xticks(loc, [f"{s} m" for s in spacing])
        ax.set_xlabel("Drill spacing")
    save(fig, "information")

    shell = read("shells")
    gt = read("grade_tonnage")
    fig, (a, b) = panel(
        "Nested pit material by revenue factor", "Tonnage above copper cut-off"
    )
    a.stackplot(
        shell.factor,
        shell.ore_t / 1e6,
        shell.waste_t / 1e6,
        colors=[COPPER, PALE],
        labels=["Mill feed", "Waste"],
    )
    a.axvline(1, ls="--", lw=1.5, color=INK)
    a.set(
        xlabel="Revenue factor",
        ylabel="Material (Mt)",
        xlim=(shell.factor.min(), shell.factor.max()),
    )
    a.set_ylim(0, 1.26 * a.get_ylim()[1])
    a.legend(ncol=2, loc="upper left")
    for label, color in [("Model", INK), ("Pit", COPPER)]:
        d = gt[gt.domain == label]
        b.step(
            d.cutoff_pct, d.tonnes / 1e6, color=color, label=label, where="post", lw=2
        )
    b.axvline(summary["cutoff_pct"], color=TEAL, ls="--", label="Processing cut-off")
    b.set(xlabel="Cu cut-off (%)", ylabel="Material (Mt)", xlim=(0, 2), ylim=(0, None))
    b.legend()
    save(fig, "shells")

    cf = read("annual")
    sim = read("simulations")
    fig, (a, b) = panel("Annual movement by destination", "Fixed-plan NPV distribution")
    a.bar(cf.year, cf.ore_t / 1e6, color=COPPER, label="Mill feed")
    a.bar(cf.year, cf.waste_t / 1e6, bottom=cf.ore_t / 1e6, color=PALE, label="Waste")
    a.set(
        xlabel="Production year",
        ylabel="Material (Mt)",
        ylim=(0, cf.mined_t.max() / 1e6 * 1.24),
    )
    a.legend(ncol=2, loc="upper left")
    b.hist(sim.npv_usd / 1e9, bins=52, color=TEAL, edgecolor="white", linewidth=0.45)
    for key, color in [("p10", COPPER), ("p50", INK), ("p90", COPPER)]:
        v = summary["risk"][key] / 1e9
        b.axvline(v, color=color, ls="--", lw=1.4)
        b.text(
            v,
            1.025,
            key.upper(),
            ha="center",
            transform=b.get_xaxis_transform(),
            fontsize=9,
            color=color,
        )
    b.set(xlabel="Pre-tax NPV (USD billions)", ylabel="Scenarios")
    save(fig, "risk")

    fig, (a, b) = panel("Horizontal continuity", "Vertical continuity")
    bins = read("variograms")
    bins = bins[(bins.phase == 0) & (bins.spacing_m == mid)]
    for ax, col, other in [(a, "h_m", "v_m"), (b, "v_m", "h_m")]:
        part = bins[bins[other] == 0].sort_values(col)
        for include, c, label in [
            (True, TEAL, "Fitted bins"),
            (False, COPPER, "Check only"),
        ]:
            data = part[part.in_fit == include]
            ax.scatter(data[col], data.gamma, s=23, color=c, label=label, zorder=4)
        ax.plot(part[col], part.fitted, color=INK, lw=1.8, label="Spherical")
        ax.set(xlabel="Lag distance (m)", ylabel="Semivariance (% Cu)²", ylim=(0, None))
        ax.legend(loc="upper left")
    save(fig, "variogram")

    with np.load(out / "estimates.npz") as store:
        est = store[f"p0_s{mid}_OK_grade"]
        observed = store[f"p0_s{mid}_sample"]
    y = 20
    # With phase 0, choose the most populated y-section intersecting a drill fence.
    y = int(blocks.y[observed].value_counts().idxmax())
    fig, axes = plt.subplots(2, 1, figsize=(12, 5.65))
    fig.subplots_adjust(left=0.075, right=0.855, top=0.9, bottom=0.13, hspace=0.49)
    section = blocks.y == y
    for ax, values, title in zip(
        axes,
        [blocks.cu_pct.to_numpy(), est],
        ["Reference grades", f"Ordinary kriging  /  {mid} m spacing"],
    ):
        image = np.full((blocks.z.max() + 1, blocks.x.max() + 1), np.nan)
        image[blocks.z[section], blocks.x[section]] = values[section]
        plot = ax.imshow(
            image,
            origin="lower",
            extent=(-10, 20 * image.shape[1] - 10, -7.5, 15 * image.shape[0] - 7.5),
            vmin=0,
            vmax=1.6,
            cmap=COPPER_MAP,
            aspect="auto",
            interpolation="nearest",
        )
        ax.set_title(
            f"{title}     ·     Y = {y * 20} m", loc="left", weight="bold", pad=8
        )
        ax.set_ylabel("Z (m)")
        ax.spines[:].set_visible(False)
    axes[-1].set_xlabel("X (m)")
    cb = fig.colorbar(plot, cax=fig.add_axes([0.89, 0.166, 0.013, 0.69]), extend="max")
    cb.set_label("Copper grade (%)")
    save(fig, "section")
