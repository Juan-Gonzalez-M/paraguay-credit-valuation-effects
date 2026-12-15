# Sign-change exercise: year-on-year real credit growth g versus growth net of the exchange-rate valuation term
# (g - v), under a decision rule fixed before the results were read. Descriptive: no p-values, no ranking, no
# causal reading. Overlapping year-on-year months. M, F, e, C, P are built from data/derived (Cuadros 24a and 14).
# Run from the repository root: python3 src/sign_changes.py   (outputs in results/sign/)
import numpy as np, pandas as pd, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER = f'{ROOT}/data/derived'
OUT = f'{ROOT}/results/sign'
os.makedirs(OUT, exist_ok=True)
os.chdir(OUT)

# ---------------------------------------------------------------- data
def rd(f):
    d = pd.read_csv(f'{DER}/{f}'); d['ym'] = pd.PeriodIndex(pd.to_datetime(d['date']), freq='M'); return d.drop(columns='date').set_index('ym')
cr = rd('bcp_credit_banks_fin_private.csv')
cr = cr[cr.index >= pd.Period('1996-01', 'M')]          # monthly from 1996-01 (quarterly before)
cpi = rd('bcp_cpi.csv')
idx = pd.period_range('1996-01', str(cr.index.max()), freq='M')   # every published month of credit
D = pd.DataFrame(index=idx)
D['M'] = cr['credit_mn']; D['F'] = cr['credit_me_usd']; D['e'] = cr['fx']; D['C'] = cr['credit_total']; D['MEPYG'] = cr['credit_me_pyg']
D['P'] = cpi['cpi']
assert D.notna().all().all(), 'huecos en los datos'
print('Datos:', idx.min(), '->', idx.max(), 'N =', len(idx))

r0 = float(((D['C'] - (D['M'] + D['e'] * D['F'])).abs() / D['C']).max())
print('Cierre C = M + eF (rel. max):', r0)

# ---------------------------------------------------------------- accounting identity C = M + eF
def terminos(base_lag, fwd):
    """Base en t-base_lag, extremo en t+fwd. Principal: (12, 0). R-base de D1: (1, 12)."""
    L = lambda s: s.shift(base_lag); Fw = lambda s: s.shift(-fwd)
    C0, C1 = L(D['C']), Fw(D['C']); M0, M1 = L(D['M']), Fw(D['M']); F0, F1 = L(D['F']), Fw(D['F'])
    e0, e1 = L(D['e']), Fw(D['e']); P0, P1 = L(D['P']), Fw(D['P'])
    T = pd.DataFrame(index=D.index)
    T['MN'] = 100 * (M1 - M0) / C0
    T['VOL_ME'] = 100 * 0.5 * (e0 + e1) * (F1 - F0) / C0
    T['VALUACION'] = 100 * 0.5 * (F0 + F1) * (e1 - e0) / C0
    T['PRECIOS'] = 100 * (P0 / P1 - 1) * C1 / C0
    T['res_real'] = T[['MN', 'VOL_ME', 'VALUACION', 'PRECIOS']].sum(axis=1, min_count=4) - 100 * ((C1 / P1) / (C0 / P0) - 1)
    T['res_nom'] = T[['MN', 'VOL_ME', 'VALUACION']].sum(axis=1, min_count=3) - 100 * (C1 - C0) / C0
    T['dlog_e'] = 100 * (np.log(e1) - np.log(e0))
    return T

VERS = {}
Tp = terminos(12, 0); Tb = terminos(1, 12)
resid = max(Tp['res_real'].abs().max(), Tp['res_nom'].abs().max(), Tb['res_real'].abs().max(), Tb['res_nom'].abs().max())
print('Identidad: |residuo| max (pp) =', resid)
if not resid < 1e-8:
    print('LA IDENTIDAD NO CIERRA: se detiene'); sys.exit(1)

