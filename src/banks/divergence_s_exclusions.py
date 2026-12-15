"""Months with S_t >= 0.5 leaving out one entity at a time.

Contemporaneous perimeter (valuacion_banco_p1.csv, ~excl_p1), cf = v. The entity is removed by lineage (pf), with its
later mergers consolidated. Does not modify the outputs of run_banks.py.
Run from the repository root after src/banks/run_banks.py: python3 src/banks/divergence_s_exclusions.py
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


def altos(D: pd.DataFrame) -> list[str]:
    return D.index[D.S >= 0.5].tolist()


D0 = an.divergencia(E)
ref = pd.read_csv(OUT / "divergencia_signo.csv", index_col=0)
ref.index = ref.index.astype(str)
orig = altos(D0)
assert orig == ref.index[ref.S >= 0.5].tolist(), "paridad de meses S>=0,5 con divergencia_signo.csv"
dif = float((D0.S - ref.S).abs().max())
assert dif < 1e-9, dif
print("paridad principal: meses S>=0,5", orig, "max |dif S|", dif)

# neutral labels by rank of first-window credit (neutral.py); divergencia_robusteces.csv lists ranks 1-3 as in run_banks.py
rob = pd.read_csv(OUT / "divergencia_robusteces.csv").set_index("variante")
bysize = [c for c in rob.index if c.startswith("sin_") and c != "sin_mayor_ventana"]
lab = rank_labels(E)
assert bysize == ["sin_e01", "sin_e02", "sin_e03"], bysize

rows = []
for b in ["principal"] + sorted(lab, key=lab.get):
    Y = E if b == "principal" else E[E.pf != b]
    nm = "principal" if b == "principal" else lab[b]
    D = an.divergencia(Y)
    f = altos(D)
    kept = [m for m in f if m in orig]
    rows.append({"variante": nm, "meses_S_ge_05": len(f),
                 "originales_conservados": len(kept), "originales": len(orig), "fechas": ";".join(f),
                 "fechas_nuevas": ";".join(m for m in f if m not in orig), "fechas_conservadas": ";".join(kept),
                 "S_max_original": max(float(D.S.get(m, float("nan"))) for m in orig)})
R = pd.DataFrame(rows)
Ri = R.set_index("variante")
for k in bysize:
    assert int(Ri.loc[k, "meses_S_ge_05"]) == int(rob.loc[k, "meses_S_ge_05"]), k
print("paridad con divergencia_robusteces.csv (", ", ".join(bysize), "): OK")
R.to_csv(OUT / "divergencia_s_exclusiones.csv", index=False)
loo = R[R.variante != "principal"]
print("leave-one-out: n", len(loo), "| meses S>=0,5 min-max", loo.meses_S_ge_05.min(), loo.meses_S_ge_05.max(),
      "| conservan los", len(orig), ":", int((loo.originales_conservados == len(orig)).sum()),
      "| no conservan ninguno:", loo.variante[loo.originales_conservados == 0].tolist())
with pd.option_context("display.width", 250, "display.max_colwidth", 80):
    print(R.drop(columns="originales").to_string(index=False))
