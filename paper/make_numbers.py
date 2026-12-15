#!/usr/bin/env python3
"""Write paper/numbers.tex (LaTeX macros) and paper/tables/*.tex from the pinned source CSVs (INPUTS.csv).

Usage: python3 paper/make_numbers.py
Every number in paper.tex is a macro defined in numbers.tex; the tables are written here and use only those
macros. Macro names carry no digits (LaTeX forbids them in control words), so they are descriptive words.
Also writes paper/parity_registro.csv: each headline figure against the value recorded in the author's dated run
log (ids S3-*, S4-*, S6-*, R1-*, ...); the script fails if one does not match, except the
figures that changed with the contemporaneous bank perimeter, which are listed explicitly as CHANGED.
"""
import csv
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from inputs import load

here = Path(__file__).resolve().parent
(here / "tables").mkdir(exist_ok=True)
out, names, parity = [], set(), []
MINUS = "\\ensuremath{-}"


def fmt(x, d):
    s = f"{float(x):.{d}f}"
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return MINUS + s[1:] if s.startswith("-") else s


def mac(name, value):
    if not re.fullmatch(r"[A-Za-z]+", name) or name in names:
        raise SystemExit(f"bad or repeated macro name {name}")
    names.add(name)
    out.append(f"\\newcommand{{\\{name}}}{{{value}}}")
    return f"\\{name}{{}}"


# Decimal rule (coherence round 2): percentage points and per cent changes (growth, v, delta e, the foreign-currency
# share of loans) take 2 decimals; frequencies in per cent of months take 1; S_t and other shares on a 0-1 scale
# take 3; correlations take 4 (several lie above 0.99). Counts are integers.
def N(name, x, d=2):
    return mac(name, fmt(x, d))


def I(name, x):
    return mac(name, str(int(x)))


def check(rid, label, got, reg, tol=0.0, changed=None, note=""):
    """Compare a figure with the value registered under rid (rounded as registered)."""
    ok = abs(float(got) - float(reg)) <= tol + 1e-9
    status = "yes" if ok else ("CHANGED" if changed else "NO")
    parity.append(dict(id=rid, cifra=label, numbers_tex=got, registrado=reg, coincide=status, nota=changed or note))
    if not ok and not changed:
        raise SystemExit(f"parity failure {rid} {label}: {got} vs registered {reg}")


def row(*cells):
    return " & ".join(cells) + " \\\\"


def dash(x):
    return "--" if x is None or (isinstance(x, float) and np.isnan(x)) else x


def per(s):  # '2003-07' -> '2003--07'
    return s.replace("-", "--")


# ================================================================ series (system aggregate)
ss = load("serie_signo")
ss = ss[ss.version == "principal"].copy()
ss["mes"] = pd.PeriodIndex(ss.mes, freq="M")
ss = ss.set_index("mes")
g, gv, v = ss.g_total, ss.g_sin_val, ss.VALUACION
assert np.allclose(g - gv, v, atol=1e-8)
ss["flip"] = np.sign(g) != np.sign(gv)
ss["ratio"] = (v.abs() / gv.abs()).where(gv.abs() >= 0.5)  # ratio excluded where |g - v| < 0.5 pp
RATIO_EXCL = 0.5
mac("RatioExclThreshold", f"{RATIO_EXCL}")
P = lambda s: pd.Period(s, "M")
END = P("2026-06")


def stats(a, b="2026-06"):
    W = ss.loc[P(a):P(b)]
    av = W.VALUACION.abs()
    return dict(n=len(W), med=av.median(), p90=av.quantile(0.9), mean=W.VALUACION.mean(),
                c2=int((av >= 2).sum()), c5=int((av >= 5).sum()), cr=int((av > W.g_sin_val.abs()).sum()),
                sg=int(W.flip.sum()), months=[str(m) for m in W.index[W.flip]], W=W)


SAMPLES = [("Main", "2003-01"), ("Six", "2006-01"), ("Five", "2005-01")]  # Main = 2003-, Six = 2006-, Five = 2005-
S = {k: stats(a) for k, a in SAMPLES}
for k, st in S.items():
    I(f"Obs{k}", st["n"])
    N(f"MedAbsVal{k}", st["med"])
    N(f"PNinetyAbsVal{k}", st["p90"])
    N(f"MeanVal{k}", st["mean"])
    for c, lab in [("c2", "TwoPlus"), ("c5", "FivePlus"), ("cr", "ExceedsRest")]:
        I(f"Cnt{lab}{k}", st[c])
        N(f"Shr{lab}{k}", 100 * st[c] / st["n"], 1)
    I(f"SignRev{k}", st["sg"])
    mac(f"SignRevMonths{k}", ", ".join(st["months"]))
for k, a in SAMPLES:
    mac(f"Sample{k}Start", a[:4])
mac("SampleEnd", END.strftime("%B %Y")); mac("SampleEndYear", str(END.year))
mac("ThrLow", "2"); mac("ThrHigh", "5")  # thresholds of |v| used in stats() (pp)
mac("BaseAverageYear", str((P(SAMPLES[0][1]) - 12).year))  # base year of the first windows of the main sample
for k, a, b in [("EarlyPeriod", "2003-01", "2007-12"), ("MiddlePeriod", "2008-01", "2015-12"), ("LatePeriod", "2016-01", "2026-06")]:
    I(f"CntExceedsRest{k}", stats(a, b)["cr"])  # |v|>|g-v| without the |g-v|>=0.5 exclusion of the ratio (R2P-003)
check("R2P-003", "|v|>|g-v| 2016-26 sin exclusion (de 126)", stats("2016-01", "2026-06")["cr"], 34)

# parity with the registered tapa (S3-001/002), S4-005 and R1-001
tm = load("tapa_muestras").set_index("ventana")
for k, key, rid in [("Main", "a_2003", "S3-001"), ("Five", "b_2005", "S3-002")]:
    r = tm.loc[key]
    assert abs(r.med_abs - S[k]["med"]) < 1e-9 and abs(r.p90_abs - S[k]["p90"]) < 1e-9 and r.n_signo == S[k]["sg"]
reg = {"Main": (2.78, 8.91, 6, 282, 179, 77, 50), "Five": (2.70, 8.78, 5, 258, 163, 66, 46)}
for k, (m_, p_, s_, n_, a2, a5, ar) in reg.items():
    rid, lab = ("S3-001", "2003-") if k == "Main" else ("S3-002", "2005-")
    check(rid, f"{lab} mediana |v|", round(S[k]["med"], 2), m_)
    check(rid, f"{lab} p90 |v|", round(S[k]["p90"], 2), p_)
    check(rid, f"{lab} meses signo distinto", S[k]["sg"], s_)
    check(rid, f"{lab} n", S[k]["n"], n_)
    check("S4-005", f"{lab} |v|>=2", S[k]["c2"], a2)
    check("S4-005", f"{lab} |v|>=5", S[k]["c5"], a5)
    check("S4-005", f"{lab} |v|>|g-v|", S[k]["cr"], ar)
check("R1-001", "2006- n", S["Six"]["n"], 246)
check("R1-001", "2006- mediana |v|", round(S["Six"]["med"], 2), 2.81)
check("R1-001", "2006- p90 |v|", round(S["Six"]["p90"], 2), 8.90)
check("R1-001", "2006- meses signo distinto", S["Six"]["sg"], 4)

# ---- sample restrictions (R1-011, R1-012): read from r1_agregado.csv and re-derived from the series
r1 = load("r1_agregado").set_index("caso")
RES = [("NoTwoThousandTwo", "T5a 2003- sin 2003-01..04 (literal compuerta)", "R1-011", (278, 2.70, 8.54, 6)),
       ("NoJumps", "T5b 2003- sin ventanas de saltos [m, m+12] (regla P3 A5)", "R1-012", (215, 2.65, 7.90, 5)),
       ("NoJumpsStrict", "T5b 2003- sin ventanas de saltos [m, m+11] (ventanas que contienen el cambio)", "R1-012", (218, 2.65, 7.95, 5))]
base = S["Main"]["W"]
w2002 = base[(base.index < P("2003-01")) | (base.index > P("2003-04"))]
_avg = sorted(m - 12 for m in base.index if P("2003-01") <= m <= P("2003-04"))  # base months of the dropped windows (R1-011)
I("CntNoAvgWindows", len(_avg)); mac("NoAvgBaseFrom", _avg[0].strftime("%B")); mac("NoAvgBaseTo", _avg[-1].strftime("%B"))
assert len(_avg) == len(base) - len(w2002) == 4 and str(_avg[0]) == "2002-01" and str(_avg[-1]) == "2002-04"
assert len(w2002) == int(r1.loc[RES[0][1], "n"]) and abs(w2002.VALUACION.abs().quantile(.9) - r1.loc[RES[0][1], "p90_abs"]) < 1e-9
for key, caso, rid, regv in RES:
    r = r1.loc[caso]
    I(f"Obs{key}", r.n); N(f"MedAbsVal{key}", r.med_abs); N(f"PNinetyAbsVal{key}", r.p90_abs); I(f"SignRev{key}", r.n_signo)
    check(rid, f"{key} n", int(r.n), regv[0]); check(rid, f"{key} mediana", round(r.med_abs, 2), regv[1], tol=0.0101 if key == "NoJumps" else 0.0, note="exacto 2.64499; R1-012 redondeo mal 2.65; corregido en R2P-001" if key == "NoJumps" else "")
    check(rid, f"{key} p90", round(r.p90_abs, 2), regv[2]); check(rid, f"{key} signo", int(r.n_signo), regv[3])
# R1-012: the list of unexplained level jumps (P3 A4, corrida2.log:100; same list as r1_agregado.py), re-derived here
JM = ['2003-05', '2004-10', '2004-11', '2005-10', '2005-11', '2007-06', '2007-08', '2007-10', '2007-11', '2008-01', '2008-02', '2008-09']
JF = ['2003-05', '2007-09', '2008-03']
J = sorted({P(x) for x in JM + JF})
nj = base[~base.index.isin([m + i for m in J for i in range(13)])]
assert len(nj) == int(r1.loc[RES[1][1], "n"]) and abs(nj.VALUACION.abs().median() - r1.loc[RES[1][1], "med_abs"]) < 1e-12
njs = base[~base.index.isin([m + i for m in J for i in range(12)])]  # only windows whose span contains the jump (R1-012, strict)
assert len(njs) == int(r1.loc[RES[2][1], "n"]) and abs(njs.VALUACION.abs().quantile(.9) - r1.loc[RES[2][1], "p90_abs"]) < 1e-12
I("CntJumpMonths", len(J)); I("CntJumpSeries", len(JM) + len(JF))
mac("JumpFirstYear", str(J[0].year)); mac("JumpLastYear", str(J[-1].year))
check("R2P-001", "NoJumps mediana (registro corregido)", round(float(r1.loc[RES[1][1], "med_abs"]), 2), 2.64)

# ---- subperiods (S4-006) and terciles (S4-007)
t2 = load("t2_subperiodos").set_index("subperiodo")
SUB = [("EarlyPeriod", "2003-07"), ("MiddlePeriod", "2008-15"), ("LatePeriod", "2016-26"), ("AllPeriod", "2003- total")]
for k, key in SUB:
    r = t2.loc[key]
    I(f"Obs{k}", r.n); N(f"MedAbsVal{k}", r.med_abs_v); N(f"PNinetyAbsVal{k}", r.p90_abs_v)
    N(f"MedRatio{k}", r.med_ratio); N(f"PNinetyRatio{k}", r.p90_ratio); I(f"SignRev{k}", r.signo_distinto)
    N(f"MedAbsGrowthNet{k}", r.med_abs_gv); I(f"CntExceedsRestRatioBasis{k}", r.n_ratio_gt1); I(f"CntRatioExcluded{k}", r.excluidos_gv_lt_05)
    mac(f"Label{k}", per(key) if key[0].isdigit() and "total" not in key else f"{SAMPLES[0][1][:4]} onward")
