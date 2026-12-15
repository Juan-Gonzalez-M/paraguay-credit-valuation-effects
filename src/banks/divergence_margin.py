"""S_t with a minimum margin around zero and without the loans to public administration and the financial sector.

S_t (analysis.divergencia) is the share of eligible credit (balance at t-12) in banks whose real growth g and growth
net of valuation g - v have opposite signs. Two variants, on the contemporaneous perimeter (~excl_p1, cf = v):
- margin delta (pp): a bank counts only if, besides the opposite signs, |g| > delta and |g - v| > delta;
  delta = 0 is the published S_t (parity with divergencia_signo.csv is asserted).
- sector exclusion: each bank's loan portfolio (performing + past due, by currency and month) net of its loans to
  public administration and to the financial sector (bulletin sheet "Credito Sector", as in bridge_sectors.py);
  the panel, exchange rate, CPI and merger treatment are rebuilt from those balances with core.panel_p1.
Columns S_d<delta> (delta in tenths of a pp: d0, d5, d10, d20) for the full portfolio and S_sinpf_d<delta> for the
sector exclusion, by month t. Does not modify the outputs of run_banks.py.
Run from the repository root after src/banks/bridge_sectors.py: python3 src/banks/divergence_margin.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis as an  # noqa: E402
from bridge_sectors import FIN, PUB, credito_sector  # noqa: E402
from config import OUT  # noqa: E402
from core import panel_crudo, panel_p1  # noqa: E402

DELTAS = (0.0, 0.5, 1.0, 2.0)


def s_margen(E: pd.DataFrame, d: float) -> pd.Series:
    g, gv = E.g_real, E.g_real - E.v_S
    flip = (np.sign(g) != np.sign(gv)) & (g.abs() > d) & (gv.abs() > d)
    S = (E.C0 * flip).groupby(E.t).sum() / E.C0.groupby(E.t).sum()
    S.index = S.index.astype(str)
    return S


def elegibles(X: pd.DataFrame) -> pd.DataFrame:
    return X[~X.excl_p1.astype(bool)].copy()


def main() -> None:
    X = pd.read_csv(OUT / "valuacion_banco_p1.csv", dtype={"ym": str, "t": str, "t0": str})
    E = elegibles(X)
    ref = pd.read_csv(OUT / "divergencia_signo.csv", index_col=0)
    ref.index = ref.index.astype(str)
    R = pd.DataFrame(index=ref.index)
    for d in DELTAS:
        R[f"S_d{int(round(10 * d))}"] = s_margen(E, d)
    assert float((R.S_d0 - ref.S).abs().max()) < 1e-12, "delta = 0 reproduces divergencia_signo.csv"

    # sector exclusion: subtract public administration and financial sector from each bank's total, by currency
    cs = credito_sector()
    cs["total"] = cs.vigente.fillna(0.0) + cs.vencida.fillna(0.0)
    sub = cs[cs.sector.isin([PUB, FIN])].groupby(["ym", "banco", "moneda"]).total.sum().rename("pub_fin")
    tot = cs.groupby(["ym", "banco", "moneda"]).total.sum().rename("sectores")
    p = panel_crudo()
    p = p.merge(sub.reset_index(), on=["ym", "banco", "moneda"], how="left").merge(tot.reset_index(), on=["ym", "banco", "moneda"], how="left")
    m = p.total.notna()
    assert p.loc[m, "sectores"].notna().all(), "every bank-month-currency with a portfolio has the sector split"
    rel = (p.loc[m, "sectores"] - p.loc[m, "total"]).abs() / p.loc[m, "total"].abs().clip(lower=1.0)
    print("Credito Sector vs Carteras por banco-mes-moneda: max |dif| relativa", float(rel.max()))
    p["pub_fin"] = p.pub_fin.fillna(0.0)
    p.loc[m, "total"] = p.loc[m, "total"] - p.loc[m, "pub_fin"]
    assert (p.loc[m, "total"] >= -1e-6).all()
    Xs = panel_p1(p=p, perimetro="contemporaneo")
    Es = elegibles(Xs)
    for d in DELTAS:
        R[f"S_sinpf_d{int(round(10 * d))}"] = s_margen(Es, d)
    assert R.notna().all().all()
    R.index.name = "t"
    R.to_csv(OUT / "divergencia_margen.csv")
    with pd.option_context("display.width", 200):
        print(R.describe().T.round(4))
        print(R.loc[["2026-04", "2026-05", "2026-06"]].round(4).to_string())
        print("meses S>=0,5:", (R >= 0.5).sum().to_dict())


if __name__ == "__main__":
    main()
