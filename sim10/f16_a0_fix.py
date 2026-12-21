"""F16 A0 보정 데이터셋 (실전 DB는 건드리지 않음): 2026-08-03 이후 엔진 전 종목 KIS 일봉(정규장) → f16/kis_overlay.pkl
마지막 날은 12/18까지만 (당일 KIS 일봉은 16시 이후 애프터마켓 가격이 섞임)"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'; os.environ['SIM_END'] = '2026-12-18'
import numpy as np, pandas as pd, engine10 as E, f16_kis as K
t0 = int(np.searchsorted(E.DATES, pd.Timestamp('2026-06-01')))
codes = [c for j, c in enumerate(E.CODES) if E.UNIV[t0:, j].any() or E.px[c].attrs.get('source') == 'naver']
ov = {}
for n, c in enumerate(codes, 1):
    try: r = K.daily(c, '20260801', '20261218')
    except RuntimeError as e: print('실패', c, e); continue
    if r: ov[c] = pd.DataFrame(r).assign(d=lambda x: pd.to_datetime(x.d)).set_index('d').rename(columns=dict(o='Open', h='High', l='Low', c='Close', v='Volume'))
    if n % 200 == 0: print(n, '/', len(codes), K.STATS, flush=True)
pd.to_pickle(ov, os.path.join(K.D, 'kis_overlay.pkl')); print('보정 데이터 완료', len(ov), '종목', K.STATS)
