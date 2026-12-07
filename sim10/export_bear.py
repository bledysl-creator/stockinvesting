import json, numpy as np, pandas as pd
from jsonclean import clean
p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
Z = pd.read_pickle('pricesINV.pkl'); P = Z['px']; c = lambda k: P[k]['Close']
EP = [('2018 무역분쟁', '2018-01-29', '2018-10-29'), ('2020 코로나', '2020-02-17', '2020-03-19'), ('2021~22 약세장', '2021-06-25', '2022-09-30'), ('2024-08 블랙먼데이', '2024-07-11', '2024-08-05'),
      ('2026 하반기', '2026-06-30', '2026-12-04'), ('2023 상승', '2023-01-01', '2023-12-31'), ('2025 상승', '2025-01-01', '2025-12-31'), ('10년 보유', '2017-01-01', '2026-12-04')]
g = lambda k, a, b: float((c(k)[a:b].iloc[-1] / c(k)[a:b].iloc[0] - 1) * 100)
etf = [dict(ep=e, k200=g('069500', a, b), i1=g('114800', a, b), i2=g('252670', a, b), kq=g('229200', a, b), iq=g('251340', a, b)) for e, a, b in EP]
R = pd.read_pickle('inv1000.pkl'); R['oop'] = R.OOS.rank(pct=True) * 100
fac = {col: R.groupby(col)[['IS', 'OOS', 'mdd', 'h_mdd', 'days']].median().reset_index().astype({col: str}).sort_values('OOS', ascending=False).to_dict('records') for col in ('ent', 'ex', 'inst')}
top = R[R.IS > 0].sort_values('IS', ascending=False).head(10)[['ent', 'ex', 'conf', 'inst', 'vol', 'days', 'trades', 'IS', 'OOS', 'oop', 'mdd']].to_dict('records')
I2 = pd.read_pickle('inv2.pkl'); I3 = pd.read_pickle('invday.pkl'); I4 = pd.read_pickle('invday16.pkl')
ed = I3.groupby(['side', 'inst'])[['IS', 'OOS']].median().reset_index().to_dict('records')
G = pd.read_pickle('ddgrid.pkl')
gsum = [dict(m=m, a=float(G[m]['20일선'].median()), b=float(G[m]['20일선+고점−10%'].median()), imp=int((G[m]['20일선+고점−10%'] > G[m]['20일선']).sum())) for m in ('total', 'mdd', 'h26', 'pre')]
d1f = [dict(f='20일선 위 (기존)', tot=26.0, mdd=-21.4, n=298, avg=0.27, h=[12.7, -3.0, 7.0, 7.5, 19.7, -16.3]), dict(f='20·60일선 위', tot=44.1, mdd=-11.5, n=254, avg=0.47, h=[3.1, 0.0, 9.4, 7.6, 19.5, -0.7]),
       dict(f='20일선 위 + 60일 고점 −10% 이내', tot=55.8, mdd=-11.5, n=262, avg=0.56, h=[12.7, -1.4, 7.0, 7.4, 22.0, 0.1]), dict(f='20일선 위 + 20일선 상승', tot=36.7, mdd=-12.9, n=258, avg=0.42, h=[5.5, 0.4, 9.5, 5.5, 20.1, -7.1])]
crash = [dict(ep='2018 무역분쟁', ks=-21.4, v5=4.3), dict(ep='2020 코로나', ks=-22.5, v5=0.3), dict(ep='2021~22 약세장', ks=-30.6, v5=-2.9), dict(ep='2024-08 블랙먼데이', ks=-7.5, v5=-1.9, d1=0.0), dict(ep='2026 하반기 급락', ks=-38.2, v5=0.3, d1=-16.3)]
D['bear'] = clean(dict(etf=etf, n=len(R), pos=int((R.cagr > 0).sum()), both=int(((R.IS > 0) & (R.OOS > 0)).sum()), hm=int((R.h_mdd > -50.7).sum()), fac=fac, top=top,
                       mode=I2['R'].to_dict('records'), epi=I2['E'].to_dict('records'), ed=ed, d16=I4.to_dict('records'), gsum=gsum, d1f=d1f, crash=crash))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok')
