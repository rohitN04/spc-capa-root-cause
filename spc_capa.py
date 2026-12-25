"""SPC + CAPA root cause study for a circuit-board assembly line.

DATA: SIMULATED. 52 weeks of inspection results for an electronics assembly
line. A reflow-oven profile drift is planted in weeks 30-37 (solder bridging
rises), and a corrective action (oven profile check at every shift start) is
planted at week 38. The study has to find the shift from the data alone,
attribute it, and prove the corrective action worked.

Methods: p-chart with Phase I limits from weeks 1-26 (AIAG SPC manual),
Western Electric rules 1 and 4, Pareto analysis, two-proportion z-tests,
and a CAPA effectiveness check (no recurrence for 15 weeks).
"""
import json
import math

import numpy as np
import pandas as pd

CATS = {  # weekly baseline defect rates per unit
    "Solder bridge": 0.0040,
    "Missing component": 0.0025,
    "Connector damage": 0.0018,
    "Firmware load fail": 0.0012,
    "Cosmetic": 0.0010,
    "No fault found": 0.0015,
}
DRIFT_WEEKS = range(30, 38)
CAPA_WEEK = 38
WEEKS = 52
PHASE1 = range(1, 27)


def simulate(seed=21):
    rng = np.random.default_rng(seed)
    rows = []
    for w in range(1, WEEKS + 1):
        units = int(rng.poisson(1200))
        for cat, p in CATS.items():
            if cat == "Solder bridge":
                if w in DRIFT_WEEKS:
                    p *= 3.0 + 0.25 * (w - 30)            # drift grows until caught
                elif w >= CAPA_WEEK:
                    p *= 0.45                              # profile check at shift start
            rows.append({"week": w, "units": units, "category": cat, "defects": int(rng.binomial(units, p))})
    return pd.DataFrame(rows)


def p_chart(df):
    wk = df.groupby("week").agg(units=("units", "first"), defects=("defects", "sum")).reset_index()
    wk["p"] = wk.defects / wk.units
    base = wk[wk.week.isin(PHASE1)]
    pbar = base.defects.sum() / base.units.sum()
    wk["ucl"] = pbar + 3 * np.sqrt(pbar * (1 - pbar) / wk.units)
    wk["lcl"] = (pbar - 3 * np.sqrt(pbar * (1 - pbar) / wk.units)).clip(lower=0)
    wk["rule1"] = (wk.p > wk.ucl) | (wk.p < wk.lcl)
    above = (wk.p > pbar).astype(int)
    run = above.groupby((above != above.shift()).cumsum()).cumsum() * above
    wk["rule4"] = run >= 8                                   # 8 in a row above center line
    wk["signal"] = wk.rule1 | wk.rule4
    return wk, pbar


