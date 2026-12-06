import numpy as np, pandas as pd
from engine10 import SPLIT
def comb(cs, cq, w, reb):
    rs, rq = cs.pct_change().fillna(cs.iloc[0] / 1e8 - 1), cq.pct_change().fillna(cq.iloc[0] / 1e8 - 1)
    if reb == '없음': return w * cs + (1 - w) * cq
    key = {'매월': cs.index.to_period('M'), '매년': cs.index.year}[reb]
    eq, a, b, out, last = 1e8, w * 1e8, (1 - w) * 1e8, [], None
    for d, x, y, k in zip(cs.index, rs, rq, key):
        if last is not None and k != last: tot = a + b; a, b = w * tot, (1 - w) * tot
        a *= 1 + x; b *= 1 + y; out.append(a + b); last = k
    return pd.Series(out, cs.index)
def cstats(c):
    c0 = np.r_[1e8, c.values]; yrs = len(c) / 245; si = (c.index < SPLIT).sum()
    y = c.groupby(c.index.year).last(); yy = (y / np.r_[1e8, y.values[:-1]] - 1) * 100; yy = yy[yy.index >= 2017]
    m = c.groupby(c.index.to_period('M')).last(); mr = m.pct_change().dropna()
    return dict(cagr=round(((c.iloc[-1] / 1e8) ** (1 / yrs) - 1) * 100, 2), IS=round(((c.iloc[si - 1] / 1e8) ** (245 / si) - 1) * 100, 2),
                OOS=round(((c.iloc[-1] / c.iloc[si - 1]) ** (245 / (len(c) - si)) - 1) * 100, 2), mdd=round((c0 / np.maximum.accumulate(c0) - 1).min() * 100, 1),
                final=int(c.iloc[-1]), worstY=round(yy.min(), 1), lossY=int((yy < 0).sum()), msh=round(mr.mean() / mr.std() * np.sqrt(12), 2))
