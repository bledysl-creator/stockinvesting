import json, numpy as np, pandas as pd
from jsonclean import clean
c = pd.read_pickle('combo.pkl'); v = pd.read_pickle('combo_val.pkl'); p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
A = c['A'][c['A'].filt != '둘 중 하나 상승']; B = c['B']
cv = pd.DataFrame({k: v['curves'][k] for k in ('통합 K3 코스피우선', '통합 K5 코스피우선', '분할 75/25 매월')})
cv['KS'] = c['sub']['KS3']; cv['KQ'] = c['sub']['KQ3']
idx = {'KOSPI': pd.read_pickle('prices10.pkl')['KOSPI'].Close, 'KOSDAQ': pd.read_pickle('pricesKQ.pkl')['KOSPI'].Close}
for nm, s in idx.items(): s = s.reindex(cv.index).ffill(); cv[nm] = s / s.iloc[0] * 1e8
cy = {k: {int(y): round(float(x), 1) for y, x in ((s.groupby(s.index.year).last() / np.r_[1e8, s.groupby(s.index.year).last().values[:-1]] - 1) * 100).items() if y >= 2017} for k, s in cv.items()}
cw = cv.groupby(cv.index.to_period('W-FRI')).last(); cw.index = [str(i)[:10] for i in cw.index]
D['combo'] = clean(dict(A=A.to_dict('records'), B=B.to_dict('records'), cand=[{k: x for k, x in r.items() if k != 'yearly'} for r in v['res']], placebo=v['placebo'], split=v['split'],
    curve=[dict(d=i, **{k: round(float(x)) for k, x in r.items()}) for i, r in cw.iterrows()], yearly=cy))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', len(cw))