def two_prop_z(x1, n1, x2, n2):
    p1, p2 = x1 / n1, x2 / n2
    p = (x1 + x2) / (n1 + n2)
    z = (p1 - p2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    pval = math.erfc(abs(z) / math.sqrt(2))
    return p1, p2, z, pval


def run(seed=21):
    df = simulate(seed)
    wk, pbar = p_chart(df)
    signals = wk.loc[wk.signal, "week"].tolist()
    phase1_false = wk[wk.week.isin(PHASE1) & wk.signal].week.tolist()
    first_signal = min([w for w in signals if w >= 27], default=None)

    # attribution: which category moved in the signal weeks vs Phase I
    sig_weeks = [w for w in signals if w >= 27 and w < CAPA_WEEK]
    by = df.pivot_table(index="week", columns="category", values="defects", aggfunc="sum")
    units = df.groupby("week").units.first()
    rate = by.div(units, axis=0)
    lift = (rate.loc[sig_weeks].mean() / rate.loc[list(PHASE1)].mean()).sort_values(ascending=False)
    share_of_excess = None
    exc = (by.loc[sig_weeks].sum() - rate.loc[list(PHASE1)].mean() * units.loc[sig_weeks].sum())
    share_of_excess = float(exc["Solder bridge"] / exc[exc > 0].sum())

    # which lifts are real? two-proportion z-test per category, Bonferroni over 6 categories
    cat_tests = {}
    for c in CATS:
        x1 = int(by.loc[sig_weeks, c].sum()); n1 = int(units.loc[sig_weeks].sum())
        x2 = int(by.loc[list(PHASE1), c].sum()); n2 = int(units.loc[list(PHASE1)].sum())
        _, _, z, pv = two_prop_z(x1, n1, x2, n2)
        cat_tests[c] = {"signal_defects": x1, "z": round(z, 2), "p_bonf": min(1.0, pv * len(CATS)),
                        "significant": pv * len(CATS) < 0.05}

    pareto = df.groupby("category").defects.sum().sort_values(ascending=False)
    pareto_cum = (pareto.cumsum() / pareto.sum()).round(4)

    sb = df[df.category == "Solder bridge"]
    def tot(weeks):
        s = sb[sb.week.isin(weeks)]
        return int(s.defects.sum()), int(s.units.sum())
    drift = tot(DRIFT_WEEKS); after = tot(range(CAPA_WEEK, WEEKS + 1)); base = tot(PHASE1)
    p_d, p_a, z_da, pv_da = two_prop_z(*drift, *after)
    p_b, p_a2, z_ba, pv_ba = two_prop_z(*base, *after)
    post_signals = [w for w in signals if w >= CAPA_WEEK]

    all_units = int(units.sum())
    fpy_before = 1 - wk[wk.week.isin(PHASE1)].defects.sum() / wk[wk.week.isin(PHASE1)].units.sum()
    fpy_after = 1 - wk[wk.week >= CAPA_WEEK].defects.sum() / wk[wk.week >= CAPA_WEEK].units.sum()
    nff_share = float(pareto["No fault found"] / pareto.sum())

    res = {
        "weeks": WEEKS, "units": all_units, "defects": int(pareto.sum()),
        "pbar_phase1": pbar, "signal_weeks": signals, "phase1_false_alarms": phase1_false,
        "first_signal_week": first_signal, "drift_start_week": DRIFT_WEEKS.start,
        "lift_by_category": lift.round(2).to_dict(), "category_tests": cat_tests,
        "drift_weeks_flagged": f"{sum(1 for w in signals if w in DRIFT_WEEKS)}/{len(DRIFT_WEEKS)}", "solder_share_of_excess_defects": share_of_excess,
        "pareto_counts": pareto.to_dict(), "pareto_cum": pareto_cum.to_dict(),
        "solder_rate_baseline_ppm": p_b * 1e6, "solder_rate_drift_ppm": p_d * 1e6, "solder_rate_after_ppm": p_a * 1e6,
        "z_drift_vs_after": z_da, "p_drift_vs_after": pv_da, "z_base_vs_after": z_ba, "p_base_vs_after": pv_ba,
        "signals_after_capa": post_signals, "fpy_before": fpy_before, "fpy_after": fpy_after,
        "nff_share": nff_share,
    }
    return res, df, wk, pareto


def export(res, df, wk, pareto, path="out/spc_capa_workbook.xlsx"):
    """Excel workbook with LIVE formulas: p-chart limits and Pareto cumulative %."""
    import os
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference
    os.makedirs("out", exist_ok=True)
    wb = Workbook()
    ws = wb.active; ws.title = "p-chart"
    ws.append(["week", "units", "defects", "p", "p-bar (Phase I)", "UCL", "LCL", "signal"])
    n = len(wk)
    for i, r in enumerate(wk.itertuples(), start=2):
        ws.append([r.week, r.units, r.defects, f"=C{i}/B{i}",
                   f"=SUMIFS($C$2:$C${n+1},$A$2:$A${n+1},\"<=26\")/SUMIFS($B$2:$B${n+1},$A$2:$A${n+1},\"<=26\")",
                   f"=E{i}+3*SQRT(E{i}*(1-E{i})/B{i})", f"=MAX(0,E{i}-3*SQRT(E{i}*(1-E{i})/B{i}))",
                   f"=IF(OR(D{i}>F{i},D{i}<G{i}),\"OUT\",\"\")"])
    ch = LineChart(); ch.title = "Weekly defect rate (p-chart)"; ch.height, ch.width = 8, 18
    ch.add_data(Reference(ws, min_col=4, max_col=6, min_row=1, max_row=n + 1), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=2, max_row=n + 1))
    ws.add_chart(ch, "J2")
    wp = wb.create_sheet("Pareto")
    wp.append(["category", "defects", "share", "cumulative %"])
    k = len(pareto)
    for i, (c, v) in enumerate(pareto.items(), start=2):
        wp.append([c, int(v), f"=B{i}/SUM($B$2:$B${k+1})", f"=SUM($B$2:B{i})/SUM($B$2:$B${k+1})"])
    bc = BarChart(); bc.title = "Pareto of defects"; bc.add_data(Reference(wp, min_col=2, min_row=1, max_row=k + 1), titles_from_data=True)
    bc.set_categories(Reference(wp, min_col=1, min_row=2, max_row=k + 1)); wp.add_chart(bc, "F2")
    wc = wb.create_sheet("CAPA")
    rows = [
        ["CAPA field", "Entry"],
        ["Problem", "Weekly defect rate signaled out of control (p-chart rule 1/rule 4) starting week %s" % res["first_signal_week"]],
        ["Containment", "100% AOI re-inspection of boards built in signal weeks"],
        ["Why 1", "Solder bridging rose %.1fx vs. Phase I baseline" % res["lift_by_category"]["Solder bridge"]],
        ["Why 2", "Excess solder on fine-pitch pads after reflow"],
        ["Why 3", "Reflow oven peak temperature drifted above profile"],
        ["Why 4", "Thermocouple profile was verified only at monthly PM"],
        ["Why 5 (root cause)", "No shift-start profile verification in the work instruction"],
        ["Corrective action", "Shift-start oven profile check added to work instruction (week %d)" % CAPA_WEEK],
        ["Effectiveness check", "Solder bridge rate %.0f ppm before vs %.0f ppm after (p=%.2g); %d p-chart signals in 15 weeks" %
         (res["solder_rate_drift_ppm"], res["solder_rate_after_ppm"], res["p_drift_vs_after"], len(res["signals_after_capa"]))],
    ]
    for r in rows:
        wc.append(r)
    wc.column_dimensions["A"].width = 22; wc.column_dimensions["B"].width = 110
    wb.save(path)


if __name__ == "__main__":
    res, df, wk, pareto = run()
    print(json.dumps(res, indent=1, default=float))
    export(res, df, wk, pareto)
    df.to_csv("out/inspection_results.csv", index=False)
