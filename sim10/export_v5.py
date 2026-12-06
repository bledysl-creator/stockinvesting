import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
lim = [dict(u='코스피 상위400', rule='종가베팅 3배', old=21.64, new=9.04, share=55), dict(u='코스피 상위400', rule='v2', old=24.17, new=11.94, share=46), dict(u='코스피 상위400', rule='v3', old=27.6, new=13.57, share=42),
       dict(u='코스피 전체+상폐', rule='v3', old=34.07, new=14.03, share=47), dict(u='코스닥 상위400', rule='v2', old=58.05, new=10.15, share=82), dict(u='코스닥 상위400', rule='v3', old=54.05, new=8.03, share=82),
       dict(u='코스피+코스닥', rule='v4.1 (5종목)', old=53.12, new=12.91, share=69)]
fam = []
for u in ('KS', 'KQ'):
    R = pd.read_csv(f'runs500_nolim_{u}.csv'); g = R.groupby('fam').cagr.agg(['median', 'max'])
    for f, r in g.iterrows(): fam.append(dict(u=u, fam=f, med=r['median'], mx=r['max']))
oldf = {f['fam']: f['med'] for f in D['fam']}
for f in fam:
    if f['u'] == 'KS': f['old'] = oldf.get(f['fam'])
cs = pd.read_pickle('cs2.pkl'); pick = ['당일 상승률 %', '거래량 배수', '몸통 %', '20일 이격 %', '5일 상승 %', '윗꼬리 %', '자기 시장 지수 20·60일선 위', '주말·연휴 전']
chart = {k: cs[k].to_dict('records') for k in pick}
H = pd.read_csv('honest.csv'); H['ooPct'] = H.ooQS.rank(pct=True) * 100
fac = {c: H.groupby(c)[['cagr', 'IS', 'OOS', 'mdd']].median().round(2).reset_index().astype({c: str}).to_dict('records') for c in ('mk', 'need', 'vmin', 'filt', 'K', 'r1')}
istop = H.sort_values('isQS', ascending=False).head(10).to_dict('records')
beat = H.groupby('mk').apply(lambda d: int(((d.IS > 8.56) & (d.OOS > 12.15)).sum())).to_dict()
v = pd.read_pickle('v5val.pkl'); ov = pd.read_pickle('overlay2.pkl')
cv = ov['curves'][['20·60일선', 'v5', 'bh', 'e20·60일선']].rename(columns={'20·60일선': 'dual', 'e20·60일선': 'trend'})
cw = cv.groupby(cv.index.to_period('W-FRI')).last(); cw.index = [str(i)[:10] for i in cw.index]
yr = {k: {int(y): round(float(x), 1) for y, x in ((s.groupby(s.index.year).last() / np.r_[1e8, s.groupby(s.index.year).last().values[:-1]] - 1) * 100).items() if y >= 2017} for k, s in cv.items()}
D['v5'] = clean(dict(lim=lim, fam=fam, chart=chart, fac=fac, istop=istop, beat=beat, nH=len(H), val=v['res'].to_dict('records'), mc=v['mc'], mc1=v['mc1'],
    ov=ov['R'].reset_index().rename(columns={'index': 'k'}).to_dict('records'), curve=[dict(d=i, **{k: round(float(x)) for k, x in r.items()}) for i, r in cw.iterrows()], yearly=yr))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok')
