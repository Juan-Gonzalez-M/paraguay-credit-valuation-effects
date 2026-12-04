# Audit of 1996-2002 (provenance of the annex cells, level jumps, sensitivity of the sign rule) and the series at
# the fixed 2016 exchange rate used for the comparison with the IMF (Country Report 26/236). Descriptive. Reuses the
# construction of M, F, e, C, P in src/sign_changes.py by executing its code up to the statistics (its outputs are
# not written). The paper uses the run with the two explained jumps:
#   python3 src/audit_1996_2002.py --explicados=1997-07,2002-06   (from the repository root; outputs in results/audit/)
import hashlib, os, sys, io, contextlib
import numpy as np, pandas as pd, openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER = f'{ROOT}/data/derived'; MAN = f'{ROOT}/data/raw'
OUT = f'{ROOT}/results/audit'
os.makedirs(OUT, exist_ok=True)
SIGNO = f'{ROOT}/src/sign_changes.py'
ANEXO = f'{MAN}/Anexo_Estadístico_del_Informe_Económico_13_08_2026.xlsx'
pd.set_option('display.width', 200)

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

print('== Insumos (SHA-256)')
for p in [ANEXO, f'{DER}/bcp_credit_banks_fin_private.csv', f'{DER}/bcp_cpi.csv', f'{DER}/bcp_fx_nominal.csv',
          f'{DER}/nsdp_fx.csv', f'{DER}/vintage.csv', SIGNO, f'{ROOT}/src/build_inputs.py']:
    print(sha(p), os.path.relpath(p, ROOT))

# ------------------------------------------------------------- construction of src/sign_changes.py (literal reuse)
src = open(SIGNO, encoding='utf-8').read()
cut = src.index('COND = {}')
ns = {'__file__': SIGNO}
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(compile(src[:cut], SIGNO, 'exec'), ns)
os.chdir(OUT)
print('== signo.py ejecutado hasta "COND = {}":'); print(buf.getvalue().strip())
D = ns['D']; VERS = ns['VERS']; episodios = ns['episodios']

# ------------------------------------------------------------- A1 provenance (Annex cells)
print('\n== A1 Procedencia: Anexo hoja "CUADRO 24a" (col B=M, D=ME PYG, E=F, G=e, H=C) y "CUADRO 14" col N=P')
wb = openpyxl.load_workbook(ANEXO, read_only=True)  # formulas visible (not data_only)
rows = list(wb['CUADRO 24a'].iter_rows(min_row=11, values_only=True))
tipo = []
for r in rows:
    if r[0] is None or str(r[0]).startswith(('Fuente', '1/')): continue
    d = pd.Period(r[0], 'M') if hasattr(r[0], 'year') else None
    tipo.append(dict(fila=r[0], F_formula=isinstance(r[4], str) and r[4].startswith('='),
                     H_formula=isinstance(r[7], str) and r[7].startswith('='), e=r[6]))
T = pd.DataFrame(tipo)
sw = T.index[T['F_formula']]
print(f'Filas de datos: {len(T)}; F como número cargado: {int((~T.F_formula).sum())}; F como fórmula =D/G: {int(T.F_formula.sum())}; '
      f'primera fila con F fórmula: {T.loc[sw[0], "fila"] if len(sw) else "ninguna"}; H siempre =B+D: {bool(T.H_formula.all())}')
cr_all = pd.read_csv(f'{DER}/bcp_credit_banks_fin_private.csv', parse_dates=['date'])
cr_all['ym'] = cr_all.date.dt.to_period('M'); cr_all = cr_all.set_index('ym')
gap = cr_all.index.to_series().diff().apply(lambda x: x.n if pd.notna(x) else np.nan)
print('Frecuencia: meses con salto >1 desde el anterior:', [str(i) for i in gap.index[gap > 1]], '-> 1995 trimestral (mar/jun/sep/dic); mensual desde 1996-01')
e = cr_all['fx']
for a, b in [('1996', '1998'), ('1999', '2002'), ('2003', '2026')]:
    s = e[a:b]; print(f'fx {a}-{b}: n={len(s)}, enteros={int((s == s.round()).sum())}, múltiplos de 100={int((s % 100 == 0).sum())}, '
                     f'múltiplos de 10={int((s % 10 == 0).sum())}')
P = D['P']
print('IPC (Cuadro 14 col 14, base dic-2017=100): mensual sin huecos 1996-01..', D.index.max(), ':', bool(P.notna().all()))

# ------------------------------------------------------------- A2 cierre contable
print('\n== A2 Cierre |C - (M + eF)|/C, máx por año')
rel = ((D['C'] - (D['M'] + D['e'] * D['F'])).abs() / D['C'])
rel2 = ((D['C'] - (D['M'] + D['MEPYG'])).abs() / D['C'])
ya = rel.groupby(rel.index.year).max()
print(ya.map(lambda x: f'{x:.2e}').to_string())
print(f'1996–2002 máx: {rel[:"2002-12"].max():.3e}; 2003–2026 máx: {rel["2003-01":].max():.3e}; C=M+MEPYG máx: {rel2.max():.3e}')
A2 = dict(pre=rel[:'2002-12'].max(), post=rel['2003-01':].max())

