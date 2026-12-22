"""F18 A 교차 검증: 프로그램 순매수 비율(A2)이 당일 수익·회전율·5일 수익의 대리인지 — 날짜별 횡단면 회귀(Fama-MacBeth, 순위 변수) · 시장별. 출력 f18_a2.log"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
assert os.environ.get('SIM_END') == '2026-12-18'
import numpy as np, pandas as pd, engine10 as E
DI = pd.DatetimeIndex(E.DATES); T, N = E.T, E.N; ci = {c: j for j, c in enumerate(E.CODES)}
pg = pd.read_pickle('f16/b_prog.pkl'); pg = pg[pg.code.isin(ci)].copy(); pg['date'] = pd.to_datetime(pg.stck_bsop_date)
def M(col):
    pg[col] = pd.to_numeric(pg[col], errors='coerce'); p = pg.pivot_table(index='date', columns='code', values=col, aggfunc='last').reindex(DI); o = np.full((T, N), np.nan)
    for c in p.columns: o[:, ci[c]] = p[c].to_numpy()
    return o
q, v = M('whol_smtn_ntby_qty'), M('acml_vol'); PNB = np.where(v > 0, q / v, np.nan)
Cl, O = E.Cl, E.O; prev = np.vstack([np.full((1, N), np.nan), Cl[:-1]]); R0 = Cl / prev - 1
C5 = np.vstack([np.full((5, N), np.nan), Cl[:-5]]); R5 = Cl / C5 - 1
TO = E.V * Cl; TO = TO / pd.DataFrame(TO).rolling(20, min_periods=10).mean().to_numpy()       # 거래대금 / 20일 평균
INTRA = Cl / O - 1
Y = np.full((T, N), np.nan); Y[:-1] = Cl[1:] / O[1:] - 1                                    # 다음 날 시가→종가
t0 = int(np.searchsorted(DI, pd.Timestamp('2025-12-22')))
def nw(x, lag=1):
    x = np.asarray(x); e = x - x.mean(); n = len(x); s = e @ e / n
    for l in range(1, lag + 1): s += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    return x.mean(), x.mean() / np.sqrt(s / n)
from book2lib import KSM as KS
for mlab, mm in (('전체', np.ones(N, bool)), ('코스피', KS), ('코스닥', ~KS)):
    if mm is None: continue
    for nm, X in (('PNB 단독', [PNB]), ('PNB + 당일 수익', [PNB, R0]), ('PNB + 당일·5일 수익·회전율·장중', [PNB, R0, R5, TO, INTRA])):
        B = []
        for t in range(t0, T - 1):
            m = E.UNIV[t] & mm & np.isfinite(Y[t]) & ~E.BAD[t]
            for x in X: m &= np.isfinite(x[t])
            if m.sum() < 50: continue
            y = Y[t, m] - Y[t, m].mean(); Z = np.c_[np.ones(m.sum()), *[pd.Series(x[t, m]).rank(pct=True).to_numpy() - 0.5 for x in X]]
            B.append(np.linalg.lstsq(Z, y, rcond=None)[0][1:])
        B = np.array(B); out = ' · '.join(f'{n} {nw(B[:, i])[0]*100:+.3f}% (t={nw(B[:, i])[1]:+.2f})' for i, n in enumerate(['PNB', '당일', '5일', '회전율', '장중'][:B.shape[1]]))
        print(f'{mlab:<4} {nm:<24} 일수 {len(B)} | 순위 1단위(하위→상위) 계수: {out}', flush=True)
