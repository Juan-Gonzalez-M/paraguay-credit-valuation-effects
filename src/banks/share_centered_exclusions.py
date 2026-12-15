"""Centred within/between split of the foreign-currency share over the whole window, removing one institution at a time.

Same formula, window (2016-02 -> 2026-07), contemporaneous perimeter and exchange-rate conventions as
share_centered.py (current rate and rate fixed at 2016-01). For each institution in the panel at either end (those
present only at the end are finance companies converted into banks, an event), the panel is recomputed without it (shares and weights renormalised over the remaining banks); parte_entre_c = entre_c / dS is the
part of the fall in the panel's foreign-currency share that the centred between term accounts for. The one
whose weight in the panel's credit rose most is labelled by rule (sin_mayor_ganancia_peso); the others are sin_otra_NN,
numbered by weight at the start. The file carries no code, no weights and no flag.
Run from the repository root after src/banks/share_centered.py: python3 src/banks/share_centered_exclusions.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis as an  # noqa: E402
import arrears as mo  # noqa: E402
from config import OUT  # noqa: E402
from core import cotizaciones, mapa_ventana, panel_crudo, panel_pf  # noqa: E402
from share_centered import peso_eventos  # noqa: E402

A, B = "2016-02", "2026-07"


def centrada(W, ev1, e):
    r = an.division_participacion(W, A, B, ev1, e)
    sev, sall = peso_eventos(W, A, B, ev1, e)
    assert abs(sall) < 1e-12 and r["entradas"] == 0 and r["salidas"] == 0
    sbar = 0.5 * (r["S_desde"] + r["S_hasta"])
    entre_c, eventos_c = r["entre"] + sbar * sev, r["eventos"] - sbar * sev
    assert abs(r["dS"] - r["dentro"] - entre_c - eventos_c) < 1e-12
    return dict(dS=r["dS"], dentro=r["dentro"], entre_c=entre_c, eventos_c=eventos_c, parte_entre_c=entre_c / r["dS"])


def main() -> None:
    p = panel_crudo(); fx = cotizaciones()
    mp = mapa_ventana(A, B); ev1 = mo.evento_p1(mp=mp); W = panel_pf(p, "total", mp)
    ref = pd.read_csv(OUT / "participacion_me_centrada.csv")
    d = W[W.ym.isin([A, B])].assign(tot=lambda x: x.MN + x.ME)
    d = d[d.tot > 0]
    d["w"] = d.tot / d.groupby("ym").tot.transform("sum"); d["s"] = d.ME / d.tot
    wa, wb = d[d.ym == A].set_index("pf"), d[d.ym == B].set_index("pf")
    ambos = sorted(set(wa.index) | set(wb.index))
    nuevas = sorted(set(wb.index) - set(wa.index))
    assert set(wa.index) <= set(wb.index) and all(ev1(k, A, B) for k in nuevas), "the only entries are events (conversions)"
    wa = wa[["w", "s"]].reindex(ambos); wa["w"] = wa.w.fillna(0.0); wb = wb[["w", "s"]]
    dw = (wb.w - wa.w).loc[ambos]
    gainer = int(dw.idxmax())
    # no code in the output: the entity whose weight rose most is a rule row (sin_mayor_ganancia_peso); the others are
    # numbered by weight at the start (sin_otra_NN) and carry neither code, nor weights, nor a flag
    otros = sorted((k for k in ambos if k != gainer), key=lambda k: (-wa.w[k], -wb.w[k]))
    rows = []
    for tc, e in (("", None), ("fijo 2016-01", fx.ende)):
        base = centrada(W, ev1, e)
        q = ref[(ref.desde == A) & (ref.hasta == B) & ((ref.tc == tc) if tc else ref.tc.isna())]
        assert len(q) == 1 and abs(q.entre_c.iloc[0] - base["entre_c"]) < 1e-12, "parity with participacion_me_centrada.csv"
        rows.append(dict(variante="principal", tc=tc, **base))
        rows.append(dict(variante="sin_mayor_ganancia_peso", tc=tc, **centrada(W[W.pf != gainer], ev1, e)))
        for i, k in enumerate(otros, 1):
            rows.append(dict(variante=f"sin_otra_{i:02d}", tc=tc, **centrada(W[W.pf != k], ev1, e)))
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "participacion_me_centrada_exclusiones.csv", index=False)
    with pd.option_context("display.width", 220):
        print(R.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
