"""Run with python -m streamlit run app.py."""

import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from pitlab import ROOT
from pitlab.data import load
from pitlab.planning import Economics, shells, schedule, grade_tonnage
from pitlab.finance import simulate, metrics, sensitivity, cashflow, stress
from pitlab.experiment import increments
from pitlab.charts import TEAL, INK, ORANGE, PALE, section, style, mesh

st.set_page_config(page_title="PitLab · Copper planning", page_icon="⛏", layout="wide")
OUT = ROOT / "results"
snapshot = json.loads((OUT / "summary.json").read_text())
settings = snapshot["settings"]
version = (OUT / "summary.json").stat().st_mtime_ns
st.markdown(
    """<style>
[data-testid=stMainBlockContainer]{max-width:1450px;padding-top:2.7rem}
[data-testid=stSidebar] h1{letter-spacing:-1px;color:#123b41;font-size:2rem}
[data-testid=stMetric]{background:white;padding:14px 17px;border-top:3px solid #218478;
border-radius:5px;box-shadow:0 1px 3px #123b4115}
[data-testid=stMetricValue]{font-size:1.65rem;font-weight:650;letter-spacing:-.7px}
h1,h2,h3{letter-spacing:-.035em} h1{font-size:2.15rem} h3{font-size:1.18rem}
.kicker{color:#006b61;font-size:.75rem;font-weight:700;letter-spacing:.14em}
.key{display:inline-block;height:11px;width:11px;margin-right:6px;border-radius:2px}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def deposit():
    return load()


@st.cache_data(show_spinner=False)
def plan(e, rf_values):
    shell, entry = shells(deposit(), e, rf_values)
    if not (entry <= 1).any():
        return shell, entry, None, None
    blocks, annual = schedule(deposit(), e, entry)
    return shell, entry, blocks, cashflow(annual, e)


@st.cache_data(show_spinner=False)
def stored(name, stamp):
    return pd.read_csv(OUT / f"{name}.csv")


def table(name):
    return stored(name, version)


def chart(fig):
    st.plotly_chart(
        fig,
        use_container_width=True,
        theme=None,
        config={"displaylogo": False, "scrollZoom": False},
    )


def cards(*items):
    for col, (name, value) in zip(st.columns(len(items)), items):
        col.metric(name, value)


def export(frame, label, name):
    st.download_button(
        label, frame.to_csv(index=False).encode(), file_name=name, mime="text/csv"
    )


def key():
    st.markdown(
        f'<span class="key" style="background:{ORANGE}"></span>Mill feed &nbsp;&nbsp;'
        f'<span class="key" style="background:{PALE}"></span>Waste',
        unsafe_allow_html=True,
    )


def bn(x):
    return f"${x / 1e9:,.3f}B" if abs(x) >= 1e9 else f"${x / 1e6:,.1f}M"


def live_controls():
    base = settings["economics"]
    with st.sidebar.form("economic"):
        st.markdown("**Planning assumptions**")
        p = st.number_input(
            "Copper · USD/t metal", 1000.0, 25000.0, float(base["price"]), 250.0
        )
        r = st.slider("Recovery (%)", 40.0, 99.0, float(base["recovery"] * 100), 0.5)
        mn = st.number_input(
            "Mining · USD/t moved", 0.1, 30.0, float(base["mining"]), 0.25
        )
        pr = st.number_input(
            "Processing · USD/t feed", 1.0, 100.0, float(base["processing"]), 0.5
        )
        cap = st.number_input(
            "Initial capital · USD million", 0.0, 10000.0, base["capex"] / 1e6, 50.0
        )
        rate = st.slider("Discount rate (%)", 0.0, 30.0, 100.0 * base["discount"], 0.5)
        a = st.number_input(
            "Mine limit · Mt/year", 2.0, 100.0, base["mine_limit"] / 1e6, 1.0
        )
        b = st.number_input(
            "Mill limit · Mt/year", 2.0, 100.0, base["mill_limit"] / 1e6, 1.0
        )
        st.form_submit_button("Recalculate plan", type="primary", width="stretch")
    return Economics(p, r / 100, mn, pr, cap * 1e6, rate / 100, a * 1e6, b * 1e6)


def show_deposit(m):
    st.title("Copper block model")
    st.write("Explore the reference grades before changing the mine plan.")
    cards(
        ("Blocks", f"{len(m.grade):,}"),
        ("Model mass", f"{m.tonnes.sum() / 1e6:.2f} Mt"),
        ("Weighted Cu", f"{np.average(m.grade, weights=m.tonnes):.3f}%"),
        ("Recorded zero", f"{(m.grade == 0).mean():.1%}"),
    )
    c, d = st.columns([3, 2])
    with c:
        st.subheader("Vertical section")
        y = st.slider("Y grid row", 0, int(m.grid[:, 1].max()), 20, key="geol_y")
        chart(section(m, m.grade, y))
    with d:
        st.subheader("Grade distribution")
        minimum = st.slider("Minimum Cu grade (%)", 0.0, 1.8, 0.0, 0.05)
        sub = m.grade >= minimum
        f = go.Figure(
            go.Histogram(
                x=m.grade[sub],
                y=m.tonnes[sub] / 1e6,
                histfunc="sum",
                nbinsx=32,
                marker_color=TEAL,
            )
        )
        chart(
            style(
                f.update_layout(xaxis_title="Cu (%)", yaxis_title="Material (Mt)"), 255
            )
        )
        st.caption(
            f"{sub.sum():,} blocks · {m.tonnes[sub].sum() / 1e6:.2f} Mt above or at cut-off"
        )
    st.caption(
        "20 × 20 × 15 m blocks. Distances are relative to the grid origin. Zero is retained as recorded. No assay provenance is assumed."
    )
    with st.expander("Inspect original rows and solver checks"):
        st.dataframe(m.blocks, width="stretch", hide_index=True, height=250)
        st.dataframe(table("benchmarks"), hide_index=True)
        export(m.blocks, "Export source table", "kd_blocks.csv")


def show_pit(m, e, shell, entry, blocks):
    st.title("Ultimate pit")
    st.write(
        "The optimal selection pays for its required overburden. Adjust costs or metal price in the sidebar to solve again."
    )
    row = shell[shell.factor == 1].iloc[0]
    cards(
        ("Undiscounted value", bn(row.at_factor_usd)),
        ("Mill feed", f"{row.ore_t / 1e6:.2f} Mt"),
        ("Waste / feed", f"{row.strip:.2f}×"),
        ("Selected blocks", f"{int(row.blocks):,}"),
    )
    st.subheader("Material inside the pit limit")
    cut = st.slider(
        "Hide rows below this Y index",
        0,
        int(m.grid[entry <= 1, 1].max()),
        min(16, int(m.grid[entry <= 1, 1].max())),
        key="clip",
    )
    key()
    chart(mesh(m, (entry <= 1) & (m.grid[:, 1] >= cut), blocks.mill.to_numpy()))
    st.caption(
        "Rotate or zoom the cutaway. Only the visible geometry is clipped. Totals cover the entire pit."
    )
    export(blocks, "Download decisions and sequence", "block_decisions.csv")
    with st.expander("Benchmark comparison and saved PyVista view"):
        st.write(
            "The official MineLib objective uses different block values. This table and image are from the saved run."
        )
        st.dataframe(table("benchmarks"), hide_index=True)
        if (OUT / "figures/pit.png").exists():
            st.image(str(OUT / "figures/pit.png"))
    st.caption(
        f"Marginal processing cut-off {e.cutoff:.3f}% Cu · supplied 45° precedences · {int(row.violations)} violations"
    )


def show_shells(m, e, shell, entry):
    st.title("Nested pits and cut-offs")
    st.write(
        "Revenue factors multiply the selling price. Each point is a new optimum, including its routing decisions."
    )
    rf = st.select_slider("Revenue factor", options=shell.factor.tolist(), value=1.0)
    row = shell[shell.factor == rf].iloc[0]
    cards(
        ("Copper price", f"${rf * e.price:,.0f}/t"),
        ("Total moved", f"{(row.ore_t + row.waste_t) / 1e6:.2f} Mt"),
        ("At factor", bn(row.at_factor_usd)),
        ("At base price", bn(row.base_rescored_usd)),
    )
    a, b = st.columns(2)
    with a:
        st.subheader("Tonnage in each shell")
        f = go.Figure()
        for name, y, col in [
            ("Mill feed", shell.ore_t, ORANGE),
            ("Waste", shell.waste_t, PALE),
        ]:
            f.add_scatter(
                x=shell.factor,
                y=y / 1e6,
                stackgroup="a",
                name=name,
                line_color=col,
                fillcolor=col,
            )
        f.add_vline(x=rf, line_dash="dot", line_color=INK)
        chart(
            style(
                f.update_layout(
                    xaxis_title="Revenue factor", yaxis_title="Material (Mt)"
                )
            )
        )
    with b:
        st.subheader("Grade and tonnage inside selected pit")
        gt = grade_tonnage(m.grade, m.tonnes, entry <= rf, e.recovery)
        d = gt[gt.domain == "Pit"]
        f = make_subplots(specs=[[{"secondary_y": True}]])
        f.add_scatter(x=d.cutoff_pct, y=d.tonnes / 1e6, name="Mt", line_color=TEAL)
        f.add_scatter(
            x=d.cutoff_pct,
            y=d.mean_pct,
            name="Mean Cu (%)",
            line_color=ORANGE,
            secondary_y=True,
        )
        f.update_layout(
            xaxis_title="Cu cut-off (%)",
            yaxis_title="Material (Mt)",
            yaxis2_title="Mean Cu (%)",
        )
        chart(style(f))
    y = st.slider("Cross-section · Y row", 0, 41, 20)
    values = np.where(entry <= rf, entry, np.nan)
    chart(section(m, values, y, "First RF", shell.factor.max(), "Viridis"))
    st.caption(
        "The cross-section colours blocks by first inclusion. A blank section means the shell does not intersect this row."
    )
    st.dataframe(shell, hide_index=True)
    export(shell, "Download shell results", "shells.csv")
    export(gt, "Download grade-tonnage curves", "grade_tonnage.csv")


def show_risk(e, annual):
    st.title("Production and NPV risk")
    st.write(
        "The sequence and destinations stay fixed across scenarios. Every financial input is in constant USD."
    )
    with st.expander("Scenario distributions and random seed"):
        risk = settings["risk"].copy()
        a, b, c = st.columns(3)
        for key, label, col in [
            ("price_sigma", "Price log σ", a),
            ("mining_sigma", "Mining log σ", b),
            ("processing_sigma", "Processing log σ", c),
        ]:
            risk[key] = col.number_input(
                label, 0.0, 1.0, float(risk[key]), 0.01, format="%.5f"
            )
        risk["recovery_sd"] = a.number_input(
            "Recovery SD", 0.0, 0.09, risk["recovery_sd"], 0.005, format="%.3f"
        )
        risk["seed"] = b.number_input("Seed", 0, 2**32 - 1, risk["seed"])
        risk["draws"] = c.number_input("Scenarios", 100, 100000, risk["draws"], 1000)
        st.caption(
            "One independent draw per driver per mine life. Price volatility uses the IMF 2015–25 series. Costs and recovery are illustrative."
        )
    draws = simulate(annual, e, **risk)
    r = metrics(draws)
    cards(
        ("Base NPV", bn(annual.cumulative_pv_usd.iloc[-1])),
        ("10th percentile", bn(r["p10"])),
        ("Median NPV", bn(r["p50"])),
        ("90th percentile", bn(r["p90"])),
    )
    a, b = st.columns(2)
    with a:
        st.subheader("Annual mining and processing")
        f = go.Figure()
        for col, name, color in [
            ("ore_t", "Mill feed", ORANGE),
            ("waste_t", "Waste", PALE),
        ]:
            f.add_bar(x=annual.year, y=annual[col] / 1e6, name=name, marker_color=color)
        chart(
            style(
                f.update_layout(
                    barmode="stack", xaxis_title="Year", yaxis_title="Material (Mt)"
                )
            )
        )
    with b:
        st.subheader("NPV distribution")
        fig = go.Figure(
            go.Histogram(x=draws.npv_usd / 1e9, nbinsx=60, marker_color=TEAL)
        )
        for label in ["p10", "p50", "p90"]:
            fig.add_vline(x=r[label] / 1e9, line_color=INK, line_dash="dot")
        chart(
            style(
                fig.update_layout(
                    xaxis_title="NPV (USD billions)", yaxis_title="Scenarios"
                )
            )
        )
    losses = int((draws.npv_usd < 0).sum())
    st.write(
        f"**{losses:,} of {len(draws):,} scenarios** had negative NPV ({r['loss_probability']:.2%}). Mean NPV in the worst 5% was **{bn(r['tail_mean'])}**."
    )
    st.caption(
        "Zero observed losses do not rule out losses. No taxes, royalties, sustaining capital or closure charges are modelled."
    )
    a, b = st.columns(2)
    with a:
        st.subheader("Cumulative discounted cash flow")
        f = go.Figure(
            go.Scatter(
                x=[0, *annual.year],
                y=[-e.capex / 1e6, *list(annual.cumulative_pv_usd / 1e6)],
                line_color=TEAL,
            )
        )
        chart(
            style(f.update_layout(xaxis_title="Year", yaxis_title="USD millions"), 270)
        )
    with b:
        st.subheader("Sensitivity to each input")
        s = sensitivity(draws)
        f = go.Figure(
            go.Bar(
                y=s.driver,
                x=s.rho,
                orientation="h",
                marker_color=np.where(s.rho >= 0, TEAL, ORANGE),
            )
        )
        chart(
            style(
                f.update_layout(
                    xaxis_title="Spearman correlation with NPV", xaxis_range=[-1, 1]
                ),
                270,
            )
        )
    scenarios = stress(annual, e)
    with st.expander("Stress test the fixed plan"):
        st.markdown(
            f"At base operating costs, the plan breaks even at **USD {scenarios.break_even_price.iloc[0]:,.0f}/t Cu**. The table shows NPV in USD millions."
        )
        grid = (
            scenarios.pivot(
                index="cost_factor", columns="price_factor", values="npv_usd"
            )
            / 1e6
        )
        grid.columns = [f"{v:.0%} price" for v in grid.columns]
        grid.index = [f"{v:.0%} costs" for v in grid.index]
        st.dataframe(grid.round(1))
        export(scenarios, "Download stress test", "stress.csv")
    st.dataframe(annual, hide_index=True)
    export(annual, "Download yearly cash flows", "annual.csv")
    export(draws, "Download simulation draws", "simulations.csv")


def show_info(m):
    st.title("How much is closer drilling worth?")
    st.write(
        "Choose the pit and destinations from sparse samples, then score those decisions on the original KD grades."
    )
    frame = table("drilling")
    c1, c2, c3 = st.columns(3)
    method = c1.selectbox(
        "Estimator",
        ["OK", "IDW"],
        format_func=lambda v: "Ordinary kriging" if v == "OK" else "Inverse distance²",
    )
    spacing = settings["experiment"]["spacing_m"]
    step = c2.selectbox("Drill spacing (m)", spacing, index=len(spacing) // 2)
    cost = c3.number_input(
        "Drilling cost · USD/m",
        0.0,
        50000.0,
        float(settings["experiment"]["drill_usd_m"]),
        50.0,
    )
    data = frame[frame.method == method]
    means = data.groupby("spacing_m").mean(numeric_only=True).loc[spacing]
    row = means.loc[step]
    first = means.iloc[0]
    net = first.regret_usd - row.regret_usd - cost * (row.metres - first.metres)
    cards(
        ("Mean drill metres", f"{row.metres:,.0f}"),
        ("RMSE · Cu points", f"{row.rmse:.3f}"),
        ("Mean regret", bn(row.regret_usd)),
        (f"Net vs {spacing[0]} m", bn(net)),
    )
    st.caption(
        "Averages across paired grid origins. Regret is the lost undiscounted value compared with planning from all grades. Net gain subtracts additional drilling cost."
    )
    a, b = st.columns(2)
    labels = [f"{s} m" for s in spacing]
    with a:
        st.subheader("Where value was lost")
        f = go.Figure()
        for col, name, color in [
            ("routing_usd", "Routing", TEAL),
            ("geometry_usd", "Pit boundary", INK),
        ]:
            f.add_bar(x=labels, y=means[col] / 1e6, name=name, marker_color=color)
        f.add_scatter(
            x=[f"{x} m" for x in data.spacing_m],
            y=data.regret_usd / 1e6,
            mode="markers",
            name="Individual origins",
            marker=dict(color=ORANGE, size=7, line_width=1, line_color="white"),
        )
        chart(
            style(f.update_layout(barmode="stack", yaxis_title="Loss (USD millions)"))
        )
    with b:
        st.subheader("Estimation error")
        f = go.Figure()
        for tag, label, col in [("OK", "Kriging", TEAL), ("IDW", "IDW²", ORANGE)]:
            d = frame[frame.method == tag].groupby("spacing_m").rmse.mean().loc[spacing]
            f.add_scatter(
                x=labels,
                y=d,
                mode="lines+markers",
                name=label,
                line=dict(color=col, width=3),
            )
        chart(
            style(
                f.update_layout(
                    yaxis_title="RMSE (Cu percentage points)", yaxis_rangemode="tozero"
                )
            )
        )
    st.subheader("Incremental benefit from infill")
    inc = increments(data, cost)
    summary = (
        inc.groupby(["from_m", "spacing_m"], sort=False)[
            ["extra_m", "benefit_usd", "net_usd"]
        ]
        .mean()
        .reset_index()
    )
    summary["break_even_usd_m"] = summary.benefit_usd / summary.extra_m
    summary.columns = [
        "From (m)",
        "To (m)",
        "Extra metres",
        "Gross USD",
        "Net USD",
        "Break-even USD/m",
    ]
    st.dataframe(summary.map(lambda n: f"{n:,.0f}"), hide_index=True, width="stretch")
    st.caption(
        "The break-even rate divides mean gross benefit by mean extra metres. These are retrospective scenarios on one model, without scheduling or discounting."
    )
    st.divider()
    st.subheader("Inspect an individual drilling campaign")
    phase = st.selectbox(
        "Grid origin",
        data.phase.unique().tolist(),
        format_func=lambda x: f"{x + 1}   ·   {settings['experiment']['offsets'][x]} grid cells",
    )
    label = f"p{phase}_s{step}"
    with np.load(OUT / "estimates.npz") as arch:
        sample = arch[label + "_sample"]
        pred = arch[f"{label}_{method}_grade"]
        mask = arch[f"{label}_{method}_pit"]
        route = arch[f"{label}_{method}_mill"]
        common = ~arch[f"p{phase}_s{spacing[-1]}_sample"]
    collars = table("collars")
    holes = collars[(collars.phase == phase) & (collars.spacing_m == step)]
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{len(holes)} vertical holes**")
        loc = np.unique(m.grid[:, :2], axis=0) * 20
        f = go.Figure(
            go.Scatter(
                x=loc[:, 0],
                y=loc[:, 1],
                mode="markers",
                marker=dict(color="#d5e5e2", size=5),
                hoverinfo="skip",
            )
        )
        f.add_scatter(
            x=holes.x * 20,
            y=holes.y * 20,
            mode="markers",
            marker=dict(color=TEAL, size=6),
            text=holes.metres,
            hovertemplate="X %{x} · Y %{y}<br>%{text} m drilled<extra></extra>",
        )
        chart(
            style(
                f.update_layout(
                    showlegend=False, xaxis_title="X (m)", yaxis_title="Y (m)"
                ),
                290,
            )
        )
    with b:
        st.markdown("**Common held-out blocks**")
        f = go.Figure(
            go.Histogram2d(
                x=m.grade[common],
                y=pred[common],
                nbinsx=46,
                nbinsy=46,
                colorscale="Teal",
                zmax=40,
                colorbar=dict(title="Count", thickness=10),
            )
        )
        f.add_scatter(
            x=[0, 1.9], y=[0, 1.9], mode="lines", line=dict(color=ORANGE, dash="dot")
        )
        chart(
            style(
                f.update_layout(
                    showlegend=False,
                    xaxis_title="Reference Cu (%)",
                    yaxis_title="Estimated Cu (%)",
                ),
                290,
            )
        )
        st.caption(
            "Colour saturates at 40 blocks per bin. The dotted line marks perfect predictions."
        )
    y = st.slider("Compare sections · Y row", 0, 41, 20)
    st.markdown("**Reference**")
    chart(section(m, m.grade, y))
    st.markdown("**Estimated**")
    chart(section(m, pred, y))
    selection = m.blocks[["id", "x", "y", "z", "cu_pct"]].assign(
        sampled=sample, held_out=common, estimate_pct=pred, pit=mask, mill=route
    )
    export(selection, "Export this campaign", "campaign.csv")
    export(inc, "Export paired comparisons", "infill.csv")
    with st.expander("Variogram and model limits"):
        case = data[(data.spacing_m == step) & (data.phase == phase)].iloc[0]
        st.write(
            f"Fitted horizontal range {case.horizontal:.0f} m · vertical range {case.vertical:.0f} m · nugget {case.nugget:.4f}. IDW uses the same distance scaling."
        )
        vari = table("variograms")
        v = vari[(vari.phase == phase) & (vari.spacing_m == step)]
        a, b = st.columns(2)
        for col, x, other, label in [
            (a, "h_m", "v_m", "Horizontal"),
            (b, "v_m", "h_m", "Vertical"),
        ]:
            subset = v[v[other] == 0].sort_values(x)
            fig = go.Figure()
            for incl, tag, color in [(True, "Fit", TEAL), (False, "Check", ORANGE)]:
                q = subset[subset.in_fit == incl]
                fig.add_scatter(
                    x=q[x], y=q.gamma, mode="markers", name=tag, marker_color=color
                )
            fig.add_scatter(
                x=subset[x], y=subset.fitted, mode="lines", name="Model", line_color=INK
            )
            with col:
                chart(
                    style(
                        fig.update_layout(
                            xaxis_title=label + " lag (m)", yaxis_title="Semivariance"
                        ),
                        300,
                    )
                )
        st.caption(
            "Block-scale samples, recorded zeros retained. Long vertical lags depart from the fitted model. Grid origins measure layout sensitivity, not independent geological realizations."
        )


st.sidebar.title("PitLab")
st.sidebar.caption("KD   /   ARIZONA COPPER")
pages = [
    "Drilling value",
    "Block model",
    "Ultimate pit",
    "Nested pits",
    "Schedule & risk",
]
page = st.sidebar.radio("Workspace", pages, label_visibility="collapsed")
st.sidebar.divider()
m = deposit()
st.markdown(
    '<div class="kicker">MINE PLANNING &nbsp; / &nbsp; KD COPPER &nbsp; / &nbsp; '
    + page.upper()
    + "</div>",
    unsafe_allow_html=True,
)
if page == "Drilling value":
    st.sidebar.markdown("**Saved experiment**")
    e = Economics(**settings["economics"])
    st.sidebar.write(
        f"Copper · ${e.price:,.0f}/t\n\nRecovery · {e.recovery:.0%}\n\nMining · ${e.mining:,.2f}/t\n\nProcessing · ${e.processing:,.2f}/t"
    )
    st.sidebar.caption(
        "This study uses saved base economics. Live changes on other pages do not affect it."
    )
    show_info(m)
elif page == "Block model":
    show_deposit(m)
else:
    e = live_controls()
    shell, entry, blocks, cf = plan(e, tuple(settings["experiment"]["factors"]))
    if page == "Nested pits":
        show_shells(m, e, shell, entry)
    elif blocks is None:
        st.warning(
            "The best base pit is empty. Increase the price or reduce costs to evaluate a producing plan."
        )
    elif page == "Ultimate pit":
        show_pit(m, e, shell, entry, blocks)
    else:
        show_risk(e, cf)
st.sidebar.divider()
st.sidebar.caption(
    "Educational model · MineLib CC BY-SA 3.0 · No operational design or valuation advice."
)
st.sidebar.link_button("MineLib source ↗", "https://minelib.org/v1/kd.xhtml")
