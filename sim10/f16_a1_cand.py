"""F16 A1 대상 종목-일: 2025-12-22~2026-12-21, 유니버스 & 종가 ≥ 전일까지 20일 최고가×0.95 & 거래량 ≥ 20일 평균(전일까지)×1.2 & 당일 상승. 출력 f16/a1_cand.csv"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
import numpy as np, pandas as pd
from book2lib import *
from live_old import dq_ok, F5
t0 = int(np.searchsorted(DATES, pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else '2025-12-22'))); rows = []
for t in range(t0, T - 1):     # 다음 날 시가가 있어야 하므로 마지막 날 제외
    m = UNIV[t] & ~BAD[t] & np.isfinite(Cl[t]) & (Cl[t] >= 0.95 * HH[20][t - 1]) & (V[t] >= 1.2 * VMA20[t - 1]) & (RET[t] > 0)
    for j in np.where(m)[0]:
        rows.append(dict(d=DATES[t].strftime('%Y%m%d'), t=t, code=CODES[j], kq=bool(ISKQ[j]), sigb=bool(SIGB[t, j]), sc=float(SC[t, j]), f_v5=bool(F5[t, j]),
                         dq=bool(dq_ok(t)[j]), limup=bool(LIMUP_C[t, j]), cl=float(Cl[t, j]), nxt_o=float(O[t + 1, j])))
df = pd.DataFrame(rows); df.to_csv(sys.argv[2] if len(sys.argv) > 2 else 'f16/a1_cand.csv', index=False, encoding='utf-8-sig')
print('종목-일', len(df), '· 일수', df.d.nunique(), '· 하루 평균', round(len(df) / df.d.nunique(), 1), '· 종가 v5신호(SIGB)', int(df.sigb.sum()), '· 그중 필터 켜짐', int((df.sigb & df.f_v5).sum()), '· 코스닥 비중', round(df.kq.mean(), 2))
