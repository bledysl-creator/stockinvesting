"""10년 시뮬레이션 데이터: 현재 코스닥 시총 상위 400 보통주(과거 상위 200 근사용) + KOSPI 지수"""
import sys, os, time, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import krx_data as k
L = k.listing()
L = L[(L.Market.str.startswith('KOSDAQ')) & L.Code.str.endswith('0') & ~L.Name.str.contains('우$|우B$|스팩|리츠|ETN')]
L = L.sort_values('Marcap', ascending=False).head(400)
px, meta, fail = {}, [], []
for i, (c, n, sh) in enumerate(zip(L.Code, L.Name, L.Stocks)):
    d = None
    for src in ('naver', 'yahoo'):
        try:
            d = k.get_ohlcv(c, source=src, use_cache=False); break
        except Exception as e:
            pass
    if d is None or len(d) < 60:
        fail.append(c); continue
    d = d[d.index >= '2015-01-01']
    px[c] = d; meta.append((c, n, sh, d.attrs.get('source')))
    if i % 50 == 0: print(i, c, n, len(d), d.attrs.get('source'), flush=True)
px['KOSPI'] = k.get_ohlcv('KOSDAQ', session='krx', use_cache=False)
pd.to_pickle(px, 'pricesKQ.pkl')
pd.DataFrame(meta, columns=['Code', 'Name', 'Shares', 'src']).to_csv('metaKQ.csv', index=False, encoding='utf-8-sig')
print('ok', len(px), 'fail', fail, 'KOSPI', px['KOSPI'].index[0])
