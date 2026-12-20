# PitLab · Copper pit optimization and the value of drilling

**How much economic value is lost when a mine plan is based on sparse grades?**

On the MineLib KD copper model, reducing simulated drill spacing from 160 m to 40 m lowered mean economic regret by **75.2%** across four paired grid origins. Most of the gain came from better decisions about what to send to the mill. The loss associated with the pit boundary was much smaller.

[Three-page results brief](results/PitLab_Report.pdf) · [Methods and assumptions](docs/METHODS.md) · [Demonstration and interview guide](docs/DEFENCE.md) · [Source manifest](sources.csv)

![Estimation error and economic loss at three drill spacings](results/figures/information.png)

### What changed?

| Drill grid | Mean holes | Mean metres | Kriging RMSE¹ | IDW² RMSE¹ | Pit boundary loss | Routing loss | Total regret |
|---|---:|---:|---:|---:|---:|---:|---:|
| 160 m | 34 | 3,319 | 0.203 | 0.226 | $19.8m | $266.1m | $285.9m |
| 80 m | 134.25 | 13,298 | 0.150 | 0.166 | $9.9m | $148.0m | $157.9m |
| 40 m | 539 | 53,074 | 0.112 | 0.127 | $4.2m | $66.9m | $71.0m |

¹ Copper percentage points on a common held-out set within each origin. IDW² uses inverse squared distance. Rounded components can differ from totals. Dots on the bars show grid origins.

At 160 m, an average of **23.0 Mt** would have gone to the mill even though dumping would have been more profitable at the reference grades. At 40 m that fell to **6.5 Mt**. At an assumed $150 per additional metre, the modelled gain after infill cost was **$207.4m**. This is an undiscounted, retrospective comparison on one existing block model. The true meaning of all recorded zero grades is unknown. The calculation cannot establish the expected return on a real drilling campaign.

## Run locally

Use a 64-bit Python 3.12 installation. Extract the ZIP and open a terminal **inside the PitLab folder** containing this README and app.py. Run one of the following sets of commands. Installation needs internet. Data and computed results are included for offline use afterwards.

**Windows · PowerShell or Command Prompt**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Open the local URL shown in the terminal. Stop with Ctrl+C. The dashboard uses Plotly for live 3D, with a bundled PyVista image for viewing without WebGL. No API keys or commercial software are needed.

### Five views

![Drilling value dashboard in Streamlit](docs/dashboard.png)

1. **Drilling value** opens the saved experiment. Switch estimators, change spacing and drilling cost, inspect an origin and export its 14,153 decisions. The reference economic assumptions are displayed in the sidebar.
2. **Block model** exposes the grade histogram, vertical sections and original rows.
3. **Ultimate pit** recomputes the pit with editable economics. Drag the cutaway slider and rotate the selected material.
4. **Nested pits** shows revenue shells and the weighted grade-tonnage curve within the chosen pit.
5. **Schedule & risk** recalculates cash flow and Monte Carlo risk. Open the stress test for the fixed-plan break-even price.

Use **Recalculate plan** after changing sidebar inputs. Edits to the live planning pages do not rewrite the saved drilling study. To change the reference case, edit [config.toml](config.toml), run the pipeline and restart Streamlit.

## Reproduce and test

In the following commands, use the same virtual-environment Python executable as above in place of `python`, or activate that environment first.

```bash
python -m pytest -q
python -m pitlab.pipeline --benchmarks
python -m pitlab.pipeline
```

The standard run regenerates all numerical outputs, charts and PDF without needing a graphics driver. It removes previous PyVista files so they cannot be mistaken for a changed case. The PDF then uses a shell figure on page 2. For the full 3D build, including the VTK surface and off-screen PyVista cutaway, run the following instead of the standard run.

```bash
python -m pip install -r requirements-3d.txt
python -m pitlab.pipeline --render
```

The numerical run is staged in a temporary directory before replacing the generated results. Save a copy of results before comparing different configurations. Keep input files byte-for-byte unchanged. SHA-256 checks guard against accidental data edits. The supplied Git attributes preserve line endings.

### Independent benchmark results