# Astra A1 P2c: the denominator of the ratio by subperiod (all months, and the months on which the ratio is computed)
for k, a, b in [("MiddlePeriod", "2008-01", "2015-12"), ("LatePeriod", "2016-01", "2026-06")]:
    _W = ss.loc[P(a):P(b)]; _r = _W.g_sin_val.abs(); _keep = _W.ratio.notna()
    _key = dict(MiddlePeriod="2008-15", LatePeriod="2016-26")[k]
    assert len(_W) == int(t2.loc[_key].n) and abs(_r.median() - t2.loc[_key].med_abs_gv) < 1e-9
    assert int(_keep.sum()) == int(t2.loc[_key].n) - int(t2.loc[_key].excluidos_gv_lt_05)
    I(f"CntRatioBasis{k}", _keep.sum()); N(f"MedAbsGrowthNetRatioBasis{k}", _r[_keep].median())
check("A1-P2c", "mediana |g-v| 2008-15 (pp)", round(float(t2.loc["2008-15"].med_abs_gv), 1), 17.2)
check("A1-P2c", "mediana |g-v| 2016-26, todos los meses (pp)", round(float(t2.loc["2016-26"].med_abs_gv), 1), 3.5)
check("A1-P2c", "n del cociente 2008-15", int(t2.loc["2008-15"].n) - int(t2.loc["2008-15"].excluidos_gv_lt_05), 96)
check("A1-P2c", "n del cociente 2016-26", int(t2.loc["2016-26"].n) - int(t2.loc["2016-26"].excluidos_gv_lt_05), 122)
# R7C-003: median ratio by subperiod without the jump windows and with the deflated term
r7r = load("r7c_cocientes").set_index(["variante", "subperiodo"])
for k, key in SUB[:3]:
    assert abs(r7r.loc[("base", key), "med_ratio"] - t2.loc[key].med_ratio) < 1e-9
    N(f"RatioNoJumps{k}", r7r.loc[("sin_saltos", key), "med_ratio"]); I(f"CntRatioNoJumps{k}", r7r.loc[("sin_saltos", key), "n_cociente"])
    N(f"RatioDefl{k}", r7r.loc[("deflactada", key), "med_ratio"])
check("R7C-003", "cociente sin saltos 2003-07", round(r7r.loc[("sin_saltos", "2003-07"), "med_ratio"], 3), 0.486)
check("R7C-003", "cociente sin saltos 2003-07: n", int(r7r.loc[("sin_saltos", "2003-07"), "n_cociente"]), 12)
check("R7C-003", "cociente deflactado 2003-07", round(r7r.loc[("deflactada", "2003-07"), "med_ratio"], 4), 0.3952)
check("R7C-003", "cociente deflactado 2016-26", round(r7r.loc[("deflactada", "2016-26"), "med_ratio"], 4), 0.3945)
for key, regv in [("2003-07", (60, 3.38, 7.71, 0.38, 3)), ("2008-15", (96, 3.49, 10.48, 0.19, 0)), ("2016-26", (126, 2.24, 5.45, 0.43, 3))]:
    r = t2.loc[key]
    check("S4-006", f"{key} n", int(r.n), regv[0]); check("S4-006", f"{key} mediana |v|", round(r.med_abs_v, 2), regv[1])
    check("S4-006", f"{key} p90 |v|", round(r.p90_abs_v, 2), regv[2]); check("S4-006", f"{key} mediana ratio", round(r.med_ratio, 2), regv[3])
    check("S4-006", f"{key} signo", int(r.signo_distinto), regv[4])
for k, a, b in [("EarlyPeriod", "2003-01", "2007-12"), ("MiddlePeriod", "2008-01", "2015-12"), ("LatePeriod", "2016-01", "2026-06")]:
    assert stats(a, b)["sg"] == t2.loc[dict(EarlyPeriod="2003-07", MiddlePeriod="2008-15", LatePeriod="2016-26")[k], "signo_distinto"]

t3 = load("t3_terciles")
TER = [("Appreciation", 0), ("Central", 1), ("Depreciation", 2)]
for k, i in TER:
    r = t3.iloc[i]
    I(f"Obs{k}Tercile", r.n); N(f"MeanVal{k}Tercile", r.media_v); N(f"MedAbsVal{k}Tercile", r.mediana_abs_v); I(f"SignRev{k}Tercile", r.signo_distinto)
    N(f"DeLow{k}Tercile", r.de_min); N(f"DeHigh{k}Tercile", r.de_max)
for i, (a, b, c) in enumerate([(94, -4.95, 2), (94, 0.64, 3), (94, 5.58, 1)]):
    check("S4-007", f"tercil {i + 1} n", int(t3.iloc[i].n), a); check("S4-007", f"tercil {i + 1} media v", round(t3.iloc[i].media_v, 2), b)
    check("S4-007", f"tercil {i + 1} signo", int(t3.iloc[i].signo_distinto), c)

# ================================================================ Table 1
def cc(c, s, k):  # "count (share%)"
    return "\\Cnt" + c + k + "{} (\\Shr" + c + k + "{}\\%)"


KS = ["Main", "Six", "Five"]
def rowA(lab, *c):  # Q16-P3: the 2005 column stays in numbers.tex, not in the table
    return row(lab, *c[:2])
A = [rowA("Months $n$", *[f"\\Obs{k}{{}}" for k in KS]),
     rowA("Median $|v|$ (pp)", *[f"\\MedAbsVal{k}{{}}" for k in KS]),
     rowA("90th percentile of $|v|$ (pp)", *[f"\\PNinetyAbsVal{k}{{}}" for k in KS]),
     rowA("Mean $v$ (pp)", *[f"\\MeanVal{k}{{}}" for k in KS]),
     rowA("Months with $|v|\\geq \\ThrLow{}$ pp", *[cc("TwoPlus", "c2", k) for k in KS]),
     rowA("Months with $|v|\\geq \\ThrHigh{}$ pp", *[cc("FivePlus", "c5", k) for k in KS]),
     rowA("Months with $|v|>|g-v|$", *[cc("ExceedsRest", "cr", k) for k in KS]),
     rowA("Months with sign reversal", *[f"\\SignRev{k}{{}}" for k in KS])]
B = [row("Main sample", "\\ObsMain{}", "\\MedAbsValMain{}", "\\PNinetyAbsValMain{}", "\\SignRevMain{}", "--")]
B += [row("Excluding bases \\NoAvgBaseFrom{}--\\NoAvgBaseTo{} \\BaseAverageYear{}", "\\ObsNoTwoThousandTwo{}", "\\MedAbsValNoTwoThousandTwo{}", "\\PNinetyAbsValNoTwoThousandTwo{}", "\\SignRevNoTwoThousandTwo{}", "--"),
      row("Excluding windows at unexplained jumps", "\\ObsNoJumps{}", "\\MedAbsValNoJumps{}", "\\PNinetyAbsValNoJumps{}", "\\SignRevNoJumps{}", "--"),
      row("\\quad only windows that span a jump", "\\ObsNoJumpsStrict{}", "\\MedAbsValNoJumpsStrict{}", "\\PNinetyAbsValNoJumpsStrict{}", "\\SignRevNoJumpsStrict{}", "--")]
# Alternative measures, main sample (R1S-001 and convention runs; coherence round 1: text figures moved into a table)
B += ["\\addlinespace"]
B += [row(lab, "\\ObsMain{}", f"\\ConvMedAbs{k}{{}}", f"\\ConvPNinetyAbs{k}{{}}", f"\\ConvSignRev{k}{{}}", "--")
      for k, lab in [("OrderA", "Order A (cross term in valuation)"), ("OrderB", "Order B (cross term in volume)"),
                     ("ChainedS", "Chained, symmetric"), ("ChainedA", "Chained, order A")]]
B += [row("Valuation deflated, $(P_0/P_1)\\,v$", "\\ObsMain{}", "\\DeflMedAbsVal{}", "\\DeflPNinetyAbsVal{}", "\\RevCountDeflated{}", "--"),
      row("Gap to growth at the rate of $t-12$", "\\ObsMain{}", "\\FrozenMedAbsGap{}", "\\FrozenPNinetyAbsGap{}", "\\RevCountFrozen{}", "--")]
B += ["\\addlinespace"]
B += [row(f"\\Label{k}{{}}", f"\\Obs{k}{{}}", f"\\MedAbsVal{k}{{}}", f"\\PNinetyAbsVal{k}{{}}", f"\\SignRev{k}{{}}", f"\\MedRatio{k}{{}}")
      for k in ["EarlyPeriod", "MiddlePeriod", "LatePeriod"]]
C = [row(lab, f"\\Obs{k}Tercile{{}}", f"\\MeanVal{k}Tercile{{}}", f"\\MedAbsVal{k}Tercile{{}}", f"\\SignRev{k}Tercile{{}}")
     for k, lab in [("Appreciation", "Lowest third of $\\Delta e$ (appreciation)"), ("Central", "Middle third"), ("Depreciation", "Highest third (depreciation)")]]
tab1 = rf"""\begin{{table}}[tbp]
\caption{{Valuation moves real credit growth by several points in a typical month but averages close to zero}}\label{{tab:size}}
\footnotesize
\setlength{{\tabcolsep}}{{4pt}}
\begin{{tabular}}{{@{{}}lrr@{{}}}}
\toprule
\multicolumn{{3}}{{@{{}}l}}{{\textit{{Panel A. Size of the valuation term $v$, by sample start}}}}\\
\midrule
 & \SampleMainStart{{}} onward (main) & \SampleSixStart{{}} onward \\
\midrule
{chr(10).join(A)}
\bottomrule
\end{{tabular}}

\medskip
\begin{{tabular}}{{@{{}}lrrrrr@{{}}}}
\toprule
\multicolumn{{6}}{{@{{}}l}}{{\textit{{Panel B. Sample restrictions, alternative measures and subperiods}}}}\\
\midrule
 & $n$ & Median $|v|$ & P90 $|v|$ & Reversals & Median $|v|/|g-v|$ \\
\midrule
{chr(10).join(B)}
\bottomrule
\end{{tabular}}

\medskip
\begin{{tabular}}{{@{{}}lrrrr@{{}}}}
\toprule
\multicolumn{{5}}{{@{{}}l}}{{\textit{{Panel C. Terciles of the twelve-month change in the exchange rate $\Delta e$, \SampleMainStart{{}} onward}}}}\\
\midrule
 & $n$ & Mean $v$ & Median $|v|$ & Reversals \\
\midrule
{chr(10).join(C)}
\bottomrule
\end{{tabular}}
\tablenote[\scriptsize]{{$v$ is the valuation term: the part of twelve-month real growth of private credit that comes from revaluing foreign-currency balances at the change in the exchange rate, in percentage points of the credit stock twelve months earlier. $g$ is real growth, so $g-v$ is growth net of valuation. A reversal is a month in which $g$ and $g-v$ have opposite signs. Windows are twelve-month and overlap: months are not independent observations. The ratio $|v|/|g-v|$ leaves out months with $|g-v|$ below \RatioExclThreshold{{}} pp. The first restriction drops the \CntNoAvgWindows{{}} windows with base months in \NoAvgBaseFrom{{}}--\NoAvgBaseTo{{}} \BaseAverageYear{{}}, the last months valued at average exchange rates. The jump exclusion drops every window that contains one of the \CntJumpMonths{{}} months of unexplained level change in the \JumpFirstYear{{}}--\JumpLastYear{{}} series or starts in it; the row below it drops only the windows whose span contains the change. All of them fall in the early years. The alternative measures replace $v$ in the columns $|v|$ by the term named in the row: orders A and B put the whole cross term in valuation or in volume, the chained versions add monthly decompositions over the twelve months, the deflated term is $(P_0/P_1)\,v$, and the gap is $|g-g^{{fx}}|$, with $g^{{fx}}$ real growth with foreign-currency credit valued at the exchange rate of twelve months earlier; their reversals compare $g$ with $g$ net of that term. In the subperiod rows, the median ratio $|v|/|g-v|$ excluding the jump windows is \RatioNoJumpsEarlyPeriod{{}} in \LabelEarlyPeriod{{}} (\CntRatioNoJumpsEarlyPeriod{{}} months), \RatioNoJumpsMiddlePeriod{{}} in \LabelMiddlePeriod{{}} and unchanged in \LabelLatePeriod{{}}; with the deflated term it is \RatioDeflEarlyPeriod{{}}, \RatioDeflMiddlePeriod{{}} and \RatioDeflLatePeriod{{}}. The denominator of the ratio differs across subperiods: the median of $|g-v|$ is \MedAbsGrowthNetMiddlePeriod{{}} pp in \LabelMiddlePeriod{{}} and \MedAbsGrowthNetLatePeriod{{}} pp in \LabelLatePeriod{{}} over all months, and \MedAbsGrowthNetRatioBasisMiddlePeriod{{}} and \MedAbsGrowthNetRatioBasisLatePeriod{{}} pp over the \CntRatioBasisMiddlePeriod{{}} and \CntRatioBasisLatePeriod{{}} months on which the ratio is computed. $n$ is the number of months.}}
\end{{table}}
"""
(here / "tables" / "tab1_size.tex").write_text(tab1)

