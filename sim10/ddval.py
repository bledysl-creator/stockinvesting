import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
ns = (RET >= 0.15).astype(int) + (vx >= 5) + (BODY >= 0.12) + (DISP20 >= 0.2) + (R5 >= 0.25)
sigb = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2) & (ns >= 2) & ~ISKQ[None, :]
SC = vx * (Cl / P(HH[20]))
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
s = pd.Series(kc); dd = (s / s.rolling(60).max() - 1 > -0.10).to_numpy()
sq = pd.Series(kq); ddq = (sq / sq.rolling(60).max() - 1 > -0.10).to_numpy()
def own(a, b): return np.where(ISKQ[None, :], b[:, None], a[:, None])
sp = S(sigb, SC, 'close', hold='next_open')
for nm, f in (('v5 기존 (20·60일선 위)', own(ksU, kqU)), ('+ 60일 고점 −10% 이내', own(ksU & dd, kqU & ddq))):
    r = run(sp, 3, f, max_part=0.01); y = r['yearly']
    print(f"{nm:22s} 연 {r['cagr']:.2f}% 앞 {r['IS']:.2f} 뒤 {r['OOS']:.2f} 낙폭 {r['mdd']:.1f} 거래 {r['n']} |", ' '.join(f'{k}:{v*100:+.1f}' for k, v in y.items() if k >= 2017))
