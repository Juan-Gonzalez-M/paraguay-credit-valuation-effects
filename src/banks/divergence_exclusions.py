"""Months in which the panel aggregate changes sign, leaving out one entity at a time.

Contemporaneous perimeter (valuacion_banco_p1.csv, ~excl_p1). Does not modify the outputs of run_banks.py.
Run from the repository root after src/banks/run_banks.py: python3 src/banks/divergence_exclusions.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis as an  # noqa: E402
from config import OUT  # noqa: E402
from neutral import rank_labels  # noqa: E402

X = pd.read_csv(OUT / "valuacion_banco_p1.csv", dtype={"ym": str, "t": str, "t0": str})
E = X[~X.excl_p1].copy()
E["t"] = pd.PeriodIndex(E.t, freq="M"); E["t0"] = pd.PeriodIndex(E.t0, freq="M")

def fechas(D: pd.DataFrame) -> list[str]:
    return D.index[D.agregado_cambia_signo].tolist()

D0 = an.divergencia(E)
ref = pd.read_csv(OUT / "divergencia_signo.csv", index_col=0)
ref.index = ref.index.astype(str)
orig = fechas(D0)
assert orig == ref.index[ref.agregado_cambia_signo].tolist(), "paridad de fechas con divergencia_signo.csv"
dif = max(float((D0.g_sys - ref.g_sys).abs().max()), float((D0.g_sys_sin_val - ref.g_sys_sin_val).abs().max()))
assert dif < 1e-9, dif
print("paridad principal: fechas", orig, "max |dif|", dif)

imax = E.groupby("t").C0.idxmax()
print("mayor por ventana:", E.loc[imax, "pf"].nunique(), "entidades distintas en", len(imax), "ventanas")
lab = rank_labels(E)
var = [("principal", "", E), ("sin_mayor_ventana", "R4S-001", E.drop(index=imax.values))]
for b in sorted(lab, key=lab.get):
    var.append((lab[b], "loo", E[E.pf != b]))

rows = []
for nm, tag, Y in var:
    f = fechas(an.divergencia(Y))
    kept = [m for m in f if m in orig]
    rows.append({"variante": nm, "grupo": tag, "meses_agregado_cambia_signo": len(f),
                 "originales_conservadas": len(kept), "originales": len(orig),
                 "fechas": ";".join(f), "fechas_nuevas": ";".join(m for m in f if m not in orig),
                 "fechas_conservadas": ";".join(kept)})
R = pd.DataFrame(rows)
rob = pd.read_csv(OUT / "divergencia_robusteces.csv").set_index("variante").meses_agregado_cambia_signo
for k in ("principal", "sin_e01", "sin_e02", "sin_e03", "sin_mayor_ventana"):
    assert int(R.set_index("variante").loc[k, "meses_agregado_cambia_signo"]) == int(rob[k]), k
print("paridad con divergencia_robusteces.csv: OK")
R.to_csv(OUT / "divergencia_exclusiones.csv", index=False)
with pd.option_context("display.width", 250, "display.max_colwidth", 120):
    print(R.drop(columns="originales").to_string(index=False))