# ================================================================ Table 2
t4 = load("t4_seis_meses")
YN = {"sí": "yes", "no": "no"}
rows2 = []
FLAGS = ["sobrevive_deflactada", "sobrevive_TC congelado", "sobrevive_orden A", "sobrevive_orden B", "sobrevive_encad. S", "sobrevive_encad. A"]
nflag = {k: 0 for k in FLAGS}
for i, r in t4.iterrows():
    nm = ["One", "Two", "Three", "Four", "Five", "Six"][i]
    mac(f"RevMonth{nm}", r.mes)
    N(f"RevGrowth{nm}", r.g); N(f"RevGrowthNet{nm}", r.g_menos_v); N(f"RevVal{nm}", r.v); N(f"RevDe{nm}", r.de_pct)
    for k in FLAGS:
        nflag[k] += r[k] == "sí"
    bank = "n.a." if r.perimetro_bancos == "sin datos" else ("no" if r.perimetro_bancos.startswith("no") else "yes")
    mac(f"RevBank{nm}", bank)
    for j, k in enumerate(FLAGS):
        mac(f"RevSurv{nm}{'ABCDEF'[j]}", YN[r[k]])
    rows2.append(row(f"\\RevMonth{nm}{{}}", f"\\RevGrowth{nm}{{}}", f"\\RevGrowthNet{nm}{{}}", f"\\RevVal{nm}{{}}", f"\\RevDe{nm}{{}}",
                     *[f"\\RevSurv{nm}{'ABCDEF'[j]}{{}}" for j in range(6)], f"\\RevBank{nm}{{}}"))
assert list(t4.mes) == ["2004-09", "2005-06", "2006-12", "2016-06", "2017-06", "2022-04"]
check("S4-008", "6 meses de cambio de signo", len(t4), 6)
check("S4-008", "variante deflactada (meses que sobreviven)", nflag["sobrevive_deflactada"], 5)
tv = load("t4_variantes").set_index("variante")
for k, key in [("Deflated", "deflactada"), ("Frozen", "TC congelado"), ("OrderA", "orden A"), ("OrderB", "orden B"), ("ChainedS", "encad. S"), ("ChainedA", "encad. A")]:
    I(f"RevCount{k}", tv.loc[key, "n_signo"]); I(f"RevCommon{k}", tv.loc[key, "en_comun_con_base"])
check("S4-008", "variante encadenada Shapley: en comun con base", int(tv.loc["encad. S", "en_comun_con_base"]), 5)
mac("RevExtraChained", "2005-11")
assert "2005-11" in tv.loc["encad. S", "meses"]

# Panel B: perimeter, common months 2017-01..2026-06
dc, dp = load("div_cont"), load("div_pf")
T1c, T1p = load("t1_umbral"), load("t1_umbral_proforma")
com = pd.period_range("2017-01", "2026-06", freq="M")


def bank_series(d):
    d = d.copy(); d["t"] = pd.PeriodIndex(d.t, freq="M"); d = d.set_index("t").loc[com]
    return d.v_sys, d.g_sys, d.g_sys_sin_val


sysv, sysg, sysgv = ss.loc[com, "VALUACION"], ss.loc[com, "g_total"], ss.loc[com, "g_sin_val"]
CRIT = [("TwoPlus", "$|v|\\geq \\ThrLow{}$ pp", lambda v_, g_, gv_: v_.abs() >= 2, "|v|>=2"),
        ("FivePlus", "$|v|\\geq \\ThrHigh{}$ pp", lambda v_, g_, gv_: v_.abs() >= 5, "|v|>=5"),
        ("ExceedsRest", "$|v|>|g-v|$", lambda v_, g_, gv_: v_.abs() > gv_.abs(), "|v|>|g-v|"),
        ("SignRev", "Sign reversal", lambda v_, g_, gv_: np.sign(g_) != np.sign(gv_), "signo distinto")]
I("ObsCommon", len(com))
rows2b = []
flip_sets = {}
for k, lab, fn, key in CRIT:
    a = fn(sysv, sysg, sysgv)
    bc = fn(*bank_series(dc)); bp = fn(*bank_series(dp))
    I(f"CntCommonSystem{k}", a.sum()); I(f"CntCommonBank{k}", bc.sum()); I(f"CntCommonBankProforma{k}", bp.sum())
    I(f"AgreeContemp{k}", (a == bc).sum()); I(f"AgreeProforma{k}", (a == bp).sum())
    # parity with the S4 tabulations (contemporaneous = current CSV; pro forma = S4 original)
    for T, tag, B_, AG in [(T1c, "contemporaneous", bc, (a == bc).sum()), (T1p, "pro forma", bp, (a == bp).sum())]:
        r = T[(T.serie == "bancos") & (T.ventana == "comun 2017-") & (T.criterio == key)].iloc[0]
        assert int(r.meses) == B_.sum() and int(r.coinciden) == AG, (key, tag)
    rows2b.append(row(lab, f"\\CntCommonSystem{k}{{}}", f"\\CntCommonBank{k}{{}}", f"\\AgreeContemp{k}{{}}"))  # Q16-P3: pro forma agreement stays in numbers.tex
    if k == "SignRev":
        flip_sets = dict(sys=set(a.index[a]), bank=set(bc.index[bc]))
both = sorted(flip_sets["sys"] & flip_sets["bank"])
mac("RevBothMonths", ", ".join(str(m) for m in both))
I("CntRevBoth", len(both))
check("S4-005", "bancos |v|>|g-v|: meses que coinciden (de 114; contemporaneo)", int(T1c[(T1c.serie == "bancos") & (T1c.criterio == "|v|>|g-v|")].coinciden.iloc[0]), 102,
      changed="perimetro contemporaneo: 102 -> 104 (R2-001)")
check("S4-005", "bancos |v|>|g-v|: meses (contemporaneo)", int(T1c[(T1c.serie == "bancos") & (T1c.criterio == "|v|>|g-v|")].meses.iloc[0]), 29,
      changed="perimetro contemporaneo: 29 -> 31 (R2-001)")
check("S4-005", "bancos |v|>=2: coinciden", int(T1c[(T1c.serie == "bancos") & (T1c.criterio == "|v|>=2")].coinciden.iloc[0]), 113)
check("S4-005", "bancos |v|>=5: coinciden", int(T1c[(T1c.serie == "bancos") & (T1c.criterio == "|v|>=5")].coinciden.iloc[0]), 111)
check("S4-005", "bancos signo: coinciden", int(T1c[(T1c.serie == "bancos") & (T1c.criterio == "signo distinto")].coinciden.iloc[0]), 109)
check("S4-005", "bancos signo: meses en comun con el agregado", len(both), 1)
assert both == [P("2022-04")]

# Panel C: reversals by the size of the smaller of |g| and |g-v|
m_ = np.minimum(ss.loc[P("2003-01"):END, "g_total"].abs(), ss.loc[P("2003-01"):END, "g_sin_val"].abs())
fl = ss.loc[P("2003-01"):END, "flip"]
EDGES = [(0, 0.5), (0.5, 1), (1, 2), (2, 5), (5, np.inf)]
EDGE_MAC = {0.5: "\\BinEdgeHalf{}", 1: "\\BinEdgeOne{}", 2: "\\BinReversalCutoff{}", 5: "\\ThrHigh{}"}
mac("BinEdgeHalf", "0.5"); mac("BinEdgeOne", "1")
rows2c = []
tot = 0
for j, (lo, hi) in enumerate(EDGES):
    sel = (m_ >= lo) & (m_ < hi)
    key = "ABCDE"[j]
    I(f"CntBin{key}", sel.sum()); I(f"RevBin{key}", fl[sel].sum()); N(f"ShrBin{key}", 100 * fl[sel].sum() / sel.sum(), 1)
    lab = f"$<{EDGE_MAC[hi]}$" if lo == 0 else (f"$\\geq {EDGE_MAC[lo]}$" if np.isinf(hi) else f"${EDGE_MAC[lo]}$ to $<{EDGE_MAC[hi]}$")
    rows2c.append(row(lab + " pp", f"\\CntBin{key}{{}}", f"\\RevBin{key}{{}}", f"\\ShrBin{key}{{}}\\%"))
    tot += fl[sel].sum()
assert tot == S["Main"]["sg"]
N("MaxMinAbsGrowthAtReversal", m_[fl].max(), 2)
mac("BinReversalCutoff", "2")  # all reversals have min(|g|,|g-v|) below this cutoff (asserted below)
assert m_[fl].max() < 2
share_lt2 = 100 * ((m_ < 2).sum()) / len(m_)
N("ShrMonthsNearZero", share_lt2, 1)
I("CntMonthsNearZero", (m_ < 2).sum())
# Astra A1 P1.2/P2.2 and Codex R1 P1.5: reversals of the aggregate with a margin around zero, and classification changes
# at thresholds other than zero, over the main sample (results/sign/serie_signo.csv, version principal, 2003-01..2026-06).
# Margin delta: a month counts if g and g-v have opposite signs and both |g| > delta and |g-v| > delta (strict).
# Threshold c (Codex R1, P1.5, "(g-c)(g-v-c) < 0"): a month changes classification if g and g-v lie on opposite sides of
# c pp of real growth, i.e. (g - c)(g - v - c) < 0 with g - v = g_sin_val; c = 0 gives the sign reversals.
_gA, _gvA = ss.loc[P("2003-01"):END, "g_total"], ss.loc[P("2003-01"):END, "g_sin_val"]
assert len(_gA) == S["Main"]["n"]
for _d, _k in [(0.5, "Half"), (1, "One"), (2, "Two")]:
    I(f"AggRevMargin{_k}", (fl & (_gA.abs() > _d) & (_gvA.abs() > _d)).sum())
mac("MarginValHalf", "0.5"); mac("MarginValOne", "1"); mac("MarginValTwo", "2")
assert int(((_gA * _gvA) < 0).sum()) == S["Main"]["sg"] == int(fl.sum())
for _c, _k in [(2, "Two"), (5, "Five"), (10, "Ten")]:
    I(f"AggClassChangeThr{_k}", (((_gA - _c) * (_gvA - _c)) < 0).sum())
mac("ClassThrValTwo", "2"); mac("ClassThrValFive", "5"); mac("ClassThrValTen", "10")
check("A1-P1.2", "agregado: reversiones con margen 0,5 pp", int((fl & (_gA.abs() > 0.5) & (_gvA.abs() > 0.5)).sum()), 2)
check("A1-P1.2", "agregado: reversiones con margen 1 pp", int((fl & (_gA.abs() > 1) & (_gvA.abs() > 1)).sum()), 1)
check("A1-P1.2", "agregado: reversiones con margen 2 pp (no recalculado antes)", int((fl & (_gA.abs() > 2) & (_gvA.abs() > 2)).sum()), 0)
for _c, _reg in [(2, 39), (5, 39), (10, 42)]:
    check("R1-P1.5", f"agregado: meses que cambian de clasificacion con umbral {_c}%", int((((_gA - _c) * (_gvA - _c)) < 0).sum()), _reg)