| MineLib model | Blocks | Required pairs | Blocks chosen | Published UPIT | Violations | IDs different from supplied solution |
|---|---:|---:|---:|---:|---:|---:|
| Newman1 | 1,060 | 3,922 | 1,059 | 26,086,899 | 0 | 0 |
| KD | 14,153 | 219,778 | 12,154 | 652,195,037 | 0 | 0 |
| Marvin | 53,271 | 650,631 | 8,516 | 1,415,655,436 | 0 | 0 |

The solver reads the original objective coefficients and precedences. Supplied decision lists are used only to check the solutions. See [benchmark output](results/benchmarks.csv) for unrounded sums.

### Custom KD plan

![Cutaway of selected KD blocks with mill feed in copper and stripped waste in teal](docs/default_cutaway.png)

*The cutaway shows material selected for extraction. Copper colour indicates mill feed and teal indicates waste. The near side is removed for visibility. Geometry follows the supplied precedence graph and excludes ramps or operational bench design.*

The custom assumptions select **12,362 blocks** with **96.55 Mt of mill feed** at **0.840% Cu** and **97.26 Mt of waste**. The stripping ratio is 1.007 t/t. The 14 revenue factors give 12 distinct block selections. Equal boundaries can still have different mill routing.

![Material by shell and grade-tonnage curve](results/figures/shells.png)

### Fixed-plan risk

| Measure | Default run |
|---|---:|
| Undiscounted pit contribution | $4.970bn |
| Schedule length | 10 years |
| Deterministic pre-tax NPV at 10% | $2.777bn |
| 10th / 50th / 90th percentile NPV | $1.966bn / $2.718bn / $3.667bn |
| Mean NPV of worst 5% | $1.587bn |
| Negative NPV draws | 0 of 10,000 |
| Break-even price with original plan and costs | $2,753/t Cu |

![Annual production and fixed-plan NPV](results/figures/risk.png)

The stress case of $2,250/t Cu produces **−$223.7m** NPV with the plan frozen. Zero losses in the default draws reflect the assumptions and finite sample. Taxes, royalties, sustaining capital, closure, dilution, rehabilitation, ramp access and detailed geotechnical design are outside this educational model.

## Repository map

| Path | Responsibility |
|---|---|
| `app.py`, `pitlab/charts.py` | Streamlit controls, interactive sections and exposed-face 3D mesh |
| `config.toml` | Economics, capacities, random seed, revenue factors and drilling experiment |
| `pitlab/data.py`, `sources.csv` | MineLib parsers, schema checks and original checksums |
| `pitlab/closure.py` | OR-Tools maximum flow, flow certificate and illustrative slope-cone builder |
| `pitlab/planning.py` | Copper routing, nested pits, grade-tonnage and within-year extraction order |
| `pitlab/finance.py`, `pitlab/prices.py` | Discounted cash flows, stochastic risk, stress cases and price calibration |
| `pitlab/geology.py`, `pitlab/experiment.py` | Sampling, anisotropic variogram, local ordinary kriging, IDW and regret |
| `pitlab/pipeline.py` | End-to-end execution and reconciliation |
| `pitlab/figures.py`, `pitlab/render.py`, `pitlab/report.py` | Figures, optional PyVista model and PDF generator |
| `data/`, `optional/` | Original KD and Newman1 data, Marvin benchmark and KD scheduling examples |
| `results/` | Reproducible CSVs, compressed predictions, JSON settings, figures and report |
| `tests/` | Brute-force graph checks, MineLib, scheduling, kriging, cash flows and app navigation |

## Attribution

D. Espinoza, M. Goycoolea, E. Moreno and A. Newman, [MineLib: A Library of Open Pit Mining Problems](https://doi.org/10.1007/s10479-012-1258-3). [MineLib](https://minelib.org/v1/) is released under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Retain that attribution and license for the bundled data and derived data products. Original MineLib files are unmodified. The transformed outputs, charts and analyses are generated by PitLab. The optional KD CPIT solution is credited to Gonzalo Muñoz.

The price-volatility input uses [IMF monthly copper prices via FRED, PCOPPUSDM](https://fred.stlouisfed.org/series/PCOPPUSDM). The raw third-party price history is excluded. Instructions for recalculating the scalar are in [Methods](docs/METHODS.md).
