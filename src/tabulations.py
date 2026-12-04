# Tabulations T1-T6 of the paper for 2003 onwards. Accounting and descriptive: no inference, no random numbers.
# Overlapping year-on-year months.
# Run from the repository root after src/sign_changes.py, src/conventions.py and src/banks/:
#   python3 src/tabulations.py                     outputs in results/tabulations/
#   python3 src/tabulations.py --banks-proforma    same tables with the bank system aggregated pro forma for mergers
#                                                  (only T1 uses the bank files), outputs in results/tabulations/proforma/
import hashlib, os, sys, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER, SIG, BAN = f'{ROOT}/data/derived', f'{ROOT}/results/sign', f'{ROOT}/results/banks'
PF = '--banks-proforma' in sys.argv[1:]
_OUT = f'{ROOT}/results/tabulations' + ('/proforma' if PF else '')
os.makedirs(_OUT, exist_ok=True); os.chdir(_OUT)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 200)
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
FILES = dict(c24a=f'{DER}/bcp_credit_banks_fin_private.csv', cpi=f'{DER}/bcp_cpi.csv', serie_signo=f'{SIG}/serie_signo.csv',
             serie_me_sola=f'{SIG}/serie_me_sola.csv', bancos_sys=f'{BAN}/valuacion_sistema_p1' + ('_proforma' if PF else '') + '.csv',
             bancos_div=f'{BAN}/divergencia_signo' + ('_proforma' if PF else '') + '.csv',
             tapa_agregado=f'{ROOT}/results/conventions/tapa_agregado.csv')
print('SHA-256 de insumos:')
for k, p in FILES.items(): print(f'  {k}: {sha(p)}  {p}')

def rd(f):
    d = pd.read_csv(f); d['ym'] = pd.PeriodIndex(pd.to_datetime(d['date']), freq='M'); return d.drop(columns='date').set_index('ym')
cr = rd(FILES['c24a']); cr = cr[cr.index >= pd.Period('1996-01', 'M')]; cpi = rd(FILES['cpi'])
idx = pd.period_range('1996-01', str(cr.index.max()), freq='M')
D = pd.DataFrame(index=idx)
D['M'] = cr['credit_mn']; D['F'] = cr['credit_me_usd']; D['e'] = cr['fx']; D['C'] = cr['credit_total']; D['MEPYG'] = cr['credit_me_pyg']; D['P'] = cpi['cpi']
assert D.notna().all().all()

# ---- literal copy of descomp() from src/conventions.py (not imported: that would run the whole module)
def descomp(M, F, e, C, P, h=12):
    L = lambda s: s.shift(h)
    M0, F0, e0, C0, P0 = L(M), L(F), L(e), L(C), L(P)
    T = pd.DataFrame(index=M.index)
    T['C0'] = C0
    T['MN'] = 100 * (M - M0) / C0
    T['PRECIOS'] = 100 * (P0 / P - 1) * C / C0
    T['g_real'] = 100 * ((C / P) / (C0 / P0) - 1)
    T['g_nom'] = 100 * (C - C0) / C0
    dF, de = F - F0, e - e0
    T['q_S'] = 100 * 0.5 * (e0 + e) * dF / C0; T['v_S'] = 100 * 0.5 * (F0 + F) * de / C0
    T['q_A'] = 100 * e0 * dF / C0;               T['v_A'] = 100 * F * de / C0
    T['q_B'] = 100 * e * dF / C0;                T['v_B'] = 100 * F0 * de / C0
    T['x'] = 100 * dF * de / C0
    dFm, dem = F.diff(), e.diff(); Fb, eb = 0.5 * (F + F.shift(1)), 0.5 * (e + e.shift(1))
    roll = lambda s: s.rolling(h, min_periods=h).sum()
    T['q_cS'] = 100 * roll(eb * dFm) / C0;          T['v_cS'] = 100 * roll(Fb * dem) / C0
    T['q_cA'] = 100 * roll(e.shift(1) * dFm) / C0;  T['v_cA'] = 100 * roll(F * dem) / C0
    T['x_c'] = 100 * roll(dFm * dem) / C0
    T['PRECIOS_puro'] = 100 * (P0 / P - 1); T['x_precio'] = T['PRECIOS'] - T['PRECIOS_puro']
    return T