hdr = " & ".join(["Month", "$g$", "$g-v$", "$v$", "$\\Delta e$ (\\%)", "Defl.", "Frozen", "A", "B", "Chain S", "Chain A", "Banks"]) + " \\\\"
tab2 = rf"""\begin{{table}}[tbp]
\caption{{Valuation changes the sign of growth only when growth, with or without valuation, is within \BinReversalCutoff{{}} points of zero}}\label{{tab:sign}}
\footnotesize
\setlength{{\tabcolsep}}{{4pt}}
\begin{{tabular}}{{@{{}}lrrrrcccccc c@{{}}}}
\toprule
\multicolumn{{12}}{{@{{}}l}}{{\textit{{Panel A. The sign reversals of the main sample and whether each survives an alternative construction}}}}\\
\midrule
{hdr}
\midrule
{chr(10).join(rows2)}
\bottomrule
\end{{tabular}}

\medskip
\small
\settowidth{{\dimen0}}{{\textit{{Panel B. Months in common with the bank-level panel (\ObsCommon{{}} months)}}}}
\begin{{tabular*}}{{\dimen0}}{{@{{\extracolsep{{\fill}}}}lrrr@{{}}}}
\toprule
\multicolumn{{4}}{{@{{}}l@{{}}}}{{\makebox[0pt][l]{{\textit{{Panel B. Months in common with the bank-level panel (\ObsCommon{{}} months)}}}}}}\\
\midrule
 & System & Bank panel & Agree \\
\midrule
{chr(10).join(rows2b)}
\bottomrule
\end{{tabular*}}

\medskip
\begin{{tabular}}{{@{{}}lrrr@{{}}}}
\toprule
\multicolumn{{4}}{{@{{}}l}}{{\textit{{Panel C. Reversals by the smaller of $|g|$ and $|g-v|$, \SampleMainStart{{}} onward}}}}\\
\midrule
Smaller of $|g|$ and $|g-v|$ & Months & Reversals & Share of months \\
\midrule
{chr(10).join(rows2c)}
\bottomrule
\end{{tabular}}
\tablenote{{Panel A: $g$ is real credit growth, $v$ the valuation term and $\Delta e$ the twelve-month change in the exchange rate; $g$, $g-v$ and $v$ are in percentage points. The columns report whether the reversal survives, in turn, deflating the valuation term, freezing the exchange rate at its level twelve months earlier, the two extreme orderings of the decomposition (A and B), two chained versions (S, A), and whether growth and growth net of valuation also have opposite signs in the bank-level panel (n.a.: no bank data). The chained versions do not select a subset of the main months: they add \RevExtraChained{{}}. Panel B: counts of months in the common window; ``Agree'' is the number of months in which the system series and the bank panel fall on the same side of the criterion, with the bank panel on the main perimeter. Only \RevBothMonths{{}} is a reversal in both. Panel C: the \ObsMain{{}} months of the main sample grouped by the smaller of $|g|$ and $|g-v|$, in percentage points; the share is reversals over months in the group. Every reversal has the smaller of the two below \BinReversalCutoff{{}} pp (largest: \MaxMinAbsGrowthAtReversal{{}}). On the longer series from \SignLongStart{{}}, the sign differs in \SignRevLong{{}} of \ObsLong{{}} months; \SignRevPre{{}} of them fall in the \ObsPre{{}} months before \SampleMainStart{{}}, including two runs of \SignRunPreShort{{}} and \SignRunPreLong{{}} consecutive months. Windows are twelve-month and overlap.}}
\end{{table}}
"""
(here / "tables" / "tab2_sign.tex").write_text(tab2)

# ================================================================ Table 3 (fixed-base validation)
fv = pd.concat([load("fmi_validacion"), load("fmi_pre2017")], ignore_index=True)  # R5S-001 adds 2003-01..2016-12
PER = [("Full", "2017-01..2026-06"), ("Early", "2017-01..2019-12"), ("Middle", "2020-01..2024-12"), ("Late", "2025-01..2026-06"), ("Pre", "2003-01..2016-12")]
rows3 = []
for k, p in PER:
    a = fv[(fv.periodo == p) & (fv.comparador == "g_menos_v")].iloc[0]
    b = fv[(fv.periodo == p) & (fv.comparador == "g_tc_corriente")].iloc[0]
    I(f"FixObs{k}", a.n); N(f"FixCorrNet{k}", a["corr"], 4); N(f"FixMaxNet{k}", a.max_abs_dif); N(f"FixMedNet{k}", a.mediana_abs_dif)
    N(f"FixCorrCur{k}", b["corr"], 4); N(f"FixMaxCur{k}", b.max_abs_dif); N(f"FixMedCur{k}", b.mediana_abs_dif)
    mac(f"FixMaxMonthNet{k}", a.mes_max); mac(f"FixMaxMonthCur{k}", b.mes_max); N(f"FixMeanDifNet{k}", a.media_dif)
    pr = p.replace("..", "--").replace("-01--", "--")
    a0, b0 = (P(x) for x in p.split(".."))
    mac(f"FixFrom{k}", str(a0.year)); mac(f"FixTo{k}", str(b0.year) + ("" if b0.month == 12 else f" (to {b0.strftime('%B')})"))
    lab = f"\\FixFrom{k}{{}}--\\FixTo{k}{{}}"
    if k == "Pre": rows3.append("\\midrule")
    rows3.append(row(lab, f"\\FixObs{k}{{}}", f"\\FixCorrNet{k}{{}}", f"\\FixMaxNet{k}{{}}", f"\\FixMedNet{k}{{}}", f"\\FixCorrCur{k}{{}}", f"\\FixMaxCur{k}{{}}", f"\\FixMedCur{k}{{}}"))
check("S6-002", "corr base fija vs g-v", round(float(fv[(fv.periodo == PER[0][1]) & (fv.comparador == "g_menos_v")]["corr"].iloc[0]), 4), 0.9974)
check("S6-002", "max |dif| vs g-v", round(float(fv[(fv.periodo == PER[0][1]) & (fv.comparador == "g_menos_v")].max_abs_dif.iloc[0]), 2), 1.01)
check("S6-002", "corr vs TC corriente", round(float(fv[(fv.periodo == PER[0][1]) & (fv.comparador == "g_tc_corriente")]["corr"].iloc[0]), 3), 0.706)
check("S6-002", "max |dif| vs TC corriente", round(float(fv[(fv.periodo == PER[0][1]) & (fv.comparador == "g_tc_corriente")].max_abs_dif.iloc[0]), 2), 12.77)
check("R1-009", "mediana |dif| completo", round(float(fv[(fv.periodo == PER[0][1]) & (fv.comparador == "g_menos_v")].mediana_abs_dif.iloc[0]), 2), 0.13)
check("R1-009", "corr 2025-26", round(float(fv[(fv.periodo == PER[3][1]) & (fv.comparador == "g_tc_corriente")]["corr"].iloc[0]), 2), -0.19)
_pre = fv[(fv.periodo == PER[4][1]) & (fv.comparador == "g_menos_v")].iloc[0]
check("R5S-001", "2003-16 n", int(_pre.n), 168); check("R5S-001", "2003-16 mediana |dif| vs g-v", round(float(_pre.mediana_abs_dif), 2), 0.48)
check("R5S-001", "2003-16 max |dif| vs g-v", round(float(_pre.max_abs_dif), 2), 5.07); check("R5S-001", "2003-16 mes del max es 2003-04 (1=si)", int(_pre.mes_max == "2003-04"), 1)
fs = load("fmi_serie")
mac("FixBaseYear", "2016")  # base year of the fixed-rate series C16 (S6-002, R1-009: "base fija 2016")
assert len(fs) == 114
# Q16-P4: points the BCP actually publishes (nominal y/y, "sin efecto cambiario"), next to this paper's nominal g - v
# (R-nom version of serie_signo: same decomposition, no deflator). Published figures read from the BCP reports
# (IEF May 2023 p. 14; IPoM Sept 2026 Chart II.5 p. 23), verified 2026-12-01.
_ss = load("serie_signo"); _nom = _ss[_ss.version == "R-nom"].set_index("mes")
mac("PubIefValue", "7.5"); mac("PubIefMonth", "March 2023")
N("PubIefOurs", _nom.loc["2023-03", "g_sin_val"]); check("Q16-P4", "g-v nominal 2023-03", round(float(_nom.loc["2023-03", "g_sin_val"]), 2), 7.64)
mac("PubIpomValue", "16.6"); mac("PubIpomMonth", "August 2026")
assert _nom.index.max() == "2026-06"  # the paper's series ends before the IPoM point
N("PubIpomOursLast", _nom.loc["2026-06", "g_sin_val"]); check("Q16-P4", "g-v nominal 2026-06", round(float(_nom.loc["2026-06", "g_sin_val"]), 2), 14.75)
mac("PubOursLastMonth", "June 2026")
tab3 = rf"""\begin{{table}}[tbp]
\caption{{A reconstruction of growth at a fixed base-year exchange rate closely tracks growth net of valuation}}\label{{tab:fixed}}
\small
\begin{{tabular}}{{@{{}}lrrrrrrr@{{}}}}
\toprule
\multicolumn{{8}}{{@{{}}l}}{{\textit{{Panel A. Reconstruction at the fixed exchange rate of \FixBaseYear{{}}}}}}\\
\midrule
 & & \multicolumn{{3}}{{c}}{{Against growth net of valuation}} & \multicolumn{{3}}{{c}}{{Against growth at current rates}} \\
\cmidrule(lr){{3-5}}\cmidrule(lr){{6-8}}
Period & $n$ & Corr. & Max & Median & Corr. & Max & Median \\
\midrule
{chr(10).join(rows3)}
\bottomrule
\end{{tabular}}

\medskip
\begin{{tabular}}{{@{{}}llcc@{{}}}}
\toprule
\multicolumn{{4}}{{@{{}}l}}{{\textit{{Panel B. Published growth excluding the exchange-rate effect, nominal, year on year (\%)}}}}\\
\midrule
Source & Month & Published & This paper, $g-v$ nominal \\
\midrule
BCP, Financial Stability Report, p.~14 & \PubIefMonth{{}} & \PubIefValue{{}} & \PubIefOurs{{}} \\
BCP, Monetary Policy Report, Chart~II.5 & \PubIpomMonth{{}} & \PubIpomValue{{}} & -- \\
\bottomrule
\end{{tabular}}
\tablenote{{Each row compares the series of real credit growth computed by converting foreign-currency credit at a fixed base-year exchange rate with, on the left, the system's growth net of valuation ($g-v$) and, on the right, real growth at current exchange rates ($g$). Max and Median are the largest and the median absolute difference, in percentage points; Corr. is the correlation; $n$ is the number of months. The base year of the fixed rate is \FixBaseYear{{}}. In \FixFromFull{{}}--\FixToFull{{}}, the largest difference against growth net of valuation falls in \FixMaxMonthNetFull{{}}; against growth at current rates, in \FixMaxMonthCurFull{{}}. Panel A uses this paper's reconstruction of the fixed-rate series, not a published one. Panel B reports the total-credit figures the BCP publishes net of the exchange-rate effect, which are nominal, next to this paper's nominal growth net of valuation ($g-v$ without the deflator) in the same month; the paper's series ends in \PubOursLastMonth{{}}, when that figure was \PubIpomOursLast{{}}\%. The two may differ in perimeter and in how the exchange-rate effect is removed, so the comparison is indicative.}}
\end{{table}}
"""
(here / "tables" / "tab3_fixed.tex").write_text(tab3)

