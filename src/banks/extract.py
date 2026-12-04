"""Extraction of the SIB bulletin (Carteras, EEFF, Ratios) and of the daily reference exchange rate.

Port of the bulletin and exchange-rate readers of the author's banking-dollarization replication package (v1.1.0).
Extractions go to results/banks/cache/ (not versioned): cell-by-cell copies of the source workbooks.
Every row read is counted with its reason (accounting of source rows).
"""
from __future__ import annotations

import math

import pandas as pd
from openpyxl import load_workbook

from config import CACHE, CUR, FX_CODE, PYG_CODE, insumo, sha256

CARTERAS_ITEMS = ("Cartera Vigente", "Cartera Vencida")
DEPOSIT_ITEMS = ("Depósitos CDA", "Depósitos Cta. Cte.", "Depósitos a Plazo Fijo", "Depósitos a la Vista")
RATIO_ITEMS = {"Morosidad ME": "ME", "Morosidad MN": "MN", "Cartera Vencida/Cartera Total - Morosidad": "total"}
MONTHS = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
          "AGO": 8, "SEP": 9, "SET": 9, "OCT": 10, "NOV": 11, "DIC": 12}


def _sheet(wb, sheet, item_col, items, value_col, need_cur, rep=None):
    ws = wb[sheet]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    ix = {n: header.index(n) for n in header if n is not None}
    keep, counts = [], {}
    for r, row in enumerate(rows, start=2):
        if all(v is None for v in row):
            reason = "blank_row"
        elif rep and row[ix[rep[0]]] != rep[1]:
            reason = f"not_used:{rep[0]}"
        elif row[ix[item_col]] not in items:
            reason = "not_used:item_out_of_scope"
        elif need_cur and row[ix["Codigo Moneda"]] not in (FX_CODE, PYG_CODE):
            reason = "rejected:unknown_currency_code"
        elif row[ix[value_col]] is None:
            reason = "kept_missing_value"
        else:
            reason = "kept"
        counts[reason] = counts.get(reason, 0) + 1
        if reason.startswith("kept"):
            rec = {"ym": pd.Timestamp(row[ix["Fecha"]]).strftime("%Y-%m"),
                   "banco": int(row[ix["Codigo Entidad"]]), "item": row[ix[item_col]],
                   "valor": row[ix[value_col]], "fila_origen": r}
            if need_cur:
                rec["moneda"] = CUR[int(row[ix["Codigo Moneda"]])]
            keep.append(rec)
    out = pd.DataFrame(keep)
    key = ["ym", "banco", "item"] + (["moneda"] if need_cur else [])
    if out.duplicated(key, keep=False).any():
        raise ValueError(f"{sheet}: filas que chocan en la clave {key}")
    acct = pd.DataFrame([{"hoja": sheet, "motivo": k, "filas": v} for k, v in sorted(counts.items())])
    return out.sort_values(key).reset_index(drop=True), acct


def extraer_boletin(force: bool = False) -> dict[str, pd.DataFrame]:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = insumo("boletin_jul26")
    tag = sha256(path)[:12]
    files = {k: CACHE / f"{k}_{tag}.csv" for k in ("carteras", "eeff", "ratios", "contabilidad_filas")}
    if not force and all(f.is_file() for f in files.values()):
        return {k: pd.read_csv(f) for k, f in files.items()}
    wb = load_workbook(path, read_only=True, data_only=True)
    car, a1 = _sheet(wb, "Carteras", "Codigo Cuenta", CARTERAS_ITEMS, "Importe", True)
    eef, a2 = _sheet(wb, "EEFF", "Sub_Rubro", DEPOSIT_ITEMS, "Importe", True, rep=("Reporte", "BG"))
    rat, a3 = _sheet(wb, "Ratios", "Sub_Rubro", tuple(RATIO_ITEMS), "Total", False)
    wb.close()
    rat["moneda"] = rat.item.map(RATIO_ITEMS)
    out = {"carteras": car, "eeff": eef, "ratios": rat, "contabilidad_filas": pd.concat([a1, a2, a3], ignore_index=True)}
    for k, df in out.items():
        df.to_csv(files[k], index=False)
    return out


def cotizacion_referencia(force: bool = False) -> pd.DataFrame:
    """Last published quote of the month (sell and buy side) of the daily reference exchange rate."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = insumo("tcn_referencial_diario")
    f = CACHE / f"tcn_cierre_{sha256(path)[:12]}.csv"
    if not force and f.is_file():
        return pd.read_csv(f)
    wb = load_workbook(path, read_only=True, data_only=True)
    found = {}
    for ws in wb.worksheets:
        try:
            year, side = ws.title.split("_"); year = int(year)
        except ValueError:
            continue
        side = side.lower()
        if side not in ("venta", "compra"):
            continue
        rows = list(ws.iter_rows(values_only=True))
        hdr_i = next(i for i, r in enumerate(rows) if r and str(r[0]).strip() == "#")
        for c, label in enumerate(rows[hdr_i]):
            m = MONTHS.get(str(label).strip().upper()[:3]) if label else None
            if not m:
                continue
            last = None
            for r in rows[hdr_i + 1:]:
                if r[0] is None or not str(r[0]).strip().isdigit():
                    continue
                v = r[c]
                if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)):
                    last = (int(str(r[0]).strip()), float(v))
                elif v not in (None, "ND") and str(v).strip() not in ("", "ND"):
                    raise ValueError(f"Celda inesperada {v!r} en {ws.title}")
            if last is not None:
                ym = f"{year}-{m:02d}"
                found[(ym, side)] = {"ym": ym, "lado": side, "dia": last[0], "tasa": last[1]}
    wb.close()
    d = pd.DataFrame(found.values()).pivot(index="ym", columns="lado", values="tasa").reset_index()
    d = d.rename(columns={"venta": "fx_ref_sell_close", "compra": "fx_ref_buy_close"})
    d.columns.name = None
    d.to_csv(f, index=False)
    return d


if __name__ == "__main__":
    o = extraer_boletin(force=True)
    for k, v in o.items():
        print(k, v.shape)
    print(cotizacion_referencia(force=True).shape)
