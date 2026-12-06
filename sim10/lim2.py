import os, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
base = lambda vmin: (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin)
UP = RET >= 0.295; sc = vx * (Cl / P(HH[20]))
F3 = MF['ma20'] & MF['ma60']
R = {'종가베팅 3배': (closebet(20, 3, 0.02, 'next_open')['order'], MF['ma20']), 'v2': (base(1.5) & (NS >= 1), MF['ma20']), 'v3': (base(2) & (NS >= 2), F3), '기본 돌파(1.5배)': (base(1.5), MF['ma20'])}
for nm, (o, fm) in R.items():
    a = run(S(o, sc, 'close', hold='next_open'), 3, fm, record=True); b = run(S(o & ~UP, sc, 'close', hold='next_open'), 3, fm)
    t = a['trades']; u = UP[t.t0, t.j]
    print(sys.argv[1], nm, '| 전체', a['cagr'], '| 상한가 제외', b['cagr'], b['IS'], b['OOS'], b['mdd'], '| 상한가 거래', int(u.sum()), '/', len(t), '손익비중 %.0f%%' % (t.pnl[u].sum() / t.pnl.sum() * 100))
