"""Divergence episode under the joint condition of the paper's data section (S_t >= 0.5 and the panel aggregate keeps
its sign), removing one entity at a time.

Inputs already computed: divergencia_s_exclusiones.csv (months with S >= 0.5 per removal) and
divergencia_exclusiones.csv (months in which the aggregate changes sign per removal). Recomputes nothing of the panel.
Run from the repository root after src/banks/divergence_exclusions.py and src/banks/divergence_s_exclusions.py:
  python3 src/banks/divergence_joint.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import OUT  # noqa: E402

EP = ["2026-04", "2026-05", "2026-06"]
S = pd.read_csv(OUT / "divergencia_s_exclusiones.csv").fillna("").set_index("variante")
A = pd.read_csv(OUT / "divergencia_exclusiones.csv").fillna("").set_index("variante")
sp = lambda x: set(x.split(";")) - {""}
assert sorted(sp(S.at["principal", "fechas"])) == EP, "episodio principal"
assert not (sp(A.at["principal", "fechas"]) & set(EP)), "el agregado completo conserva el signo en el episodio"
rows = []
for k in S.index:
    if k not in A.index:
        continue
    s, a = sp(S.at[k, "fechas"]), sp(A.at[k, "fechas"])
    rev = [m for m in EP if m in a]
    rows.append(dict(variante=k, s_ge_05_en_episodio=sum(m in s for m in EP), agregado_revierte_en_episodio=len(rev),
                     meses_revierte=";".join(rev), conjunta_3_meses=all(m in s and m not in a for m in EP)))
R = pd.DataFrame(rows)
L = R[R.variante != "principal"]
assert len(L) == 20, len(L)
R.to_csv(OUT / "divergencia_conjunta.csv", index=False)
print(R.to_string(index=False))
print("LOO n", len(L), "| S>=0,5 en los 3:", int((L.s_ge_05_en_episodio == 3).sum()),
      "| conjunta en los 3:", int(L.conjunta_3_meses.sum()),
      "| agregado revierte en algún mes:", int((L.agregado_revierte_en_episodio > 0).sum()),
      "| en los 3:", int((L.agregado_revierte_en_episodio == 3).sum()))
