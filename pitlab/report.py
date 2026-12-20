"""Build a short, reproducible field report from the saved tables and figures."""

import json
import pandas as pd
from matplotlib import get_data_path
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

INK = "#163744"
TEAL = "#006f67"
RUST = "#ae5024"
MUTE = "#49666d"
TINT = "#ebf3f0"
W, H = 620, 850


class Report:
    def __init__(self, root):
        self.root = root
        self.c = canvas.Canvas(
            str(root / "PitLab_Report.pdf"), pagesize=(W, H), invariant=1
        )
        self.c.setTitle("PitLab | Copper pit planning and the value of drilling")
        self.c.setAuthor("PitLab")
        for name, suffix in [("Reg", ""), ("Bold", "-Bold")]:
            file = Path(get_data_path()) / "fonts" / "ttf" / f"DejaVuSans{suffix}.ttf"
            pdfmetrics.registerFont(TTFont(name, str(file)))

    def text(self, x, y, s, size=10, color=INK, bold=False, right=False):
        self.c.setFont("Bold" if bold else "Reg", size)
        self.c.setFillColor(HexColor(color))
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x, H - y, s)

    def box(self, x, y, w, h, color=TINT):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def para(self, y, text, size=10.4, width=538, x=40, color=INK):
        for line in simpleSplit(text, "Reg", size, width):
            self.text(x, y, line, size, color)
            y += size * 1.47
        return y

    def page(self, n, label, title):
        self.box(0, 0, W, 6, TEAL)
        self.text(40, 40, "PITLAB    /    KD COPPER", 10, TEAL, True)
        self.text(580, 40, label.upper(), 9, MUTE, True, True)
        self.text(40, 84, title, 24, INK, True)
        self.box(40, 803, 540, 1)
        self.text(
            40,
            823,
            "MineLib   /   Arizona copper deposit     •     Educational case study",
            8.3,
            MUTE,
        )
        self.text(580, 823, f"0{n}    /    03", 8.5, TEAL, True, True)

    def stats(self, y, items):
        self.box(40, y, 540, 68)
        for i, (caption, value) in enumerate(items):
            x = 52 + i * 180
            self.text(x, y + 20, caption.upper(), 8.3, TEAL, True)
            self.text(x, y + 49, value, 17, INK, True)

    def image(self, y, name, height):
        self.c.drawImage(
            str(self.root / "figures" / f"{name}.png"),
            34,
            H - y - height,
            width=552,
            height=height,
            preserveAspectRatio=True,
            anchor="c",
        )

    def table(self, y, rows, colx):
        for i, row in enumerate(rows):
            top = y + i * 24
            if i % 2 == 0:
                self.box(40, top, 540, 24, INK if i == 0 else TINT)
            for j, (cell, x) in enumerate(zip(row, colx)):
                self.text(
                    x,
                    top + 16,
                    cell,
                    9,
                    "#ffffff" if not i else INK,
                    not i or not j,
                    j != 0,
                )


