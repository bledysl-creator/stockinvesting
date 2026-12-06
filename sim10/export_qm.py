import json, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
q = pd.read_pickle('q500_all.pkl'); m = pd.read_pickle('m500_all.pkl'); v = pd.read_pickle('v3val.pkl')
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
def clean(o):
    if isinstance(o, dict): return {str(k): clean(x) for k, x in o.items()}
    if isinstance(o, (list, tuple)): return [clean(x) for x in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (float, np.floating)): return None if not np.isfinite(o) else round(float(o), 3)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o
cv = v['curve']; c3 = dict(zip(cv.index.strftime('%Y-%m-%d'), cv.v3))
for r in D['curve']: r['v3'] = round(c3.get(r['d'], np.nan)) if r['d'] in c3 else None
QM = q['QM']; R = q['R']
qser = lambda rid: [round(x * 100, 2) for x in QM.loc[rid].values]
v3q_id = R[(R.name.str.contains('돌파20 거래량≥2 강도[any2] CLV≥0.7', regex=False)) & (R.mf == 'ma20&60') & (R.K == 3)].run.iloc[0]
# 코스피 분기 수익
kc = pd.Series({r['d']: r['kospi'] for r in D['curve']}); kc.index = pd.to_datetime(kc.index)
kq = kc.groupby(kc.index.to_period('Q')).last(); kq = (kq / kq.shift(1) - 1).reindex(QM.columns)
quarters = [dict(q=str(c), v2=a, v3=b, kospi=None if not np.isfinite(k) else round(k * 100, 2)) for c, a, b, k in zip(QM.columns, qser(q['v2id']), qser(v3q_id), kq.values)]
m3 = v['m3']; m3 = m3[m3.index >= '2017-01']
months = [dict(m=k, r=round(x * 100, 2)) for k, x in m3.items()]
R2 = R.copy(); isq = [c for c in QM.columns if str(c) < '2022Q1']; ooq = [c for c in QM.columns if str(c) >= '2022Q1']
sh = lambda h: h.mean(1) / h.std(1); R2['isQS'] = R2.run.map(sh(QM[isq])); R2['ooQS'] = R2.run.map(sh(QM[ooq])); R2['ooPct'] = R2.ooQS.rank(pct=True) * 100
istop = R2.sort_values('isQS', ascending=False).head(10)[['run', 'name', 'mf', 'K', 'IS', 'OOS', 'mdd', 'isQS', 'ooQS', 'ooPct']].to_dict('records')
M = m['R']; b = M[(M.pause == 0) & (~M.kill) & (M.weekend == 'all')]; key = ['filt', 'strength', 'K']
def pair(sel, lab):
    x = M[sel].merge(b, on=key, suffixes=('_x', '_b'))
    return dict(k=lab, n=len(x), cagr=(x.cagr_x - x.cagr_b).median(), IS=(x.IS_x - x.IS_b).median(), OOS=(x.OOS_x - x.OOS_b).median(), mdd=(x.mdd_x - x.mdd_b).median(), better=(x.cagr_x > x.cagr_b).mean() * 100)
pairs = [pair((M.kill) & (M.weekend == 'all') & (M.pause == 0), '자동 중단(직전 20일 신호 성과<0이면 쉼)'),
         pair((~M.kill) & (M.weekend == 'no_weekend') & (M.pause == 0), '주말·연휴 전날 매수 안 함'),
         pair(M.pause > 0, '평가금 −10% 낙폭 시 10일 휴식')]
filt = b.groupby('filt').agg(cagr=('cagr', 'median'), IS=('IS', 'median'), OOS=('OOS', 'median'), mdd=('mdd', 'median'), ms=('msharpe', 'median')).reset_index().sort_values('ms', ascending=False).to_dict('records')
strength = [dict(st=st, K=K, **{c: float(r[c]) for c in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'mworst', 'msharpe')}) for st in ('any', 'body12', 'any2') for K in (2, 3, 5)
            for _, r in b[(b.filt == '지수>20일선') & (b.strength == st) & (b.K == K)].iterrows()]
W = q['W'].to_dict('records'); WM = m['W'].to_dict('records')
cal = m['cal'].pivot_table(index='m', columns='half', values='r', aggfunc='mean').round(2).reset_index().to_dict('records')
nb = v['neighbors']
D['qm'] = clean(dict(v2=v['v2'], v3=v['v3'], quarters=quarters, months=months, istop=istop, pairs=pairs, filt=filt, strength=strength, wfq=W, wfm=WM, cal=cal,
    neighbors=dict(n=len(nb), min=nb.cagr.min(), med=nb.cagr.median(), max=nb.cagr.max(), mddmin=nb.mdd.min(), beat=int(((nb.IS > 8.56) & (nb.OOS > 12.15)).sum())),
    placebo=v['placebo'], late1=v['late1'], next_close=v['next_close'], slip=v['slip'],
    qcount=dict(spearman=round(float(R2[['isQS', 'ooQS']].corr('spearman').iloc[0, 1]), 2), runs=len(R)), mcount=len(M)))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':'))
print('ok', v3q_id, len(quarters), len(months))