T = descomp(D.M, D.F, D.e, D.C, D.P)
T['de'] = 100 * (D.e / D.e.shift(12) - 1)
T['v_defl'] = T.v_S * D.P.shift(12) / D.P
Cfx = D.M + D.e.shift(12) * D.F
T['v_fx'] = T.g_real - 100 * ((Cfx / D.P) / (D.C.shift(12) / D.P.shift(12)) - 1)   # g - g_fx
T['g_USD'] = 100 * (D.F / D.F.shift(12) - 1); T['g_PYG'] = 100 * (D.MEPYG / D.MEPYG.shift(12) - 1)
T = T.loc['1997-01':'2026-06']
g = T.g_real
def flips(v): return np.sign(g) != np.sign(g - v)

# ================= paridad
ss = pd.read_csv(FILES['serie_signo']); ss = ss[ss.version == 'principal']; ss['mes'] = pd.PeriodIndex(ss.mes, freq='M'); ss = ss.set_index('mes')
p1 = (ss.VALUACION - T.v_S.reindex(ss.index)).abs().max(); p2 = (ss.g_total - g.reindex(ss.index)).abs().max()
print(f'\nParidad serie_signo: max|v_S - VALUACION| {p1:.2e}; max|g - g_total| {p2:.2e}; n {len(ss)}')
assert p1 < 1e-10 and p2 < 1e-10
print('Identidad v_fx = (P0/P)·v_A: max abs %.2e' % (T.v_fx - T.v_A * D.P.shift(12).loc[T.index] / D.P.loc[T.index]).abs().max())
W = {'2003-': ('2003-01', '2026-06'), '2005-': ('2005-01', '2026-06'), '1997-': ('1997-01', '2026-06')}
def win(a, b): return T.loc[a:b]
TAPA_ESP = {'2003-': (2.78, 8.91, 6, 282), '2005-': (2.70, 8.78, 5, 258), '1997-': (3.20, 10.61, 31, 354)}
ok = True
for k, (a, b) in W.items():
    X = win(a, b); v = X.v_S.abs(); n = int(flips(X.v_S).loc[X.index].sum())
    m, p, nn, N = TAPA_ESP[k]
    c = abs(round(v.median(), 2) - m) < 0.005 and abs(round(v.quantile(.9), 2) - p) < 0.005 and n == nn and len(X) == N
    ok &= c
    print(f'Paridad tapa {k}: mediana {v.median():.4f} p90 {v.quantile(.9):.4f} signo {n} de {len(X)} -> {"OK" if c else "FALLA"}')
if not ok: sys.exit('PARIDAD DE TAPA FALLA: se para.')
me = pd.read_csv(FILES['serie_me_sola']); me['mes'] = pd.PeriodIndex(me.mes, freq='M'); me = me.set_index('mes')
print('Paridad serie_me_sola: max|dif| g_USD %.2e g_PYG %.2e' % ((me.g_USD - T.g_USD.reindex(me.index)).abs().max(), (me.g_PYG - T.g_PYG.reindex(me.index)).abs().max()))
X = win('1997-01', '2026-06'); n97 = int((np.sign(X.g_USD) != np.sign(X.g_PYG)).sum()); print(f'Paridad USD vs PYG 1997-: {n97} de {len(X)} (esperado 73 de 354)')
assert n97 == 73 and len(X) == 354
TA = pd.read_csv(FILES['tapa_agregado']).set_index('convencion'); X = win('1997-01', '2026-06')
for c in ['S', 'A', 'B', 'cS', 'cA']:
    v = X[f'v_{c}'].abs(); d = abs(v.median() - TA.loc[c, 'med_abs_val']) + abs(v.quantile(.9) - TA.loc[c, 'p90_abs_val'])
    assert d < 1e-10 and int(flips(X[f'v_{c}']).loc[X.index].sum()) == TA.loc[c, 'n_signo_distinto_real'], c
print('Paridad tapa_agregado.csv (1997-, S/A/B/cS/cA): OK')
print('Ceros en g o g - v_S (1997-):', int(((X.g_real == 0) | (X.g_real - X.v_S == 0)).sum()))

# ================= T1
rows = []
for k in ['2003-', '2005-']:
    X = win(*W[k]); v = X.v_S; r = (g - v).loc[X.index]; n = len(X)
    for crit, m in [('|v|>=2', v.abs() >= 2), ('|v|>=5', v.abs() >= 5), ('|v|>|g-v|', v.abs() > r.abs()), ('signo distinto', flips(v).loc[X.index])]:
        rows.append(dict(serie='C24a', ventana=k, criterio=crit, n=n, meses=int(m.sum()), pct=100 * m.mean()))
