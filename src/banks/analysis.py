"""Level jumps, foreign-currency share split, bridge to Cuadro 24a, perimeter bridge, sign divergence and cohort on the
bank panel (main valuation convention)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import insumo
from core import M, agregar, cotizaciones, eventos, mapa_pf, mensual_04, raiz, panel_pf

TN = 1e6  # millions of PYG -> trillions (10^12)


# ----------------------------------------------------------------------------- punto 2: saltos
def meses_evento_pf(mp: dict | None = None) -> dict[int, set[str]]:
    ev = eventos(); mp = mapa_pf(ev) if mp is None else mp; out: dict[int, set[str]] = {}
    for r in ev.itertuples():
        for ent in str(r.entidad_continua).split(";") + str(r.entidad_sale).split(";"):
            if ent.startswith("bank:"):
                out.setdefault(raiz(int(ent.split(":")[1]), mp), set()).add(r.primer_mes)
    return out


def saltos(W: pd.DataFrame, e: pd.Series, umbral: float = 0.20, mp: dict | None = None) -> pd.DataFrame:
    """Monthly |Δlog| above a threshold by pro forma unit (total, foreign currency in USD equivalent, local currency),
    with an event flag. With W on contemporaneous codes pass mp={}: the month of a merger is flagged in both parties."""
    ev = meses_evento_pf(mp); rows = []
    for pf, g in W.groupby("pf"):
        g = g.set_index("ym").sort_index()
        idx = [str(x) for x in pd.period_range(g.index.min(), g.index.max(), freq="M")]
        g = g.reindex(idx)
        ser = {"total": g.MN + g.ME, "ME_usd": g.ME / g.index.map(e), "MN": g.MN}
        for k, s in ser.items():
            dl = np.log(s.where(s > 0)).diff()
            for t, x in dl[dl.abs() > umbral].items():
                rows.append({"pf": pf, "ym": t, "serie": k, "dlog": x, "con_evento": t in ev.get(pf, set())})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- item 3: foreign-currency share
def division_participacion(W: pd.DataFrame, a: str, b: str, evento_de, e: pd.Series | None = None) -> dict:
    """ΔS (S = system FC/(LC+FC)) = within + between + events + entries - exits (aggregate decomposition of the banking-dollarization package)."""
    d = W[W.ym.isin([a, b])].copy()
    if e is not None:                       # TC fijo: ME revaluado al cierre base
        d["ME"] = d.ME * e.loc["2016-01"] / d.ym.map(e)
    d["tot"] = d.MN + d.ME; d = d[d.tot > 0]
    d["s"] = d.ME / d.tot; d["w"] = d.tot / d.groupby("ym").tot.transform("sum")
    A, B = d[d.ym == a].set_index("pf"), d[d.ym == b].set_index("pf")
    t = dict(dentro=0.0, entre=0.0, eventos=0.0, entradas=0.0, salidas=0.0)
    for k in A.index.union(B.index):
        if evento_de(k, a, b):
            t["eventos"] += (B.at[k, "w"] * B.at[k, "s"] if k in B.index else 0) - (A.at[k, "w"] * A.at[k, "s"] if k in A.index else 0)
        elif k in A.index and k in B.index:
            t["dentro"] += (A.at[k, "w"] + B.at[k, "w"]) / 2 * (B.at[k, "s"] - A.at[k, "s"])
            t["entre"] += (A.at[k, "s"] + B.at[k, "s"]) / 2 * (B.at[k, "w"] - A.at[k, "w"])
        elif k in B.index:
            t["entradas"] += B.at[k, "w"] * B.at[k, "s"]
        else:
            t["salidas"] -= A.at[k, "w"] * A.at[k, "s"]
    dS = (B.w * B.s).sum() - (A.w * A.s).sum()
    return {"desde": a, "hasta": b, "S_desde": (A.w * A.s).sum(), "S_hasta": (B.w * B.s).sum(), "dS": dS, **t,
            "residuo": dS - sum(t.values())}


# ----------------------------------------------------------------------------- punto 5: «43 billones»
def puente_43(p: pd.DataFrame, fx: pd.Series, a: str = "2016-01", b: str = "2026-07") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sum over eligible bank-months against end to end, by foreign-currency concept (performing, gross, deposits)."""
    filas, fuera = [], []
    for concepto in ("vigente", "total", "depositos"):
        v = mensual_04(p, fx, concepto)
        v = v[v.ym.between(str(M(a) + 1), b)]
        el = v[v.status == "ok"]; ex = v[v.status != "ok"]
        # system endpoints (all banks with the concept observed)
        S = p.pivot_table(index="ym", columns="moneda", values=concepto, aggfunc="sum")["ME"]
        B0, B1, e0, e1 = S.loc[a], S.loc[b], fx.loc[a], fx.loc[b]
        U0, U1 = B0 / e0, B1 / e1
        ext = dict(dB=B1 - B0, v_S=0.5 * (U0 + U1) * (e1 - e0), v_A=U1 * (e1 - e0))
        # entries and exits month by month (bank-month without a previous / next month)
        w = p.pivot_table(index=["banco", "ym"], columns="moneda", values=concepto, aggfunc="first")["ME"].dropna()
        meses = [str(x) for x in pd.period_range(M(a) + 1, M(b), freq="M")]
        pres = {m: set(w.xs(m, level="ym").index) for m in [a] + meses}
        alta = baja = 0.0; prev = a
        for m in meses:
            for bk in pres[m] - pres[prev]:
                alta += w.loc[(bk, m)]; fuera.append({"concepto": concepto, "banco": bk, "ym": m, "motivo": "alta", "dB": w.loc[(bk, m)]})
            for bk in pres[prev] - pres[m]:
                baja -= w.loc[(bk, prev)]; fuera.append({"concepto": concepto, "banco": bk, "ym": m, "motivo": "baja", "dB": -w.loc[(bk, prev)]})
            prev = m
        for r in ex.itertuples():
            fuera.append({"concepto": concepto, "banco": r.banco, "ym": r.ym, "motivo": r.status, "dB": r.dB, "v_S": r.v_S})
        tot_all_vS = float(v.v_S.sum())
        # chained monthly Shapley on the full aggregate
        Ua = S / fx.reindex(S.index); idx = [a] + meses
        cad_agr = float(sum(0.5 * (Ua[m0] + Ua[m1]) * (fx[m1] - fx[m0]) for m0, m1 in zip(idx[:-1], idx[1:])))
        filas.append({"concepto": f"ME {concepto}", "cotizacion": fx.name,
                      "suma_elegible_dB": el.dB.sum() / TN, "suma_elegible_vS": el.v_S.sum() / TN, "suma_elegible_vA": el.v_A.sum() / TN,
                      "n_elegibles": len(el),
                      "extremos_dB": ext["dB"] / TN, "extremos_vS": ext["v_S"] / TN, "extremos_vA": ext["v_A"] / TN,
                      "perimetro_filas_excluidas_dB": ex.dB.sum() / TN, "n_excluidas": len(ex),
                      "perimetro_altas": alta / TN, "perimetro_bajas": baja / TN,
                      "residuo_dB": (ext["dB"] - el.dB.sum() - ex.dB.sum() - alta - baja) / TN,
                      "val_perimetro_filas_excluidas": ex.v_S.sum() / TN,
                      "val_trayectoria": (ext["v_S"] - tot_all_vS) / TN,
                      "val_trayectoria_agregado": (ext["v_S"] - cad_agr) / TN,
                      "val_altas_bajas": (cad_agr - tot_all_vS) / TN})
    return pd.DataFrame(filas), pd.DataFrame(fuera)


