"""Comparison with the IMF convention (Country Report 26/236: credit at the fixed 2016 average exchange rate): our
series net of valuation (g - v) versus the fixed-rate series C16.
Run from the repository root after src/sign_changes.py and src/audit_1996_2002.py: python3 src/imf_validation.py
Outputs (results/imf_validation/): fmi_validacion.csv (table) and fmi_serie.csv (monthly)."""
import hashlib, os, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(f'{ROOT}/results/imf_validation', exist_ok=True); os.chdir(f'{ROOT}/results/imf_validation')
INS = {'c24a': f'{ROOT}/data/derived/bcp_credit_banks_fin_private.csv', 'ipc': f'{ROOT}/data/derived/bcp_cpi.csv',
       'tc': f'{ROOT}/data/derived/bcp_fx_nominal.csv', 'signo': f'{ROOT}/results/sign/serie_signo.csv'}
for k, p in INS.items(): print('SHA-256', k, hashlib.sha256(open(p, 'rb').read()).hexdigest())
rd = lambda p: pd.read_csv(p).assign(ym=lambda d: d.date.str[:7]).set_index('ym')
cr, cpi, fx = rd(INS['c24a']), rd(INS['ipc']), rd(INS['tc'])
e16 = float(fx.loc['2016-01':'2016-12', 'pyg_usd'].mean()); print('e2016 =', round(e16, 4))
R16 = (cr.credit_mn + e16 * cr.credit_me_usd) / cpi.cpi.reindex(cr.index)
idx = pd.PeriodIndex(cr.index, freq='M'); R16.index = idx
g16 = 100 * (R16 / R16.shift(12, freq='M').reindex(idx) - 1)
s = pd.read_csv(INS['signo']); s = s[s.version == 'principal'].set_index('mes'); s.index = pd.PeriodIndex(s.index, freq='M')
D = pd.DataFrame({'C16': g16, 'g_menos_v': s.g_sin_val, 'g_tc_corriente': s.g_total}).loc['2017-01':'2026-06'].dropna()
ref = pd.read_csv(f'{ROOT}/results/audit/serie_fmi_2016er.csv', index_col=0); ref.index = pd.PeriodIndex(ref.index, freq='M')
print('paridad C16 vs auditoria.py: máx |dif| =', float((D.C16 - ref.C16_real_yoy.reindex(D.index)).abs().max()))
D.to_csv('fmi_serie.csv')
rows = []
for lab, a, b in [('2017-01..2026-06', '2017-01', '2026-06'), ('2017-01..2019-12', '2017-01', '2019-12'),
                  ('2020-01..2024-12', '2020-01', '2024-12'), ('2025-01..2026-06', '2025-01', '2026-06')]:
    W = D.loc[a:b]
    for comp in ('g_menos_v', 'g_tc_corriente'):
        dif = W.C16 - W[comp]
        rows.append(dict(periodo=lab, comparador=comp, n=len(W), corr=W.C16.corr(W[comp]), max_abs_dif=dif.abs().max(),
                         mes_max=str(dif.abs().idxmax()), mediana_abs_dif=dif.abs().median(), media_dif=dif.mean()))
T = pd.DataFrame(rows); T.to_csv('fmi_validacion.csv', index=False)
pd.set_option('display.width', 250); print(T.round(4).to_string())