B = pd.read_csv(FILES['bancos_sys']); B['t'] = pd.PeriodIndex(B.t, freq='M'); B = B.set_index('t')
dv = pd.read_csv(FILES['bancos_div']); dv['t'] = pd.PeriodIndex(dv.t, freq='M'); dv = dv.set_index('t')
B['flip'] = np.sign(B.g_real) != np.sign(B.g_real - B.v_S)
assert (B.flip == dv.agregado_cambia_signo.reindex(B.index)).all()
com = B.index.intersection(T.index); Xc = T.loc[com]; Bc = B.loc[com]
print(f'\nMeses comunes C24a ∩ bancos: {len(com)} ({com.min()}..{com.max()})')
def crits(gg, vv): return {'|v|>=2': vv.abs() >= 2, '|v|>=5': vv.abs() >= 5, '|v|>|g-v|': vv.abs() > (gg - vv).abs(), 'signo distinto': np.sign(gg) != np.sign(gg - vv)}
cc, cb = crits(Xc.g_real, Xc.v_S), crits(Bc.g_real, Bc.v_S)
for crit in cc:
    a, b = cc[crit], cb[crit]
    rows.append(dict(serie='C24a', ventana='comun 2017-', criterio=crit, n=len(com), meses=int(a.sum()), pct=100 * a.mean()))
    rows.append(dict(serie='bancos', ventana='comun 2017-', criterio=crit, n=len(com), meses=int(b.sum()), pct=100 * b.mean(),
                     ambos=int((a & b).sum()), coinciden=int((a == b).sum()),
                     solo_c24a=','.join(str(m) for m in com[a & ~b]), solo_bancos=','.join(str(m) for m in com[b & ~a])))
T1 = pd.DataFrame(rows); T1.to_csv('T1_sin_umbral.csv', index=False); print('\nT1'); print(T1.round(2).to_string(index=False))
print('Corr v_S C24a vs bancos (comunes): %.4f; corr g_real: %.4f' % (Xc.v_S.corr(Bc.v_S), Xc.g_real.corr(Bc.g_real)))

# ================= T2
rows = []
for lab, a, b in [('2003-07', '2003-01', '2007-12'), ('2008-15', '2008-01', '2015-12'), ('2016-26', '2016-01', '2026-06'), ('2003- total', '2003-01', '2026-06')]:
    X = win(a, b); v = X.v_S.abs(); r = (X.g_real - X.v_S).abs(); keep = r >= 0.5
    rows.append(dict(subperiodo=lab, n=len(X), med_abs_v=v.median(), p90_abs_v=v.quantile(.9), med_ratio=(v[keep] / r[keep]).median(),
                     p90_ratio=(v[keep] / r[keep]).quantile(.9), excluidos_gv_lt_05=int((~keep).sum()), n_ratio_gt1=int((v[keep] / r[keep] > 1).sum()),
                     signo_distinto=int(flips(X.v_S).loc[X.index].sum()), med_abs_gv=r.median()))
T2 = pd.DataFrame(rows); T2.to_csv('T2_subperiodos.csv', index=False); print('\nT2'); print(T2.round(3).to_string(index=False))

# ================= T3
X = win('2003-01', '2026-06').copy(); X['tercil'] = pd.qcut(X.de, 3, labels=['T1 (aprecia/menor)', 'T2', 'T3 (deprecia/mayor)'])
qs = X.de.quantile([1 / 3, 2 / 3]); print('\nCortes de terciles de Δe (%%): %.3f, %.3f' % tuple(qs))
X['flip'] = flips(X.v_S).loc[X.index]
T3 = X.groupby('tercil', observed=True).agg(de_min=('de', 'min'), de_max=('de', 'max'), n=('v_S', 'size'), media_v=('v_S', 'mean'),
                                            mediana_v=('v_S', 'median'), mediana_abs_v=('v_S', lambda s: s.abs().median()), signo_distinto=('flip', 'sum'),
                                            meses_signo=('flip', lambda s: ','.join(str(m) for m in s.index[s.values])))
T3.to_csv('T3_terciles_de.csv'); print('T3'); print(T3.round(3).to_string())

