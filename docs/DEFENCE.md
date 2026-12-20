# Demonstrate and defend the project

## A two-minute walkthrough

**0–20 seconds · State the decision.** A grade estimate affects which blocks are worth uncovering and which mined blocks are worth processing. How much value might closer drilling protect? Show the loss breakdown for 160 m and 40 m drilling. Explain the comparison against the same reference grades.

**20–45 seconds · Establish credibility.** Open Block model and inspect the official checks. All three original selections match. Show a copper percentage, then explain why 0.836% must become 0.00836 before computing recovered metal. Point out that 57% of recorded KD grades are zero.

**45–75 seconds · Show the pit and schedule.** In Ultimate pit, rotate the cutaway. Switch to Nested pits, compare revenue factors 0.25 and 1.00, then explain why exposure of waste can enable access to profitable material. In Schedule & risk, show the 10 Mt annual mill limit. The undiscounted value and NPV answer different questions.

**75–100 seconds · Challenge the risk result.** Open the fixed-plan stress test. The plan breaks even at about $2,753/t and loses about $224m at $2,250/t. Explain why this is possible even with no losses among the 10,000 default draws. To demonstrate a different decision, change price to $4,000/t and recalculate. This re-optimizes the pit before repricing the resulting schedule.

**100–120 seconds · Close with a limitation.** Return to Drilling value. The saved study retains the original economics. Inspect a held-out section. The model is an existing block model and all four layouts share the same geology. A prospective drilling decision needs alternative geological realizations and realistic grade control.

## Short pitch

“PitLab tests whether better grade estimates improve mining decisions. It reproduces three MineLib pit benchmarks, schedules a custom copper pit and evaluates price and cost risk. In a synthetic drilling study, mean economic regret fell 75.2% between 160 m and 40 m spacing. Most of that difference came from material sent to the wrong destination. I would test that finding against alternative geological realizations before making a drilling recommendation.”

## CV examples

Use claims you have personally reproduced and can explain. Identify the work as a portfolio simulation and describe your own contribution accurately.

- Validated maximum-closure pit optimization on three MineLib instances covering up to 53,271 blocks and 650,631 precedence pairs, matching every published UPIT selection.
- Evaluated 14 copper revenue factors, a capacity-feasible 10-year schedule and 10,000 fixed-plan Monte Carlo scenarios in Python and Streamlit.
- Compared ordinary kriging and inverse-distance weighting across 12 synthetic drilling layouts. Mean kriging-based decision loss fell 75.2% from 160 m to 40 m spacing on one reference model.

## Ten likely interview questions

**1. Why can a negative block belong to an optimal pit?**

It may be necessary to uncover profitable material. The optimizer weighs the benefit of the whole set of dependent blocks against the cost of the overburden.

**2. Is this a coded implementation of the original Lerchs–Grossmann or pseudoflow algorithm?**

The project formulates the same maximum-closure problem and solves an equivalent min-cut using OR-Tools SimpleMaxFlow. MineLib’s supplied reference uses Hochbaum’s pseudoflow algorithm.

**3. Why point an arc from the lower block to an upper block?**

The implication is “mining the lower block requires the upper block.” A cut that separates them that way would pay more than selecting nothing. Physical extraction proceeds in the reverse dependency order.

**4. How did you handle slope angle?**

The reported runs use the supplied 45° KD relationships. The geometry demonstration projects a cone of radius h/tan(angle). Mine design still needs geotechnical domains, roads, benches, berms and operating widths.

**5. Why is mining cost missing from the marginal processing cut-off?**

Once the block is required, both possible destinations incur its mining cost. The incremental processing decision compares recovered revenue against additional mill cost. Mining cost remains in pit selection.

**6. Why is UPIT value higher than the discounted result?**

Cash flow arrives over time, upfront capital is deducted and the extraction order matters. The comparison only makes sense under the same economics. The official KD benchmark uses a different profit model.

**7. What are nugget, sill and range?**

Nugget describes the discontinuity near zero distance. The sill is the model’s plateau. The spherical model reaches it at the range. The experiment fits separate vertical and horizontal ranges.

**8. How did you prevent leakage?**

Select entire columns by location. Use only sampled Cu grades and coordinates to fit and estimate. Do not supply original profitability or destination to the planner. Freeze pit and routing decisions before evaluating with the full model. Compare errors on a common held-out set per origin.

**9. Does a lower RMSE guarantee a better pit?**

No. Misestimating a marginal block can change the routing decision or trigger removal of many predecessors. A similarly large error far from the cut-off may leave the decision unchanged. Score both prediction error and economic regret.

**10. Should this deposit actually be drilled at 40 m?**

The tested 40 m grid had the smallest mean regret under these assumptions. Net gain is sensitive to grade support, drill cost, geological uncertainty and later grade control. A field recommendation would require further modelling and engineering review.

## Further study

- [Lerchs and Grossmann, Optimum Design of Open-Pit Mines](https://onetunnel.org/documents/optimum-design-of-open-pit-mines) · Original paper listing. The abstract is public.
- [Dorit Hochbaum, UC Berkeley IEOR 266 notes](https://hochbaum.ieor.berkeley.edu/files/ieor266-2012.pdf) · See maximum closure and the open-pit mining problem.
- [Hochbaum, The Pseudoflow Algorithm](https://hochbaum.ieor.berkeley.edu/html/pub/Hochbaum-OR.pdf) · Alternative exact network method.
- [Google OR-Tools maximum flow](https://developers.google.com/optimization/flow/maxflow) · Python network construction and cut extraction.
- [Michael Pyrcz, Variogram Modeling](https://www.youtube.com/watch?v=-Bi63Y3u6TU) and [Kriging](https://www.youtube.com/watch?v=CVkmuwF8cJ8) · GeostatsGuy university lectures.
- [PyKrige variogram equations](https://geostat-framework.readthedocs.io/projects/pykrige/en/stable/variogram_models.html) · Partial sill and model conventions.
- [Harding and Deutsch, Value of Information Principles in Mining Geostatistics](https://www.ccgalberta.com/wp-content/uploads/2020/09/2020-153-Value-of-Information-Principles-in-Mining-Geostatistics.pdf) · How to extend a retrospective test to geological realizations.
