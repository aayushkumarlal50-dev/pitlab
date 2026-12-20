# Engineering methods and audit trail

## Data and units

All original files are bundled. If a checksum fails, replace the exact file from the URL in [sources.csv](../sources.csv). Use the direct download, preserve the extension and avoid spreadsheet resaves. [MineLib’s file specification](minelib_format.pdf) describes whitespace, colon delimiters and percent comments. The block schema varies by deposit. All joins use the zero-based block ID.

[Newman1](https://minelib.org/v1/newman1.xhtml) is a small solver check. [Marvin](https://minelib.org/v1/marvin.xhtml) is a larger two-metal benchmark. [KD](https://minelib.org/v1/kd.xhtml) supplies the copper grades and dimensions for every custom experiment. The optional KD CPIT files illustrate a different scheduling problem with 12 periods, a 10 million ton processing limit and 15% discounting. They do not drive the custom schedule.

KD columns are ID, x, y, z, block mass, block value, destination, Cu percent and processing contribution. The supplied benchmark relationship is block value = processing contribution − 0.75 × block mass. The UPIT coefficients already include mining. The instance page uses “tons” without an explicit short/metric distinction. The custom scenario assumes metric tonnes. A full 20 × 20 × 15 m block at 16,380 t would have density 2.73 t/m³. Use each supplied mass, since the values vary.

Treat grid positions as **relative centre coordinates** (20x, 20y, 15z) m. There is no surveyed origin. The original data contain 8,068 zero-Cu records and 154 positive-Cu waste records. Preserve both. A zero could reflect a modelling convention. A synthetic drillhole through blocks is a sample of a model with block support, not a new physical assay.

## Optimization

Each row in .prec contains an ID, a count and that many required IDs. For each pair (i,j), selecting i requires j. A 45° angle from horizontal means a vertical rise h projects a horizontal distance h/tan(45°). The illustrative cone function checks centre distances for one or several levels. Grid discretization, trimming and redundant arcs can differ between generators. All reported pits use MineLib’s supplied graph. In KD a one-bench rise of 15 m is less than the horizontal centre spacing of 20 m, so a one-level centre rule would omit lateral neighbours.

For each signed block value v, put an arc from the source to a profitable block with capacity v, or from a loss block to the sink with capacity −v. Add i → j with capacity one more than all positive integer capacities combined. Cutting even one such arc costs more than choosing the empty pit. The source side of a minimum cut is a closed pit.

The solver scales coefficients by 10⁶ and rounds to int64. It checks overflow, feasibility and the identity **selected scaled value = sum of positive capacities − max flow**. Financial totals use the original floating-point values. All three official objectives agree when rounded to the published units. For other graphs a tie could yield multiple valid selections.

## Custom economics

| Parameter | Default | Interpretation |
|---|---:|---|
| Cu price | USD 9,000/t | Scenario price per tonne of recovered copper |
| Recovery | 88% | Constant metal recovery in the deterministic case |
| Mining | USD 2.50/t | All extracted material |
| Processing | USD 10/t | Mill feed only |
| Capital | USD 300m | Paid at year zero |
| Discount | 10% | Real annual rate and end-year operating flows |
| Annual capacities | 25 Mt mine, 10 Mt mill | Hard upper bounds on whole blocks |
| Additional drilling | USD 150/m | Illustrative all-in variable cost |

The inputs are illustrative student assumptions. Only the volatility scalar is calibrated to the external price history. No selling deductions, payability adjustments, inflation, financing, capital replacement, fixed overheads or taxes are included.

For Cu grade g in percent, recovery R, price P, revenue factor f and costs c:

```text
mill margin per t = (g / 100) × R × P × f − processing cost
block contribution = block tonnes × (max(0, mill margin) − mining cost)
processing cut-off (%) = 100 × processing cost / (R × P × f)
```

Mining applies to both destinations. A block with positive mill margin can still have negative total contribution. It can be worth processing if extraction is unavoidable. A zero margin is routed to waste. Raw destinations and original processing contributions are never used in the custom decision rule.

Revenue factors scale the gross price only. The code tests set inclusion at every step. first_rf records the first factor at which a block is selected. Blank means never selected in the sweep. The grade-tonnage curves include grades greater than or equal to each test cut-off, report weighted grades, and leave grade undefined when there is no material. The model curve includes waste and is not a reserve estimate.

## Scheduling and uncertainty

The scheduler ranks selected blocks by earliest shell, descending elevation and ID. Each year it scans this order, deferring blocks that would exceed either capacity or whose predecessors remain unmined. Same-year extraction is allowed in strict sequence. No fractional blocks, blending, stockpiles, fleet constraints or minimum working width. Year zero and sequence −1 identify unselected rows in blocks.csv. The sequence is a feasible heuristic for these simplified constraints.

For each year, multiply feed tonnes by the grade fraction to get contained Cu. Apply recovery and price, then deduct mining and processing expenditure. The sum of these operating flows must match the undiscounted optimum before CAPEX. Discount years 1 through T and subtract initial capital once. The schedule optimizes neither discounting nor operational access.

Each of 10,000 scenarios uses a single persistent draw per driver on the fixed schedule. For log standard deviation s, the multiplier is exp(sZ − s²/2) for a standard normal Z. Its mean is one. Price, mining and processing multipliers are independent with log standard deviations 0.16077, 0.15 and 0.12. Recovery has a beta distribution with mean 0.88 and standard deviation 0.025. The risk code discounts annual quantities once, then prices those totals per scenario. A zero-uncertainty test reconciles with the annual cash flow.

Price calibration uses 132 monthly IMF observations from January 2015 to December 2025, expressed in nominal USD per metric tonne. Take the sample standard deviation of 131 monthly log changes and multiply by √12. Using this annual volatility as the scale of a permanent mine-life price shock is a **stress assumption**. It does not give a forecast of long-run average price uncertainty or model mean reversion.

```bash
python -m pitlab.prices
python -m pitlab.prices copper.csv
```

The first command reads [FRED CSV](https://fred.stlouisfed.org/graph/fredgraph.csv?id=PCOPPUSDM) online. The second accepts a local download with the date column first and PCOPPUSDM second. Either prints the scalar. The offline run reads the recorded value in config.toml. Revised history could change the recalculation.

Percentiles use the ordinary cumulative distribution convention. P10 is the lower 10th percentile. Tail mean averages the lowest 5% of observations. Spearman correlations describe monotonic sensitivity. The stress table holds production fixed and crosses 25–125% of price with 100–150% of operating costs. The break-even price equals capital plus discounted operating costs divided by discounted recovered metal.

## Geostatistical experiment

1. At each of four fixed origins (0,0), (1,5), (4,3) and (7,6) in grid cells, select all columns congruent with that origin modulo 8, 4 or 2 in both x and y. The 160 m grid is a subset of the 80 m grid, which is a subset of the 40 m grid. The four phases cover every distinct 40 m lattice. Only four of the possible coarser layouts were used. These comparisons describe the chosen layouts.
2. A hole samples every modelled block in the column. Metres are the top-to-bottom span including gaps, multiplied by 15 m per bench. No projection to a separate terrain surface is made.
3. Fit the variogram anew for each campaign using only sampled grades. The empirical semivariance is half the average squared difference over pairs. Group by horizontal separation rounded to 20 m and vertical separation rounded to 15 m. Keep bins with ≥10 pairs. Pair statistics are accumulated in batches. Use separations up to 480 m horizontally and 90 m vertically for fitting. Retain longer lags for checking.
4. Use a spherical model with geometric anisotropy. Fit horizontal range, vertical range and nugget by robust least squares. Total sill is fixed to the variance of sampled grades. Weight the residual by √(min(pair count,100)/100) divided by (1 + horizontal lag/320 + vertical lag/150), doubling directional weights. This prevents abundant long-distance pairs from overwhelming nearby continuity. The long vertical lags deviate strongly from the sill. A trend or geological domains are worth investigating with additional evidence.
5. Stretch z by the ratio of fitted horizontal to vertical range. A SciPy KD-tree finds 24 nearby observations in this metric. A batched ordinary kriging system uses PyKrige’s spherical function and a Lagrange multiplier so weights sum to one. The tests compare predictions and variances to PyKrige’s OrdinaryKriging3D. The IDW² baseline uses the same neighbourhood and transformed distance. Floor negative kriging predictions at zero. Retain observed grades exactly and count clipped predictions. The variance relates to the untruncated estimator.
6. For each origin, score errors on the complement of the densest sample grid, held fixed for all spacings and both estimators. Report equal-block MAE, signed bias and RMSE in Cu percentage points. Also report RMSE by reference mill-margin sign. Classification by true grade happens only during evaluation. No raw destination, economic value, processing profit or unsampled grade is available to the estimator.
7. Optimize a pit and destinations from each estimated model. Hold tonnes, economics, geometry and precedences fixed. Freeze pit P and mill set M. Only now reveal all original grades to score the decisions. Charging full processing cost for misclassified waste is essential.

![Reference and estimated sections](../results/figures/section.png)

![Observed and modelled semivariances](../results/figures/variogram.png)

### Economic accounting

Let V* be the full-information static optimum, V(P,M) the value of frozen decisions under original grades and V(P,best) the same pit with perfect routing.

- Boundary loss = V* − V(P,best).
- Routing loss = V(P,best) − V(P,M).
- Regret = sum of both losses = V* − V(P,M).
- Infill gain = coarse-grid regret − finer-grid regret for the same origin.
- Net infill gain = gross gain − extra metres × assumed drill cost.
- Aggregate break-even rate = mean paired gain divided by mean extra metres.

The drilling analysis excludes scheduling and discounting so the full-information static optimum is a valid upper bound. All four origins share one geological reference model. Benefits are particularly sensitive to the low processing cut-off and recorded zeros. A real mine might revise routing using production sampling, reducing losses. Treat this as a retrospective information experiment. A predictive study would require several plausible geological realizations, support corrections, drilling constraints and explicit treatment of future grade control.

### Output guide

- [summary.json](../results/summary.json) archives the inputs and headline numbers. [blocks.csv](../results/blocks.csv) provides decisions and sequence. [annual.csv](../results/annual.csv) gives operating years 1–T. Initial capital is included in cumulative discounted value.
- [drilling.csv](../results/drilling.csv) contains one row per origin, grid and method. [infill.csv](../results/infill.csv) compares adjacent grids. Reported false ore and lost ore are routing errors inside the chosen pit.
- [variograms.csv](../results/variograms.csv) contains empirical bins and fitted values. [collars.csv](../results/collars.csv) uses grid indices. [spacing_means.csv](../results/spacing_means.csv) averages individual runs equally.
- estimates.npz stores masks and predictions in ID order. For example, p0_s80_sample is the observation mask, p0_s80_var the kriging variance and p0_s80_OK_grade, p0_s80_OK_pit, p0_s80_OK_mill contain the estimated grades and decisions for origin 0 at 80 m. Use IDW instead of OK for the comparison.
