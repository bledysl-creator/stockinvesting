import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
st = {}
for k, lab, data in (('q26', '2026 분기', '60분봉'), ('h', '2024~2026 반기', '60분봉'), ('y10', '2017~2026 연도', '일봉(10년, 상장폐지 포함)')):
    Z = pd.read_pickle(f'stage_{k}.pkl'); R, EV, PL = Z['R'], Z['EV'], Z['PL']
    ev = EV[EV.mk == '합계']; pv = ev.pivot_table(index=['fam', 'name'], columns='per', values='avg')[PL + ['전체']].reset_index()
    fm = R.groupby('fam')[PL + ['total']].median().reset_index()
    st[k] = dict(lab=lab, data=data, PL=PL, idx={q: Z['IDX'][q] * 100 for q in PL}, n=len(R), pos_all=int(R.pos_all.sum()), rc=[float(x) for x in Z['rc']],
                 ev=pv.to_dict('records'), fam=fm.to_dict('records'), cv=Z['CV'].to_dict('records'),
                 filt=R.groupby('filt')['total'].median().to_dict(), exits=R.groupby(['stop', 'tgt'])['total'].median().reset_index().to_dict('records'))
Y = pd.read_pickle('stage_y10.pkl')['R']; V = pd.read_pickle('val5m.pkl')
bias = V.groupby(['stop', 'tgt'])['일봉 유리'].mean() - V.groupby(['stop', 'tgt'])['5분봉(실제)'].mean()
Y['corr'] = Y.avg - [bias[(s, t)] for s, t in zip(Y.stop, Y.tgt)]
st['y10'].update(pos_raw=int((Y.avg > 0).sum()), pos_corr=int((Y['corr'] > 0).sum()))
val = V.groupby(['stop', 'tgt'])[['5분봉(실제)', '60분봉', '일봉 불리', '일봉 유리']].mean().reset_index().to_dict('records')
G = pd.read_pickle('gross.pkl')
C = pd.read_pickle('combo_intra.pkl'); q = C[C.nIS >= 150]
fac = {c: q.groupby(c)[['IS', 'OOS']].median().reset_index().astype({c: str}).to_dict('records') for c in ('gmin', 'vr', 'ent', 'tr', 'ex', 'filt')}
cs = dict(n=len(q), is_pos=int((q.IS > 0).sum()), both=int(((q.IS > 0) & (q.OOS > 0)).sum()), rc=float(q.IS.rank().corr(q.OOS.rank())))
dv = pd.read_pickle('dayval.pkl'); cv = dv['curves']
keys = {'D1': 'D1 큰 갭 첫 봉 확인 (10시 매수, 첫 봉 저가 손절)|지수 20일선 위|3', 'D2': 'D2 갭 3%+ 첫 봉 고가 돌파 (2% 손절)|지수 20일선 위|3'}
I = pd.read_pickle('idxHD.pkl')['KOSPI'].Close.reindex(cv.index).ffill()
cur = pd.DataFrame({k: (1 + cv[v]).cumprod() * 1e8 for k, v in keys.items()}); cur['ks'] = I / I.iloc[0] * 1e8 * (1 + 0)
cur = cur.groupby(cur.index.to_period('W-FRI')).last(); cur.index = [str(i)[:10] for i in cur.index]
D['day'] = clean(dict(st=st, val=val, gross=G.to_dict('records'), fac=fac, cs=cs, cand=dv['R'].to_dict('records'), PL=dv['PL'],
                      placebo=dict(mean=float(dv['placebo'].mean()), p95=float(np.percentile(dv['placebo'], 95)), mx=float(dv['placebo'].max())), stress=dv['stress'],
                      curve=[dict(d=i, **{k: round(float(x)) for k, x in r.items()}) for i, r in cur.iterrows()]))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', len(json.dumps(D['day'])) // 1024, 'KB')
