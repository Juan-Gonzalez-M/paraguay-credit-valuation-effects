"""Bank x currency x month panel, event catalogue, pro forma and valuation decompositions.

Headline convention (P1): window t-12 -> t, Shapley (midpoint) on e·F, in percentage points of the bank's own
credit at t-12, real with PRECIOS; x = ΔF·Δe as a memo line; orders A and B end to end and monthly chained
Shapley/order A as robustness. Pro forma perimeter F1-F4 backwards; windows that cross C1-C3 and E05 are excluded.
Convention of the banking-dollarization package (parity): monthly, performing loans / EEFF deposits, sell-side close,
raw codes, windows with an event of any party excluded (status = ok).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import CONFIG, insumo
from extract import cotizacion_referencia, extraer_boletin

M = lambda s: pd.Period(s, "M")  # noqa: E731


# ----------------------------------------------------------------------------- insumos
def cotizaciones() -> pd.DataFrame:
    """ENDE (NSDP, main), sell-side and buy-side month closes of the daily reference exchange rate."""
    fx = pd.read_csv(insumo("nsdp_fx"))
    fx["ym"] = fx.date.str[:7]
    ref = cotizacion_referencia()
    d = fx[["ym", "pyg_usd_eop"]].rename(columns={"pyg_usd_eop": "ende"}).merge(ref, on="ym", how="outer")
    return d.rename(columns={"fx_ref_sell_close": "venta", "fx_ref_buy_close": "compra"}).set_index("ym").sort_index()


def ipc() -> pd.Series:
    c = pd.read_csv(insumo("bcp_cpi"))
    c["ym"] = c.date.str[:7]
    return c.set_index("ym").cpi


def eventos() -> pd.DataFrame:
    return pd.read_csv(CONFIG / "perimeter_events.csv", dtype=str)


def mapa_pf(ev: pd.DataFrame | None = None) -> dict[int, int]:
    ev = eventos() if ev is None else ev
    f = ev[ev.tratamiento == "pro_forma"]
    return {int(r.entidad_sale.split(":")[1]): int(r.entidad_continua.split(":")[1]) for r in f.itertuples()}


def mapa_ventana(t0, t, ev: pd.DataFrame | None = None) -> dict[int, int]:
    """Contemporaneous perimeter: only the mergers F with t0 < first_month <= t (those the window crosses)."""
    ev = eventos() if ev is None else ev
    t0, t = pd.Period(str(t0), "M"), pd.Period(str(t), "M")
    f = ev[ev.tratamiento == "pro_forma"]
    return {int(r.entidad_sale.split(":")[1]): int(r.entidad_continua.split(":")[1])
            for r in f.itertuples() if t0 < M(r.primer_mes) <= t}


def raiz(b: int, mp: dict) -> int:
    while b in mp:
        b = mp[b]
    return b


def panel_crudo() -> pd.DataFrame:
    """bank x month x currency: performing, past-due (absent = 0, flagged), total; EEFF deposits."""
    ex = extraer_boletin()
    c = ex["carteras"].pivot_table(index=["ym", "banco", "moneda"], columns="item", values="valor", aggfunc="first")
    c = c.rename(columns={"Cartera Vigente": "vigente", "Cartera Vencida": "vencida_pub"}).reset_index()
    c.columns.name = None
    c["vencida_ausente"] = c.vencida_pub.isna()
    c["vencida"] = c.vencida_pub.fillna(0.0)
    c["total"] = c.vigente + c.vencida
    # deposits: block total missing if any component is missing
    d = ex["eeff"]
    g = d.groupby(["ym", "banco", "moneda"]).valor
    dep = g.sum(min_count=1).where(g.count() == g.size()).rename("depositos").reset_index()
    p = c.merge(dep, on=["ym", "banco", "moneda"], how="outer")
    return p.sort_values(["banco", "moneda", "ym"]).reset_index(drop=True)


def ancho(p: pd.DataFrame, unidad: str, concepto: str) -> pd.DataFrame:
    """unit x month with LC and FC columns (millions of PYG) for one concept."""
    w = p.pivot_table(index=[unidad, "ym"], columns="moneda", values=concepto, aggfunc="sum", dropna=False)
    w = w.dropna(how="all")  # dropna=False builds the Cartesian product: drop absent unit-months
    w.columns.name = None
    return w.reset_index()


def panel_pf(p: pd.DataFrame | None = None, concepto: str = "total", mp: dict | None = None) -> pd.DataFrame:
    """Pro forma F1-F4 backwards (the absorbed bank is added to the absorbing one). `mp` restricts the consolidated
    mergers (e.g. mapa_ventana(a, b)); {} keeps the contemporaneous codes."""
    p = panel_crudo() if p is None else p
    mp = mapa_pf() if mp is None else mp
    q = p[["ym", "banco", "moneda", concepto]].dropna(subset=[concepto]).copy()
    q["pf"] = q.banco.map(lambda b: raiz(b, mp))
    s = q.groupby(["pf", "ym", "moneda"], as_index=False)[concepto].sum()
    w = s.pivot_table(index=["pf", "ym"], columns="moneda", values=concepto, aggfunc="sum").fillna(0.0)
    w.columns.name = None
    return w.reset_index()


# ----------------------------------------------------------------------------- exclusiones
def cruza(t0, t, m) -> np.ndarray:
    return (t0 < m) & (m <= t)


def ventanas_excluidas(X: pd.DataFrame, extra: tuple[str, ...] = (), mp: dict | None = None) -> pd.Series:
    """Windows (t-h, t] of pro forma units that cross C1-C3 and E05 (+ treatments in `extra`).
    `mp`: mergers consolidated in those windows (default: the full pro forma)."""
    ev = eventos(); mp = mapa_pf(ev) if mp is None else mp
    trat = ("excluir_ventanas",) + tuple(extra)
    m = pd.Series(False, index=X.index)
    for r in ev[ev.tratamiento.isin(trat)].itertuples():
        mes = M(r.primer_mes)
        for ent in str(r.entidad_continua).split(";"):
            if ent.startswith("bank:"):
                b = raiz(int(ent.split(":")[1]), mp)
                m |= (X.pf == b) & cruza(X.t0, X.t, mes)
    return m


def ventanas_fusion(X: pd.DataFrame, mp: dict | None = None) -> pd.Series:
    """Windows of the pro forma absorbing bank that cross F1-F4 (to repeat the main results without them)."""
    ev = eventos(); mp = mapa_pf(ev) if mp is None else mp
    m = pd.Series(False, index=X.index)
    for r in ev[ev.tratamiento == "pro_forma"].itertuples():
        b = raiz(int(r.entidad_continua.split(":")[1]), mp)
        m |= (X.pf == b) & cruza(X.t0, X.t, M(r.primer_mes))
    return m


# ----------------------------------------------------------------------------- convention P1
def descomp_ventana(W: pd.DataFrame, e: pd.Series, P: pd.Series | None, h: int = 12,
                    unidad: str = "pf", desde: str = "2017-01", hasta: str = "2026-07") -> pd.DataFrame:
    """Terms t-h -> t by unit (matched at t and t-h). W: unit, ym, MN, ME (millions of PYG)."""
    W = W.copy()
    W["e"] = W.ym.map(e); W["F"] = W.ME / W.e; W["C"] = W.MN + W.ME
    W["t"] = pd.PeriodIndex(W.ym, freq="M"); W["t0"] = W.t - h
    if P is not None:
        W["P"] = W.ym.map(P)
    cols = [unidad, "t", "F", "C", "e", "MN", "ME"] + (["P"] if P is not None else [])
    L = W[cols].rename(columns={"t": "t0", "F": "F0", "C": "C0", "e": "e0", "MN": "MN0", "ME": "ME0", "P": "P0"})
    X = W.merge(L, on=[unidad, "t0"], how="inner")
    X = X[(X.t >= M(desde)) & (X.t <= M(hasta)) & (X.C0 > 0)].copy()
    dF, de = X.F - X.F0, X.e - X.e0
    X["MNt"] = 100 * (X.MN - X.MN0) / X.C0
    X["q_S"] = 100 * 0.5 * (X.e0 + X.e) * dF / X.C0; X["v_S"] = 100 * 0.5 * (X.F0 + X.F) * de / X.C0
    X["q_A"] = 100 * X.e0 * dF / X.C0; X["v_A"] = 100 * X.F * de / X.C0
    X["q_B"] = 100 * X.e * dF / X.C0; X["v_B"] = 100 * X.F0 * de / X.C0
    X["x"] = 100 * dF * de / X.C0
    X["g_nom"] = 100 * (X.C - X.C0) / X.C0
    X["de"] = de
    if P is not None:
        X["PRECIOS"] = 100 * (X.P0 / X.P - 1) * X.C / X.C0
        X["g_real"] = 100 * ((X.C / X.P) / (X.C0 / X.P0) - 1)
        X["g_real_fx0"] = 100 * (((X.MN + X.e0 * X.F) / X.P) / (X.C0 / X.P0) - 1)  # TC congelado en t-h
    return X.reset_index(drop=True)


def encadenado(W: pd.DataFrame, e: pd.Series, X: pd.DataFrame, h: int = 12, unidad: str = "pf") -> pd.DataFrame:
    """R-cadena: Σ de h variaciones mensuales (Shapley y orden A), en pp de C_{t-h}. NaN si falta un mes."""
    W = W.copy(); W["e"] = W.ym.map(e); W["F"] = W.ME / W.e; W["t"] = pd.PeriodIndex(W.ym, freq="M")
    out = []
    for u, g in W.groupby(unidad):
        g = g.set_index("t").reindex(pd.period_range(g.t.min(), g.t.max(), freq="M"))
        dF, de = g.F.diff(), g.e.diff()
        Fb = 0.5 * (g.F + g.F.shift(1))
        r = lambda s: s.rolling(h, min_periods=h).sum()  # noqa: E731
        out.append(pd.DataFrame({unidad: u, "t": g.index, "vcS_lvl": r(Fb * de).to_numpy(),
                                 "vcA_lvl": r(g.F * de).to_numpy()}))
    Z = pd.concat(out, ignore_index=True)
    Y = X.merge(Z, on=[unidad, "t"], how="left")
    Y["v_cS"] = 100 * Y.vcS_lvl / Y.C0; Y["v_cA"] = 100 * Y.vcA_lvl / Y.C0
    return Y.drop(columns=["vcS_lvl", "vcA_lvl"])


PERIMETROS = ("pro_forma", "contemporaneo")


def clave_fusiones(t, h: int = 12, ev: pd.DataFrame | None = None) -> str:
    """Mergers F that the window (t-h, t] crosses, as text ('' if none)."""
    ev = eventos() if ev is None else ev
    t = pd.Period(str(t), "M")
    f = ev[ev.tratamiento == "pro_forma"]
    return ";".join(r.evento for r in f.itertuples() if t - h < M(r.primer_mes) <= t)


def paneles_contemporaneos(p: pd.DataFrame, concepto: str, desde: str, hasta: str, h: int = 12) -> dict[str, tuple]:
    """{merger key: (mp, W, months t)} for the windows (t-h, t] with t in [desde, hasta]."""
    ev = eventos(); out: dict[str, tuple] = {}
    for t in pd.period_range(desde, hasta, freq="M"):
        k = clave_fusiones(t, h, ev)
        if k not in out:
            mp = mapa_ventana(t - h, t, ev)
            out[k] = (mp, panel_pf(p, concepto, mp), [])
        out[k][2].append(t)
    return out


def panel_p1(fx: str = "ende", concepto: str = "total", desde: str = "2017-01", hasta: str = "2026-07",
             p: pd.DataFrame | None = None, perimetro: str = "pro_forma") -> pd.DataFrame:
    """Panel with convention P1 and the exclusion flags (does not filter).

    perimetro="pro_forma": F1-F4 consolidated backwards in every window (robustness).
    perimetro="contemporaneo" (main): banks that existed at each date; only the windows that cross a merger
    consolidate it (pro forma of that window). Column `fusiones` says which were consolidated; `pf` is the code
    of the unit in that window.
    """
    if perimetro not in PERIMETROS:
        raise ValueError(perimetro)
    p = panel_crudo() if p is None else p
    e = cotizaciones()[fx]
    if perimetro == "pro_forma":
        grupos = {"pro_forma": (mapa_pf(), panel_pf(p, concepto), None)}
    else:
        grupos = paneles_contemporaneos(p, concepto, desde, hasta)
    partes = []
    for k, (mp, W, ts) in grupos.items():
        X = descomp_ventana(W, e, ipc(), desde=desde if ts is None else str(min(ts)), hasta=hasta if ts is None else str(max(ts)))
        if ts is not None:
            X = X[X.t.isin(ts)].reset_index(drop=True)
        X = encadenado(W, e, X)
        X["excl_p1"] = ventanas_excluidas(X, mp=mp)                       # C1-C3 + E05 (R5)
        X["excl_x01"] = ventanas_excluidas(X, ("robustez_excluir",), mp=mp) & ~X.excl_p1
        X["cruza_fusion"] = ventanas_fusion(X, mp=mp)
        X["fusiones"] = k if ts is not None else ";".join(sorted(eventos().query("tratamiento == 'pro_forma'").evento))
        partes.append(X)
    X = partes[0] if len(partes) == 1 else pd.concat(partes, ignore_index=True).sort_values(["pf", "t"]).reset_index(drop=True)
    X["perimetro"] = perimetro
    X["ym"] = X.t.astype(str)
    return X


def agregar(X: pd.DataFrame) -> pd.DataFrame:
    """Sample system (Σ by month) with the same terms; common exchange rate by month."""
    g = X.groupby("t")
    A = pd.DataFrame({"MN": g.MN.sum(), "MN0": g.MN0.sum(), "F": g.F.sum(), "F0": g.F0.sum(),
                      "C": g.C.sum(), "C0": g.C0.sum(), "e": g.e.first(), "e0": g.e0.first(),
                      "P": g.P.first(), "P0": g.P0.first(), "n": g.size()})
    dF, de = A.F - A.F0, A.e - A.e0
    A["v_S"] = 100 * 0.5 * (A.F0 + A.F) * de / A.C0
    A["v_A"] = 100 * A.F * de / A.C0
    A["x"] = 100 * dF * de / A.C0
    A["g_real"] = 100 * ((A.C / A.P) / (A.C0 / A.P0) - 1)
    A["g_real_fx0"] = 100 * (((A.MN + A.e0 * A.F) / A.P) / (A.C0 / A.P0) - 1)
    A["de"] = de
    A["vw"] = (X.v_S * X.C0).groupby(X.t).sum() / A.C0
    return A


# ----------------------------------------------------------------------------- convention of the banking-dollarization package
def meses_evento_04(ev: pd.DataFrame | None = None) -> dict[str, list[str]]:
    ev = eventos() if ev is None else ev
    out: dict[str, list[str]] = {}
    for e in ev[ev.id_04.notna()].itertuples():
        for party in (e.entidad_sale, e.entidad_continua):
            if isinstance(party, str) and party:
                out.setdefault(party, []).append(e.primer_mes)
    return out


def mensual_04(p: pd.DataFrame, fx: pd.Series, bloque: str, meses: dict | None = None) -> pd.DataFrame:
    """Monthly Δ by bank (raw codes) with orders A, B and Shapley; status as in the banking-dollarization package."""
    meses = meses_evento_04() if meses is None else meses
    w = p.pivot_table(index=["banco", "ym"], columns="moneda", values=bloque, aggfunc="first", dropna=False)
    pres = p.groupby(["banco", "ym"]).size().index  # banco-mes presente en cualquier bloque
    w = w.reindex(pres)
    w.columns.name = None
    w = w.reset_index()
    w["e"] = w.ym.map(fx)
    w["B"] = w["ME"]; w["U"] = w.B / w.e
    rows = []
    for b, g in w.groupby("banco"):
        g = g.set_index("ym")
        ent = f"bank:{b}"
        for t in g.index:
            prev = str(M(t) - 1)
            if prev not in g.index:
                continue
            st = "ok"
            if any(prev < m <= t for m in meses.get(ent, [])):
                st = "perimeter_event"
            B1, B0, e1, e0 = g.at[t, "B"], g.at[prev, "B"], g.at[t, "e"], g.at[prev, "e"]
            if pd.isna(B1) or pd.isna(B0):
                st = "missing_value"
            U1, U0 = B1 / e1, B0 / e0
            dU, de = U1 - U0, e1 - e0
            rows.append(dict(banco=b, ym=t, status=st, dB=B1 - B0, q_A=e0 * dU, v_A=U1 * de, q_B=e1 * dU,
                             v_B=U0 * de, q_S=0.5 * (e0 + e1) * dU, v_S=0.5 * (U0 + U1) * de, x=dU * de))
    return pd.DataFrame(rows)


def resumen_04(v: pd.DataFrame, desde: str = "2016-02", hasta: str = "2026-07") -> dict:
    ok = v[(v.status == "ok") & v.ym.between(desde, hasta)]
    return {k: float(ok[k].sum()) for k in ("dB", "q_A", "v_A", "q_B", "v_B", "q_S", "v_S", "x")} | {"n": len(ok)}
