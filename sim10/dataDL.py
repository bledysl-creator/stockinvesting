"""생존편향 보정용: 2017년 이후 상장폐지 코스피·코스닥 보통주 가격 (네이버)"""
import sys, os, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import krx_data as k
x = pd.read_csv('delisted.csv', dtype={'Symbol': str})
px, meta, fail = {}, [], []
for i, r in x.iterrows():
    try:
        d = k.get_ohlcv(r.Symbol, source='naver', use_cache=False)
        d = d[(d.index >= '2015-01-01') & (d.index <= pd.Timestamp(r.DelistingDate))]
        if len(d) < 60: fail.append(r.Symbol); continue
        px[r.Symbol] = d; meta.append((r.Symbol, r.Name, r.Market, r.ListingShares, r.DelistingDate, r.Reason))
    except Exception as e: fail.append(r.Symbol)
    if i % 50 == 0: print(i, flush=True)
pd.to_pickle(px, 'pricesDL.pkl')
pd.DataFrame(meta, columns=['Code', 'Name', 'Market', 'Shares', 'Delist', 'Reason']).to_csv('metaDL.csv', index=False, encoding='utf-8-sig')
print('ok', len(px), 'fail', len(fail))
