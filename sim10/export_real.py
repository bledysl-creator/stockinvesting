import json, numpy as np, pandas as pd
from jsonclean import clean
R = pd.read_csv('real.csv'); o = pd.read_pickle('real2.pkl'); p = '../docs/data10.json'; D = json.load(open(p, encoding='utf-8'))
A = R[(R.part == 'A') & (R.K == 5)][['pb', 'vb', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'avg']]
B = R[R.part == 'B'][['exit', 'xp', 'K', 'slip', 'cagr', 'IS', 'OOS', 'mdd', 'win', 'avg']]
C = R[R.part == 'C'][['sizer', 'cap', 'K', 'cagr', 'IS', 'OOS', 'mdd']]
Dg = R[R.part == 'D'][['mpg', 'K', 'cagr', 'IS', 'OOS', 'mdd']]
c4, c41 = o['curve4'], o['curve41']; cv = pd.DataFrame({'v4': c4, 'v41': c41})
cw = cv.groupby(cv.index.to_period('W-FRI')).last(); cw.index = [str(i)[:10] for i in cw.index]
def st(c):
    yrs = len(c) / 245; si = (c.index < pd.Timestamp('2022-01-01')).sum(); c0 = np.r_[1e8, c.values]
    return dict(cagr=((c.iloc[-1] / 1e8) ** (1 / yrs) - 1) * 100, IS=((c.iloc[si - 1] / 1e8) ** (245 / si) - 1) * 100, OOS=((c.iloc[-1] / c.iloc[si - 1]) ** (245 / (len(c) - si)) - 1) * 100,
                mdd=(c0 / np.maximum.accumulate(c0) - 1).min() * 100, final=c.iloc[-1])
dec = o['decay']; dec.columns = ['y', 'kq', 'mean', 'median', 'n', 'win']
D['real'] = clean(dict(A=A.to_dict('records'), B=B.to_dict('records'), C=C.to_dict('records'), D=Dg.to_dict('records'), sz=o['sz'].to_dict('records'),
    curve=[dict(d=i, v4=round(r.v4), v41=round(r.v41)) for i, r in cw.iterrows()], s4=st(c4), s41=st(c41),
    y4={int(k): v for k, v in o['y4'].items()}, y41={int(k): v for k, v in o['y41'].items()},
    decay=dec.to_dict('records'), slope=o['slope'], worst=o['worst'].assign(ret=lambda x: x.ret * 100).to_dict('records'), q={str(k): v for k, v in o['q'].items()},
    retdist=o['retdist'], mc=o['mc'], mc1=o['mc1'], mcdd=o['mcdd'], flat=o['longest_flat']))
json.dump(clean(D), open(p, 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False, separators=(',', ':')); print('ok', st(c41))
