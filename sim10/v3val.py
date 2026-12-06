"""v3 후보(앞 5년 분기 일관성으로만 선택) 반대 검증"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
F = {'ma20': MF['ma20'], 'ma60': MF['ma60'], 'ma20&60': MF['ma20'] & MF['ma60']}
def spec(vmin=2, need=2, strong=None, hh=20):
    st = (NS >= need) if strong is None else strong
    o = (Cl > P(HH[hh])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin) & st
    return S(o, vx * (Cl / P(HH[20])), 'close', hold='next_open')
any1 = (vx >= 5) | (BODY >= 0.12) | (DISP20 >= 0.20) | (R5 >= 0.25)
V2 = spec(1.5, strong=any1); V3 = spec(2, 2)
out = {}
def summ(r): 
    m = r['monthly']; m = m[m.index >= '2017-01']; qq = (1 + m).groupby(pd.PeriodIndex(m.index, freq='M').asfreq('Q')).prod() - 1
    return dict(cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'], final=r['final'],
                qwin=round((qq > 0).mean() * 100, 1), qworst=round(qq.min() * 100, 1), mwin=round((m > 0).mean() * 100, 1), mworst=round(m.min() * 100, 1), yearly=r['yearly'])
b2 = run(V2, 3, 'ma20', record=True); b3 = run(V3, 3, F['ma20&60'], record=True)
out['v2'] = summ(b2); out['v3'] = summ(b3); print('v2', out['v2']); print('v3', out['v3'])
out['curve'] = pd.DataFrame({'v2': b2['curve'], 'v3': b3['curve']}); out['trades3'] = b3['trades']
out['m2'] = b2['monthly']; out['m3'] = b3['monthly']
# 플라시보
elig = UNIV & ~BAD & ~BAD_NEXT; elig[:S0] = False
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o
t0 = time.time(); pl = [run(V3, 3, F['ma20&60'], order_override=placebo(V3['order'], sd))['cagr'] for sd in range(100)]
out['placebo'] = dict(mean=float(np.mean(pl)), max=float(np.max(pl)), vals=list(np.round(pl, 2))); print('placebo', out['placebo']['mean'], out['placebo']['max'], round(time.time() - t0))
# 하루 늦게 / 익일 종가
o_late = shift(V3['order'].astype(float), 1) > 0
out['late1'] = run(V3, 3, F['ma20&60'], order_override=o_late)['cagr']
out['next_close'] = run(dict(V3, hold='next_close'), 3, F['ma20&60'])['cagr']; print('late', out['late1'], 'next_close', out['next_close'])
# 주변 파라미터
nb = []
for vmin in (1.5, 2, 3):
    for need in (2, 3):
        for f in F:
            for K in (2, 3, 4):
                r = run(spec(vmin, need), K, F[f]); nb.append(dict(vmin=vmin, need=need, filt=f, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n']))
nb = pd.DataFrame(nb); out['neighbors'] = nb
print(nb.describe().loc[['min', '50%', 'max'], ['cagr', 'IS', 'OOS', 'mdd']])
print('IS·OOS 모두 코스피(8.6/12.2) 초과', ((nb.IS > 8.56) & (nb.OOS > 12.15)).sum(), '/', len(nb))
# 비용
sl = {}
for s_ in (0.001, 0.0015, 0.002, 0.003):
    engine10.SLIP = s_; sl[f'{s_*100:.2f}%'] = dict(v2=run(V2, 3, 'ma20')['cagr'], v3=run(V3, 3, F['ma20&60'])['cagr'])
engine10.SLIP = 0.0005; out['slip'] = sl; print(sl)
pd.to_pickle(out, 'v3val.pkl')