# ----------------------------------------------------------------------------- item 6: perimeter bridge
def puente_perimetros(X: pd.DataFrame, W: pd.DataFrame, Ws: dict | None = None) -> pd.DataFrame:
    """By month t and currency: full bulletin = eligible + entries + excluded windows (at t and at t-12); C24a - bulletin = coverage.
    Ws: {merger key: W} for the contemporaneous perimeter (each window with its own W)."""
    cr = pd.read_csv(insumo("c24a")); cr["ym"] = cr.date.str[:7]; cr = cr.set_index("ym")
    S = W.groupby("ym")[["MN", "ME"]].sum()
    W_ = W
    rows = []
    for t, g in X.groupby("ym"):
        W = W_ if Ws is None else Ws[g.fusiones.iloc[0]]
        t0 = str(M(t) - 12)
        el = g[~g.excl_p1]; exc = g[g.excl_p1]
        pf_t = set(W.loc[W.ym == t, "pf"]); pf_0 = set(W.loc[W.ym == t0, "pf"])
        altas = pf_t - set(g.pf); bajas = pf_0 - set(g.pf)
        for cur in ("MN", "ME"):
            Wt = W[W.ym == t].set_index("pf")[cur]; W0 = W[W.ym == t0].set_index("pf")[cur]
            r = {"ym": t, "moneda": cur, "boletin_t": S.at[t, cur], "elegible_t": el[cur].sum(),
                 "altas_t": Wt.reindex(list(altas)).sum(), "excluidas_t": exc[cur].sum(),
                 "boletin_t0": S.at[t0, cur], "elegible_t0": el[cur + "0"].sum(),
                 "bajas_t0": W0.reindex(list(bajas)).sum(), "excluidas_t0": exc[cur + "0"].sum(),
                 "n_elegibles": len(el), "n_excluidas": len(exc), "altas": ";".join(map(str, sorted(altas))),
                 "bajas": ";".join(map(str, sorted(bajas))), "excluidas": ";".join(map(str, sorted(exc.pf)))}
            r["residuo_t"] = r["boletin_t"] - r["elegible_t"] - r["altas_t"] - r["excluidas_t"]
            r["residuo_t0"] = r["boletin_t0"] - r["elegible_t0"] - r["bajas_t0"] - r["excluidas_t0"]
            c24 = cr.at[t, "credit_mn" if cur == "MN" else "credit_me_pyg"] if t in cr.index else np.nan
            r["c24a_t"] = c24; r["boletin_menos_c24a"] = r["boletin_t"] - c24
            r["cobertura_elegible_sobre_boletin"] = r["elegible_t"] / r["boletin_t"]
            rows.append(r)
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- item 8: sign divergence
def divergencia(X: pd.DataFrame, cf: str = "v", boletin: pd.Series | None = None) -> pd.DataFrame:
    """By month: sign of the aggregate (g vs g - v), share of the balance and number of lineages with opposite signs.
    S uses the eligible balance at t-12 as denominator; with `boletin` (total LC+FC balance of the whole bulletin by ym)
    S_boletin = affected balance / total bulletin balance at t-12 is added."""
    Y = X.copy()
    # cf: "v" = g_real - v_S (convention P1); "vdef" = g_real - v_S·P0/P (nominal valuation brought to real
    # terms); "fx0" = exchange rate frozen at t-12.
    alt = {"v": Y.g_real - Y.v_S, "vdef": Y.g_real - Y.v_S * Y.P0 / Y.P, "fx0": Y.g_real_fx0}[cf]
    Y["flip"] = np.sign(Y.g_real) != np.sign(alt)
    A = agregar(Y)
    aalt = {"v": A.g_real - A.vw, "vdef": A.g_real - A.vw * A.P0 / A.P, "fx0": A.g_real_fx0}[cf]
    out = pd.DataFrame({"g_sys": A.g_real, "g_sys_sin_val": aalt, "v_sys": A.vw, "de": A.de,
                        "agregado_cambia_signo": np.sign(A.g_real) != np.sign(aalt),
                        "S": (Y.C0 * Y.flip).groupby(Y.t).sum() / A.C0,
                        "n_flip": Y.flip.groupby(Y.t).sum(), "n": A.n})
    out["C0_afectado"] = (Y.C0 * Y.flip).groupby(Y.t).sum(); out["C0_elegible"] = A.C0
    if boletin is not None:
        out["C0_boletin"] = boletin.reindex((out.index - 12).astype(str)).to_numpy()
        out["S_boletin"] = out.C0_afectado / out.C0_boletin
    out.index = out.index.astype(str)
    return out


