import pandas as pd

from spc_capa import DRIFT_WEEKS, CAPA_WEEK, p_chart, run, two_prop_z


def test_no_false_alarms_in_phase1_and_drift_detected():
    res, *_ = run()
    assert res["phase1_false_alarms"] == []
    assert res["first_signal_week"] in DRIFT_WEEKS


def test_root_cause_category_is_only_significant_shift():
    res, *_ = run()
    sig = [c for c, t in res["category_tests"].items() if t["significant"]]
    assert sig == ["Solder bridge"]


def test_capa_effective_and_no_recurrence():
    res, *_ = run()
    assert res["p_drift_vs_after"] < 0.001 and res["signals_after_capa"] == []


def test_p_chart_limits_known_case():
    df = pd.DataFrame({"week": range(1, 31), "units": [1000] * 30, "category": "x", "defects": [10] * 30})
    wk, pbar = p_chart(df)
    assert abs(pbar - 0.01) < 1e-12
    assert abs(wk.ucl.iloc[0] - (0.01 + 3 * (0.01 * 0.99 / 1000) ** 0.5)) < 1e-12


def test_two_prop_z_symmetry():
    _, _, z1, p1 = two_prop_z(30, 1000, 10, 1000)
    _, _, z2, p2 = two_prop_z(10, 1000, 30, 1000)
    assert abs(z1 + z2) < 1e-12 and abs(p1 - p2) < 1e-12
