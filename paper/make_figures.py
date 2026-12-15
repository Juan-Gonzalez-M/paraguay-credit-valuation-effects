#!/usr/bin/env python3
"""Draw paper/figures/*.pdf (vector) from the pinned source CSVs (INPUTS.csv).

Usage: python3 paper/make_figures.py
Style: paper/style/pub.mplstyle (STIX, 9 pt, Okabe-Ito colour-blind-safe palette). Figures are drawn
at their printed size and included without scaling. No title inside the figure: the caption carries the message.
"""
from pathlib import Path

import matplotlib

matplotlib.use("pdf")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from inputs import load  # noqa: E402

here = Path(__file__).resolve().parent
F = here / "figures"
F.mkdir(exist_ok=True)
plt.style.use(here / "style" / "pub.mplstyle")
BLUE, ORANGE, GREEN, YELLOW, PINK, SKY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9"
INK, MUTED, GREY = "#1A1A1A", "#666666", "#9A9A9A"
FULL = 6.5
META = {"CreationDate": None, "Creator": None, "Producer": None}


def save(fig, name):
    fig.savefig(F / name, metadata=META)
    plt.close(fig)


def ts(idx):
    return pd.PeriodIndex(idx, freq="M").to_timestamp(how="start")


def yearfmt(ax, step=4):
    ax.xaxis.set_major_locator(mdates.YearLocator(step))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


ss = load("serie_signo")
ss = ss[ss.version == "principal"].copy()
ss["mes"] = pd.PeriodIndex(ss.mes, freq="M")
ss = ss[ss.mes >= pd.Period("2003-01", "M")].set_index("mes")
x = ts(ss.index)
assert np.allclose(ss.MN + ss.VOL_ME + ss.VALUACION + ss.PRECIOS, ss.g_total, atol=1e-8)


def stack_bars(ax, x, comps, colors, labels, width=26):
    pos = np.zeros(len(x)); neg = np.zeros(len(x))
    for c, col, lab in zip(comps, colors, labels):
        c = np.asarray(c)
        base = np.where(c >= 0, pos, neg)
        ax.bar(x, c, bottom=base, width=width, color=col, linewidth=0, label=lab)
        pos = pos + np.where(c >= 0, c, 0); neg = neg + np.where(c < 0, c, 0)


# ---------------------------------------------------------------- Figure 1
fig, ax = plt.subplots(figsize=(FULL, 3.3))
stack_bars(ax, x, [ss.MN, ss.VOL_ME, ss.VALUACION, ss.PRECIOS], [BLUE, SKY, ORANGE, YELLOW],
           ["Guaraní credit", "Foreign-currency volume", "Valuation", "Prices"])
ax.plot(x, ss.g_total, color=INK, lw=1.1, label="Real growth $g$")
ax.plot(x, ss.g_sin_val, color=INK, lw=1.1, ls=(0, (3, 2)), label="Growth net of valuation $g-v$")
ax.axhline(0, color=MUTED, lw=0.6)
# the month that opens Section 1, marked on the existing data (no new series)
_c = pd.Period("2026-04", "M"); _xc = ts([_c])[0]
ax.annotate("April 2026", xy=(_xc, ss.g_sin_val[_c]), xytext=(-62, 10), textcoords="offset points", fontsize=8,
            color=INK, ha="center", arrowprops=dict(arrowstyle="-", color=INK, lw=0.6))
ax.set_ylabel("Percentage points, twelve-month")
yearfmt(ax)
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1), columnspacing=1.2, handlelength=1.6)
fig.savefig(F / "fig1_components.pdf", metadata=META)
# the same figure as a PNG for the repository README (about 1,400 px wide, opaque white background), drawn
# after the PDF so that the PDF is unchanged; its SHA-256 is pinned in figures/fig1_components.png.sha256
# and checked by build.sh
fig.savefig(F / "fig1_components.png", dpi=215, facecolor="white", bbox_inches="tight", pad_inches=0.08,
            metadata={"Software": None})
plt.close(fig)

# ---------------------------------------------------------------- Figure 2
me = load("t5_me_serie")
me["mes"] = pd.PeriodIndex(me.iloc[:, 0], freq="M")
me = me.set_index("mes")
p90 = ss.VALUACION.abs().quantile(0.9)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(FULL, 4.2), sharex=True, height_ratios=[1, 1])
a1.axhspan(-p90, p90, color=GREY, alpha=0.18, lw=0, label="$\\pm$ 90th percentile of $|v|$")
a1.plot(x, ss.VALUACION, color=ORANGE, lw=1.1, label="Valuation term $v$")
a1.axhline(0, color=MUTED, lw=0.6)
a1.set_ylabel("$v$, percentage points")
a1.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)  # above the axes: inside, it covered the 2003 peak
a2.plot(ts(me.index), me.de, color=BLUE, lw=1.1)
a2.axhline(0, color=MUTED, lw=0.6)
a2.set_ylabel("$100\\,\\Delta e/e_0$, per cent")
yearfmt(a2)
save(fig, "fig2_valuation_fx.pdf")

