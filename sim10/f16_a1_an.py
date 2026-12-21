"""F16 A1 분석: 15:10 봉 vs 종가 봉에 같은 v5 신호식(SIGB) 적용. 출력 f16_a1.log"""
import os, sys, glob, json; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
import numpy as np, pandas as pd
from book2lib import *
from live_old import dq_ok, F5
COST = 0.0033
rd = lambda f: pd.read_csv(f, dtype={'code': str, 'd': str}) if os.path.exists(f) else pd.DataFrame()
cand = pd.concat([rd('f16/a1_cand.csv'), rd('f16/a1_cand_ext.csv')], ignore_index=True); bars = pd.concat([rd('f16/a1_bars.csv'), rd('f16/a1_bars_ext.csv')], ignore_index=True)
assert os.environ.get('SIM_END') == '2026-12-21', 'SIM_END=2026-12-21 로 실행 (12/04 이후 날짜 인덱스)'
df = cand.merge(bars, on=['d', 'code'], how='inner'); df = df[df.err.fillna('') == ''].copy()
idx = {c: j for j, c in enumerate(CODES)}; J = df.code.map(idx).to_numpy(); Tt = df.t.to_numpy().astype(int)
pc, hh, vm, c5, ma20 = Cl[Tt - 1, J], HH[20][Tt - 1, J], VMA20[Tt - 1, J], Cl[Tt - 5, J], MA[20][Tt, J]
def sig(C, H, L, V, O):
    ret = C / pc - 1; vxx = V / vm; body = (C - O) / O; rng = H - L; clv = np.where(rng > 0, (C - L) / np.where(rng > 0, rng, 1), 0.5)
    disp = C / (ma20 + (C - df.C_day.to_numpy()) / 20) - 1; r5 = C / c5 - 1
    ns = (ret >= 0.15).astype(int) + (vxx >= 5) + (body >= 0.12) + (disp >= 0.2) + (r5 >= 0.25)
    s = (C > hh) & (body >= 0.02) & (clv >= 0.7) & (vxx >= 2) & (ns >= 2)
    return s, vxx * (C / hh), ret
O_ = df.O.to_numpy()
s_c, sc_c, _ = sig(df.C_day.to_numpy(), df.H_day.to_numpy(), df.L_day.to_numpy(), df.V_day.to_numpy(), O_)
s_m, sc_m, ret_m = sig(df.C1510.to_numpy(), df.H1510.to_numpy(), df.L1510.to_numpy(), df.V1510.to_numpy(), O_)
print('== 교차 검증 1: 종가 봉에 다시 적용한 신호식 vs 엔진 SIGB ==')
print('일치', int((s_c == df.sigb.to_numpy()).sum()), '/', len(df), '· 불일치', int((s_c != df.sigb.to_numpy()).sum()))
el = df.dq.to_numpy() & ~df.limup.to_numpy()
df['s_close'] = s_c & el; df['s_1510'] = s_m & el & (ret_m < 0.295); df['sc_c'] = sc_c; df['sc_m'] = sc_m
df['r'] = df.nxt_o / df.C_day - 1; df['rn'] = (1 + df.r) * (1 - COST) - 1; df['drift'] = df.C_day / df.C1510 - 1
print('\n해석 불가(15:10 고저가 미확정) 종목-일', int(df.unresolved.fillna(False).sum()), '· 추가 조회 평균', round(df.n_extra.mean(), 2))
for nm, fm in (('전체 날', np.ones(len(df), bool)), ('v5 필터 켜진 날', df.f_v5.to_numpy()), ('필터 꺼진 날(V5L)', ~df.f_v5.to_numpy())):
    x = df[fm]; b = x[x.s_close & x.s_1510]; co = x[x.s_close & ~x.s_1510]; mo = x[~x.s_close & x.s_1510]
    print(f'\n== {nm} ==')
    print(f'둘 다 {len(b)} · 종가에만 {len(co)} · 15:10에만 {len(mo)} → 종가 신호 중 15:10에 잡힌 비율 {len(b) / max(1, len(b) + len(co)):.0%}')
    for g, y in (('둘 다', b), ('종가에만(놓친 것)', co), ('15:10에만(잘못 산 것)', mo)):
        if len(y): print(f'  {g:<14} n={len(y):4d} 다음 날 시가 수익 평균 {y.r.mean():+.2%} (비용 후 {y.rn.mean():+.2%}) 승률 {(y.rn > 0).mean():.0%} · 15:10→종가 {y.drift.mean():+.2%}')
