import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
base = lambda vmin: (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin)
F3 = MF['ma20'] & MF['ma60']; WE = (GAPDAYS >= 3)[:, None]
sc = vx * (Cl / P(HH[20]))
V3 = base(2) & (NS >= 2)
cands = {'v3': V3, 'v3 + 주말전 2배·1개': V3 | (WE & base(2) & (NS >= 1)), 'v3 + 주말전 1.5배·1개(v2)': V3 | (WE & base(1.5) & (NS >= 1)),
         'v3 + 주말전 기본돌파(2배)': V3 | (WE & base(2)), 'v3 + 주말전 기본돌파(1.5배)': V3 | (WE & base(1.5))}
rows = []
for nm, o in cands.items():
    sp = S(o, sc + np.where(V3, 1000, 0), 'close', hold='next_open')
    r = run(sp, 3, F3); row = dict(rule=nm, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'])
    for s_ in (0.0015, 0.003):
        engine10.SLIP = s_; row[f'slip{s_*100:.2f}'] = run(sp, 3, F3)['cagr']
    engine10.SLIP = 0.0005; rows.append(row)
print(pd.DataFrame(rows).to_string(index=False))