# ------------------------------------------------------------- A3 TC: cierre o promedio
print('\n== A3 TC de C24a (col G) frente a promedio y cierre')
fx = pd.read_csv(f'{DER}/bcp_fx_nominal.csv', parse_dates=['date']); fx['ym'] = fx.date.dt.to_period('M'); fx = fx.set_index('ym')
ns_ = pd.read_csv(f'{DER}/nsdp_fx.csv', parse_dates=['date']); ns_['ym'] = ns_.date.dt.to_period('M'); ns_ = ns_.set_index('ym')
avg = fx['pyg_usd_ext']  # 60a monthly average from 1997-01; 1996 from the rescaled 60b exchange-rate index
X = pd.DataFrame({'e': D['e'], 'avg': avg, 'avg_next': avg.shift(-1)}).dropna()
X['mid'] = 0.5 * (X['avg'] + X['avg_next'])  # proxy de fin de mes (VARIANTE: no hay cierre en disco antes de 2005)
X = X.join(ns_[['pyg_usd_avg', 'pyg_usd_eop']])
md = lambda a, b, s: float((100 * (X.loc[s, a] / X.loc[s, b] - 1)).abs().median())
A3 = {}
for lab, s in [('1996-2002', slice('1996-01', '2002-12')), ('1996-1998', slice('1996-01', '1998-12')),
               ('1999-2002', slice('1999-01', '2002-12')), ('2005-2026', slice('2005-01', '2026-06'))]:
    out = f'{lab}: mediana |e/prom-1| = {md("e","avg",s):.3f}%; |e/proxy_cierre-1| = {md("e","mid",s):.3f}%; |e/prom(t+1)-1| = {md("e","avg_next",s):.3f}%'
    if lab == '2005-2026':
        out += f'; NSDP cierre {md("e","pyg_usd_eop",s):.3f}%; NSDP promedio {md("e","pyg_usd_avg",s):.3f}%; proxy vs NSDP cierre {md("mid","pyg_usd_eop",s):.3f}%'
    print(out); A3[lab] = (md('e', 'avg', s), md('e', 'mid', s))
# signal: is e at t closer to avg(t) or to avg(t+1)?
for lab, s in [('1996-2002', slice('1996-01', '2002-12')), ('2005-2026', slice('2005-01', '2026-06'))]:
    Z = X.loc[s]; c = (np.abs(np.log(Z.e / Z.avg_next)) < np.abs(np.log(Z.e / Z.avg))).mean()
    print(f'{lab}: fracción de meses con e más cerca de prom(t+1) que de prom(t): {c:.2f}')

# ------------------------------------------------------------- A4 saltos
print('\n== A4 Saltos |Δlog| > 4 σ_rob (σ_rob = MAD×1,4826 en 2003-01..2026-06, MAD alrededor de la mediana)')
dl = pd.DataFrame({'M': np.log(D['M']).diff(), 'F': np.log(D['F']).diff(), 'e': np.log(D['e']).diff()})
JUMPS = {}
for v in ['M', 'F']:
    ref = dl.loc['2003-01':, v]; med = ref.median(); sig = 1.4826 * (ref - med).abs().median()
    lit = dl[v].abs() > 4 * sig; cen = (dl[v] - med).abs() > 4 * sig
    print(f'{v}: mediana 2003+ = {100*med:.3f}%, σ_rob = {100*sig:.3f}%, umbral 4σ = {400*sig:.3f}%')
    for t in dl.index[lit | cen]:
        print(f'   {t}  Δlog{v} = {100*dl.loc[t, v]:+.2f}%  (literal={bool(lit[t])}, centrado={bool(cen[t])}; Δlog e = {100*dl.loc[t,"e"]:+.2f}%; z = {(dl.loc[t,v]-med)/sig:+.1f})')
    JUMPS[v] = dict(lit=[t for t in dl.index[lit]], cen=[t for t in dl.index[cen]], sig=sig, med=med)
pre = lambda L: [t for t in L if t <= pd.Period('2002-12', 'M')]
print('Saltos 1996–2002 (literal):', {v: [str(t) for t in pre(JUMPS[v]['lit'])] for v in JUMPS})
print('Saltos 1996–2002 (centrado, variante):', {v: [str(t) for t in pre(JUMPS[v]['cen'])] for v in JUMPS})
print('Saltos 2003–2026 (literal):', {v: [str(t) for t in JUMPS[v]['lit'] if t > pd.Period('2002-12', 'M')] for v in JUMPS})

# ------------------------------------------------------------- A5 sensitivity of the sign
# Jumps with a documented explanation are passed as "--explicados=1997-07,..."
expl = []
for a in sys.argv[1:]:
    if a.startswith('--explicados='): expl = [pd.Period(x, 'M') for x in a.split('=')[1].split(',') if x]
