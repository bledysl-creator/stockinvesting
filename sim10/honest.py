"""현실 조건(상한가 매수 불가) 재학습 탐색: 시장 × 강한 조건 정의 × 겹침 수 × 거래량 × 당일 상승 하한 × 필터 × K"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
OWN = np.where(ISKQ[None, :], kqU[:, None], ksU[:, None]); NONE = np.ones((T, N), bool)
MK = {'코스피': ~ISKQ, '코스닥': ISKQ, '두 시장': np.ones(N, bool)}
def strong(dth):
    return [(RET >= 0.15), (vx >= 5), (BODY >= 0.12), (DISP20 >= dth), (R5 >= 0.25)]
SC = vx * (Cl / P(HH[20])); RB = np.where(ISKQ[None, :], 0, 1e6)
grid = [(mk, need, vmin, dth, r1, flt, K) for mk in MK for need in (1, 2, 3) for vmin in (1.5, 2, 3) for dth in (0.2, 0.3) for r1 in (0, 0.10) for flt in ('각자 지수', '없음') for K in (2, 3, 5)]
print('runs', len(grid)); rows = []; Qs = {}; t0 = time.time(); cache = {}
for rid, (mk, need, vmin, dth, r1, flt, K) in enumerate(grid, 1):
    key = (mk, need, vmin, dth, r1)
    if key not in cache:
        cache.clear(); ns = sum(x.astype(int) for x in strong(dth))
        cache[key] = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin) & (ns >= need) & (RET >= r1) & MK[mk][None, :]
    r = run(S(cache[key], SC + RB, 'close', hold='next_open'), K, OWN if flt == '각자 지수' else NONE, max_part=0.01)
    m = r['monthly']; m = m[m.index >= '2017-01']; q = (1 + m).groupby(pd.PeriodIndex(m.index, freq='M').asfreq('Q')).prod() - 1; Qs[rid] = q
    isq, ooq = q[q.index < pd.Period('2022Q1')], q[q.index >= pd.Period('2022Q1')]
    rows.append(dict(run=rid, mk=mk, need=need, vmin=vmin, dth=dth, r1=r1, filt=flt, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'],
                     isQS=isq.mean() / isq.std() if isq.std() > 0 else 0, ooQS=ooq.mean() / ooq.std() if ooq.std() > 0 else 0))
    if rid % 100 == 0: print(rid, round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); R.to_csv('honest.csv', index=False, encoding='utf-8-sig'); pd.to_pickle(pd.DataFrame(Qs).T, 'honest_q.pkl')
pd.set_option('display.width', 250)
print('코스피 지수(10.3, IS 8.56/OOS 12.15) 두 기간 초과:', R.groupby('mk').apply(lambda d: ((d.IS > 8.56) & (d.OOS > 12.15)).sum()).to_dict())
for c in ('mk', 'need', 'vmin', 'dth', 'r1', 'filt', 'K'): print('\n■', c); print(R.groupby(c)[['cagr', 'IS', 'OOS', 'mdd']].median().round(2).to_string())
print('\n앞 5년 분기 일관성 상위 10 → 뒤 5년'); top = R.sort_values('isQS', ascending=False).head(10); R['ooPct'] = R.ooQS.rank(pct=True) * 100
print(R.loc[top.index].drop(columns=['run', 'win']).round(2).to_string(index=False))
print('spearman', round(R[['isQS', 'ooQS']].corr('spearman').iloc[0, 1], 2))
print('\n10년 상위 10'); print(R.sort_values('cagr', ascending=False).head(10).drop(columns=['run', 'win']).round(2).to_string(index=False))