def armar(T, real, nombre, ventana):
    S = T[['MN', 'VOL_ME', 'VALUACION', 'PRECIOS', 'dlog_e']].copy()
    if not real: S['PRECIOS'] = np.nan
    comp = ['MN', 'VOL_ME', 'VALUACION'] + (['PRECIOS'] if real else [])
    S['g_total'] = S[comp].sum(axis=1, min_count=len(comp))
    S['g_sin_val'] = S['g_total'] - S['VALUACION']
    S = S.dropna(subset=['g_total', 'g_sin_val'])
    S['abs_val'] = (S['g_total'] - S['g_sin_val']).abs()
    S['distinto'] = np.sign(S['g_total']) != np.sign(S['g_sin_val'])
    S['version'] = nombre; S['ventana'] = ventana
    return S

VERS['principal'] = armar(Tp, True, 'principal', 'real; base t-12 -> t; indexada en t')
VERS['R-nom'] = armar(Tp, False, 'R-nom', 'nominal; base t-12 -> t; indexada en t')
VERS['R-base'] = armar(Tb, True, 'R-base', 'real; base t-1 -> t+12 (13 meses de calendario); indexada en el origen t')

# ---------------------------------------------------------------- statistics
EST, EPI = [], []
def add(v, est, val, det=''):
    EST.append(dict(version=v, estadistico=est, valor=val, detalle=det))

def episodios(S):
    d = S['distinto'].values; t = S.index; out = []
    i = 0
    while i < len(d):
        if d[i]:
            j = i
            while j + 1 < len(d) and d[j + 1] and (t[j + 1] - t[j]).n == 1: j += 1
            if j - i + 1 >= 3:
                seg = S.iloc[i:j + 1]
                sg = lambda x: '+' if (x > 0).all() else ('-' if (x < 0).all() else 'mixto')
                ini = t[i]
                out.append(dict(inicio=str(ini), fin=str(t[j]), largo=j - i + 1,
                                signo_g_total=sg(seg['g_total']), signo_g_sin_val=sg(seg['g_sin_val']),
                                valuacion_media_pp=seg['VALUACION'].mean(),
                                fuera_2008_2009=not (pd.Period('2008-01', 'M') <= ini <= pd.Period('2009-12', 'M'))))
            i = j + 1
        else:
            i += 1
    return out

COND = {}
for v, S in VERS.items():
    n = len(S); nd = int(S['distinto'].sum())
    nz = int(((S['g_total'] == 0) | (S['g_sin_val'] == 0)).sum())
    add(v, 'n_meses', n, f'{S.index.min()} a {S.index.max()}')
    add(v, 'i_prop_signo_distinto', nd / n, f'{nd} de {n} meses')
    add(v, 'i_n_ceros_exactos', nz, 'meses con g_total o g_sin_val exactamente 0')
    q = S['abs_val']
    add(v, 'ii_abs_val_mediana_pp', q.median()); add(v, 'ii_abs_val_p90_pp', q.quantile(0.9)); add(v, 'ii_abs_val_max_pp', q.max(), str(q.idxmax()))
    a = S['dlog_e'].abs()
    cuts = a.quantile([1 / 3, 2 / 3]).values
    S['tercil'] = pd.qcut(a, 3, labels=['T1', 'T2', 'T3'])
    for k, g in S.groupby('tercil', observed=True):
        rng = f'|dlog e| en [{g["dlog_e"].abs().min():.3f}, {g["dlog_e"].abs().max():.3f}]; cortes {cuts[0]:.3f}/{cuts[1]:.3f}'
        add(v, f'iii_{k}_n', len(g), rng)
        add(v, f'iii_{k}_prop_signo_distinto', g['distinto'].mean(), f'{int(g["distinto"].sum())} de {len(g)}')
        add(v, f'iii_{k}_abs_val_mediana_pp', g['abs_val'].median())
        add(v, f'iii_{k}_abs_val_p90_pp', g['abs_val'].quantile(0.9))
        add(v, f'iii_{k}_abs_val_max_pp', g['abs_val'].max())
    ep = episodios(S)
    for e in ep: EPI.append(dict(version=v, **e))
    nf = sum(e['fuera_2008_2009'] for e in ep)
    add(v, 'iv_n_episodios', len(ep)); add(v, 'iv_n_episodios_fuera_2008_2009', nf)
    COND[v] = dict(C1=nd / n >= 0.10, C2=q.quantile(0.9) >= 2.0, C3=(len(ep) >= 3 and nf >= 2),
                   v1=nd / n, v2=q.quantile(0.9), v3=(len(ep), nf))

