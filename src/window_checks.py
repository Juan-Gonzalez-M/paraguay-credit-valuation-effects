"""Checks before drafting: headline numbers from 2006 onwards, and a diagnostic of the exchange-rate concept
(end of month vs monthly average) in 2003-04.
Run from the repository root after src/sign_changes.py: python3 src/window_checks.py   (outputs in results/window_checks/)"""
import hashlib, os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(f'{ROOT}/results/window_checks', exist_ok=True); os.chdir(f'{ROOT}/results/window_checks')
F = f'{ROOT}/results/sign/serie_signo.csv'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
print('SHA-256 serie_signo', sha(F))
d = pd.read_csv(F); d = d[d.version == 'principal'].copy(); d['mes'] = pd.PeriodIndex(d.mes, freq='M'); d = d.set_index('mes')
d['dist'] = np.sign(d.g_total) != np.sign(d.g_sin_val)
P = lambda s: pd.Period(s, 'M')

def tapa(W, lab):
    v = W.VALUACION.abs(); k = int(W.dist.sum())
    return dict(caso=lab, desde=str(W.index.min()), hasta=str(W.index.max()), n=len(W), med_abs=v.median(), p90_abs=v.quantile(.9),
                n_signo=k, meses_signo=','.join(str(m) for m in W.index[W.dist]))

base = d.loc[P('2003-01'):P('2026-06')]
rows = [tapa(base, 'T1 2003- (control)'), tapa(d.loc[P('2005-01'):P('2026-06')], 'T1 2005- (control/fila adicional)'),
        tapa(d.loc[P('2006-01'):P('2026-06')], 'T1 2006- (robustez principal)')]
# T5a
rows.append(tapa(base[base.index >= P('2004-01')], 'T5a 2003- sin 2003-01..12 (base t-12 en 2002)'))
rows.append(tapa(base[(base.index < P('2003-01')) | (base.index > P('2003-04'))], 'T5a 2003- sin 2003-01..04 (literal compuerta)'))
# T5b: literal jumps 2003-2026
SM = ['2003-05', '2004-10', '2004-11', '2005-10', '2005-11', '2007-06', '2007-08', '2007-10', '2007-11', '2008-01', '2008-02', '2008-09']
SF = ['2003-05', '2007-09', '2008-03']
J = sorted({P(x) for x in SM + SF}); print('saltos: series-mes', len(SM) + len(SF), '| meses distintos', len(J))
for lab, K in (('[m, m+12] (regla P3 A5)', 13), ('[m, m+11] (ventanas que contienen el cambio)', 12)):
    ex = {m + k for m in J for k in range(K)}
    rows.append(tapa(base[~base.index.isin(list(ex))], f'T5b 2003- sin ventanas de saltos {lab}'))
R = pd.DataFrame(rows); R.to_csv('r1_agregado.csv', index=False)
pd.set_option('display.width', 250); print(R.round(4).to_string())

# T4: exchange-rate concept 2003-04
cr = pd.read_csv(f'{ROOT}/data/derived/bcp_credit_banks_fin_private.csv'); cr['ym'] = pd.PeriodIndex(cr.date.str[:7], freq='M'); cr = cr.set_index('ym')
fx = pd.read_csv(f'{ROOT}/data/derived/bcp_fx_nominal.csv'); fx['ym'] = pd.PeriodIndex(fx.date.str[:7], freq='M'); fx = fx.set_index('ym')
X = pd.DataFrame({'e': cr.fx, 'avg': fx.pyg_usd_ext}).dropna(); X['nxt'] = X.avg.shift(-1); X['mid'] = 0.5 * (X.avg + X.nxt)
out = []
for lab, a, b in [('1996-2002 (control)', '1996-01', '2002-12'), ('2003-2004', '2003-01', '2004-12'), ('2003', '2003-01', '2003-12'),
                  ('2004', '2004-01', '2004-12'), ('2005-2026 (control)', '2005-01', '2026-06')]:
    s = X.loc[P(a):P(b)].dropna()
    md = lambda c: 100 * (s.e / s[c] - 1).abs().median()
    out.append(dict(periodo=lab, n=len(s), med_e_prom=md('avg'), med_e_proxycierre=md('mid'), med_e_promt1=md('nxt'),
                    frac_mas_cerca_prom_t1=float(((s.e - s.nxt).abs() < (s.e - s.avg).abs()).mean()),
                    enteros=int((cr.fx.loc[P(a):P(b)] == cr.fx.loc[P(a):P(b)].round()).sum()),
                    mult100=int((cr.fx.loc[P(a):P(b)] % 100 == 0).sum())))
T = pd.DataFrame(out); T.to_csv('r1_tc_concepto.csv', index=False); print(T.round(3).to_string())
print('nota: avg = pyg_usd_ext (C60a promedio; 1996 índice C60b reescalado), igual que auditoria.py A3')
