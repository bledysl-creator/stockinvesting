import os, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
base = lambda vmin: (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin)
sc = vx * (Cl / P(HH[20])); mk = lambda o: S(o, sc, 'close', hold='next_open')
R = {'MY v3': (mk(base(2) & (NS >= 2)), MF['ma20'] & MF['ma60']), 'MY v2': (mk(base(1.5) & (NS >= 1)), MF['ma20'])}
out = []
for nm, (sp, fm) in R.items():
    for mp in (None, 0.05, 0.02, 0.01, 0.005):
        r = run(sp, 3, fm, max_part=mp, record=True); tr = r['trades']
        tv = np.array([Cl[t, j] * V[t, j] for t, j in zip(tr.t0, tr.j)])
        out.append(dict(uni=sys.argv[1], rule=nm, cap=mp, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], final=r['final'], medTV=np.median(tv) / 1e8))
        print(out[-1], flush=True)
pd.to_pickle(out, f'cap_{sys.argv[1]}.pkl')
