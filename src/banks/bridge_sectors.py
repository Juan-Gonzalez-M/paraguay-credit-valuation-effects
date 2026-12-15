"""Bridge between the bank panel and the aggregate series by sector of destination and exchange rate.

The aggregate (Cuadro 24a) is credit of banks and finance companies to the private sector. The bulletin's loan
portfolio (Carteras) covers banks only and every borrower; its sheet "Credito Sector" splits the same portfolio,
performing and past due, by sector of destination, among them public administration and the financial sector.
For each month and currency this script reports the bulletin total (puente_perimetros.csv), the sector split, the
aggregate, and the gap with and without the loans to public administration and to the financial sector; and, by
month, the panel's exchange rate against the one implicit in the aggregate (guaraní over dollar balances).
Does not modify the outputs of run_banks.py. Needs openpyxl only when the sheet is not yet in the cache.
Run from the repository root after src/banks/run_banks.py: python3 src/banks/bridge_sectors.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import CACHE, CUR, OUT, ROOT, insumo, sha256  # noqa: E402

PUB, FIN = "ADMINISTRACION PUBLICA", "SECTOR FINANCIERO"


def credito_sector() -> pd.DataFrame:
    path = insumo("boletin_jul26")
    f = CACHE / f"credito_sector_{sha256(path)[:12]}.csv"
    if f.is_file():
        return pd.read_csv(f)
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    rows = wb["Credito Sector"].iter_rows(values_only=True)
    h = list(next(rows)); ix = {n: h.index(n) for n in h if n is not None}
    rec = []
    for row in rows:
        if all(v is None for v in row):
            continue
        rec.append({"ym": pd.Timestamp(row[ix["Fecha"]]).strftime("%Y-%m"), "banco": int(row[ix["Codigo Entidad"]]),
                    "moneda": CUR[int(row[ix["Codigo Moneda"]])], "sector": row[ix["Actividad_Destino_vs2"]],
                    "vigente": row[ix["CARTERA VIGENTE"]], "vencida": row[ix["CARTERA VENCIDA"]]})
    wb.close()
    d = pd.DataFrame(rec)
    CACHE.mkdir(parents=True, exist_ok=True)
    d.to_csv(f, index=False)
    return pd.read_csv(f)  # the same frame a cached run reads (the CSV round trip can move the last digit)


def main() -> None:
    cs = credito_sector()
    cs["total"] = cs.vigente.fillna(0.0) + cs.vencida.fillna(0.0)
    by = cs.pivot_table(index=["ym", "moneda"], columns="sector", values="total", aggfunc="sum", fill_value=0.0)
    sect = pd.DataFrame({"sectores_total": by.sum(axis=1), "adm_publica": by[PUB], "sector_financiero": by[FIN]})

    P = pd.read_csv(OUT / "puente_perimetros.csv").set_index(["ym", "moneda"])[["boletin_t", "c24a_t"]]
    R = P.join(sect, how="inner").reset_index()
    assert len(R) == len(P), "every month of the bridge has the sector split"
    R["sectores_sobre_boletin_pct"] = 100 * (R.sectores_total / R.boletin_t - 1)
    R["brecha_pct"] = 100 * (R.boletin_t - R.c24a_t) / R.c24a_t
    R["brecha_sin_pub_fin_pct"] = 100 * (R.boletin_t - R.adm_publica - R.sector_financiero - R.c24a_t) / R.c24a_t

    A = pd.read_csv(ROOT / "data/derived/bcp_credit_banks_fin_private.csv")
    A["ym"] = A.date.str[:7]
    A = A.set_index("ym")
    X = pd.read_csv(OUT / "valuacion_banco_p1.csv", dtype={"t": str})
    e = X.groupby("t").e.agg(["min", "max"])
    assert (e["max"] - e["min"]).abs().max() < 1e-6, "one exchange rate per month in the panel"
    fx = (100 * (e["min"] / (A.credit_me_pyg / A.credit_me_usd) - 1)).rename("tc_panel_sobre_agregado_pct")
    R = R.merge(fx, left_on="ym", right_index=True, how="left")
    R.to_csv(OUT / "puente_sectores.csv", index=False)

    with pd.option_context("display.width", 200):
        print(R.groupby("moneda")[["sectores_sobre_boletin_pct", "brecha_pct", "brecha_sin_pub_fin_pct"]].describe().T.round(2))
    print("tc del panel sobre el implícito del agregado (%): |max|", round(R.tc_panel_sobre_agregado_pct.abs().max(), 3),
          "mediana", round(R.tc_panel_sobre_agregado_pct.median(), 3))
    print(R[R.ym == R.ym.max()].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
