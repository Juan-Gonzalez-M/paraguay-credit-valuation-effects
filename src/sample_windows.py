# Headline numbers by sample window (2003-, 2005-, 1997-, 1997-2002).
# Run from the repository root after src/sign_changes.py: python3 src/sample_windows.py   (outputs in results/samples/)
import hashlib, os, numpy as np, pandas as pd
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(f'{_REPO}/results/samples', exist_ok=True); os.chdir(f'{_REPO}/results/samples')
F = f'{_REPO}/results/sign/serie_signo.csv'
print('SHA-256', F, hashlib.sha256(open(F,'rb').read()).hexdigest())
d = pd.read_csv(F); d = d[d.version == 'principal'].copy(); d['mes'] = pd.PeriodIndex(d.mes, freq='M')
d['dist2'] = np.sign(d.g_total) != np.sign(d.g_sin_val)
assert (d.dist2 == d.distinto.astype(bool)).all() if d.distinto.dtype != object else True
rows = []
for lab, a, b in [('a_2003', '2003-01', '2026-06'), ('b_2005', '2005-01', '2026-06'), ('c_1997', '1997-01', '2026-06'), ('d_1997_2002', '1997-01', '2002-12')]:
    W = d[(d.mes >= pd.Period(a, 'M')) & (d.mes <= pd.Period(b, 'M'))]
    v = W.VALUACION.abs(); k = int(W.dist2.sum())
    meses = ','.join(str(m) for m in W.mes[W.dist2]) if k <= 10 else f'{k} meses'
    rows.append(dict(ventana=lab, desde=a, hasta=b, n=len(W), med_abs=v.median(), p90_abs=v.quantile(.9), max_abs=v.max(),
                     n_signo=k, frac_signo=k/len(W), media_val=W.VALUACION.mean(), meses_signo=meses,
                     ceros=int(((W.g_total == 0) | (W.g_sin_val == 0)).sum())))
R = pd.DataFrame(rows); R.to_csv('tapa_muestras.csv', index=False)
pd.set_option('display.width', 250); print(R.drop(columns='meses_signo').round(4).to_string(index=False))
for r in rows: print(r['ventana'], r['meses_signo'])
