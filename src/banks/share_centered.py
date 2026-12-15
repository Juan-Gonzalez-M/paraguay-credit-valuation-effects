"""Within/between split of the foreign-currency share with each bank's share centred on the panel's (Sbar = average
of S at the two end points).

entre_c = sum_{k without event} (sbar_k - Sbar) dw_k ;  eventos_c = eventos - Sbar * sum_{k with event} dw_k ; within unchanged.
Since sum_k dw_k = 0 (no entries or exits in the panel), entre_c + eventos_c = entre + eventos and the residual stays at 0.
Same pairs, contemporaneous perimeter and exchange-rate conventions as run_banks.py; parity with
participacion_me_dentro_entre.csv.
Run from the repository root after src/banks/run_banks.py: python3 src/banks/share_centered.py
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
from run_banks import PARES  # noqa: E402


def peso_eventos(W, a, b, evento_de, e=None):
    """Sum of dw_k over the entities with an event and over all of them (same preparation as an.division_participacion)."""
    d = W[W.ym.isin([a, b])].copy()
    if e is not None:
        d["ME"] = d.ME * e.loc["2016-01"] / d.ym.map(e)
    d["tot"] = d.MN + d.ME; d = d[d.tot > 0]
    d["w"] = d.tot / d.groupby("ym").tot.transform("sum")
    A, B = d[d.ym == a].set_index("pf").w, d[d.ym == b].set_index("pf").w
    dw = B.reindex(A.index.union(B.index), fill_value=0) - A.reindex(A.index.union(B.index), fill_value=0)
    ev = sum(dw[k] for k in dw.index if evento_de(k, a, b))
    return ev, float(dw.sum())


def main() -> None:
    p = panel_crudo(); fx = cotizaciones()
    ref = pd.read_csv(OUT / "participacion_me_dentro_entre.csv")
    rows = []
    for tc, e in ((None, None), ("fijo 2016-01", fx.ende)):
        for a, b in PARES:
            mp = mapa_ventana(a, b); ev1 = mo.evento_p1(mp=mp); Wab = panel_pf(p, "total", mp)
            r = an.division_participacion(Wab, a, b, ev1, e)
            sev, sall = peso_eventos(Wab, a, b, ev1, e)
            sbar = 0.5 * (r["S_desde"] + r["S_hasta"])
            q = ref[(ref.desde == a) & (ref.hasta == b) & (ref.tc.isna() if tc is None else ref.tc == tc)]
            assert len(q) == 1
            for c in ("dS", "dentro", "entre", "eventos"):
                assert abs(q[c].iloc[0] - r[c]) < 1e-12, (a, b, tc, c)
            assert abs(sall) < 1e-12 and r["entradas"] == 0 and r["salidas"] == 0
            out = dict(desde=a, hasta=b, tc=tc or "", Sbar=sbar, dw_eventos=sev, dS=r["dS"], dentro=r["dentro"],
                       entre=r["entre"], eventos=r["eventos"], entre_c=r["entre"] + sbar * sev, eventos_c=r["eventos"] - sbar * sev)
            out["residuo_c"] = out["dS"] - out["dentro"] - out["entre_c"] - out["eventos_c"]
            rows.append(out)
    R = pd.DataFrame(rows); R.to_csv(OUT / "participacion_me_centrada.csv", index=False)
    pd.set_option("display.width", 200); print((R.set_index(["desde", "hasta", "tc"]) * 1).round(4).to_string())


if __name__ == "__main__":
    main()