# Q16-P6 (S2-005 bridge): bank panel minus aggregate series at the end of the sample, as % of the aggregate's balance
_pu = load("puente").set_index(["ym", "moneda"])
for cur, k in [("ME", "Fc"), ("MN", "Gs")]:
    r = _pu.loc[("2026-06", cur)]
    N(f"BridgeGap{k}Pct", abs(100 * r.boletin_menos_c24a / r.c24a_t), 1)
    assert (r.boletin_menos_c24a > 0) == (cur == "ME")  # text: panel above the aggregate in FC, below in guaranies
    check("Q16-P6", f"panel - agregado 2026-06 {cur} (billones)", round(float(r.boletin_menos_c24a) / 1e6, 2), 8.20 if cur == "ME" else -5.00)
mac("BridgeMonth", "June 2026")
# Astra A1 P1.4: bridge by sector of destination (bulletin, Credito Sector) and exchange rate
_ps = load("puente_sect")
_ps = _ps[_ps.c24a_t.notna()]
assert len(_ps) == 2 * int(len(com)), "the sector bridge covers the months the two series share"
assert _ps.sectores_sobre_boletin_pct.abs().median() < 0.01, "the sector split adds up to the bulletin's portfolio"
for cur, k in [("ME", "Fc"), ("MN", "Gs")]:
    r = _ps.set_index(["ym", "moneda"]).loc[("2026-06", cur)]
    assert abs(round(float(r.brecha_pct), 1)) == round(abs(100 * float(_pu.loc[("2026-06", cur)].boletin_menos_c24a / _pu.loc[("2026-06", cur)].c24a_t)), 1)
    N(f"BridgeGap{k}NoPubFinPct", abs(float(r.brecha_sin_pub_fin_pct)), 1)
_fc = _ps[_ps.moneda == "ME"]
assert (_fc.brecha_pct > 0).all() and (_ps[_ps.moneda == "MN"].brecha_pct < 0).all()
N("BridgeGapFcMin", _fc.brecha_pct.min(), 1); N("BridgeGapFcMax", _fc.brecha_pct.max(), 1)
_fxd = float(_ps.tc_panel_sobre_agregado_pct.abs().max())
N("BridgeFxMaxPct", math.ceil(10 * _fxd) / 10, 1)  # bound, rounded up
check("A1-P1.4", "brecha ME sin adm. publica ni sector financiero 2026-06 (%)", round(float(_ps.set_index(["ym", "moneda"]).loc[("2026-06", "ME")].brecha_sin_pub_fin_pct), 1), 4.4)

# ================================================================ Table 4 (bank-level valuation)
bc_, bp_ = load("banco_cont"), load("banco_pf")
sc_, sp_ = load("sistema_cont"), load("sistema_pf")
ROWS4 = [("MainShapley", "Main perimeter, symmetric (Shapley) order", bc_, "v_S"), ("MainOrderA", "Main perimeter, order A", bc_, "v_A"),
         ("MainOrderB", "Main perimeter, order B", bc_, "v_B"), ("ProformaShapley", "Full pro forma perimeter, symmetric order", bp_, "v_S")]
rows4 = []
for k, lab, d, c in ROWS4:
    e = d[~d.excl_p1.astype(bool)]
    a = e[c].abs()
    I(f"BankObs{k}", len(e)); N(f"BankMedAbs{k}", a.median()); N(f"BankPNinetyAbs{k}", a.quantile(0.9))
    rows4.append(row(lab, f"\\BankObs{k}{{}}", f"\\BankMedAbs{k}{{}}", f"\\BankPNinetyAbs{k}{{}}"))
for k, d, lab in [("Main", sc_, "Aggregate of the same panel, main perimeter"), ("Proforma", sp_, "Aggregate of the same panel, pro forma perimeter")]:
    a = d.v_S.abs()
    I(f"SysObs{k}", len(d)); N(f"SysMedAbs{k}", a.median()); N(f"SysPNinetyAbs{k}", a.quantile(0.9))
    rows4.append(row(lab, f"\\SysObs{k}{{}}", f"\\SysMedAbs{k}{{}}", f"\\SysPNinetyAbs{k}{{}}"))
N("SysMedSignedMain", sc_.v_S.median())
I("BankPanelFirstYear", pd.Period(sc_.t.min(), "M").year)
bn = {k: len(d[~d.excl_p1.astype(bool)]) for k, _, d, _ in ROWS4[:1] + ROWS4[3:]}
check("R1-002", "N banco-ventana (contemporaneo)", bn["MainShapley"], 1889)
check("R1-002", "N banco-ventana (pro forma)", bn["ProformaShapley"], 1636)
e = bc_[~bc_.excl_p1.astype(bool)].v_S.abs(); check("R1-002", "contemporaneo mediana |v_S|", round(e.median(), 3), 2.024); check("R1-002", "contemporaneo p90 |v_S|", round(e.quantile(.9), 3), 6.174)
e = bp_[~bp_.excl_p1.astype(bool)].v_S.abs(); check("R1-002", "pro forma mediana |v_S|", round(e.median(), 3), 2.022); check("R1-002", "pro forma p90 |v_S|", round(e.quantile(.9), 3), 6.480)
check("R1-002", "mediana v sistema (con signo)", round(sc_.v_S.median(), 3), 1.592)
tab4 = rf"""\begin{{table}}[tbp]
\caption{{Valuation at the bank level is of the same order as in the aggregate of the panel, under every convention, but the months in which the panel aggregate changes sign depend on single institutions}}\label{{tab:banks}}
\footnotesize\renewcommand{{\arraystretch}}{{0.88}}
\begin{{tabular}}{{@{{}}lrrr@{{}}}}
\toprule
\multicolumn{{4}}{{@{{}}l}}{{\textit{{Panel A. Size of valuation, bank by bank and in the aggregate of the panel}}}}\\
\midrule
 & Bank-windows & Median $|v_b|$ & P90 $|v_b|$ \\
\midrule
{chr(10).join(rows4[:3])}
\addlinespace
{rows4[3]}
\midrule
{chr(10).join(rows4[4:])}
\bottomrule
\end{{tabular}}

\medskip
\begin{{tabular}}{{@{{}}lrr@{{}}}}
\toprule
\multicolumn{{3}}{{@{{}}l}}{{\textit{{Panel B. Months in which the aggregate of the panel changes sign with valuation, main perimeter}}}}\\
\midrule
 & Months & Main months kept \\
\midrule
All institutions & \DivAggChanges{{}} & \DivAggChanges{{}} \\
Without the largest institution at the start of the panel & \DivAggChangesNoLargest{{}} & \DivKeptNoLargest{{}} \\
Without the largest bank twelve months earlier, in each window & \DivAggChangesNoLargestWindow{{}} & \DivKeptNoLargestWindow{{}} \\
Each of the \DivLooN{{}} institutions removed in turn (range) & \DivLooMin{{}}--\DivLooMax{{}} & \DivLooKeptMin{{}}--\DivLooKeptMax{{}} \\
\quad of which, the only one whose removal keeps none & \DivAggChangesNoKey{{}} & \DivKeptNoKey{{}} \\
\bottomrule
\end{{tabular}}

\medskip
\begin{{tabular}}{{@{{}}lrrr@{{}}}}
\toprule
\multicolumn{{4}}{{@{{}}l}}{{\textit{{Panel C. Share $S_t$ of eligible credit in banks whose growth changes sign with valuation}}}}\\
\midrule
 & Median $S_t$ & P90 $S_t$ & Months $S_t\geq 0.5$ \\
\midrule
Main perimeter & \DivMedS{{}} & \DivPNinetyS{{}} & \DivMonthsHalf{{}} \\
Pro forma perimeter & \DivMedSProforma{{}} & \DivPNinetySProforma{{}} & \DivMonthsHalfProforma{{}} \\
Exchange rate frozen at $t-12$ & \DivRobFrozenMedS{{}} & \DivRobFrozenPNinetyS{{}} & \DivRobFrozenMonthsHalf{{}} \\
Valuation deflated & \DivRobDeflMedS{{}} & \DivRobDeflPNinetyS{{}} & \DivRobDeflMonthsHalf{{}} \\
Buying instead of midpoint rate & \DivRobBuyMedS{{}} & \DivRobBuyPNinetyS{{}} & \DivRobBuyMonthsHalf{{}} \\
Both $|g_b|$ and $|g_b-v_b|$ above \MarginValHalf{{}} pp & \DivMarginHalfMedS{{}} & \DivMarginHalfPNinetyS{{}} & \DivMarginHalfMonthsHalf{{}} \\
Both $|g_b|$ and $|g_b-v_b|$ above \MarginValOne{{}} pp & \DivMarginOneMedS{{}} & \DivMarginOnePNinetyS{{}} & \DivMarginOneMonthsHalf{{}} \\
Both $|g_b|$ and $|g_b-v_b|$ above \MarginValTwo{{}} pp & \DivMarginTwoMedS{{}} & \DivMarginTwoPNinetyS{{}} & \DivMarginTwoMonthsHalf{{}} \\
Without public administration and financial sector & \DivNoPubFinMedS{{}} & \DivNoPubFinPNinetyS{{}} & \DivNoPubFinMonthsHalf{{}} \\
Without the largest institution & -- & -- & \DivMonthsHalfNoLargest{{}} \\
Each institution removed in turn (range) & -- & -- & \DivSLooMin{{}}--\DivSLooMax{{}} \\
\quad removals that keep the episode as divergence & -- & -- & \DivJointLooKept{{}} of \DivEpLooN{{}} \\
\bottomrule
\end{{tabular}}
\tablenote[\scriptsize]{{Panel A: $v_b$ is the valuation term of bank $b$ in a twelve-month window, in percentage points of the bank's credit twelve months earlier. On the main perimeter, windows are built on the institutions that existed at each date and a merger is consolidated only in the windows that straddle it; the pro forma perimeter applies every merger to all dates. Orders A and B value the exchange-rate change at the closing and at the opening foreign-currency volume, respectively, so that the cross term goes entirely to valuation in A and entirely to volume in B; the symmetric order averages them. The last two rows give the same statistic for the aggregate of the panel, in months. Windows overlap and bank-windows are not independent. Panel B: months, from \DivStart{{}} to \DivEnd{{}}, in which the panel aggregate $g$ and $g-v$ have opposite signs, with all eligible institutions and with one institution removed; ``main months kept'' counts how many of the \DivAggChanges{{}} months of the full panel are still among them. The institution with the largest credit at the start of the panel is removed with its later mergers consolidated; the bank removed in each window is the one whose credit twelve months earlier, the balance that weights the aggregate, is largest. \DivLooAllKept{{}} of the \DivLooN{{}} single removals keep all \DivAggChanges{{}} months. Without the institution in the last row, the aggregate changes sign only in \DivNoKeyList{{}}. Panel C: $S_t$ as in Figure~\ref{{fig:divergence}}, over the \DivObs{{}} months from \DivStart{{}} to \DivEnd{{}}; the largest institution is ranked by credit at the start of the panel, and it is removed with its later mergers consolidated. Removing each of the \DivSLooN{{}} institutions in turn leaves between \DivSLooMin{{}} and \DivSLooMax{{}} such months. The last row counts only the \DivEpLooN{{}} institutions present in the episode: the other \DivEpAbsorbed{{}} had been absorbed before it, so removing them leaves the episode as it is. Each of these \DivEpLooN{{}} removals keeps all \DivMonthsHalf{{}} months of the full panel. Divergence also requires the panel aggregate to keep its sign: \DivJointLooKept{{}} of the \DivEpLooN{{}} removals keep both conditions in all \DivMonthsHalf{{}} months; in the other \DivJointLooBroken{{}} the aggregate itself changes sign in \CaseMonthLong{{}}, when its growth with all banks was \DivAggGrowthApr{{}}\%, and in \DivJointLooBrokenAll{{}} of them in all \DivMonthsHalf{{}} months. In the rows with a margin, a bank counts in $S_t$ only if, besides the opposite signs, both its growth $g_b$ and its growth net of valuation $g_b-v_b$ exceed the margin in absolute value. The row without public administration and the financial sector subtracts each bank's loans to those two sectors (bulletin, sheet of credit by sector of destination) from its balances in both currencies before computing $g_b$ and $v_b$.}}
\end{{table}}
"""
(here / "tables" / "tab4_banks.tex").write_text(tab4)

