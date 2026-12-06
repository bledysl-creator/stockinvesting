import sys, pandas as pd, numpy as np
import os; HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import krx_data as k
START = pd.Timestamp('2025-12-05'); END = pd.Timestamp('2026-12-04')
L = k.listing()
L = L[(L.Market == 'KOSPI') & L.Code.str.endswith('0')]
L = L[~L.Name.str.contains('우$|우B$|스팩|리츠')].sort_values('Marcap', ascending=False).head(130)
rows = []
for c, n, sh in zip(L.Code, L.Name, L.Stocks):
    try:
        d = k.get_ohlcv(c)
        px = d.Close[d.index <= START].iloc[-1]
        rows.append((c, n, px * sh))
    except Exception as e:
        print('fail', c, n, e)
R = pd.DataFrame(rows, columns=['Code', 'Name', 'MarcapAtStart']).sort_values('MarcapAtStart', ascending=False).head(50)
R.to_csv('universe50.csv', index=False, encoding='utf-8-sig')
print(R.to_string())
px = {}
for c in list(R.Code) + ['KOSPI']:
    try:
        d = k.get_ohlcv(c, session='krx')
    except Exception as e:
        print('krx fail', c, e); d = k.get_ohlcv(c)
    px[c] = d
pd.to_pickle(px, 'prices.pkl')
for c in list(px)[:3]:
    print(c, px[c][px[c].index >= START].shape, px[c].attrs)
print('KOSPI 1y', px['KOSPI'].Close[px['KOSPI'].index >= START].iloc[[0, -1]].to_dict())