# 포트폴리오: 날마다 상위 3 (점수 순), 종가 판단 vs 15:10 판단, 둘 다 종가 매수 → 다음 날 시가 매도
def port(mask_col, sc_col, fm):
    x = df[fm & df[mask_col]]; days = sorted(df[fm].d.unique()); R = []
    for d in days:
        y = x[x.d == d].sort_values(sc_col, ascending=False).head(3); R.append(y.rn.sum() / 3 if len(y) else 0.0)
    R = np.array(R); return (1 + R).prod() - 1, (R != 0).sum(), R
print('\n== 포트폴리오 (상위 3, 각 1/3, 비용 후, 1년) ==')
for nm, fm in (('v5 필터 켜진 날', df.f_v5.to_numpy()), ('필터 꺼진 날(V5L 방식)', ~df.f_v5.to_numpy())):
    a = port('s_close', 'sc_c', fm); b = port('s_1510', 'sc_m', fm)
    print(f'{nm}: 종가 판단(백테스트) {a[0]:+.1%} (거래일 {a[1]}) · 15:10 판단(실전) {b[0]:+.1%} (거래일 {b[1]}) · 차이 {b[0] - a[0]:+.1%}p')
df.to_csv('f16/a1_result.csv', index=False, encoding='utf-8-sig')
# 교차 검증 2: 우리 1분봉 수집 DB(12/10~)
print('\n== 교차 검증 2: KIS 재구성 15:10 vs 우리 실시간 1분봉 기록 ==')
rows = []
for f in sorted(glob.glob('live/minute/*.pkl')):
    d = os.path.basename(f)[:8]; x = df[df.d == d]
    if not len(x): continue
    m = pd.read_pickle(f); m = m[m.ts.dt.strftime('%H:%M') == '15:10'].drop_duplicates('code', keep='last').set_index('code')
    for _, r in x.iterrows():
        if r.code in m.index: z = m.loc[r.code]; rows.append(dict(d=d, code=r.code, c=r.C1510 / z.price - 1, h=r.H1510 / z.high - 1, l=r.L1510 / z.low - 1, v=r.V1510 / z.vol - 1))
z = pd.DataFrame(rows)
if len(z): print('비교', len(z), '종목-일 · 차이 중앙값/최대(절대) — 가격', f'{z.c.abs().median():.2%}/{z.c.abs().max():.2%}', '고가', f'{z.h.abs().median():.2%}/{z.h.abs().max():.2%}', '저가', f'{z.l.abs().median():.2%}/{z.l.abs().max():.2%}', '거래량', f'{z.v.abs().median():.1%}/{z.v.abs().max():.1%}')
# 교차 검증 3: 실제 15:10 신호 파일
print('\n== 교차 검증 3: 실제 15:10 신호 파일 vs 재현 ==')
for f in sorted(glob.glob('live/signal_*_live.json')):
    d = f.split('_')[1].replace('-', ''); s = json.load(open(f, encoding='utf-8')); x = df[(df.d == d) & df.s_1510]
    live = sorted({y['code'] for k in ('v5_buy', 'v5e_buy', 'v5l_buy') for y in s.get(k, [])} | set(s.get('v5_more', [])))
    print(d, '실제', live, '· 재현', sorted(x.code))
