"""v5e 기준선 (10년 백테스트): v5 메인 거래 vs v5e 가 추가한 거래 (20일선 위·60일선 아래) — 분기별 분포 → live/v5e_baseline.json"""
import sys, json; sys.stdout.reconfigure(encoding='utf-8')
from book2lib import *
from book2lib import go
sp, K, F = base('v5'); F5E = own(kc > KMA[20], kq > KQMA[20])
a = go(sp, K, F, record=True)['trades']; b = go(sp, K, F5E, record=True)['trades']
key = lambda t: set(zip(t.t0.astype(int), t.j.astype(int)))
ex = b[[k not in key(a) for k in zip(b.t0.astype(int), b.j.astype(int))]].copy()
ex['q'] = pd.PeriodIndex(DATES[ex.t0.astype(int)], freq='Q'); g = ex.groupby('q').ret.mean()
out = dict(v5_avg=round(a.ret.mean() * 100, 3), extra_n=len(ex), extra_avg=round(ex.ret.mean() * 100, 3), extra_win=round((ex.ret > 0).mean() * 100, 1),
           q_n=int(len(g)), q_pos=round((g > 0).mean() * 100, 1), by_q={str(k): round(v * 100, 2) for k, v in g.items()})
json.dump(out, open('live/v5e_baseline.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(out)