# ================================================================ Table 5 (within / between)
pc, pp_ = load("part_cont"), load("part_pf")
WINS = [("First", "2016-02", "2019-12"), ("Second", "2019-12", "2024-12"), ("Third", "2024-12", "2026-07"), ("ToDecTwentyFour", "2016-02", "2024-12"),
        ("Whole", "2016-02", "2026-07")]


def sel(d, a, b, fixed):
    x = d[(d.desde == a) & (d.hasta == b)]
    x = x[x.tc.notna()] if fixed else x[x.tc.isna()]
    assert len(x) == 1
    return x.iloc[0]


rows5 = []
fxm = pc.tc.dropna().unique(); assert len(fxm) == 1 and fxm[0].startswith("fijo ")
mac("FixedShareMonth", fxm[0].split()[1])
for k, a, b in WINS:
    cells = []
    mac(f"WinStart{k}", a); mac(f"WinEnd{k}", b)
    for tag, fixed in [("Cur", False), ("Fix", True)]:
        r = sel(pc, a, b, fixed)
        assert abs(r.dS - (r.dentro + r.entre + r.eventos + r.entradas - r.salidas)) < 1e-12 and abs(r.residuo) < 1e-12
        assert r.entradas == 0 and r.salidas == 0
        for c, nm in [("dS", "Total"), ("dentro", "Within"), ("entre", "Between"), ("eventos", "Events")]:
            if k == "First" and nm == "Events":
                cells.append("--")  # merged into the within term (decision of 14 Dec 2026): the term belongs to a single institution
                continue
            v = r[c] + (r.eventos if (k == "First" and nm == "Within") else 0.0)
            N(f"Share{tag}{nm}{k}", 100 * v, 2)
            cells.append(f"\\Share{tag}{nm}{k}{{}}")
        if k in ("First", "Whole"):
            N(f"Share{tag}Start{k}", 100 * r.S_desde); N(f"Share{tag}End{k}", 100 * r.S_hasta)
    if k == "ToDecTwentyFour":
        assert a == WINS[0][1] and b == WINS[1][2]
        rows5.append("\\addlinespace")
    rows5.append(row(f"\\WinStart{k}{{}} to \\WinEnd{k}{{}}" + ("\\textsuperscript{a}" if k == "First" else ""), *cells))
# registered values (R1-005: current rate, 2016-02 -> 2026-07)
r = sel(pc, "2016-02", "2026-07", False)
check("R1-005", "dS 2016-02->2026-07 (pp)", round(100 * r.dS, 2), -6.65); check("R1-005", "dentro", round(100 * r.dentro, 2), -2.31, tol=0.0101, note="exacto -2.3048; R1-005 redondeo mal -0.0231; corregido en R2P-002")
check("R2P-002", "dentro (registro corregido)", round(100 * r.dentro, 2), -2.30)
assert abs(r.dS - (r.dentro + r.entre + r.eventos)) < 1e-12
check("R1-005", "entre", round(100 * r.entre, 2), -6.04); check("R1-005", "eventos", round(100 * r.eventos, 2), 1.70)
# R7C-002: between and events with each bank's share centred on the panel's average share
pcc = load("part_centrada")
for tag, fixed in [("Cur", False), ("Fix", True)]:
    x = pcc[(pcc.desde == "2016-02") & (pcc.hasta == "2026-07") & (pcc.tc.notna() if fixed else pcc.tc.isna())]
    assert len(x) == 1; x = x.iloc[0]
    ref = sel(pc, "2016-02", "2026-07", fixed)
    assert abs(x.dentro - ref.dentro) < 1e-12 and abs(x.entre - ref.entre) < 1e-12 and abs(x.residuo_c) < 1e-12
    N(f"Share{tag}BetweenCentWhole", 100 * x.entre_c, 2); N(f"Share{tag}EventsCentWhole", 100 * x.eventos_c, 2)
    if not fixed:
        N("ShareEventsWeightGainWhole", 100 * x.dw_eventos, 2)
        check("R7C-002", "entre centrado 2016-02->2026-07 (pp)", round(100 * x.entre_c, 2), -4.27)
        check("R7C-002", "eventos centrado 2016-02->2026-07 (pp)", round(100 * x.eventos_c, 2), -0.07)
        check("R7C-002", "peso ganado por entidades con evento (pp)", round(100 * x.dw_eventos, 2), 3.75)
# Astra A1 P1.3: the centred split over the window that closes in 2024-12 (participacion_me_centrada.csv, same pairs)
for tag, fixed in [("Cur", False), ("Fix", True)]:
    x = pcc[(pcc.desde == "2016-02") & (pcc.hasta == "2024-12") & (pcc.tc.notna() if fixed else pcc.tc.isna())]
    assert len(x) == 1; x = x.iloc[0]
    ref = sel(pc, "2016-02", "2024-12", fixed)
    assert abs(x.dentro - ref.dentro) < 1e-12 and abs(x.entre - ref.entre) < 1e-12 and abs(x.residuo_c) < 1e-12
    N(f"Share{tag}BetweenCentToDecTwentyFour", 100 * x.entre_c, 2); N(f"Share{tag}EventsCentToDecTwentyFour", 100 * x.eventos_c, 2)
    if fixed:
        assert abs(x.dentro) > abs(x.entre_c), "at the fixed rate, within dominates up to 2024-12"
        _xw = pcc[(pcc.desde == "2016-02") & (pcc.hasta == "2026-07") & pcc.tc.notna()].iloc[0]
        assert abs(_xw.entre_c) > abs(_xw.dentro), "at the fixed rate, between dominates over the whole window"
# Codex R1 P1.1 (menu point 15): the centred between part of the whole-window fall, without the institution whose weight
# in the panel's credit rose most over the window (the paper gives no name or code), and under the other single removals
pcx = load("part_centrada_excl")
_g = "sin_mayor_ganancia_peso"; assert (pcx.variante == _g).sum() == 2
for tag, fixed in [("Cur", False), ("Fix", True)]:
    _x = pcx[(pcx.tc.notna() if fixed else pcx.tc.isna())].set_index("variante")
    _base = pcc[(pcc.desde == "2016-02") & (pcc.hasta == "2026-07") & (pcc.tc.notna() if fixed else pcc.tc.isna())].iloc[0]
    assert abs(_x.loc["principal", "entre_c"] - _base.entre_c) < 1e-12
    N(f"Share{tag}BetweenCentPartWhole", 100 * _x.loc["principal", "parte_entre_c"], 1)
    N(f"Share{tag}BetweenCentPartNoGainer", 100 * _x.loc[_g, "parte_entre_c"], 1)
    _oth = _x[_x.index.str.startswith("sin_otra_")]
    N(f"Share{tag}BetweenCentPartOthersMin", 100 * _oth.parte_entre_c.min(), 1)
    assert (_oth.parte_entre_c > 0.5).all() and _x.loc[_g, "parte_entre_c"] < 0.5
    check("R1-P1.1", f"parte entre centrada, ventana completa, {tag} (%)", round(100 * _x.loc["principal", "parte_entre_c"], 1), 56.7 if fixed else 64.2)
    check("R1-P1.1", f"parte entre centrada sin la que mas peso gano, {tag} (%)", round(100 * _x.loc[_g, "parte_entre_c"], 1), 30.7 if fixed else 36.1)
I("ShareBetweenCentOthersN", len(_oth))
tab5 = rf"""\begin{{table}}[tbp]
\caption{{Dedollarization of loans: between and within banks, by window}}\label{{tab:within}}
\small
\setlength{{\tabcolsep}}{{4.5pt}}
\begin{{tabular}}{{@{{}}lrrrrrrrr@{{}}}}
\toprule
 & \multicolumn{{4}}{{c}}{{Current exchange rate}} & \multicolumn{{4}}{{c}}{{Exchange rate fixed at base}} \\
\cmidrule(lr){{2-5}}\cmidrule(lr){{6-9}}
Window & Total & Within & Between & Events & Total & Within & Between & Events \\
\midrule
{chr(10).join(rows5)}
\bottomrule
\end{{tabular}}
\tablenote{{Change in the foreign-currency share of the bank panel's loans, in percentage points, split into the contribution of changes in the share within banks, the contribution of changes in the weight of banks with different shares (between), and the whole change between the two ends of the window of banks whose perimeter changed within it through the conversion or absorption of a finance company (events); mergers between banks are consolidated. In each block, within, between and events add to the total up to rounding. ``Exchange rate fixed at base'' values foreign-currency loans at the exchange rate of the first month of the bank panel in every period, which removes valuation from the share; that month is \FixedShareMonth{{}}. The first three windows are consecutive; the fourth row spans the first two and the last row all three. Within, between and events are computed on each window's own end points, so the three windows do not add to the whole-period terms; only the totals do. The first window opens in \WinStartWhole{{}}, the first month in which the panel's month-on-month changes are defined, rather than in the panel's first month, whose exchange rate is the fixed rate. Over the whole window the share falls from \ShareCurStartWhole{{}}\% to \ShareCurEndWhole{{}}\% at current rates; the total is the difference of the unrounded shares. Bank panel on the contemporaneous perimeter (main); on the full pro forma perimeter, which applies every merger to all dates, the whole-window row is identical, because that window straddles every merger and both perimeters consolidate them all. \textsuperscript{{a}}In the first window the events term, which corresponds to a single institution, is added to the within term and the Events cells are left empty; the within, between and total terms of that window then add up as in the others. The between term weights each bank's change in weight by its own average share; since the banks with events gained \ShareEventsWeightGainWhole{{}} points of weight over the whole window, the changes in weight of the other banks do not add to zero. Measuring each share relative to the panel's average share at the two ends, the whole-window between term is \ShareCurBetweenCentWhole{{}} points and events \ShareCurEventsCentWhole{{}} at current rates (\ShareFixBetweenCentWhole{{}} and \ShareFixEventsCentWhole{{}} at the fixed rate); the within term does not change. From \WinStartToDecTwentyFour{{}} to \WinEndToDecTwentyFour{{}} the centred between term is \ShareCurBetweenCentToDecTwentyFour{{}} points and events \ShareCurEventsCentToDecTwentyFour{{}} at current rates (\ShareFixBetweenCentToDecTwentyFour{{}} and \ShareFixEventsCentToDecTwentyFour{{}} at the fixed rate). Over the whole window the centred between term is \ShareCurBetweenCentPartWhole{{}}\% of the total change at current rates and \ShareFixBetweenCentPartWhole{{}}\% at the fixed rate; without the institution that gained most weight, it is \ShareCurBetweenCentPartNoGainer{{}}\% and \ShareFixBetweenCentPartNoGainer{{}}\%, and without any one of the other \ShareBetweenCentOthersN{{}} institutions at least \ShareCurBetweenCentPartOthersMin{{}}\% and \ShareFixBetweenCentPartOthersMin{{}}\%.}}
\end{{table}}
"""
(here / "tables" / "tab5_within.tex").write_text(tab5)

