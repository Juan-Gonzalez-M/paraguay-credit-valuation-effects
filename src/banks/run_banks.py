"""Bank-level panel from the SIB bulletin: inputs checked by SHA-256, valuation by bank and for the system (contemporaneous
and pro forma perimeters), sign divergence between banks and the aggregate and its robustness checks, perimeter bridge
to Cuadro 24a, level jumps, cohort, and the within/between split of the foreign-currency share and of arrears.

Run from the repository root after src/build_inputs.py: python3 src/banks/run_banks.py   (CSV files in results/banks/)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import CONFIG, INSUMOS, OUT, sha256  # noqa: E402
import analysis as an  # noqa: E402
import arrears as mo  # noqa: E402
from core import (agregar, cotizaciones, mapa_pf, mapa_ventana, panel_crudo, panel_p1, panel_pf,  # noqa: E402
                    paneles_contemporaneos)

TN = 1e6
ENDS = ["2016-02", "2019-12", "2024-12", "2026-07"]
PARES = [("2016-02", "2019-12"), ("2019-12", "2024-12"), ("2024-12", "2026-07"), ("2016-02", "2024-12"), ("2016-02", "2026-07")]


def ahora() -> str:
    return subprocess.run(["date", "+%F %H:%M %Z"], capture_output=True, text=True).stdout.strip()


def tapa_panel(E: pd.DataFrame) -> dict:
    out = {"N": len(E)}
    for k in ("v_S", "v_A", "v_B", "v_cS", "v_cA", "x"):
        a = E[k].abs(); out[f"med|{k}|"] = a.median(); out[f"p90|{k}|"] = a.quantile(.9)
    A = agregar(E)
    out["sis_vS_mediana"] = A.vw.median(); out["sis_id_max"] = float((A.vw - A.v_S).abs().max())
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    print("inicio", ahora())
    for k, (p, esp) in INSUMOS.items():
        h = sha256(p); print(f"insumo {k}: {p} sha256={h}", "" if esp is None else ("OK" if h == esp else "NO COINCIDE"))
    for f in sorted(CONFIG.glob("*.csv")):
        print(f"config {f.name}: sha256={sha256(f)}")

    p = panel_crudo(); fx = cotizaciones(); W = panel_pf(p, "total")

    # ---- arrears by currency (cells checked against the Ratios sheet). The parity checks against the published
    # derived files of the banking-dollarization package and against the development panel were run when the code
    # was ported and are not repeated here (those files are not part of this repository).
    r = mo.ratios_validacion(); c = mo.celdas(r)
    pr = mo.paridad_ratios(c, r); pr.to_csv(OUT / "morosidad_paridad_ratios.csv", index=False)
    print("Ratios: celdas", len(pr), "| fuera de tol", int((~pr.dentro_tol).sum()), "| de ellas listadas",
          int(pr.loc[~pr.dentro_tol, "excepcion_listada"].sum()), "| ceros confirmados",
          int((c.presencia == "ausente_cero_confirmado").sum()), dict(c[c.presencia == "ausente_cero_confirmado"].moneda.value_counts()))
    c.to_csv(OUT / "morosidad_celdas.csv", index=False)
    s04 = mo.serie_sistema(c, fx.venta); s04.to_csv(OUT / "morosidad_sistema_04.csv")
    dm = mo.division_moneda(s04, PARES); dm.to_csv(OUT / "morosidad_division_moneda_04.csv", index=False)

    X = panel_p1(p=p); E = X[~X.excl_p1]
    G = an.r4(p, fx.ende); G.to_csv(OUT / "r4_bancos_presentes_en_ambos_extremos.csv"); d = G.dropna()
    print("R4 max |a-b|:", float((G.a - G.b).abs().max()), "| corr(b, C24a):", round(d.b.corr(d.c24a), 6))

    # ---- perimeters: main = contemporaneous; robustness = full pro forma (merger lineages).
    # Files without suffix = main (contemporaneous); suffix _proforma = robustness by lineage.
    Xp, Ep = X, E
    Xc = panel_p1(p=p, perimetro="contemporaneo"); Ec = Xc[~Xc.excl_p1]
    Ws = {k: W_ for k, (_, W_, _) in paneles_contemporaneos(p, "total", "2017-01", "2026-07").items()}
    W0 = panel_pf(p, "total", {})                     # contemporaneous codes (not consolidated)
    bol = W.groupby("ym")[["MN", "ME"]].sum().sum(axis=1)   # bulletin total balance (invariant to the perimeter)
    PER = (("contemporaneo", Xc, Ec, ""), ("pro_forma", Xp, Ep, "_proforma"))
    print("perímetro contemporáneo: ventanas por fusiones consolidadas:", Xc.fusiones.value_counts().to_dict())

    for lab, X_, E_, suf in PER:
        # ---- item 1: valuation by bank and system (P1)
        X_.to_csv(OUT / f"valuacion_banco_p1{suf}.csv", index=False)
        A = agregar(E_); A.to_csv(OUT / f"valuacion_sistema_p1{suf}.csv")
        print(f"[{lab}] punto 1 tapa:", tapa_panel(E_))
        ident = max(float((E_.q_S + E_.v_S - (E_.ME - E_.ME0) / E_.C0 * 100).abs().max()),
                    float((E_.q_A + E_.v_A - E_.q_S - E_.v_S).abs().max()), float((E_.v_A - E_.v_B - E_.x).abs().max()),
                    float((E_.MNt + E_.q_S + E_.v_S - E_.g_nom).abs().max()))
        print(f"[{lab}] identidades P1 (max abs, pp):", ident)
        Xk = panel_p1(fx="compra", p=p, perimetro=lab); print(f"[{lab}] robustez cotización compra:", tapa_panel(Xk[~Xk.excl_p1]))
        print(f"[{lab}] sin ventanas que cruzan F1-F4:", tapa_panel(E_[~E_.cruza_fusion]))
        print(f"[{lab}] robustez CEFISA (excluye las ventanas de 1020/1040 y 1043 que cruzan 2023-02):", tapa_panel(E_[~E_.excl_cefisa]))

        # ---- punto 8
        D = an.divergencia(E_, boletin=bol); D.to_csv(OUT / f"divergencia_signo{suf}.csv")
        print(f"[{lab}] punto 8 tapa:", an.tapa_divergencia(D))
        print(f"[{lab}] meses con S >= 0,5:", D.index[D.S >= 0.5].tolist())
        sel = ["2020-07", "2020-08", "2020-10", "2026-04", "2026-05", "2026-06"]
        with pd.option_context("display.width", 250):
            print(D.loc[sel, ["S", "S_boletin", "C0_afectado", "C0_elegible", "C0_boletin", "n", "agregado_cambia_signo"]].to_string())
        print(f"[{lab}] S_boletin: mediana {D.S_boletin.median():.6f} p90 {D.S_boletin.quantile(.9):.6f} meses >= 0,5 {int((D.S_boletin >= 0.5).sum())}")
        top = W[W.ym == "2016-01"].assign(C=lambda d: d.MN + d.ME).nlargest(3, "C").pf.tolist()
        _vars = [("principal", D), ("compra", an.divergencia(Xk[~Xk.excl_p1])),
                 ("fx0", an.divergencia(E_, "fx0")), ("vdef", an.divergencia(E_, "vdef"))]
        _vars += [(f"sin_{b}", an.divergencia(E_[E_.pf != b])) for b in top]
        # without the eligible bank with the largest C0 (the t-12 balance that weights the aggregate) in each window
        _imax = E_.groupby("t").C0.idxmax()
        print(f"[{lab}] R4S-001 mayor banco por ventana (pf: meses):", E_.loc[_imax, "pf"].value_counts().to_dict())
        _vars += [("sin_mayor_ventana", an.divergencia(E_.drop(index=_imax.values)))]
        _rows = []
        for _nm, _D in _vars:
            _t = an.tapa_divergencia(_D); _t["meses_S_ge_05"] = int((_D.S >= 0.5).sum()); _rows.append({"variante": _nm, **_t})
        pd.DataFrame(_rows).to_csv(OUT / f"divergencia_robusteces{suf}.csv", index=False)
        print(f"[{lab}] 8 robustez compra:", an.tapa_divergencia(_vars[1][1]))
        print(f"[{lab}] 8 robustez TC congelado t-12:", an.tapa_divergencia(_vars[2][1]))
        print(f"[{lab}] 8 robustez valuación deflactada (v·P0/P):", an.tapa_divergencia(_vars[3][1]))
        print(f"[{lab}] 8 robustez sin mayor banco por ventana (R4S-001):", an.tapa_divergencia(_vars[-1][1]))
        for (_nm, _D), b in zip(_vars[4:], top):
            print(f"[{lab}] 8 robustez sin {b}:", an.tapa_divergencia(_D))

        # ---- punto 6
        B = an.puente_perimetros(X_, W, Ws if lab == "contemporaneo" else None); B.to_csv(OUT / f"puente_perimetros{suf}.csv", index=False)
        print(f"[{lab}] punto 6: max |residuo_t|, |residuo_t0| (mPYG):", B.residuo_t.abs().max(), B.residuo_t0.abs().max())
        print(f"[{lab}]   boletín - C24a 2026-06 (tn):", B[B.ym == "2026-06"].set_index("moneda").boletin_menos_c24a.div(TN).to_dict())

    # ---- item 2: jumps (contemporaneous on bulletin codes; pro forma on lineages)
    sl0 = an.saltos(W0, fx.ende, mp={}); sl0.to_csv(OUT / "saltos_dlog_020.csv", index=False)
    print("[contemporaneo] saltos |dlog|>0.20 sin evento (banco, serie):", sl0[~sl0.con_evento].groupby(["pf", "serie"]).size().to_dict())
    sl = an.saltos(W, fx.ende); sl.to_csv(OUT / "saltos_dlog_020_proforma.csv", index=False)
    print("[pro_forma] saltos |dlog|>0.20 sin evento (pf, serie):", sl[~sl.con_evento].groupby(["pf", "serie"]).size().to_dict())
    print("[pro_forma] saltos con evento:", sl[sl.con_evento][["pf", "ym", "serie"]].to_dict("records"))
    e = fx.ende; g8 = W[W.pf == 1008].set_index("ym")
    F1, F0 = g8.at["2023-12", "ME"] / e["2023-12"], g8.at["2023-11", "ME"] / e["2023-11"]
    print("Sudameris 2023-12 q_S (tn, ENDE):", 0.5 * (e["2023-12"] + e["2023-11"]) * (F1 - F0) / TN,
          "| dME bruto:", (g8.at["2023-12", "ME"] - g8.at["2023-11", "ME"]) / TN)

    # ---- item 9: the cohort window (2016-01..2026-07) crosses F1-F4, so by the rule it is the pro forma one
    for est, lab in ((True, "estricta"), (False, "pro forma")):
        co = an.cohorte(W, sl, est)
        cov = {mm: W[(W.ym == mm) & W.pf.isin(co)].eval("MN+ME").sum() / W[W.ym == mm].eval("MN+ME").sum() for mm in ("2016-01", "2026-07")}
        print(f"punto 9 cohorte {lab}: {co} cobertura {cov}")
        for per, _, E_, _ in PER:
            Ek = E_[E_.pf.isin(co)]
            print(f"  [{per}] valuación:", tapa_panel(Ek)); print(f"  [{per}] divergencia:", an.tapa_divergencia(an.divergencia(Ek)))

    # ---- item 5 (raw codes: does not depend on the perimeter)
    for fxn in ("venta", "ende"):
        t5, o5 = an.puente_43(p, fx[fxn].rename(fxn))
        t5.to_csv(OUT / f"puente_43_{fxn}.csv", index=False); o5.to_csv(OUT / f"puente_43_filas_fuera_{fxn}.csv", index=False)
        with pd.option_context("display.width", 250):
            print(f"punto 5 ({fxn}):\n", t5.set_index("concepto").T)
        print("  fuera por motivo (vigente):", o5[o5.concepto == "vigente"].groupby("motivo").dB.agg(["size", "sum"]).div([1, TN]).to_dict())

    # ---- items 3 and 4 in convention P1 (ENDE). Contemporaneous: each pair (a, b) consolidates only the mergers
    # with a < first_month <= b; pro forma: all of them.
    for lab, suf in (("contemporaneo", ""), ("pro_forma", "_proforma")):
        dmp, bb, dcp, sh = [], [], [], []
        for a, b in PARES:
            mp = mapa_ventana(a, b) if lab == "contemporaneo" else mapa_pf()
            cp = mo.celdas_pf(c, mp); ev1 = mo.evento_p1(mp=mp); Wab = panel_pf(p, "total", mp)
            sp = mo.serie_sistema(cp, fx.ende)
            dmp.append(mo.division_moneda(sp, [(a, b)])); dmp.append(pd.DataFrame(mo.perimetro_constante(cp, a, b, ev1, "pf", fx.ende)))
            bb.append(mo.division_bancos_por_moneda(cp, a, b, ev1))
            dcp.append(pd.DataFrame([mo.division_celdas(cp, a, b, ev1, unidad="pf")]))
            fus = ";".join(sorted(str(k) for k in mp))
            sh.append(dict(an.division_participacion(Wab, a, b, ev1), fusiones_consolidadas=fus))
            sh.append(dict(an.division_participacion(Wab, a, b, ev1, fx.ende), tc="fijo 2016-01", fusiones_consolidadas=fus))
        dmp = pd.concat(dmp, ignore_index=True); bb = pd.concat(bb, ignore_index=True); dcp = pd.concat(dcp, ignore_index=True)
        sh = pd.DataFrame(sh)
        sh = pd.concat([sh[sh.tc.isna()], sh[sh.tc.notna()]], ignore_index=True)
        dmp.to_csv(OUT / f"morosidad_division_moneda_p1{suf}.csv", index=False)
        bb.to_csv(OUT / f"morosidad_entre_bancos_p1{suf}.csv", index=False)
        dcp.to_csv(OUT / f"morosidad_division_celdas_p1{suf}.csv", index=False)
        sh.to_csv(OUT / f"participacion_me_dentro_entre{suf}.csv", index=False)
        with pd.option_context("display.width", 250, "display.float_format", "{:.5f}".format):
            print(f"[{lab}] punto 4 P1 (moneda):\n", dmp[["desde", "hasta", "pesos", "d_mora", "composicion", "dentro_ME", "dentro_MN", "residuo"]].to_string())
            print(f"[{lab}] punto 4 P1 (entre bancos por moneda):\n", bb.to_string())
            print(f"[{lab}] punto 3 P1 (celdas):\n", dcp.to_string())
            print(f"[{lab}] punto 3 participación ME:\n", sh.to_string())
    print("fin", ahora())


if __name__ == "__main__":
    main()
