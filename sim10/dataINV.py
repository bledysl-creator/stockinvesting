"""국내 인버스 ETF + 기초 지수 일봉"""
import yfinance as yf, pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
T = {'114800': 'KODEX 인버스 (코스피200 −1배)', '123310': 'TIGER 인버스 (코스피200 −1배)', '252670': 'KODEX 200선물인버스2X (−2배)', '252710': 'TIGER 200선물인버스2X (−2배)',
     '251340': 'KODEX 코스닥150선물인버스 (−1배)', '069500': 'KODEX 200 (코스피200 +1배)', '229200': 'KODEX 코스닥150 (+1배)', '153130': 'KODEX 단기채권 (현금 대용)'}
out = {}
for c, n in T.items():
    d = yf.download(c + '.KS', start='2009-01-01', progress=False, auto_adjust=False)
    if len(d) == 0: print('없음', c); continue
    d.columns = d.columns.droplevel(1); d = d[d.Volume > 0]
    j = d.Close.pct_change().abs(); out[c] = d[['Open', 'High', 'Low', 'Close', 'Adj Close', 'Volume']]
    print(c, n, d.index.min().date(), '~', d.index.max().date(), len(d), '일 | 하루 30% 넘는 변동', int((j > 0.3).sum()), '| 최근 거래대금(억) %.0f' % ((d.Close * d.Volume).tail(20).mean() / 1e8))
for k, t in (('K200', '^KS200'), ('KOSPI', '^KS11'), ('KOSDAQ', '^KQ11')):
    d = yf.download(t, start='2009-01-01', progress=False, auto_adjust=False); d.columns = d.columns.droplevel(1); out[k] = d[['Open', 'High', 'Low', 'Close']]; print(k, d.index.min().date(), len(d))
pd.to_pickle(dict(px=out, names=T), 'pricesINV.pkl')
