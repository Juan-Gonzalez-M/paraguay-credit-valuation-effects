# Valuation term with the exchange rate frozen at its 2003 level (summary and monthly series g, v, v_defl used by
# src/ratio_subperiods.py). Accounting only, no inference. M, F, e, C, P built as in src/sign_changes.py.
# Run from the repository root after src/sign_changes.py: python3 src/frozen_fx.py   (outputs in results/conventions/)
import hashlib, os, numpy as np, pandas as pd
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(f'{_REPO}/results/conventions', exist_ok=True); os.chdir(f'{_REPO}/results/conventions')
R = f'{_REPO}/data/derived/'
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
for f in ['bcp_credit_banks_fin_private.csv', 'bcp_cpi.csv']: print(f, sha(R + f))
def rd(f):
    d = pd.read_csv(R + f); d['ym'] = pd.PeriodIndex(pd.to_datetime(d['date']), freq='M'); return d.drop(columns='date').set_index('ym')
cr = rd('bcp_credit_banks_fin_private.csv'); cr = cr[cr.index >= pd.Period('1996-01', 'M')]
P = rd('bcp_cpi.csv')['cpi']
D = pd.DataFrame({'M': cr.credit_mn, 'F': cr.credit_me_usd, 'e': cr.fx, 'C': cr.credit_total, 'MEPYG': cr.credit_me_pyg}).join(P.rename('P'))
L = D.shift(12)
print('F*e vs credit_me_pyg, rel. max:', float(((D.F * D.e - D.MEPYG).abs() / D.MEPYG).max()))
g = 100 * ((D.C / D.P) / (L.C / L.P) - 1)
v = 100 * 0.5 * (L.F + D.F) * (D.e - L.e) / L.C
vA = 100 * D.F * (D.e - L.e) / L.C
gfx = 100 * (((D.M + L.e * D.F) / D.P) / (L.C / L.P) - 1)
# R1S-002: same identity on the foreign-currency portfolio alone (in guaranies = F*e)
gme = 100 * ((D.F * D.e / D.P) / (L.F * L.e / L.P) - 1)
vme = 100 * 0.5 * (L.F + D.F) * (D.e - L.e) / (L.F * L.e)
S = pd.DataFrame({'g': g, 'v': v, 'g_sin_val': g - v, 'g_fx': gfx, 'dif_fx_menos_neta': gfx - (g - v), 'g_menos_gfx': g - gfx,
                  'v_defl': v * L.P / D.P, 'g_me': gme, 'v_me': vme, 'g_me_sin_val': gme - vme})
S['rev_me'] = np.sign(S.g_me) != np.sign(S.g_me - S.v_me)
S = S.loc['2003-01':'2026-06']
assert S.drop(columns='rev_me').notna().all().all() and len(S) == 282
ss = pd.read_csv(f'{_REPO}/results/sign/serie_signo.csv'); ss = ss[ss.version == 'principal']; ss['mes'] = pd.PeriodIndex(ss.mes, freq='M'); ss = ss.set_index('mes').loc[S.index]
pg, pv = (S.g - ss.g_total).abs().max(), (S.v - ss.VALUACION).abs().max()
pid = (S.g_menos_gfx - (vA * L.P / D.P).loc[S.index]).abs().max()
print(f'paridad serie_signo: g {pg:.2e}  v {pv:.2e} | identidad g-gfx=(P0/P1)vA {pid:.2e}')
assert pg < 1e-9 and pv < 1e-9 and pid < 1e-9
a = S.dif_fx_menos_neta.abs()
late = S.loc['2016-01':]
res = {'n': len(S), 'g_2026_04': S.loc['2026-04', 'g'], 'g_sin_val_2026_04': S.loc['2026-04', 'g_sin_val'], 'g_fx_2026_04': S.loc['2026-04', 'g_fx'],
       'med_abs_dif_fx_neta': a.median(), 'max_abs_dif_fx_neta': a.max(), 'mes_max_abs_dif_fx_neta': str(a.idxmax()),
       'med_abs_g_menos_gfx': S.g_menos_gfx.abs().median(), 'p90_abs_g_menos_gfx': S.g_menos_gfx.abs().quantile(.9),
       'med_abs_v_defl': S.v_defl.abs().median(), 'p90_abs_v_defl': S.v_defl.abs().quantile(.9),
       'rev_me_2003': int(S.rev_me.sum()), 'n_2016': len(late), 'rev_me_2016': int(late.rev_me.sum())}
R_ = pd.Series(res); print(R_.to_string())
R_.rename('valor').rename_axis('cifra').to_csv('tc_congelado_2003_resumen.csv')
S.to_csv('tc_congelado_2003.csv')
print('meses rev_me:', ' '.join(map(str, S.index[S.rev_me])))