# ---------------------------------------------------------------- Figure 3
fig, ax = plt.subplots(figsize=(FULL, 3.1))
xm = ts(me.index)
diff = np.sign(me.g_USD.values) != np.sign(me.g_PYG.values)
# Shade the whole calendar span of every month with opposite signs (fill_between with
# step="mid" drew isolated months with zero width): from the first day of the first month of a run to the first day
# of the month after its last, so the shading covers the months themselves rather than a span centred on their first
# day (Codex R1, P3). Runs of adjacent months are merged into one span.
_mi = [i for i, d_ in enumerate(diff) if d_]
_runs = []
for i in _mi:
    if _runs and i == _runs[-1][1] + 1:
        _runs[-1][1] = i
    else:
        _runs.append([i, i])
for j, (i0, i1) in enumerate(_runs):
    ax.axvspan(ts(me.index[i0:i0 + 1])[0], (pd.Period(me.index[i1], "M") + 1).to_timestamp(how="start"),
               color=GREY, alpha=0.22, lw=0, label="Signs differ" if j == 0 else None)
assert sum(i1 - i0 + 1 for i0, i1 in _runs) == int(diff.sum())
ax.plot(xm, me.g_USD, color=BLUE, lw=1.1, label="Measured in dollars")
ax.plot(xm, me.g_PYG, color=ORANGE, lw=1.1, label="Measured in guaraníes")
ax.axhline(0, color=MUTED, lw=0.6)
ax.set_ylabel("Twelve-month growth, per cent")
yearfmt(ax)
ax.legend(ncol=3, loc="lower right", bbox_to_anchor=(1, 1.0))  # above the axes: inside, it sat on the shaded months
save(fig, "fig3_fc_loans.pdf")

# ---------------------------------------------------------------- Figure 4
dc, dp = load("div_cont"), load("div_pf")
for d in (dc, dp):
    d["t"] = pd.PeriodIndex(d.t, freq="M")
dc, dp = dc.set_index("t"), dp.set_index("t")
fig, ax = plt.subplots(figsize=(FULL, 3.1))
ax.plot(ts(dp.index), dp.S, color=GREY, lw=1.1, label="Full pro forma perimeter")
ax.plot(ts(dc.index), dc.S, color=BLUE, lw=1.3, label="Contemporaneous, eligible banks (main)")
ax.axhline(0.5, color=MUTED, lw=0.7, ls=":")
chg = dc.index[dc.agregado_cambia_signo.astype(bool)]
ax.plot(ts(chg), np.full(len(chg), -0.035), ls="none", marker="|", ms=7, mew=1.2, color=INK,
        label="Aggregate of the bank panel changes sign", clip_on=False)
ax.set_ylim(-0.06, 1.0)
ax.set_ylabel("Share of credit")
ax.xaxis.set_major_locator(mdates.YearLocator(1))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.legend(ncol=2, loc="upper left", fontsize=8)
save(fig, "fig4_divergence.pdf")

# ---------------------------------------------------------------- Figure 5
pc = load("part_cont")
WINS = [("2016-02", "2019-12"), ("2019-12", "2024-12"), ("2024-12", "2026-07"), ("2016-02", "2026-07")]
fig, axes = plt.subplots(1, 2, figsize=(FULL, 3.1), sharey=True)
for ax, fixed, ttl in [(axes[0], False, "Current exchange rate"), (axes[1], True, "Exchange rate fixed at base")]:
    rows = []
    for a, b in WINS:
        r = pc[(pc.desde == a) & (pc.hasta == b)]
        r = r[r.tc.notna()] if fixed else r[r.tc.isna()]
        assert len(r) == 1
        r = r.iloc[0].copy()
        if (a, b) == WINS[0]:  # first window: the events term belongs to a single institution, so it is added to within (as in Table 5)
            r["dentro"] += r["eventos"]; r["eventos"] = 0.0
        rows.append(r)
    xs = np.arange(len(rows)); posb = np.zeros(len(rows)); negb = np.zeros(len(rows))
    for key, col, lab in [("dentro", BLUE, "Within banks"), ("entre", ORANGE, "Between banks"), ("eventos", YELLOW, "Events (perimeter changes)")]:
        h = 100 * np.array([r[key] for r in rows])
        base = np.where(h >= 0, posb, negb)
        ax.bar(xs, h, bottom=base, width=0.6, color=col, linewidth=0, label=lab)
        posb += np.where(h >= 0, h, 0); negb += np.where(h < 0, h, 0)
    ax.plot(xs, 100 * np.array([r.dS for r in rows]), ls="none", marker="D", ms=5, color=INK, label="Total change", zorder=5)
    ax.axhline(0, color=MUTED, lw=0.6)
    ax.set_xticks(xs, [f"{a[:4]}$-$\n{b[:4]}" if i < 3 else "Whole\nperiod" for i, (a, b) in enumerate(WINS)])
    ax.set_title(ttl)
    ax.grid(axis="x", visible=False)
axes[0].set_ylabel("Percentage points of the share")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, ncol=4, loc="outside lower center", fontsize=8)
save(fig, "fig5_within_between.pdf")
print("wrote 5 figures to", F)
