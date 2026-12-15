# Single convention for the decomposition of real credit growth into the valuation term and the rest, applied to
# the aggregate (Cuadro 24a, banks and finance companies, private sector; BCP CPI), with the residual of every
# identity reported. Accounting only: no inference, no random numbers. Inputs as in src/sign_changes.py.
# Run from the repository root after src/sign_changes.py: python3 src/conventions.py   (outputs in results/conventions/)
import numpy as np, pandas as pd, os, hashlib, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER = f'{ROOT}/data/derived'
SIG = f'{ROOT}/results/sign'
OUT = f'{ROOT}/results/conventions'
os.makedirs(OUT, exist_ok=True)
os.chdir(OUT)
pd.set_option('display.width', 220); pd.set_option('display.max_columns', 40)

def sha(p):
    h = hashlib.sha256(); h.update(open(p, 'rb').read()); return h.hexdigest()

FILES = {k: v for k, v in {
    'c24a': f'{DER}/bcp_credit_banks_fin_private.csv', 'cpi': f'{DER}/bcp_cpi.csv',
    'serie_signo': f'{SIG}/serie_signo.csv'}.items()}
print('SHA-256 de insumos:')
for k, p in FILES.items(): print(f'  {k}: {sha(p)}  {p}')

RES = []   # table of residuals
def res(nivel, identidad, convencion, r, n, unidad):
    RES.append(dict(nivel=nivel, identidad=identidad, convencion=convencion, residuo_max_abs=float(r), n=int(n), unidad=unidad))

# =============================================================== 1. AGREGADO (C24a)
def rd(f):
    d = pd.read_csv(f); d['ym'] = pd.PeriodIndex(pd.to_datetime(d['date']), freq='M'); return d.drop(columns='date').set_index('ym')
cr = rd(FILES['c24a']); cr = cr[cr.index >= pd.Period('1996-01', 'M')]
cpi = rd(FILES['cpi'])
idx = pd.period_range('1996-01', str(cr.index.max()), freq='M')
D = pd.DataFrame(index=idx)
D['M'] = cr['credit_mn']; D['F'] = cr['credit_me_usd']; D['e'] = cr['fx']; D['C'] = cr['credit_total']; D['P'] = cpi['cpi']
assert D.notna().all().all()

def descomp(M, F, e, C, P, h=12):
    """Every convention over the window (t-h, t], in percentage points of C_{t-h}. Returns a DataFrame."""
    L = lambda s: s.shift(h)
    M0, F0, e0, C0, P0 = L(M), L(F), L(e), L(C), L(P)
    T = pd.DataFrame(index=M.index)
    T['C0'] = C0
    T['MN'] = 100 * (M - M0) / C0
    T['PRECIOS'] = 100 * (P0 / P - 1) * C / C0
    T['g_real'] = 100 * ((C / P) / (C0 / P0) - 1)
    T['g_nom'] = 100 * (C - C0) / C0
    dF, de = F - F0, e - e0
    # extremo a extremo (base t-h)
    T['q_S'] = 100 * 0.5 * (e0 + e) * dF / C0; T['v_S'] = 100 * 0.5 * (F0 + F) * de / C0       # propuesta (= signo.py)
    T['q_A'] = 100 * e0 * dF / C0;               T['v_A'] = 100 * F * de / C0                  # orden A (04 publicado)
    T['q_B'] = 100 * e * dF / C0;                T['v_B'] = 100 * F0 * de / C0                 # orden B
    T['x'] = 100 * dF * de / C0                                                                 # cross term
    # monthly chained (as in the banking-dollarization package): sum of h monthly changes, each normalised by C_{t-h}
    dFm, dem = F.diff(), e.diff(); Fb, eb = 0.5 * (F + F.shift(1)), 0.5 * (e + e.shift(1))
    roll = lambda s: s.rolling(h, min_periods=h).sum()
    T['q_cS'] = 100 * roll(eb * dFm) / C0;          T['v_cS'] = 100 * roll(Fb * dem) / C0
    T['q_cA'] = 100 * roll(e.shift(1) * dFm) / C0;  T['v_cA'] = 100 * roll(F * dem) / C0
    T['x_c'] = 100 * roll(dFm * dem) / C0
    # nominal x price cross term inside PRECIOS: PRECIOS = (P0/P-1) + (P0/P-1)*g_nom/100
    T['PRECIOS_puro'] = 100 * (P0 / P - 1); T['x_precio'] = T['PRECIOS'] - T['PRECIOS_puro']
    return T

