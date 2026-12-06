"""생존편향 보정: 현재 코스피 보통주 중 상위 400 밖 전부 (네이버)"""
import sys, os, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import krx_data as k
L = k.listing(); have = set(pd.read_csv('meta10.csv', dtype={'Code': str}).Code)
L = L[(L.Market == 'KOSPI') & L.Code.str.endswith('0') & ~L.Name.str.contains('우$|우B$|스팩|리츠|ETN') & ~L.Code.isin(have)]
px, meta = {}, []
for i, (c, n, sh) in enumerate(zip(L.Code, L.Name, L.Stocks)):
    try:
        d = k.get_ohlcv(c, source='naver', use_cache=False); d = d[d.index >= '2015-01-01']
        if len(d) >= 60: px[c] = d; meta.append((c, n, sh))
    except Exception: pass
    if i % 100 == 0: print(i, len(L), flush=True)
pd.to_pickle(px, 'pricesKSX.pkl'); pd.DataFrame(meta, columns=['Code', 'Name', 'Shares']).to_csv('metaKSX.csv', index=False, encoding='utf-8-sig'); print('ok', len(px))
