# spc-capa-root-cause

**Live demo:** https://rohitn04.github.io/spc-capa-root-cause/

![Live demo preview](docs/preview.png)

Statistical process control and a CAPA root cause study for a circuit-board assembly line.

**Data: simulated.** 52 weeks, 62,854 units, 793 defects in 6 categories. A reflow-oven profile drift is planted in weeks 30 to 37 and a corrective action in week 38; the analysis has to find, attribute, and verify them from the data.

## Methods
p-chart with Phase I limits from weeks 1 to 26 (AIAG SPC), Western Electric rules 1 and 4, Pareto analysis, two-proportion z-tests with Bonferroni correction, 5 Whys CAPA record, and an effectiveness check.

## Results
- Zero false alarms in 26 baseline weeks; first signal in week 31, one week after the drift began; flagged 5 of 8 drift weeks.
- Pareto: solder bridging was 40.4% of all defects; the top 3 categories were 72.3%.
- Attribution: solder bridging rose 3.77x in the signal weeks and explained 92.3% of excess defects. Firmware load failures showed a 2.06x lift but were not significant after Bonferroni correction (p = 0.25, 11 defects), so the CAPA did not chase them.
- Corrective action (shift-start oven profile check): solder bridging fell from 14,868 ppm during the drift to 1,661 ppm (z = 13.3, p < 0.001), 62% below the 4,412 ppm baseline, with no p-chart signals in the 15 weeks after. First pass yield 98.83% to 99.00%.
- Limitation: "no fault found" was 11.3% of defects and cannot be root-caused from inspection data alone.

Outputs: `out/spc_capa_workbook.xlsx` (live p-chart limit and Pareto formulas, charts, CAPA sheet). `pytest` (5 tests).
