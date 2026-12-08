"""G1 데이터 자동 점검 — 모든 시뮬레이션 전에 실행. 결과 data_audit.pkl + 콘솔 요약
점검: ① 날짜별 결측 종목 수 ② 거래량 0인데 가격 변동(가짜 정지) ③ 하루 ±31% 초과(액면분할 미반영 의심) ④ OHLC 모순 ⑤ 같은 가격 장기 반복(시세 멈춤) ⑥ 지수 결측·급변"""
import os; os.environ.setdefault('SIM_UNI', 'ALL')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
import engine10 as E
O, H, L, C, V, U, D = E.O, E.H, E.L, E.Cl, E.V, E.UNIV, E.DATES
R = {}
# ① 결측 (유니버스 안)
miss = (~np.isfinite(C) & U).sum(1); R['miss_days'] = pd.Series(miss, index=D)[miss > 5]
R['gapfilled'] = int(E.GAPFILL.sum()) if E.FILLGAP else 0
# ② 거래량 0인데 가격이 전일과 다름
pc = np.vstack([np.full(C.shape[1], np.nan), C[:-1]])
z = (V <= 0) & np.isfinite(C) & np.isfinite(pc) & (np.abs(C / pc - 1) > 0.001) & U
R['zero_vol_moves'] = int(z.sum()); zz = pd.Series(z.sum(1), index=D); R['zero_vol_days_top'] = zz.nlargest(5)
zv = (V <= 0) & np.isfinite(C) & U; R['zero_vol_total'] = int(zv.sum())
R['zero_vol_by_stock'] = pd.Series(zv.sum(0), index=[E.NAMES.get(c, c) for c in E.CODES]).nlargest(8)
# ③ 큰 점프
jmp = np.abs(C / pc - 1) > 0.31
R['jumps'] = int((jmp & U).sum())
ji = np.argwhere(jmp & U)[:200]
R['jump_list'] = [(str(D[t].date()), E.NAMES.get(E.CODES[j], E.CODES[j]), round(float(C[t, j] / pc[t, j] - 1), 3)) for t, j in ji[:30]]
# ④ OHLC 모순
bad = (np.isfinite(H) & np.isfinite(L) & ((H < L) | (C > H * 1.0001) | (C < L * 0.9999) | (O > H * 1.0001) | (O < L * 0.9999))) & U
R['ohlc_bad'] = int(bad.sum())
# ⑤ 시세 멈춤: 같은 종가 10일 이상 연속 + 거래량 > 0
same = pd.DataFrame((C == pc) & (V > 0) & U).rolling(10).sum().to_numpy() >= 10
R['stale10'] = int(same.sum())
# ⑥ 지수
kr = pd.Series(E.kc, index=D).pct_change(); R['idx_big'] = kr[kr.abs() > 0.08]
R['idx_nan'] = int(np.isnan(E.kc).sum())
pd.to_pickle(R, 'data_audit.pkl')
for k, v in R.items():
    print('◆', k); print(v if not isinstance(v, (pd.Series, list)) or len(v) < 40 else v[:40])
