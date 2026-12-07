"""0라운드: 기준 전략 재현 + R 배수·상위 10건 비중·로버스트 척도·E-비율"""
import time; t0 = time.time()
from book2lib import *
print('load', round(time.time() - t0), 's')
rows = []
for nm in ('v5', 'S1', 'VCP'):
    sp, K, f = base(nm); r = go(sp, K, f, record=True)
    d = row(nm, r, **r_stats(r, sp), **robust(r['curve'])); d['E10'], d['nsig'] = eratio(sp['order'], 10); rows.append(d)
    print(nm, {k: d[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'expR', 'q', 'sqn', 'top10', 'rar', 'r3', 'E10')}, flush=True)
for seed in range(3):
    print('random E10', eratio(placebo(SIGB, seed), 10))
pd.DataFrame(rows).to_pickle('b2_r00.pkl'); print('done', round(time.time() - t0), 's')
