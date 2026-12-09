"""실전 신호(live_old.ranked) vs 백테스트 엔진 진입 종목 대조 — 2024-01 ~ 마지막 날"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8')
import live_old as LO
from live_old import *
r5 = go(LO.SP_V5, 3, LO.F5, start='2024-01-02', record=True)
tr = pd.DataFrame(r5['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
bad = 0; days = sorted(set(tr.t0))
for t in days:
    eng = set(tr[tr.t0 == t].j); live = set(LO.ranked(LO.SP_V5['order'], LO.SP_V5['score'], LO.F5, t)[:3])
    if eng != live: bad += 1; print('v5 다름', DATES[t].date(), [CODES[j] for j in eng], [CODES[j] for j in live])
print(f'v5: 진입일 {len(days)}일 중 불일치 {bad}일')
rv = go(LO.SP_VCP, 10, LO.STAGE, start='2024-01-02', record=True)
tv = pd.DataFrame(rv['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
ok = 0; n = 0
for t in sorted(set(tv.t0)):
    lv = LO.ranked(LO.SP_VCP['order'], LO.SP_VCP['score'], LO.STAGE, t)
    for j in tv[tv.t0 == t].j: n += 1; ok += j in lv
print(f'VCP: 엔진 진입 {n}건 중 실전 후보에 포함 {ok}건 (보유 중 종목·남은 자리 때문에 순위는 다를 수 있음)')
print('VCP 엔진 마지막 보유', rv['open_pos'])
