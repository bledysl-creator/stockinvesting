import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
exec(open('real.py', encoding='utf-8').read().split('rows = []; t0')[0])
base = sig(); rk = SC / np.nanmedian(np.where(base, SC, np.nan)); SQ = np.sqrt(rk)
UP = RET >= 0.295   # 상한가 마감(전일 대비 +29.5% 이상)
NEAR = (RET >= 0.25) & ~UP
r = run(S(base, SC + RANKB, 'close', hold='next_open'), 5, OWN, max_part=0.01, sizer=SQ, size_cap=2.0, record=True); tr = r['trades']
tr['up'] = UP[tr.t0, tr.j]; tr['near'] = NEAR[tr.t0, tr.j]; tr['kq'] = ISKQ[tr.j]
print('v4.1', r['cagr'], r['n']); print(tr.groupby(['up']).agg(n=('ret', 'size'), avg=('ret', 'mean'), pnl=('pnl', 'sum')).assign(avg=lambda x: x.avg * 100, pnl=lambda x: x.pnl / 1e8).round(3))
print(tr.groupby(['near']).agg(n=('ret', 'size'), avg=('ret', 'mean')).assign(avg=lambda x: x.avg * 100).round(3))
print('총 손익(억)', tr.pnl.sum() / 1e8)
for nm, o in (('상한가 제외', base & ~UP), ('상한가·+25% 이상 제외', base & ~UP & ~NEAR)):
    for K in (3, 5):
        x = run(S(o, SC + RANKB, 'close', hold='next_open'), K, OWN, max_part=0.01, sizer=SQ, size_cap=2.0)
        print(nm, K, x['cagr'], x['IS'], x['OOS'], x['mdd'], x['n'])
