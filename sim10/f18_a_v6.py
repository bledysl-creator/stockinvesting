"""F18 A 적용(서술): 통과 신호 A2(프로그램 순매수 비율)를 V6 거래에 '하위 1/5 제외' 필터로 붙였을 때 2026년 거래 성과. 신호 판단 시점에 알 수 있는 값만 사용(진입일 전날 장 마감 값)."""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
assert os.environ.get('SIM_END') == '2026-12-18'
import numpy as np, pandas as pd, live_old as LO, engine10 as E
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
from f8_run import run_v
DI = pd.DatetimeIndex(E.DATES); T, N = E.T, E.N; ci = {c: j for j, c in enumerate(E.CODES)}
pg = pd.read_pickle('f16/b_prog.pkl'); pg = pg[pg.code.isin(ci)].copy(); pg['date'] = pd.to_datetime(pg.stck_bsop_date)
for c in ('whol_smtn_ntby_qty', 'acml_vol'): pg[c] = pd.to_numeric(pg[c], errors='coerce')
def M(col):
    p = pg.pivot_table(index='date', columns='code', values=col, aggfunc='last').reindex(DI); o = np.full((T, N), np.nan)
    for c in p.columns: o[:, ci[c]] = p[c].to_numpy()
    return o
q, v = M('whol_smtn_ntby_qty'), M('acml_vol'); PNB = np.where(v > 0, q / v, np.nan)
# 날짜별 유니버스 안 백분위 (0~1)
PCT = np.full((T, N), np.nan)
for t in range(T):
    m = E.UNIV[t] & np.isfinite(PNB[t])
    if m.sum() >= 50: PCT[t, m] = pd.Series(PNB[t, m]).rank(pct=True).to_numpy()
out = {}
out['v5'] = LO.go(LO.SP_V5, 3, LO.F5, record=True, start='2016-12-01', lot=True)
out['vcp'] = LO.go(LO.SP_VCP, 10, LO.STAGE, record=True, start='2016-12-01', lot=True)
for mkt in ('코스피', '코스닥'): out['n52_' + mkt] = run_v(mk(C3, mkt, EX['X2 20일선 이탈'], True, P(TV)))[0]
t0 = int(np.searchsorted(DI, pd.Timestamp('2025-12-23')))
tr0 = pd.DataFrame(out['v5']['trades']); print('거래 열', list(tr0.columns))
rc = [c for c in ('ret', 'r', 'pnl_pct', 'rn') if c in tr0.columns][0]; print('수익 열', rc)
for k, r in out.items():
    tr = pd.DataFrame(r['trades']); tr = tr[tr.t0.astype(int) >= t0].copy()
    if not len(tr): print(k, '2026 거래 없음'); continue
    # 진입 판단에 쓸 수 있는 프로그램 값: v5 는 종가 진입 → 전날, 나머지(다음 날 시가 진입) → 진입 전날 = 신호일
    tt = tr.t0.astype(int).to_numpy() - 1; jj = tr.j.astype(int).to_numpy(); tr['pct'] = PCT[tt, jj]
    a = tr[rc].astype(float); f = tr[~(tr.pct < 0.2)][rc].astype(float); x = tr[tr.pct < 0.2][rc].astype(float)
    print(f'{k:<10} 2026 거래 {len(tr)} 평균 {a.mean()*100:+.2f}% 합 {a.sum()*100:+.1f}%p | 하위 1/5 제외 후 {len(f)} 평균 {f.mean()*100:+.2f}% 합 {f.sum()*100:+.1f}%p | 제외된 {len(x)} 평균 {x.mean()*100 if len(x) else float("nan"):+.2f}% · 값 없음 {tr.pct.isna().sum()}')
    print('    3분위별(전날 프로그램 백분위): ' + ' · '.join(f'{g} n{len(z)} {z[rc].astype(float).mean()*100:+.2f}%' for g, z in tr.dropna(subset=['pct']).groupby(pd.cut(tr.pct.dropna(), [0, 1/3, 2/3, 1], labels=['하', '중', '상']), observed=True)))
