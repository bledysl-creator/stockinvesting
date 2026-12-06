import json, numpy as np, pandas as pd, sys
from jsonclean import clean
w = pd.read_pickle('wk500_all.pkl'); p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
R, WM = w['R'], w['WM']
v3 = WM.loc[w['v3id']]
b = R[(R.hold == 'next_open') & (R.K == 3)]
g3 = b[b.day.isin(['전 요일', '월요일 제외', '금요일 제외'])]
agg = lambda df, c: df.groupby(c)[['cagr', 'IS', 'OOS', 'mdd', 'avg', 'wsharpe']].median().round(2).reset_index().sort_values('wsharpe', ascending=False).to_dict('records')
h = R[(R.strength == 'v3(2배·겹침2)') & (R.day == '전 요일') & (R.K == 3)]
v31 = [dict(rule='v3', cagr=27.60, IS=21.71, OOS=34.00, mdd=-8.3, n=546, avg=1.399, s15=23.01, s30=16.45),
       dict(rule='v3 + 주말 전날엔 강한 조건 1개도 허용', cagr=29.10, IS=24.29, OOS=34.29, mdd=-8.7, n=654, avg=1.224, s15=23.57, s30=15.73),
       dict(rule='v3 + 주말 전날엔 기본 돌파만으로', cagr=28.36, IS=23.04, OOS=34.10, mdd=-9.7, n=953, avg=0.823, s15=20.43, s30=9.46)]
D['wk'] = clean(dict(
    weeks=[dict(w=k[:10], r=round(x * 100, 2)) for k, x in v3.items()],
    stats=dict(n=len(v3), act=round((v3 != 0).mean() * 100, 1), win=round((v3[v3 != 0] > 0).mean() * 100, 1), worst=round(v3.min() * 100, 1), best=round(v3.max() * 100, 1)),
    wfilt=w['PW'].to_dict('records'), mkt=agg(g3, 'mkt'), day=agg(b, 'day'), strength=agg(g3, 'strength'),
    hold=h.groupby('hold')[['cagr', 'IS', 'OOS', 'mdd', 'wsharpe']].median().round(2).reset_index().to_dict('records'),
    wf=w['W'].to_dict('records'), dow=w['dow'], v31=v31,
    top=R.sort_values('wsharpe', ascending=False).head(10).to_dict('records')))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', len(v3))
