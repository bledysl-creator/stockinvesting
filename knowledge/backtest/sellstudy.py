"""Event study for SELL signals: for days when a holder is in an uptrend context (close>ma60),
compare forward returns after a sell signal with the context baseline (same context, no signal).
A useful sell signal => lower forward return / higher drawdown probability than baseline."""
import pandas as pd, numpy as np, glob, os, sys, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(__file__))
from engine import load, segments, ind, DATA


def sigs(d):
    s = {}
    s['X1_대량장대음봉'] = (d.Volume >= 2 * d.vma20) & (d.body <= -0.05)
    s['X2_20선종가이탈'] = (d.Close < d.ma20) & (d.Close.shift(1) >= d.ma20.shift(1))
    br = (d.Close > d.hh60) & (d.Volume > 2 * d.vma20)
    lvl = d.hh60.where(br).ffill(limit=10)
    s['X3_강세함정(돌파후박스복귀)'] = br.shift(1).rolling(10).max().fillna(0).astype(bool) & (d.Close < lvl * 0.97)
    bear = (d.Close < d.Open) & (d.Close < d.Close.shift(1))
    s['X4_흑삼병'] = bear & bear.shift(1).fillna(False).astype(bool) & bear.shift(2).fillna(False).astype(bool)
    s['X5_20일이격20%+'] = d.Close / d.ma20 >= 1.20
    s['X6_과열후5선이탈'] = ((d.Close / d.ma20).rolling(5).max() >= 1.15) & (d.Close < d.ma5) & (d.Close.shift(1) >= d.ma5.shift(1))
    s['X7_20x60데드'] = (d.ma20 < d.ma60) & (d.ma20.shift(1) >= d.ma60.shift(1))
    gap = d.Open > d.High.shift(1) * 1.02
    pre = d.Close.shift(1).where(gap).ffill(limit=10)
    s['X8_상승갭메움'] = gap.shift(1).rolling(10).max().fillna(0).astype(bool) & (d.Close < pre)
    s['X9_전고점윗꼬리음봉'] = (d.High >= d.hh120 * 0.97) & (d.Close < d.Open) & (d.upwick >= 0.03)
    s['X10_3일연속하락'] = (d.ret < 0) & (d.ret.shift(1) < 0) & (d.ret.shift(2) < 0)
    s['X11_60선이탈'] = (d.Close < d.ma60) & (d.Close.shift(1) >= d.ma60.shift(1))
    s['X12_고가권대량윗꼬리'] = (d.Close >= d.hh120 * 0.9) & (d.Volume >= 3 * d.vma20) & (d.upwick >= 0.05)
    return s


rows = []
for f in glob.glob(f'{DATA}/*.csv'):
    code = os.path.basename(f)[:-4]
    if not code[0].isdigit():
        continue
    for seg in segments(load(code)):
        d = ind(seg).iloc[240:]
        if len(d) < 100:
            continue
        C = d.Close.values
        n = len(C)
        f5 = np.r_[C[5:] / C[:-5] - 1, [np.nan] * 5]
        f20 = np.r_[C[20:] / C[:-20] - 1, [np.nan] * 20]
        # max drawdown over next 20 days
        L = d.Low.values
        mdd = np.full(n, np.nan)
        for i in range(n - 20):
            mdd[i] = L[i + 1:i + 21].min() / C[i] - 1
        ctx = (d.Close.shift(1) > d.ma60.shift(1)).values  # holder was in uptrend yesterday
        S = sigs(d)
        anysig = np.zeros(n, bool)
        for k, m in S.items():
            m = m.fillna(False).values.astype(bool) & ctx
            anysig |= m
            for i in np.where(m)[0]:
                rows.append((k, d.index[i].year, f5[i], f20[i], mdd[i]))
        for i in np.where(ctx & ~anysig)[0][::5]:
            rows.append(('BASE_상승추세(신호없음)', d.index[i].year, f5[i], f20[i], mdd[i]))

R = pd.DataFrame(rows, columns=['sig', 'year', 'f5', 'f20', 'mdd20']).dropna()
R.to_pickle(os.path.join(DATA, '..', 'sell.pkl'))
g = R.groupby('sig').agg(n=('f20', 'size'), f5=('f5', 'mean'), f20=('f20', 'mean'), f20med=('f20', 'median'),
                         p_down10=('mdd20', lambda x: (x <= -0.10).mean()), p_up=('f20', lambda x: (x > 0).mean()))
g[['f5', 'f20', 'f20med']] *= 100
g[['p_down10', 'p_up']] *= 100
print(g.round(2).sort_values('f20').to_string())