saltos_pre = sorted(set(pre(JUMPS['M']['lit'])) | set(pre(JUMPS['F']['lit'])))
sin_expl = [t for t in saltos_pre if t not in expl]
print('\n== A5 Sensibilidad del signo (descriptiva; la regla sellada no se reabre)')
print('Saltos 1996–2002 sin explicación usados en (i):', [str(t) for t in sin_expl], '| explicados:', [str(t) for t in expl])
excl = set()
for t in sin_expl:
    for k in range(13): excl.add(t + k)
def stats(S):
    n = len(S); nd = int(S['distinto'].sum()); ep = episodios(S)
    return dict(n=n, desde=str(S.index.min()), C1=nd / n, nd=nd, p90=S['abs_val'].quantile(0.9),
                n_ep=len(ep), n_ep_fuera=sum(e['fuera_2008_2009'] for e in ep),
                ep='; '.join(f"{e['inicio']}..{e['fin']}({e['largo']})" for e in ep))
RES = []
for v, S in VERS.items():
    for lab, SS in [('base', S), ('(i) sin saltos s/expl.+12', S[~S.index.isin(list(excl))]), ('(ii) desde 2003-01', S[S.index >= pd.Period('2003-01', 'M')])]:
        r = stats(SS); r.update(version=v, caso=lab); RES.append(r)
R = pd.DataFrame(RES)[['version', 'caso', 'desde', 'n', 'nd', 'C1', 'p90', 'n_ep', 'n_ep_fuera', 'ep']]
print(R.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
R.to_csv('sensibilidad_signo.csv', index=False)
pre_d = VERS['principal'].loc[:'2002-12', 'distinto'].sum()
print(f'Meses con signo distinto (principal) anteriores a 2003: {int(pre_d)} de {int(VERS["principal"]["distinto"].sum())}')

# ------------------------------------------------------------- B comparison with the IMF
print('\n== B Comparación con el FMI (Paraguay 2016-ER)')
e16 = fx.loc['2016-01':'2016-12', 'pyg_usd']; e16n = ns_.loc['2016-01':'2016-12', 'pyg_usd_avg']
eb = float(e16.mean())
print(f'ē2016 = {eb:.4f} (promedio de 12 promedios mensuales, Cuadro 60a); NSDP ENDA 2016 = {float(e16n.mean()):.4f}; n={len(e16)}')
C16 = D['M'] + eb * D['F']; R16 = C16 / D['P']
g16 = 100 * (R16 / R16.shift(12) - 1)
gcur = 100 * ((D['C'] / D['P']) / (D['C'] / D['P']).shift(12) - 1)
gMN = 100 * ((D['M'] / D['P']) / (D['M'] / D['P']).shift(12) - 1)
gF = 100 * (D['F'] / D['F'].shift(12) - 1)
print('Crecimiento real interanual (%) 2025-07..2026-06:')
print(pd.DataFrame({'C16_real': g16, 'C_TC_corriente_real': gcur, 'MN_real': gMN, 'F_USD_nominal': gF}).loc['2025-07':].round(2).to_string())
m13 = float(g16['2026-01':'2026-03'].mean()); m16 = float(g16['2026-01':'2026-06'].mean())
print(f'Promedio 2026-01..03 = {m13:.3f}% -> {"COINCIDE" if 12 <= m13 <= 16 else "NO coincide"} con [12;16]; variante 2026-01..06 = {m16:.3f}%')
# variant: ē from NSDP
g16n = 100 * (((D['M'] + float(e16n.mean()) * D['F']) / D['P']).pct_change(12))
print(f'Variante ē NSDP: 2026-01..03 = {float(g16n["2026-01":"2026-03"].mean()):.3f}%')
c = pd.concat([g16, gcur], axis=1).loc['2017-01':'2026-06'].dropna()
print(f'Correlación C16 real yoy vs C (TC corriente) real yoy, 2017-01..2026-06: {c.corr().iloc[0,1]:.4f} (n={len(c)}); '
      f'diferencia media {float((c.iloc[:,0]-c.iloc[:,1]).mean()):+.2f} pp, máx |dif| {float((c.iloc[:,0]-c.iloc[:,1]).abs().max()):.2f} pp')
# main sign value (g_total = real growth at the current rate, base t-12): identity check
gt = VERS['principal']['g_total']
print('máx |g_total(signo) - gcur|:', float((gt - gcur).dropna().abs().max()))
# peaks and troughs 2017..2026 of C16 (for the qualitative comparison with the IMF Figure 13)
s = g16['2017-01':]
yr = s.groupby(s.index.year).agg(['idxmax', 'max', 'idxmin', 'min'])
print('Por año, máximo y mínimo de C16 real yoy:'); print(yr.to_string())
pd.DataFrame({'C16_real_yoy': g16, 'C_corr_real_yoy': gcur}).to_csv('serie_fmi_2016er.csv')
print('Escritos: sensibilidad_signo.csv, serie_fmi_2016er.csv')
