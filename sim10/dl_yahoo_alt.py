"""반대 논리 R1용: 네이버 소스 종목(KSX·KQ)을 야후(KRX 정규장 15:30 종가)로 다시 받아 비교용 파일로 저장"""
import os, time, concurrent.futures as cf, pandas as pd
from live_update import yahoo
os.chdir(os.path.dirname(os.path.abspath(__file__)))
for pk, sfx in (('pricesKSX.pkl', '.KS'), ('pricesKQ.pkl', '.KQ')):
    px = pd.read_pickle(pk); out = {}
    def f(c):
        d = yahoo(c + sfx, '15y')
        return c, (d[(d.index >= px[c].index[0]) & (d.index <= pd.Timestamp('2026-12-08'))] if d is not None else None)
    with cf.ThreadPoolExecutor(6) as ex:
        for c, d in ex.map(f, [c for c in px if c != 'KOSPI']):
            if d is not None and len(d): out[c] = d
    pd.to_pickle(out, pk.replace('.pkl', '_yahoo.pkl')); print(pk, len(out), 'of', len(px), flush=True)
