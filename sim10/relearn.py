import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
base = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7)
vx = V / P(VMA20); strong = lambda: (vx >= 5) | (BODY >= 0.12) | (DISP20 >= 0.20) | (Cl / shift(Cl, 5) - 1 >= 0.25)
V2 = {
 'A0 기존 후보: 거래량3배': base & (vx >= 3),
 'R1 강한돌파(거래량5배|몸통12%|이격20%|5일25%)': base & (vx >= 1.5) & strong(),
 'R2 R1 + 60일 고점 돌파': base & (vx >= 1.5) & strong() & (Cl > P(HH[60])),
 'R3 R1 + 정배열': base & (vx >= 1.5) & strong() & (MA[5] > MA[20]) & (MA[20] > MA[60]),
 'R4 거래량5배': base & (vx >= 5),
 'R5 R1 + 코스피 당일 하락 아님': base & (vx >= 1.5) & strong() & (np.r_[0, np.diff(kc)] >= 0)[:, None],
}
rows = []; recs = {}
for nm, o in V2.items():
    sp = S(o, vx * (1 + (Cl / P(HH[20]) - 1)), 'close', hold='next_open')
    for K in (3, 5):
        r = run(sp, K, 'ma20', record=(K == 3))
        if K == 3: recs[nm] = r
        rows.append(dict(rule=nm, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'], final=r['final']))
D2 = pd.DataFrame(rows); print(D2.to_string(index=False))
import engine10
for nm in ('A0 기존 후보: 거래량3배', 'R1 강한돌파(거래량5배|몸통12%|이격20%|5일25%)'):
    sp = S(V2[nm], vx, 'close', hold='next_open')
    for sl in (0.001, 0.0015):
        engine10.SLIP = sl; r = run(sp, 3, 'ma20'); print('슬리피지', sl, nm[:12], r['cagr'], r['IS'], r['OOS'])
    engine10.SLIP = 0.0005
pd.to_pickle(dict(table=rows, recs=recs), 'relearn.pkl')
for nm, r in recs.items(): print(nm[:14], r['yearly'])
