"""Median of |v|/|g-v| (floor |g-v| >= 0.5) by subperiod, excluding the windows [m, m+12] after level jumps and with
the deflated valuation term. Input: results/conventions/tc_congelado_2003.csv (g, v, v_defl by month). List of jumps:
the one in paper/make_numbers.py (JM + JF). The base case is checked against results/tabulations/T2_subperiodos.csv.
Run from the repository root after src/frozen_fx.py and src/tabulations.py: python3 src/ratio_subperiods.py
"""
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "results"; H = P / "ratios"; H.mkdir(parents=True, exist_ok=True)
X = pd.read_csv(P / "conventions/tc_congelado_2003.csv"); X["ym"] = pd.PeriodIndex(X.ym, freq="M"); X = X.set_index("ym")
T2 = pd.read_csv(P / "tabulations/T2_subperiodos.csv").set_index("subperiodo")
M = lambda s: pd.Period(s, "M")
JM = ['2003-05', '2004-10', '2004-11', '2005-10', '2005-11', '2007-06', '2007-08', '2007-10', '2007-11', '2008-01', '2008-02', '2008-09']
JF = ['2003-05', '2007-09', '2008-03']
EX = {M(j) + k for j in set(JM + JF) for k in range(13)}
SUB = [("2003-07", "2003-01", "2007-12"), ("2008-15", "2008-01", "2015-12"), ("2016-26", "2016-01", "2026-06")]
rows = []
for var, vcol, excl in (("base", "v", False), ("sin_saltos", "v", True), ("deflactada", "v_defl", False)):
    for lab, a, b in SUB:
        W = X.loc[M(a):M(b)]
        if excl:
            W = W[~W.index.isin(list(EX))]
        v = W[vcol].abs(); r = (W.g - W[vcol]).abs(); k = r >= 0.5
        rows.append(dict(variante=var, subperiodo=lab, n_meses=len(W), n_cociente=int(k.sum()), med_ratio=float((v[k] / r[k]).median())))
R = pd.DataFrame(rows)
for lab, *_ in SUB:
    got = R[(R.variante == "base") & (R.subperiodo == lab)].med_ratio.iloc[0]
    assert abs(got - T2.at[lab, "med_ratio"]) < 1e-9, (lab, got)
R.to_csv(H / "r7c_cocientes.csv", index=False); print(R.to_string(index=False)); print("paridad base = T2_subperiodos.csv OK")
