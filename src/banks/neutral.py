"""Neutral labels for single-entity removals.

Removals are labelled by rank of the entity's credit at the start of the panel (sin_e01 = largest in the pro forma
panel at 2016-01; entities absent then follow, ordered by the credit of their first eligible window), never by code,
so no output file states which code is the entity behind a single-entity result. The code-to-label map is used in
memory only and is not written to any output.
"""
from __future__ import annotations

import pandas as pd

from core import panel_crudo, panel_pf


def rank_labels(E: pd.DataFrame) -> dict[int, str]:
    """E: eligible bank-window panel (valuacion_banco_p1.csv without excl_p1). Returns {pf: 'sin_eNN'}."""
    W = panel_pf(panel_crudo(), "total")
    w0 = W[W.ym == "2016-01"].assign(C=lambda d: d.MN + d.ME).set_index("pf").C
    f = E.assign(_t0=E.t0.astype(str)).sort_values(["_t0", "pf"]).groupby("pf", as_index=False).first()
    f["w0"] = f.pf.map(w0).fillna(0.0)
    f = f.sort_values(["w0", "C0", "pf"], ascending=[False, False, True])
    return {int(b): f"sin_e{i + 1:02d}" for i, b in enumerate(f.pf)}
