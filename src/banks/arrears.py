"""Arrears by currency (port of arrears.py of the banking-dollarization package, v1.1.0) and within/between decompositions.

Ratio = past-due loans / (performing + past-due) by bank, month and currency (definition D1, without
COVID rows). Cell-by-cell parity with the Ratios sheet; 9 system exceptions listed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import CONFIG
from extract import extraer_boletin
from core import M, eventos, mapa_pf, meses_evento_04, raiz

TOL_RATIO, ZERO, SYSTEM = 1e-6, 1e-12, 1000
EXCEPCIONES = [("system", m, "1000", c) for m in ("2023-12", "2024-01", "2024-02") for c in ("ME", "MN", "total")]
MAPA_RATIOS = [(2081, "2024-04", 1045)]   # the Ratios sheet publishes 1045 under its finance-company code


def ratios_validacion() -> pd.DataFrame:
    r = extraer_boletin()["ratios"].copy()
    r["codigo_publicado"] = r.banco
    for pub, mes, dest in MAPA_RATIOS:
        hit = (r.banco == pub) & (r.ym == mes)
        assert hit.any() and not ((r.banco == dest) & (r.ym == mes)).any()
        r.loc[hit, "banco"] = dest
    return r


def celdas(r: pd.DataFrame | None = None) -> pd.DataFrame:
    r = ratios_validacion() if r is None else r
    c = extraer_boletin()["carteras"].pivot_table(index=["ym", "banco", "moneda"], columns="item", values="valor",
                                                  aggfunc="first")
    c = c.reindex(columns=["Cartera Vigente", "Cartera Vencida"]).rename(
        columns={"Cartera Vigente": "vigente", "Cartera Vencida": "vencida_pub"}).reset_index()
    c.columns.name = None
    pub = r[r.moneda.isin(["ME", "MN"])].set_index(["ym", "banco", "moneda"]).valor
    c["ratio_pub"] = c.set_index(["ym", "banco", "moneda"]).index.map(pub)
    c["presencia"] = np.select([c.vigente.isna(), c.vencida_pub.notna(), c.ratio_pub.abs() <= ZERO],
                               ["ausente_sin_explicar", "observada", "ausente_cero_confirmado"], "ausente_sin_explicar")
    c["vencida"] = np.where(c.presencia == "ausente_cero_confirmado", 0.0, c.vencida_pub)
    c["bruta"] = c.vigente + c.vencida
    c["mora"] = c.vencida / c.bruta
    return c


def paridad_ratios(c: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pub = r.set_index(["ym", "banco", "moneda"]).valor
    ok = c[c.presencia != "ausente_sin_explicar"]
    for x in ok.itertuples():
        k = (x.ym, x.banco, x.moneda)
        if k in pub.index and x.bruta != 0:
            rows.append(("bank_currency", x.ym, x.banco, x.moneda, x.mora, pub[k]))
    tot = ok.groupby(["ym", "banco"])[["vencida", "bruta"]].sum()
    for (m, b), x in tot.iterrows():
        if (m, b, "total") in pub.index and x.bruta != 0:
            rows.append(("bank_total", m, b, "total", x.vencida / x.bruta, pub[(m, b, "total")]))
    s = ok.groupby(["ym", "moneda"])[["vencida", "bruta"]].sum(); st = ok.groupby("ym")[["vencida", "bruta"]].sum()
    for m in sorted(ok.ym.unique()):
        for cur in ("ME", "MN", "total"):
            x = st.loc[m] if cur == "total" else s.loc[(m, cur)]
            if (m, SYSTEM, cur) in pub.index:
                rows.append(("system", m, SYSTEM, cur, x.vencida / x.bruta, pub[(m, SYSTEM, cur)]))
    p = pd.DataFrame(rows, columns=["nivel", "ym", "banco", "moneda", "calculada", "publicada"])
    p["dif"] = (p.calculada - p.publicada).abs()
    p["dentro_tol"] = p.dif <= TOL_RATIO
    exc = set(EXCEPCIONES)
    p["excepcion_listada"] = [(a, b, str(c_), d) in exc for a, b, c_, d in zip(p.nivel, p.ym, p.banco, p.moneda)]
    return p


# ----------------------------------------------------------------------------- system and symmetric division
def _split(A, B, s, tot):
    sbar = (A[s] + B[s]) / 2
    comp = (B[s] - A[s]) * ((A.mME + B.mME) / 2 - (A.mMN + B.mMN) / 2)
    wf, wp = sbar * (B.mME - A.mME), (1 - sbar) * (B.mMN - A.mMN)
    dm = B[tot] - A[tot]
    return dict(desde_mora=A[tot], hasta_mora=B[tot], d_mora=dm, composicion=comp, dentro_ME=wf, dentro_MN=wp,
                residuo=dm - comp - wf - wp, d_mME=B.mME - A.mME, d_mMN=B.mMN - A.mMN, d_s=B[s] - A[s],
                comp_sobre_abs=comp / abs(dm))


def serie_sistema(c: pd.DataFrame, fx: pd.Series, unidad: str = "banco", base: str = "2016-01") -> pd.DataFrame:
    ok = c[c.presencia != "ausente_sin_explicar"]
    g = ok.groupby(["ym", "moneda"])[["vencida", "bruta"]].sum().unstack("moneda")
    s = pd.DataFrame({"vME": g[("vencida", "ME")], "vMN": g[("vencida", "MN")], "bME": g[("bruta", "ME")],
                      "bMN": g[("bruta", "MN")]})
    s["e"] = s.index.map(fx)
    s["mME"], s["mMN"] = s.vME / s.bME, s.vMN / s.bMN
    s["mora"] = (s.vME + s.vMN) / (s.bME + s.bMN)
    s["s"] = s.bME / (s.bME + s.bMN)
    bfix = fx.loc[base] * s.bME / s.e
    s["s_fijo"] = bfix / (bfix + s.bMN)
    s["mora_fijo"] = s.s_fijo * s.mME + (1 - s.s_fijo) * s.mMN
    return s


def division_moneda(s: pd.DataFrame, pares) -> pd.DataFrame:
    out = []
    for a, b in pares:
        A, B = s.loc[a], s.loc[b]
        out.append({"desde": a, "hasta": b, "pesos": "corrientes", **_split(A, B, "s", "mora")})
        out.append({"desde": a, "hasta": b, "pesos": "TC fijo 2016-01", **_split(A, B, "s_fijo", "mora_fijo")})
    return pd.DataFrame(out)


def division_celdas(c: pd.DataFrame, a: str, b: str, evento_de, unidad: str = "banco") -> dict:
    """Within FC/LC cells, reallocation between cells, parties to an event, entries and exits."""
    ok = c[c.presencia != "ausente_sin_explicar"].copy()
    ok["w"] = ok.bruta / ok.groupby("ym").bruta.transform("sum")
    A = ok[ok.ym == a].set_index([unidad, "moneda"]); B = ok[ok.ym == b].set_index([unidad, "moneda"])
    t = dict(dentro_ME=0.0, dentro_MN=0.0, reasignacion=0.0, eventos=0.0, entradas=0.0, salidas=0.0)
    for k in A.index.union(B.index):
        if evento_de(k[0], a, b):
            if k in B.index: t["eventos"] += B.at[k, "w"] * B.at[k, "mora"]
            if k in A.index: t["eventos"] -= A.at[k, "w"] * A.at[k, "mora"]
        elif k in A.index and k in B.index:
            t[f"dentro_{k[1]}"] += (A.at[k, "w"] + B.at[k, "w"]) / 2 * (B.at[k, "mora"] - A.at[k, "mora"])
            t["reasignacion"] += (A.at[k, "mora"] + B.at[k, "mora"]) / 2 * (B.at[k, "w"] - A.at[k, "w"])
        elif k in B.index:
            t["entradas"] += B.at[k, "w"] * B.at[k, "mora"]
        else:
            t["salidas"] -= A.at[k, "w"] * A.at[k, "mora"]
    dm = (B.w * B.mora).sum() - (A.w * A.mora).sum()
    return {"desde": a, "hasta": b, "d_mora": dm, **t, "residuo": dm - sum(t.values())}


def division_bancos_por_moneda(c: pd.DataFrame, a: str, b: str, evento_de, unidad: str = "pf") -> pd.DataFrame:
    """ΔM^c = within bank + reallocation between banks + events + entries - exits, with bank weights by currency."""
    ok = c[c.presencia != "ausente_sin_explicar"].copy()
    ok["w"] = ok.bruta / ok.groupby(["ym", "moneda"]).bruta.transform("sum")
    out = []
    for cur in ("ME", "MN"):
        A = ok[(ok.ym == a) & (ok.moneda == cur)].set_index(unidad); B = ok[(ok.ym == b) & (ok.moneda == cur)].set_index(unidad)
        t = dict(dentro_banco=0.0, entre_bancos=0.0, eventos=0.0, entradas=0.0, salidas=0.0)
        for k in A.index.union(B.index):
            if evento_de(k, a, b):
                if k in B.index: t["eventos"] += B.at[k, "w"] * B.at[k, "mora"]
                if k in A.index: t["eventos"] -= A.at[k, "w"] * A.at[k, "mora"]
            elif k in A.index and k in B.index:
                t["dentro_banco"] += (A.at[k, "w"] + B.at[k, "w"]) / 2 * (B.at[k, "mora"] - A.at[k, "mora"])
                t["entre_bancos"] += (A.at[k, "mora"] + B.at[k, "mora"]) / 2 * (B.at[k, "w"] - A.at[k, "w"])
            elif k in B.index:
                t["entradas"] += B.at[k, "w"] * B.at[k, "mora"]
            else:
                t["salidas"] -= A.at[k, "w"] * A.at[k, "mora"]
        dm = (B.w * B.mora).sum() - (A.w * A.mora).sum()
        out.append({"desde": a, "hasta": b, "moneda": cur, "d_mora_moneda": dm, **t, "residuo": dm - sum(t.values())})
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------- perimeters
def evento_04():
    meses = meses_evento_04()
    return lambda banco, a, b: any(a < m <= b for m in meses.get(f"bank:{banco}", []))


def evento_p1(extra: tuple[str, ...] = (), mp: dict | None = None):
    ev = eventos(); mp = mapa_pf(ev) if mp is None else mp
    meses: dict[int, list[str]] = {}
    for r in ev[ev.tratamiento.isin(("excluir_ventanas",) + extra)].itertuples():
        for ent in str(r.entidad_continua).split(";"):
            if ent.startswith("bank:"):
                meses.setdefault(raiz(int(ent.split(":")[1]), mp), []).append(r.primer_mes)
    return lambda pf, a, b: any(a < m <= b for m in meses.get(pf, []))


def celdas_pf(c: pd.DataFrame, mp: dict | None = None) -> pd.DataFrame:
    """Pro forma cells: Σ past-due and gross over the codes of the chain (unexplained cells left out).
    `mp` restricts the consolidated mergers (contemporaneous perimeter of a pair: mapa_ventana(a, b))."""
    mp = mapa_pf() if mp is None else mp
    ok = c[c.presencia != "ausente_sin_explicar"].copy()
    ok["pf"] = ok.banco.map(lambda b: raiz(b, mp))
    g = ok.groupby(["ym", "pf", "moneda"], as_index=False)[["vencida", "bruta"]].sum()
    g["mora"] = g.vencida / g.bruta
    g["presencia"] = "observada"
    return g


def perimetro_constante(c: pd.DataFrame, a: str, b: str, evento_de, unidad: str, fx: pd.Series,
                        base: str = "2016-01") -> list[dict]:
    ok = c[c.presencia != "ausente_sin_explicar"]
    ents = sorted((set(ok.loc[ok.ym == a, unidad]) & set(ok.loc[ok.ym == b, unidad]))
                  - {u for u in ok[unidad].unique() if evento_de(u, a, b)})
    sub = ok[ok[unidad].isin(ents)]
    s = serie_sistema(sub, fx, base=base)
    A, B = s.loc[a], s.loc[b]
    return [{"desde": a, "hasta": b, "pesos": "corrientes, perímetro constante", "n_unidades": len(ents),
             **_split(A, B, "s", "mora")},
            {"desde": a, "hasta": b, "pesos": "TC fijo 2016-01, perímetro constante", "n_unidades": len(ents),
             **_split(A, B, "s_fijo", "mora_fijo")}]
