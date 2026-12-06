import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
BS = np.where(ISKQ, 0.001, 0.0005); engine10.SLIPJ = BS
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
OWN = np.where(ISKQ[None, :], kqU[:, None], ksU[:, None])
ns = (RET >= 0.15).astype(int) + (vx >= 5) + (BODY >= 0.12) + (DISP20 >= 0.2) + (R5 >= 0.25)
sigb = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2) & (ns >= 2)
SC = vx * (Cl / P(HH[20])); RB = np.where(ISKQ[None, :], 0, 1e6)
rk = SC / np.nanmedian(np.where(sigb, SC, np.nan)); SQ = np.sqrt(rk)
C = {'v5 코스피 K3': (sigb & ~ISKQ[None, :], 3), 'v5 코스피 K5': (sigb & ~ISKQ[None, :], 5), '두 시장 K3': (sigb, 3), '두 시장 K5': (sigb, 5)}
elig = UNIV & ~BAD & ~LIMUP_C; elig[:S0] = False
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o
res = []; curves = {}; out = {}
for nm, (o, K) in C.items():
    sp = S(o, SC + RB, 'close', hold='next_open'); row = dict(cand=nm)
    for sz_nm, sz in (('균등', None), ('√', SQ)):
        for sl, arr in (('기본', BS), ('스트레스', np.where(ISKQ, 0.003, 0.0015))):
            engine10.SLIPJ = arr; r = run(sp, K, OWN, max_part=0.01, sizer=sz, size_cap=2.0, record=True)
            row[f'{sz_nm}_{sl}'] = r['cagr']; row[f'{sz_nm}_{sl}_mdd'] = r['mdd']
            if sl == '기본': row[f'{sz_nm}_IS'] = r['IS']; row[f'{sz_nm}_OOS'] = r['OOS']; curves[f'{nm}|{sz_nm}'] = r['curve']; out[f'y|{nm}|{sz_nm}'] = r['yearly']
            if sl == '기본' and sz is None: out[f'tr|{nm}'] = r['trades']
    engine10.SLIPJ = BS
    pl = [run(sp, K, OWN, max_part=0.01, order_override=placebo(o, sd))['cagr'] for sd in range(30)]
    row['placebo_mean'] = np.mean(pl); row['placebo_max'] = np.max(pl)
    res.append(row); print(row, flush=True)
out['res'] = pd.DataFrame(res); out['curves'] = curves
# 몬테카를로 (v5 코스피 K3 균등)
c = curves['v5 코스피 K3|균등']; dr = c.pct_change().fillna(c.iloc[0] / 1e8 - 1).values; rng = np.random.default_rng(7); n = len(dr); r1 = []; d1 = []
for _ in range(5000):
    idx = np.concatenate([np.arange(s, s + 20) % n for s in rng.integers(0, n, 13)])[:245]; pth = np.cumprod(1 + dr[idx]); r1.append(pth[-1] - 1); d1.append((pth / np.maximum.accumulate(pth) - 1).min())
r1 = np.array(r1) * 100; d1 = np.array(d1) * 100
out['mc'] = dict(p5=np.percentile(r1, 5), p50=np.percentile(r1, 50), p95=np.percentile(r1, 95), loss=(r1 < 0).mean() * 100, ltk=(r1 < 10.3).mean() * 100, dd50=np.median(d1), dd95=np.percentile(d1, 5))
out['mc1'] = np.round(r1, 1).tolist(); print(out['mc'])
tr = out['tr|v5 코스피 K3']; print('거래', len(tr), '중앙 %.2f 평균 %.2f 상위5%% %.2f 하위5%% %.2f' % tuple(np.r_[tr.ret.median(), tr.ret.mean(), tr.ret.quantile(.95), tr.ret.quantile(.05)] * 100))
tr['y'] = DATES[tr.t0].year; print(tr.groupby('y').ret.agg(['mean', 'count']).assign(mean=lambda x: x['mean'] * 100).round(2).T.to_string())
pd.to_pickle(out, 'v5val.pkl')