# ================================================================ extra figure-text numbers
dcont = load("div_cont"); dcont["t"] = pd.PeriodIndex(dcont.t, freq="M"); dcont = dcont.set_index("t")
dpf = load("div_pf"); dpf["t"] = pd.PeriodIndex(dpf.t, freq="M"); dpf = dpf.set_index("t")
I("DivObs", len(dcont)); mac("DivStart", str(dcont.index.min())); mac("DivEnd", str(dcont.index.max()))
N("DivMedS", dcont.S.median(), 3); N("DivPNinetyS", dcont.S.quantile(0.9), 3)
N("DivMedSProforma", dpf.S.median(), 3); N("DivPNinetySProforma", dpf.S.quantile(0.9), 3)
hi_c = dcont.index[(dcont.S >= 0.5)]; hi_p = dpf.index[(dpf.S >= 0.5)]
I("DivMonthsHalf", len(hi_c)); mac("DivMonthsHalfList", ", ".join(str(m) for m in hi_c))
import calendar as _cal
_ep = [str(m) for m in hi_c]; _y = {m[:4] for m in _ep}
assert len(_y) == 1 and [int(m[5:]) for m in _ep] == list(range(int(_ep[0][5:]), int(_ep[-1][5:]) + 1)), "the episode is one run of months in one year"
mac("DivEpisodeSpan", f"{_cal.month_name[int(_ep[0][5:])]}--{_cal.month_name[int(_ep[-1][5:])]} {_ep[0][:4]}")
I("DivMonthsHalfProforma", len(hi_p)); mac("DivMonthsHalfListProforma", ", ".join(str(m) for m in hi_p))
I("DivAggChanges", dcont.agregado_cambia_signo.sum())
drob = load("divrob_cont").set_index("variante")  # robustness variants, contemporaneous perimeter (run_all.py)
check("R1-008", "DivAggChanges (principal)", int(drob.loc["principal", "meses_agregado_cambia_signo"]), 5)
assert int(drob.loc["principal", "meses_agregado_cambia_signo"]) == int(dcont.agregado_cambia_signo.sum())
_bysize = [c for c in drob.index if c.startswith("sin_") and c != "sin_mayor_ventana"]  # run_all.py lists them in decreasing size of credit at 2016-01
check("R1-008", "sin el mayor: meses de cambio de signo", int(drob.loc[_bysize[0], "meses_agregado_cambia_signo"]), 15)
I("DivAggChangesNoLargest", drob.loc[_bysize[0], "meses_agregado_cambia_signo"])
for _k, _lab in (("compra", "Buy"), ("fx0", "Frozen"), ("vdef", "Defl")):
    _r = drob.loc[_k]
    N(f"DivRob{_lab}MedS", _r.mediana_S, 3); N(f"DivRob{_lab}PNinetyS", _r.p90_S, 3); I(f"DivRob{_lab}MonthsHalf", _r.meses_S_ge_05)
    check("R1-008", f"{_k} mediana S", round(_r.mediana_S, 4), {"compra": 0.0060, "fx0": 0.0053, "vdef": 0.0056}[_k])
    check("R1-008", f"{_k} p90 S", round(_r.p90_S, 3), 0.289); check("R1-008", f"{_k} meses S>=0,5", int(_r.meses_S_ge_05), 3)
# R4S-001: largest eligible bank by initial balance (C0) dropped in each window
check("R4S-001", "sin el mayor banco de cada ventana: meses de cambio de signo", int(drob.loc["sin_mayor_ventana", "meses_agregado_cambia_signo"]), 4)
I("DivAggChangesNoLargestWindow", drob.loc["sin_mayor_ventana", "meses_agregado_cambia_signo"])
# R6S-001: one institution removed at a time; which of the main months survive
dex = load("divexcl_cont").set_index("variante")
_orig = [str(m) for m in dcont.index[dcont.agregado_cambia_signo]]
assert dex.loc["principal", "fechas"].split(";") == _orig
for _k in ("principal", "sin_mayor_ventana", _bysize[0]):
    assert int(dex.loc[_k, "meses_agregado_cambia_signo"]) == int(drob.loc[_k, "meses_agregado_cambia_signo"]), _k
I("DivKeptNoLargest", dex.loc[_bysize[0], "originales_conservadas"]); I("DivKeptNoLargestWindow", dex.loc["sin_mayor_ventana", "originales_conservadas"])
_loo = dex[dex.index.str.match(r"sin_e\d+$")]
I("DivLooN", len(_loo)); I("DivLooMin", _loo.meses_agregado_cambia_signo.min()); I("DivLooMax", _loo.meses_agregado_cambia_signo.max())
I("DivLooKeptMin", _loo.originales_conservadas.min()); I("DivLooKeptMax", _loo.originales_conservadas.max())
I("DivLooAllKept", (_loo.originales_conservadas == len(_orig)).sum())
_none = _loo[_loo.originales_conservadas == 0]; assert len(_none) == 1  # a single institution keeps none
I("DivAggChangesNoKey", _none.meses_agregado_cambia_signo.iloc[0]); I("DivKeptNoKey", 0)
mac("DivNoKeyList", " and ".join(_none.fechas.iloc[0].split(";")))
check("R6S-001", "sin la entidad que no conserva ninguna: meses de cambio de signo", int(_none.meses_agregado_cambia_signo.iloc[0]), 2)
check("R6S-001", "sin la entidad que no conserva ninguna: originales conservadas", int(_none.originales_conservadas.iloc[0]), 0)
check("R6S-001", "entidades cuya exclusion no conserva ninguna", len(_none), 1)
check("R6S-001", "sin mayor al inicio: conservadas", int(dex.loc[_bysize[0], "originales_conservadas"]), 4)
check("R6S-001", "sin mayor por ventana: conservadas", int(dex.loc["sin_mayor_ventana", "originales_conservadas"]), 1)
check("R6S-001", "LOO: n entidades", len(_loo), 20); check("R6S-001", "LOO: min meses", int(_loo.meses_agregado_cambia_signo.min()), 2)
check("R6S-001", "LOO: max meses", int(_loo.meses_agregado_cambia_signo.max()), 16); check("R6S-001", "LOO: conservan las 5", int((_loo.originales_conservadas == 5).sum()), 13)
# R4S-002: divergence outside the episode (S < 0.5) and panel aggregate in the case month
_out = dcont.S[dcont.S < 0.5]
N("DivMaxSOutside", _out.max(), 3); mac("DivMaxSOutsideMonth", str(_out.idxmax()))
check("R4S-002", "max S fuera del episodio", round(_out.max(), 3), 0.497); check("R4S-002", "mes del max fuera es 2025-12 (1=si)", int(str(_out.idxmax()) == "2025-12"), 1)
mac("DivMonthJulTwenty", "2020-07"); N("DivAggGrowthJulTwenty", dcont.g_sys[P("2020-07")]); N("DivAggGrowthNetJulTwenty", dcont.g_sys_sin_val[P("2020-07")])
check("R4S-002", "g panel 2020-07", round(dcont.g_sys[P("2020-07")], 2), 8.81); check("R4S-002", "g-v panel 2020-07", round(dcont.g_sys_sin_val[P("2020-07")], 2), 1.97)
N("DivAggGrowthApr", dcont.g_sys[P("2026-04")]); N("DivAggGrowthNetApr", dcont.g_sys_sin_val[P("2026-04")])
check("R4S-002", "g panel 2026-04", round(dcont.g_sys[P("2026-04")], 2), 0.10); check("R4S-002", "g-v panel 2026-04", round(dcont.g_sys_sin_val[P("2026-04")], 2), 13.52)
# R6F-001: months with S >= 0.5 without each institution in turn, and without the largest at the start
dsx = load("divsexcl_cont").set_index("variante")
assert dsx.loc["principal", "fechas"].split(";") == [str(m) for m in hi_c]
for _k in _bysize[:3]:
    assert int(dsx.loc[_k, "meses_S_ge_05"]) == int(drob.loc[_k, "meses_S_ge_05"]), _k
I("DivMonthsHalfNoLargest", dsx.loc[_bysize[0], "meses_S_ge_05"])
_sloo = dsx[dsx.index.str.match(r"sin_e\d+$")]
I("DivSLooN", len(_sloo)); I("DivSLooMin", _sloo.meses_S_ge_05.min()); I("DivSLooMax", _sloo.meses_S_ge_05.max())
I("DivSLooAllKept", (_sloo.originales_conservados == len(hi_c)).sum())
check("R6F-001", "sin el mayor al inicio: meses S>=0,5", int(dsx.loc[_bysize[0], "meses_S_ge_05"]), 3)
check("R6F-001", "sin el mayor al inicio: originales conservados", int(dsx.loc[_bysize[0], "originales_conservados"]), 3)
check("R6F-001", "LOO: n entidades", len(_sloo), 20); check("R6F-001", "LOO: min meses S>=0,5", int(_sloo.meses_S_ge_05.min()), 3); check("R6F-001", "LOO: max meses S>=0,5", int(_sloo.meses_S_ge_05.max()), 8)
check("R6F-001", "LOO: conservan los 3", int((_sloo.originales_conservados == len(hi_c)).sum()), 20)
check("R1-008", "sin otra entidad (exclusion individual B): meses S>=0,5", int(drob.loc[_bysize[2], "meses_S_ge_05"]), 4)
# R7C-001: the joint condition of the divergence definition under single removals
djn = load("divjoint_cont").set_index("variante")
assert str(djn.loc["principal", "conjunta_3_meses"]) == "True"
_jl = djn[djn.index.str.match(r"sin_e\d+$")]
assert sorted(_jl.index) == sorted(_sloo.index)
# only the entities present in the episode perturb it; the others were absorbed earlier (Astra A1, P1.1)
_pres = _jl.presente_en_episodio.astype(str) == "True"
assert (_jl[~_pres].conjunta_3_meses.astype(str) == "True").all(), "removing an absorbed entity leaves the episode unchanged"
assert (_sloo.loc[_jl.index[_pres], "originales_conservados"] == len(hi_c)).all()
_jl = _jl[_pres]
_ok = _jl.conjunta_3_meses.astype(str) == "True"
_br = _jl[~_ok]
assert all("2026-04" in str(m).split(";") for m in _br.meses_revierte), "every broken removal reverses the aggregate in April 2026"
I("DivEpLooN", len(_jl)); I("DivEpAbsorbed", int((~_pres).sum()))
I("DivJointLooKept", _ok.sum()); I("DivJointLooBroken", len(_br))
I("DivJointLooBrokenAll", (_br.agregado_revierte_en_episodio == len(hi_c)).sum())
check("R7C-001", "LOO: entidades presentes en el episodio", len(_jl), 16)
check("R7C-001", "LOO presentes en el episodio: conservan la condicion conjunta en los 3 meses", int(_ok.sum()), 10)
check("R7C-001", "LOO: revierten el agregado en algun mes del episodio", len(_br), 6)
check("R7C-001", "LOO: revierten el agregado en los 3 meses", int((_br.agregado_revierte_en_episodio == len(hi_c)).sum()), 1)
check("R1-008", "sin otra entidad (exclusion individual A): cambios de signo del agregado", int(drob.loc[_bysize[1], "meses_agregado_cambia_signo"]), 4)
N("DivMaxS", dcont.S.max(), 3); N("DivMaxSBulletin", dcont.S_boletin.max(), 3)
I("DivDiffBulletin", (dcont.S - dcont.S_boletin).abs().gt(1e-9).sum()); N("DivMaxDiffBulletin", (dcont.S - dcont.S_boletin).abs().max(), 3)
for m in ["2020-07", "2020-08", "2020-10"]:
    tag = {"2020-07": "Jul", "2020-08": "Aug", "2020-10": "Oct"}[m]
    N(f"DivS{tag}Twenty", dcont.S[P(m)], 3); N(f"DivS{tag}TwentyProforma", dpf.S[P(m)], 3)
for m, tag in [("2026-04", "Apr"), ("2026-05", "May"), ("2026-06", "Jun")]:
    N(f"DivS{tag}Latest", dcont.S[P(m)], 3)
# Astra A1 P1.2 / Codex R1 P1.5-P1.6: S_t with a margin delta around zero (a bank counts only if |g| and |g-v| exceed
# delta) and without each bank's loans to public administration and the financial sector (divergence_margin.py)
dmg = load("div_margen"); dmg["t"] = pd.PeriodIndex(dmg.t, freq="M"); dmg = dmg.set_index("t")
assert (dmg.index == dcont.index).all() and float((dmg.S_d0 - dcont.S).abs().max()) < 1e-12
for col, k in [("S_d5", "MarginHalf"), ("S_d10", "MarginOne"), ("S_d20", "MarginTwo"), ("S_sinpf_d0", "NoPubFin")]:
    _s = dmg[col]
    N(f"Div{k}MedS", _s.median(), 3); N(f"Div{k}PNinetyS", _s.quantile(0.9), 3); I(f"Div{k}MonthsHalf", (_s >= 0.5).sum())
