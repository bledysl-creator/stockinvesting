import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
R = pd.read_pickle('ppvcp.pkl'); V = pd.read_pickle('ppvcp_val.pkl'); VR = V['R']
fam = []
for f, nm in (('PP', '포켓 피벗'), ('VCP', 'VCP'), ('E7', '강한 돌파 (비교 기준)')):
    q = R[R.fam == f]; fam.append(dict(name=nm, n=len(q), both=int(((q.IS > 0) & (q.OOS > 0)).sum()), beat=int(((q.IS > 8.56) & (q.OOS > 12.15)).sum()),
                                      IS=q.IS.median(), OOS=q.OOS.median(), mdd=q.mdd.median(), avg=q.avg.median(), win=q.win.median()))
ex = R[R.fam != 'E7'].groupby(['fam', 'ex'])[['IS', 'OOS', 'mdd', 'avg']].median().reset_index()
mk = R[R.fam != 'E7'].groupby(['fam', 'mkt'])[['IS', 'OOS', 'mdd']].median().reset_index()
ent = R[R.fam != 'E7'].groupby('ent')[['IS', 'OOS', 'mdd', 'n', 'avg']].median().reset_index().sort_values('OOS', ascending=False)
key = ['ex', 'stop', 'filt', 'mkt', 'K']; B = R[R.fam == 'E7']; m = R[R.fam != 'E7'].merge(B[key + ['cagr', 'mdd']], on=key, suffixes=('', '_b'))
vs = [dict(fam=f, ret=float((m[m.fam == f].cagr > m[m.fam == f].cagr_b).mean() * 100), dd=float((m[m.fam == f].mdd > m[m.fam == f].mdd_b).mean() * 100)) for f in ('PP', 'VCP')]
g = R[(R.fam == 'VCP') & (R.mkt == '코스피') & R.ent.str.contains('짧게') & R.ent.str.contains('추세 템플릿') & (R.ex == '50일선 이탈 (오닐 계열)')].copy()
g['fin'] = g.ent.str.extract(r'≤(\d+)%')[0]; g['dry'] = g.ent.str.extract(r'마름 ≤([\d.]+)')[0]; g['bv'] = g.ent.str.extract(r'거래량 ([\d.]+)배')[0]
nb = g.groupby(['fin', 'dry', 'bv', 'K'])[['cagr', 'IS', 'OOS', 'mdd']].median().reset_index()
nbs = dict(n=len(g), pos=int((g.cagr > 0).sum()), both=int(((g.IS > 0) & (g.OOS > 0)).sum()), beat=int((g.cagr > 10.3).sum()))
top = R[R.fam != 'E7'].sort_values('IS', ascending=False).head(10)[['ent', 'ex', 'stop', 'filt', 'mkt', 'K', 'n', 'IS', 'OOS', 'mdd']]
ys = [c for c in VR if c.startswith('y')]
val = VR[['mkt', 'K', 'lag', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'stress', 'top10', 'hold', 'pl_mean', 'pl_max'] + ys]
v5 = D['v5']['curve']; v5s = pd.Series({pd.Timestamp(x['d']): x['v5'] for x in v5}).sort_index().resample('W').last().ffill()
cs = {}
for K in (5, 10):
    c = V['curves'][f'코스피|{K}|0']; c = c[c.index >= v5s.index[0]].resample('W').last()
    cs[K] = c
mm = pd.concat([cs[5].pct_change(), cs[10].pct_change(), v5s.pct_change()], axis=1, sort=True).dropna(); mm.columns = ['k5', 'k10', 'v5']
blend = (1 + 0.7 * mm.v5 + 0.3 * mm.k5).cumprod()
cur = pd.DataFrame({'v5': (1 + mm.v5).cumprod(), 'k5': (1 + mm.k5).cumprod(), 'k10': (1 + mm.k10).cumprod(), 'mix': blend})
ny = (cur.index[-1] - cur.index[0]).days / 365.25
mix = [dict(name=n, cagr=float((cur[k].iloc[-1] ** (1 / ny) - 1) * 100), mdd=float((cur[k] / cur[k].cummax() - 1).min() * 100)) for k, n in (('v5', 'v5 단독'), ('k5', 'VCP 5종목 단독'), ('k10', 'VCP 10종목 단독'), ('mix', 'v5 70% + VCP 5종목 30%'))]
mix.append(dict(name='v5 70% + VCP 10종목 30%', **(lambda s: dict(cagr=float((s.iloc[-1] ** (1 / ny) - 1) * 100), mdd=float((s / s.cummax() - 1).min() * 100)))((1 + 0.7 * mm.v5 + 0.3 * mm.k10).cumprod())))
D['net'] = clean(dict(n=len(R), fam=fam, ex=ex.to_dict('records'), mk=mk.to_dict('records'), ent=ent.to_dict('records'), vs=vs, nb=nb.to_dict('records'), nbs=nbs, top=top.to_dict('records'),
                      rc=float(R[R.fam != 'E7'].IS.rank().corr(R[R.fam != 'E7'].OOS.rank())), val=val.to_dict('records'), mix=mix, corr=float(mm.k5.corr(mm.v5)),
                      curve=dict(d=[x.strftime('%Y-%m-%d') for x in cur.index], **{k: [round(float(v), 4) for v in cur[k]] for k in cur})))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', mix, nbs)