# ================= T4
X = win('2003-01', '2026-06'); VAR = {'base': 'v_S', 'deflactada': 'v_defl', 'TC congelado': 'v_fx', 'orden A': 'v_A', 'orden B': 'v_B', 'encad. S': 'v_cS', 'encad. A': 'v_cA'}
base = flips(X.v_S).loc[X.index]; rows = []; FL = {}
for k, c in VAR.items():
    f = flips(X[c]).loc[X.index]; FL[k] = f
    rows.append(dict(variante=k, n_signo=int(f.sum()), en_comun_con_base=int((f & base).sum()), union_con_base=int((f | base).sum()),
                     meses=','.join(str(m) for m in X.index[f])))
T4a = pd.DataFrame(rows); T4a.to_csv('T4_variantes_signo.csv', index=False); print('\nT4 variantes (2003-)'); print(T4a.to_string(index=False))
SEIS = [pd.Period(m, 'M') for m in ['2004-09', '2005-06', '2006-12', '2016-06', '2017-06', '2022-04']]
assert set(SEIS) == set(X.index[base]), 'los 6 meses no coinciden con la base'
rows = []
for m in SEIS:
    r = dict(mes=str(m), g=X.g_real[m], g_menos_v=X.g_real[m] - X.v_S[m], v=X.v_S[m], de_pct=X.de[m])
    for k in VAR:
        if k != 'base': r[f'sobrevive_{k}'] = 'sí' if FL[k][m] else 'no'
    r['perimetro_bancos'] = ('cambia' if B.flip[m] else 'no cambia') + f' (g {B.g_real[m]:.2f}, g-v {B.g_real[m] - B.v_S[m]:.2f})' if m in B.index else 'sin datos'
    rows.append(r)
T4b = pd.DataFrame(rows); T4b.to_csv('T4_tabla3_seis_meses.csv', index=False); print('Tabla 3'); print(T4b.round(2).to_string(index=False))

# ================= T5
rows = []
for lab, a, b in [('2003- total', '2003-01', '2026-06'), ('2003-07', '2003-01', '2007-12'), ('2008-15', '2008-01', '2015-12'), ('2016-26', '2016-01', '2026-06'), ('2005-', '2005-01', '2026-06'), ('1997- (control)', '1997-01', '2026-06')]:
    Y = win(a, b); d = np.sign(Y.g_USD) != np.sign(Y.g_PYG)
    rows.append(dict(ventana=lab, n=len(Y), signo_distinto=int(d.sum()), pct=100 * d.mean(), med_abs_dif_pp=(Y.g_USD - Y.g_PYG).abs().median(),
                     p90_abs_dif_pp=(Y.g_USD - Y.g_PYG).abs().quantile(.9), meses=','.join(str(m) for m in Y.index[d]) if d.sum() <= 15 else f'{int(d.sum())} meses'))
T5 = pd.DataFrame(rows); T5.to_csv('T5_me_usd_pyg.csv', index=False); print('\nT5'); print(T5.round(2).to_string(index=False))
Y = win('2003-01', '2026-06'); d = np.sign(Y.g_USD) != np.sign(Y.g_PYG)
print('T5 meses 2003- con signo distinto:', ' '.join(str(m) for m in Y.index[d]))
Y[['g_USD', 'g_PYG', 'de']].to_csv('T5_serie_me_2003.csv')
print('2026-04: g_USD %.2f g_PYG %.2f Δe %.2f' % (Y.g_USD['2026-04'], Y.g_PYG['2026-04'], Y.de['2026-04']))

# ================= T6
rows = []
for k in ['2003-', '2005-']:
    X = win(*W[k])
    for c, lab in [('S', 'extremo simétrico (principal)'), ('A', 'extremo orden A'), ('B', 'extremo orden B'), ('cS', 'encadenada Shapley (04 v1.1.0)'), ('cA', 'encadenada orden A (04 v1.0.0)')]:
        v = X[f'v_{c}']
        rows.append(dict(ventana=k, convencion=c, etiqueta=lab, n=len(X), med_abs=v.abs().median(), p90_abs=v.abs().quantile(.9), max_abs=v.abs().max(),
                         signo_distinto=int(flips(v).loc[X.index].sum()), max_abs_dif_vs_S=(v - X.v_S).abs().max()))
T6 = pd.DataFrame(rows); T6.to_csv('T6_convenciones.csv', index=False); print('\nT6'); print(T6.round(3).to_string(index=False))
X = win('2003-01', '2026-06'); print('Cruzado |x| 2003- (pp): mediana %.3f p90 %.3f máx %.3f' % (X.x.abs().median(), X.x.abs().quantile(.9), X.x.abs().max()))
for f in sorted(os.listdir('.')):
    if f.endswith('.csv'): print('salida', f, sha(f))