# (v) foreign-currency portfolio alone, nominal, base t-12 -> t (illustrative; not part of the rule)
ME = pd.DataFrame(index=D.index)
ME['g_USD'] = 100 * (D['F'] / D['F'].shift(12) - 1)
ME['g_PYG'] = 100 * (D['MEPYG'] / D['MEPYG'].shift(12) - 1)
ME['dlog_e'] = 100 * np.log(D['e'] / D['e'].shift(12))
ME['var_e_pct'] = 100 * (D['e'] / D['e'].shift(12) - 1)
ME = ME.dropna()
dme = np.sign(ME['g_USD']) != np.sign(ME['g_PYG'])
add('ME_sola', 'v_prop_signo_distinto_USD_vs_PYG', dme.mean(), f'{int(dme.sum())} de {len(ME)} meses; ilustra, no decide')
ej = ME.loc[pd.Period('2026-04', 'M')]
add('ME_sola', 'v_2026-04_g_USD_pct', ej['g_USD'], 'esperado +21,8 (09_panel_certificado.md:61)')
add('ME_sola', 'v_2026-04_g_PYG_pct', ej['g_PYG'], 'esperado -8,8')
add('ME_sola', 'v_2026-04_var_TC_pct', ej['var_e_pct'], 'esperado ~ -25')

# ---------------------------------------------------------------- decision rule (as written)
P = COND['principal']; final = {}
for c in ['C1', 'C2', 'C3']:
    if P[c]:
        fr = [not COND[r][c] for r in ['R-nom', 'R-base']]
        final[c] = not all(fr)
        nota = 'falla en las dos robusteces -> no cumplida' if all(fr) else ('falla en una robustez (se informa)' if any(fr) else 'se sostiene en las dos')
    else:
        final[c] = False; nota = 'no se cumple en la principal'
    print(f'{c}: principal={P[c]} R-nom={COND["R-nom"][c]} R-base={COND["R-base"][c]} -> final={final[c]} ({nota})')
for v in COND: print(v, {k: COND[v][k] for k in ['v1', 'v2', 'v3']})
nc = sum(final.values())
resultado = 'Fuerte' if nc == 3 else ('Intermedio' if nc == 2 else 'Débil')
print('Condiciones cumplidas:', nc, '-> RESULTADO:', resultado)

# ---------------------------------------------------------------- salidas
pd.DataFrame(EST).to_csv('estadisticos_signo.csv', index=False)
pd.DataFrame(EPI).to_csv('episodios_signo.csv', index=False)
ser = pd.concat([S.drop(columns='tercil') for S in VERS.values()])
ser.index.name = 'mes'; ser.to_csv('serie_signo.csv')
ME.index.name = 'mes'; ME.to_csv('serie_me_sola.csv')
pd.DataFrame([dict(condicion=c, principal=P[c], R_nom=COND['R-nom'][c], R_base=COND['R-base'][c], final=final[c]) for c in final]
             + [dict(condicion='resultado', principal=resultado)]).to_csv('regla_signo.csv', index=False)
print('Episodios:'); print(pd.DataFrame(EPI).to_string())
print('Estadísticos:'); print(pd.DataFrame(EST).to_string())
print('Ejemplo 2026-04:', ej.round(2).to_dict())

# figura opcional
try:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    S = VERS['principal']; x = S.index.to_timestamp()
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.plot(x, S['g_total'], lw=1.1, label='g_total (real, t−12→t)')
    ax.plot(x, S['g_sin_val'], lw=1.1, label='g_sin_val (sin valuación)')
    for t, dd in zip(x, S['distinto']):
        if dd: ax.axvspan(t, t + pd.offsets.MonthEnd(1), color='0.75', lw=0)
    ax.axhline(0, color='k', lw=0.6); ax.set_ylabel('pp del saldo inicial'); ax.legend(frameon=False)
    ax.set_title('Crédito privado total: crecimiento real interanual con y sin valuación (sombreado: signo distinto)', fontsize=9)
    fig.tight_layout(); fig.savefig('figura_signo.png', dpi=150)
    print('figura_signo.png escrita')
except Exception as ex:
    print('Figura no generada:', ex)