for col, k in [("S_d5", "MarginHalf"), ("S_d10", "MarginOne"), ("S_d20", "MarginTwo"), ("S_sinpf_d0", "NoPubFin"),
               ("S_sinpf_d5", "NoPubFinMarginHalf"), ("S_sinpf_d20", "NoPubFinMarginTwo")]:
    for m, tag in [("2026-04", "Apr"), ("2026-05", "May"), ("2026-06", "Jun")]:
        N(f"DivS{tag}Latest{k}", dmg.loc[P(m), col], 3)
for m, regm, regs in [("2026-04", 59.9, 63.5), ("2026-05", 58.3, 61.9), ("2026-06", 57.3, 51.0)]:
    check("A1-P1.2", f"S {m} con margen 2 pp (%)", round(100 * dmg.loc[P(m), "S_d20"], 1), regm)
    check("R1-P1.6", f"S {m} sin adm. publica ni sector financiero (%)", round(100 * dmg.loc[P(m), "S_sinpf_d0"], 1), regs)
check("R1-P1.6", "S 2026-06 sin adm. publica ni sector financiero, margen 0,5 pp (%; Codex ~46,0)", round(100 * dmg.loc[P("2026-06"), "S_sinpf_d5"], 1), 46.0)
check("R1-003", "S mediana (contemporaneo)", round(dcont.S.median(), 4), 0.0069); check("R1-003", "S p90 (contemporaneo)", round(dcont.S.quantile(.9), 3), 0.289)
check("R1-003", "meses S>=0,5 (contemporaneo)", len(hi_c), 3); check("R1-003", "meses S>=0,5 (pro forma)", len(hi_p), 6)
check("R1-003", "S 2020-07 contemporaneo (=S6-001)", round(dcont.S[P("2020-07")], 3), 0.392); check("R1-003", "S 2020-08 contemporaneo", round(dcont.S[P("2020-08")], 3), 0.135)
check("R1-003", "S 2020-10 contemporaneo", round(dcont.S[P("2020-10")], 3), 0.148); check("R1-003", "S 2026-04 contemporaneo", round(dcont.S[P("2026-04")], 3), 0.628)
check("R1-003", "meses en que cambia el agregado", int(dcont.agregado_cambia_signo.sum()), 5)
check("R1-004", "S_boletin mediana", round(dcont.S_boletin.median(), 4), 0.0068); check("R1-004", "S_boletin meses>=0,5", int((dcont.S_boletin >= .5).sum()), 3)
check("R1-004", "meses en que S_boletin difiere de S", int((dcont.S - dcont.S_boletin).abs().gt(1e-9).sum()), 12)
check("R1-004", "max dif S - S_boletin", round((dcont.S - dcont.S_boletin).abs().max(), 3), 0.010)

# system-series figure-text numbers
for a_, b_ in [("2003-01", "2026-06")]:
    I("FigObs", len(ss.loc[P(a_):P(b_)])); N("FigMaxAbsVal", ss.loc[P(a_):P(b_)].VALUACION.abs().max(), 2)
    mac("FigMaxAbsValMonth", str(ss.loc[P(a_):P(b_)].VALUACION.abs().idxmax()))
cs = ss.loc[P("2026-04")]
mac("CaseMonth", "2026-04"); mac("CaseMonthLong", P("2026-04").strftime("%B %Y")); N("CaseGrowth", cs.g_total); N("CaseGrowthNet", cs.g_sin_val); N("CaseVal", cs.VALUACION)
check("S4-004", "2026-04 g", round(cs.g_total, 2), 0.44); check("S4-004", "2026-04 g-v", round(cs.g_sin_val, 2), 13.03); check("S4-004", "2026-04 v", round(cs.VALUACION, 2), -12.60)
# R1S-001 / R1S-002: growth at the exchange rate frozen at t-12; the same real decomposition on FC loans alone
tcf = load("tc_congelado").set_index("cifra").valor
assert abs(float(tcf.g_sin_val_2026_04) - cs.g_sin_val) < 1e-9 and int(tcf.n) == len(ss.loc[P("2003-01"):P("2026-06")])
N("CaseGrowthFrozen", float(tcf.g_fx_2026_04))
N("FrozenMedAbsDiffNet", float(tcf.med_abs_dif_fx_neta)); N("FrozenMaxAbsDiffNet", float(tcf.max_abs_dif_fx_neta)); mac("FrozenMaxAbsDiffNetMonth", tcf.mes_max_abs_dif_fx_neta)
N("FrozenMedAbsGap", float(tcf.med_abs_g_menos_gfx)); N("FrozenPNinetyAbsGap", float(tcf.p90_abs_g_menos_gfx))
N("DeflMedAbsVal", float(tcf.med_abs_v_defl)); N("DeflPNinetyAbsVal", float(tcf.p90_abs_v_defl))
I("MeRealSignRev", int(tcf.rev_me_2003)); I("MeRealSignRevLate", int(tcf.rev_me_2016))
check("R1S-001", "2026-04 g a TC congelado t-12", round(float(tcf.g_fx_2026_04), 2), 13.95)
check("R1S-001", "mediana |g_fx-(g-v)| 2003-", round(float(tcf.med_abs_dif_fx_neta), 2), 0.09); check("R1S-001", "max |g_fx-(g-v)| 2003-", round(float(tcf.max_abs_dif_fx_neta), 2), 5.42)
check("R1S-001", "mediana |g-g_fx| 2003-", round(float(tcf.med_abs_g_menos_gfx), 2), 2.81); check("R1S-001", "p90 |g-g_fx| 2003-", round(float(tcf.p90_abs_g_menos_gfx), 2), 9.16)
check("R1S-001", "mediana |v defl| 2003-", round(float(tcf.med_abs_v_defl), 2), 2.64); check("R1S-001", "p90 |v defl| 2003-", round(float(tcf.p90_abs_v_defl), 2), 8.74)
check("R1S-002", "ME identidad real: meses con signo distinto 2003-", int(tcf.rev_me_2003), 47); check("R1S-002", "idem 2016-26", int(tcf.rev_me_2016), 32)
me = load("t5_me_serie")
me["mes"] = pd.PeriodIndex(me.iloc[:, 0], freq="M"); me = me.set_index("mes")
tm5 = load("t5_me_resumen").set_index("ventana")
mac("CaseMeGrowthUsd", fmt(me.loc[P("2026-04"), "g_USD"], 2)); mac("CaseMeGrowthPyg", fmt(me.loc[P("2026-04"), "g_PYG"], 2))
check("S4-009", "ME 2026-04 en USD", round(me.loc[P("2026-04"), "g_USD"], 2), 21.60); check("S4-009", "ME 2026-04 en PYG", round(me.loc[P("2026-04"), "g_PYG"], 2), -9.23)
# Sign rule of the dated log (rule written 2026-12-01 05:36 -03, before the exercise was run):
# thresholds are a-priori parameters, not estimates.
mac("RuleCOneMin", "10"); mac("RuleCTwoMin", "2.0"); mac("RuleCThreeRuns", "3"); mac("RuleCThreeLen", "3"); mac("RuleCThreeOutside", "2")
mac("RuleCThreeExclFrom", "January 2008"); mac("RuleCThreeExclTo", "December 2009")
# Observed values of the three conditions (P3-004/P3-005; auditoria/sensibilidad_signo.csv, version principal)
sg = load("sens_signo"); sg = sg[sg.version == "principal"].set_index("caso")
lg, mn = sg.loc["base"], sg.loc["(ii) desde 2003-01"]
mac("SignLongStart", lg.desde[:4]); I("SignRevLong", lg.nd); I("ObsLong", lg.n)
N("SignRevShareMain", 100 * mn.C1, 1); I("RunsMain", mn.n_ep)
assert mn.n_ep == 0, "Section 3.2 says there are no runs of reversals in the main sample; revise that sentence"
check("P3-004", "serie larga 1997-: meses de signo distinto (de 354)", int(lg.nd), 31); check("P3-004", "serie larga 1997-: n", int(lg.n), 354)
check("P3-005", "principal 2003-: meses de signo distinto (de 282)", int(mn.nd), 6)
# Reversals before the main sample and their runs (run of 2026-12-01)
_pre = ss.loc[:P("2002-12"), "distinto"].astype(str) == "True"
I("SignRevPre", int(_pre.sum())); I("ObsPre", len(_pre))
_runs, _n = [], 0
for _x in list(_pre) + [False]:
    if _x: _n += 1
    else:
        if _n >= 3: _runs.append(_n)
        _n = 0
assert len(_runs) == 2, _runs
I("SignRunPreShort", min(_runs)); I("SignRunPreLong", max(_runs))
assert int(_pre.sum()) + int(mn.nd) == int(lg.nd)
check("informe_signo", "1997-2002: meses de signo distinto", int(_pre.sum()), 25); check("informe_signo", "rachas 1997-2002", max(_runs), 16)
check("informe_signo", "racha corta 1997-2002", min(_runs), 5)
check("P3-005", "principal 2003-: episodios (3+ meses)", int(mn.n_ep), 0); check("P3-005", "principal 2003-: p90 |v|", round(mn.p90, 2), 8.91)
I("MeSignDiff", tm5.loc["2003- total", "signo_distinto"]); I("MeObs", tm5.loc["2003- total", "n"])
N("MeSignDiffShare", tm5.loc["2003- total", "pct"], 1); I("MeSignDiffLate", tm5.loc["2016-26", "signo_distinto"]); I("MeObsLate", tm5.loc["2016-26", "n"])
N("MeMedAbsGap", tm5.loc["2003- total", "med_abs_dif_pp"], 2); N("MePNinetyAbsGap", tm5.loc["2003- total", "p90_abs_dif_pp"], 2)
check("S4-009", "ME: meses signo USD vs PYG distinto (2003-)", int(tm5.loc["2003- total", "signo_distinto"]), 32)
check("S4-009", "ME: 2016-26", int(tm5.loc["2016-26", "signo_distinto"]), 24)
assert int(tcf.n_2016) == int(tm5.loc["2016-26", "n"])  # R1S-002 late window = T5 window
check("S4-009", "ME: mediana |g_USD-g_PYG| 2003-", round(tm5.loc["2003- total", "med_abs_dif_pp"], 2), 6.82)
assert int((np.sign(me.g_USD) != np.sign(me.g_PYG)).sum()) == 32
t6 = load("t6_convenciones")
for c, k, regv in [("A", "OrderA", (2.93, 9.59)), ("B", "OrderB", (2.58, 8.25)), ("cS", "ChainedS", (2.80, 9.19)), ("cA", "ChainedA", (2.79, 9.28))]:
    r = t6[(t6.ventana == "2003-") & (t6.convencion == c)].iloc[0]
    N(f"ConvMedAbs{k}", r.med_abs); N(f"ConvPNinetyAbs{k}", r.p90_abs); I(f"ConvSignRev{k}", r.signo_distinto)
    check("S4-010", f"convencion {c}: mediana |v|", round(r.med_abs, 2), regv[0]); check("S4-010", f"convencion {c}: p90 |v|", round(r.p90_abs, 2), regv[1])

# ================================================================ write
with open(here / "numbers.tex", "w") as f:
    f.write("% Generated by paper/make_numbers.py from the pinned CSVs in INPUTS.csv. Do not edit by hand.\n")
    f.write("\n".join(out) + "\n")
pd.DataFrame(parity).to_csv(here / "parity_registro.csv", index=False)
bad = [p for p in parity if p["coincide"] == "NO"]
print(f"wrote {len(out)} macros to numbers.tex, 5 tables; parity: {len(parity)} figures, {sum(p['coincide'] == 'yes' for p in parity)} match, "
      f"{sum(p['coincide'] == 'CHANGED' for p in parity)} changed with the contemporaneous perimeter, {len(bad)} fail")