def tapa_divergencia(D: pd.DataFrame) -> dict:
    hi = (D.S >= 0.5) & ~D.agregado_cambia_signo
    return {"meses": len(D), "mediana_S": D.S.median(), "p90_S": D.S.quantile(.9),
            "meses_S_ge_05_sin_cambio_agregado": int(hi.sum()),
            "de_ellos_depreciacion": int((hi & (D.de > 0)).sum()), "de_ellos_apreciacion": int((hi & (D.de < 0)).sum()),
            "meses_agregado_cambia_signo": int(D.agregado_cambia_signo.sum()),
            "cambios_signo_banco_ventana": int(D.n_flip.sum())}


# ----------------------------------------------------------------------------- punto 9: cohorte fija
def cohorte(W: pd.DataFrame, sl: pd.DataFrame, estricta: bool = True, a: str = "2016-01", b: str = "2026-07") -> list[int]:
    meses = [str(x) for x in pd.period_range(a, b, freq="M")]
    pres = W[W.ym.isin(meses)].groupby("pf").ym.nunique()
    completos = set(pres[pres == len(meses)].index)
    ev = eventos(); mp = mapa_pf(ev); malos = set()
    for r in ev.itertuples():
        if not estricta and r.tratamiento == "pro_forma":
            continue
        for ent in str(r.entidad_continua).split(";") + str(r.entidad_sale).split(";"):
            if ent.startswith("bank:"):
                malos.add(raiz(int(ent.split(":")[1]), mp))
    sin_explicar = set(sl.loc[~sl.con_evento & (sl.serie == "total"), "pf"])
    return sorted(completos - malos - sin_explicar)


# ----------------------------------------------------------------------------- R4 (P1): banks present at both endpoints
def r4(p: pd.DataFrame, e: pd.Series, desde: str = "2017-01") -> pd.DataFrame:
    """System of banks present at t-12 and t (raw codes, no pro forma): a = Σ w·v_b, b = v of the system; C24a."""
    from core import ancho, descomp_ventana
    Wr = ancho(p, "banco", "total").fillna(0.0)
    Z = descomp_ventana(Wr, e, None, unidad="banco", desde=desde, hasta="2099-12")
    g = Z.groupby("t")
    G = pd.DataFrame({"a": (Z.v_S * Z.C0).groupby(Z.t).sum() / g.C0.sum(),
                      "b": 100 * 0.5 * (g.F0.sum() + g.F.sum()) * (g.e.first() - g.e0.first()) / g.C0.sum()})
    cr = pd.read_csv(insumo("c24a"), parse_dates=["date"]).set_index("date").asfreq("MS")
    vc = 100 * 0.5 * (cr.credit_me_usd.shift(12) + cr.credit_me_usd) * (cr.fx - cr.fx.shift(12)) / cr.credit_total.shift(12)
    vc.index = vc.index.to_period("M"); G["c24a"] = vc
    return G
