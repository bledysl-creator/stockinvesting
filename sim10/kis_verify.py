"""KIS API로 시뮬레이션 가격 데이터 검증 (비판적 점검 1단계): 코스피 무작위 40종목 × 최근 약 6개월, KIS 수정주가 vs 우리 DB 종가"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
from kis import KIS
db = pd.read_pickle('prices10.pkl'); codes = [c for c in db if c not in ('KOSPI', 'KOSDAQ')]
rng = np.random.default_rng(20261218); pick = list(rng.choice(codes, 40, replace=False)) + ['005930', '000660']
k = KIS(); rows = []
for c in pick:
    try:
        kd = pd.DataFrame(k.daily(c, '20260701', '20261218'))
    except Exception as e:
        rows.append(dict(code=c, err=str(e)[:60])); continue
    if kd.empty: rows.append(dict(code=c, err='KIS 자료 없음')); continue
    kd.index = pd.to_datetime(kd.d); s = db[c]['Close']; j = kd.index.intersection(s.index)
    if not len(j): rows.append(dict(code=c, err='겹치는 날 없음')); continue
    r = (s.loc[j] / kd.c.loc[j] - 1).abs()
    rows.append(dict(code=c, days=len(j), kis_only=len(kd.index.difference(s.index)), db_only=int(((s.index >= kd.index.min()) & (s.index <= kd.index.max()) & ~s.index.isin(kd.index)).sum()),
                     max_gap=float(r.max()), n_off=int((r > 0.005).sum()), first_off=str(r[r > 0.005].index.min().date()) if (r > 0.005).any() else ''))
df = pd.DataFrame(rows); df.to_csv('kis_verify.csv', index=False, encoding='utf-8-sig')
ok = df[df.get('err').isna()] if 'err' in df else df
print('검증 종목', len(df), '· 비교 가능', len(ok), '· 오류', len(df) - len(ok))
print('종가 0.5% 넘게 다른 날이 있는 종목', int((ok.n_off > 0).sum()), '· 최대 차이', f"{ok.max_gap.max():.2%}")
print(ok.sort_values('max_gap', ascending=False).head(8).to_string(index=False))