TA = descomp(D['M'], D['F'], D['e'], D['C'], D['P'])
ok = TA.dropna()
for c in ['S', 'A', 'B', 'cS', 'cA']:
    rn = (ok['MN'] + ok[f'q_{c}'] + ok[f'v_{c}'] - ok['g_nom']).abs().max()
    rr = (ok['MN'] + ok[f'q_{c}'] + ok[f'v_{c}'] + ok['PRECIOS'] - ok['g_real']).abs().max()
    res('agregado C24a', 'nominal: g_nom = MN + q + v', c, rn, len(ok), 'pp')
    res('agregado C24a', 'real: g_real = MN + q + v + PRECIOS', c, rr, len(ok), 'pp')
res('agregado C24a', 'v_A - v_B = x (extremo)', 'A/B', (ok.v_A - ok.v_B - ok.x).abs().max(), len(ok), 'pp')
res('agregado C24a', 'v_S = (v_A+v_B)/2 (extremo)', 'S', (ok.v_S - 0.5 * (ok.v_A + ok.v_B)).abs().max(), len(ok), 'pp')
res('agregado C24a', 'C = M + eF (relativo)', 'datos', ((D.C - D.M - D.e * D.F).abs() / D.C).max(), len(D), 'fracción')

# parity with sign_changes.py
ss = pd.read_csv(FILES['serie_signo']); ss = ss[ss.version == 'principal']; ss['mes'] = pd.PeriodIndex(ss.mes, freq='M'); ss = ss.set_index('mes')
par = (ss['VALUACION'] - TA.loc[ss.index, 'v_S']).abs().max()
res('agregado C24a', 'v_S propuesta == VALUACION de signo.py (principal)', 'S', par, len(ss), 'pp')

# headline numbers by convention (main sign window: 1997-01..2026-06)
W = ok.loc[ss.index]
TAPA = []
for c, lab in [('S', 'extremo t-12 simétrico (propuesta = signo.py)'), ('A', 'extremo t-12 orden A'), ('B', 'extremo t-12 orden B'),
               ('cS', 'encadenado mensual simétrico (04 Shapley)'), ('cA', 'encadenado mensual orden A (04 publicado)')]:
    v = W[f'v_{c}']; gt = W['g_real']; gs = gt - v
    dist = int((np.sign(gt) != np.sign(gs)).sum())
    gsn = W['g_nom'] - v; distn = int((np.sign(W['g_nom']) != np.sign(gsn)).sum())
    TAPA.append(dict(convencion=c, etiqueta=lab, n=len(W), med_abs_val=v.abs().median(), p90_abs_val=v.abs().quantile(0.9),
                     max_abs_val=v.abs().max(), n_signo_distinto_real=dist, n_signo_distinto_nom=distn,
                     max_abs_dif_vs_S=(v - W['v_S']).abs().max(), corr_vs_S=v.corr(W['v_S'])))
TAPA = pd.DataFrame(TAPA)
print('\nNúmeros de tapa (agregado C24a, 1997-01..2026-06):'); print(TAPA.round(3).to_string())
print('Término cruzado extremo |x| (pp): mediana %.3f p90 %.3f máx %.3f' % (W.x.abs().median(), W.x.abs().quantile(.9), W.x.abs().max()))
print('Cruzado nominal x precios dentro de PRECIOS |x_precio| (pp): mediana %.3f p90 %.3f máx %.3f (%s)' %
      (W.x_precio.abs().median(), W.x_precio.abs().quantile(.9), W.x_precio.abs().max(), W.x_precio.abs().idxmax()))
TAPA.to_csv('tapa_agregado.csv', index=False)