def report(root):
    data = json.loads((root / "summary.json").read_text())
    settings = data["settings"]
    econ = settings["economics"]
    exp = settings["experiment"]

    def read(name):
        return pd.read_csv(root / (name + ".csv"))

    ok = (
        read("spacing_means")
        .query("method=='OK'")
        .sort_values("spacing_m", ascending=False)
    )
    a, b = ok.iloc[0], ok.iloc[-1]
    delta = a.regret_usd - b.regret_usd
    change = delta / a.regret_usd if a.regret_usd else 0
    extra = b.metres - a.metres
    rate = exp["drill_usd_m"]
    margin = delta - extra * rate
    base = read("shells").query("factor==1").iloc[0]
    r = Report(root)
    r.page(1, "01   /   Drilling experiment", "What did closer drilling change?")
    r.para(
        114,
        f"On MineLib’s KD model, moving from {a.spacing_m:.0f} m to {b.spacing_m:.0f} m spacing changed mean economic regret from ${a.regret_usd / 1e6:.1f}m to ${b.regret_usd / 1e6:.1f}m. Regret measures the value lost by planning with estimated grades, relative to a plan built with every recorded grade.",
    )
    r.stats(
        171,
        [
            ("Reduction in regret", f"{change:.1%}"),
            ("Gross gain", f"${delta / 1e6:.1f}m"),
            ("Net at USD %.0f/m" % rate, f"${margin / 1e6:.1f}m"),
        ],
    )
    r.image(256, "information", 190)
    r.para(
        459,
        "Dots show individual grid origins. Bars show mean kriging losses. IDW² uses inverse squared distance.",
        8.6,
        color=MUTE,
    )
    r.text(
        40, 496, "The cost of sending material to the wrong destination", 13, INK, True
    )
    share = a.routing_usd / a.regret_usd if a.regret_usd else 0
    r.para(
        519,
        f"At {a.spacing_m:.0f} m, routing accounted for {share:.1%} of the loss. An average of {a.false_ore_t / 1e6:.1f} Mt sent to the mill would have been cheaper to dump. At {b.spacing_m:.0f} m that fell to {b.false_ore_t / 1e6:.1f} Mt. Both the pit and the destinations were fixed before the original grades were used to score each plan.",
    )
    rows = [
        ["Grid", "Mean holes", "Metres", "Grade RMSE", "Scored USD m", "Loss USD m"]
    ]
    for d in ok.itertuples():
        rows.append(
            [
                f"{d.spacing_m} m",
                f"{d.holes:,.1f}",
                f"{d.metres:,.0f}",
                f"{d.rmse:.3f}",
                f"{d.realized_usd / 1e6:,.1f}",
                f"{d.regret_usd / 1e6:.1f}",
            ]
        )
    r.table(577, rows, [50, 180, 262, 352, 466, 570])
    r.para(
        701,
        f"All values above are undiscounted averages over {len(exp['offsets'])} paired grid origins. The net comparison charges ${rate:,.0f} for each of {extra:,.0f} additional metres. It omits changes in timing, capital and production capacity. These scenarios measure decisions on one existing model and cannot establish an optimal field drilling budget.",
        9.8,
        color=MUTE,
    )
    r.c.showPage()

    r.page(2, "02   /   Planning and economics", "From block values to cash flow")
    r.para(
        112,
        f"A maximum-closure solver selected {int(base.blocks):,} blocks under the supplied slope constraints. A whole-block schedule then worked through the nested shells, limiting each year to {econ['mine_limit'] / 1e6:g} Mt mined and {econ['mill_limit'] / 1e6:g} Mt milled.",
    )
    r.stats(
        161,
        [
            ("Undiscounted value", f"${data['reference_usd'] / 1e9:.3f}bn"),
            ("Mill feed", f"{base.ore_t / 1e6:.2f} Mt"),
            ("Pre-tax NPV", f"${data['npv_usd'] / 1e9:.3f}bn"),
        ],
    )
    has_mesh = (root / "figures/pit.png").exists()
    r.image(240, "pit" if has_mesh else "shells", 182)
    r.para(
        436,
        "Cutaway at Y = 320 m. Copper colour marks mill feed. Teal marks stripped waste."
        if has_mesh
        else "Shells use a price multiplier. The grade curve uses the base pit and original tonnages.",
        8.8,
        color=MUTE,
    )
    r.image(451, "risk", 178)
    risk = data["risk"]
    simulations = settings["risk"]["draws"]
    r.text(40, 655, "What the downside scenario includes", 13, INK, True)
    r.para(
        678,
        f"The plan lasts {data['years']} years. In {simulations:,} fixed-plan scenarios the 10th and 90th percentile NPVs were ${risk['p10'] / 1e9:.2f}bn and ${risk['p90'] / 1e9:.2f}bn. The worst 5% averaged ${risk['tail_mean'] / 1e9:.2f}bn. {round(risk['loss_probability'] * simulations):,} draws lost money. The simulated loss frequency is conditional on the chosen distributions.",
        10,
    )
    r.para(
        743,
        f"Illustrative inputs include ${econ['price']:,.0f}/t Cu, {econ['recovery']:.0%} recovery, ${econ['mining']:.2f}/t mined, ${econ['processing']:.2f}/t milled, ${econ['capex'] / 1e6:g}m upfront and {econ['discount']:.0%} discounting. No tax, royalties, sustaining capital, dilution or closure cost. The schedule is a heuristic.",
        9.3,
        color=MUTE,
    )
    r.c.showPage()

    r.page(3, "03   /   Validation", "How the estimates were checked")
    r.para(
        112,
        f"Vertical columns of model blocks stand in for holes. Ordinary kriging uses {exp['neighbors']} nearby samples and a spherical variogram fitted only to the sampled grades. Grade errors use the same unsampled blocks across spacings within each grid origin.",
    )
    r.image(158, "section", 208)
    r.image(377, "variogram", 175)
    r.para(
        570,
        "The plots show the first origin at the middle spacing. The long vertical lags rise above the fitted sill. The model is intended for local estimates. Of 14,153 KD blocks, 8,068 record zero Cu. Those values were retained, and the meaning of each zero is uncertain.",
        9.8,
        color=MUTE,
    )
    r.text(
        40,
        634,
        "Independent solves using the original MineLib economics",
        12,
        INK,
        True,
    )
    rows = [["Instance", "Blocks", "Dependencies", "Objective¹", "Violations"]]
    for d in read("benchmarks").itertuples():
        rows.append(
            [
                d.instance,
                f"{d.blocks:,}",
                f"{d.arcs:,}",
                f"{d.calculated:,.0f}",
                str(d.violations),
            ]
        )
    r.table(648, rows, [50, 196, 328, 466, 568])
    r.para(
        764,
        "¹ All three rounded objectives match MineLib. Data © MineLib authors, CC BY-SA 3.0, minelib.org/v1/. Price risk uses IMF copper prices via FRED, series PCOPPUSDM, 2015–2025. Full sources and equations are in the repository.",
        8.4,
        color=MUTE,
    )
    r.c.showPage()
    r.c.save()


if __name__ == "__main__":
    from . import ROOT

    report(ROOT / "results")
