"""KIS 종목별 투자자 수급(최근 30거래일) → sim10/kis_flow.pkl 누적 (date, code 기준 덮어쓰기). 사용: python tools/kis_flow.py"""
import os, sys, time, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from kis import KIS
SIM = os.path.join(ROOT, 'sim10'); OUT = os.path.join(SIM, 'kis_flow.pkl')
codes = sorted({c for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl') for c in pd.read_pickle(os.path.join(SIM, pk)) if c != 'KOSPI'})
k = KIS(); rows = []; bad = 0; t = time.time()
for i, c in enumerate(codes):
    try: rows += [dict(code=c, **x) for x in k.investor(c)]
    except Exception as e: bad += 1
    if i % 200 == 0: print(i, len(codes), round(time.time() - t), '초', flush=True)
df = pd.DataFrame(rows).dropna(subset=['frgn']); df['date'] = pd.to_datetime(df.d); df = df.drop(columns='d')
if os.path.exists(OUT): old = pd.read_pickle(OUT); df = pd.concat([old, df]).drop_duplicates(['date', 'code'], keep='last')
df.sort_values(['date', 'code']).to_pickle(OUT)
print('완료', len(df), '행', df.code.nunique(), '종목', df.date.min().date(), '~', df.date.max().date(), '실패', bad)
