"""일반 인버스(−1배)만: 하락장 판정 → KODEX 인버스 보유, 1,000회 (레버리지 없음)
판정 25 × 청산 5 × 확인 1·3일 × 변동성 필터 × 인버스 손절(없음 / 보유 중 고점 −5%)
2010~2017로 고르고 2018~2026 확인. 코스닥 인버스(251340, 2016-08~)는 상위 규칙만 따로 확인"""
import numpy as np, pandas as pd, itertools, time, warnings; warnings.filterwarnings('ignore')
from inv import P, d, ENT, EXIT, HV, LONG, stats, etf
I1 = etf('114800'); O1, C1 = I1.Open.to_numpy(), I1.Close.to_numpy()
def sim1(ent, ex, conf, vol, trail, O=O1, Cc=C1, dates=d):
    on = np.nan_to_num(ent.astype(float)) > 0
    if conf > 1: on = on & (pd.Series(on.astype(float)).rolling(conf).sum().to_numpy() >= conf)
    if vol: on &= HV[-len(on):] if len(HV) != len(on) else HV
    st = np.zeros(len(on), bool); h = False; pk = 0; lock = False
    for t in range(len(on)):
        if lock and not on[t]: lock = False
        if not h and on[t] and not lock: h = True; pk = Cc[t]
        elif h:
            pk = max(pk, Cc[t])
            if (ex is None and not on[t]) or (ex is not None and ex[t]): h = False
            elif trail and Cc[t] < pk * (1 - trail): h = False; lock = True     # 인버스 손절 → 판정이 한 번 풀릴 때까지 재진입 금지
        st[t] = h
    pos = np.r_[False, st[:-1]]; prev = np.r_[False, pos[:-1]]; pc = np.r_[np.nan, Cc[:-1]]; r = np.zeros(len(on)); cost = 0.00045
    a = pos & ~prev; r[a] = Cc[a] / O[a] * (1 - cost) - 1
    b = pos & prev; r[b] = Cc[b] / pc[b] - 1
    x = ~pos & prev; r[x] = O[x] / pc[x] * (1 - cost) - 1
    return pd.Series(np.nan_to_num(r), index=dates), pd.Series(pos, index=dates)
if __name__ == '__main__':
    lr = LONG.Close.pct_change().fillna(0); hold = stats(lr)
    grid = list(itertools.product(ENT, EXIT, (1, 3), (False, True), (None, 0.05)))
    print('실험', len(grid)); rows = []
    for i, (en, ex, cf, vf, tr) in enumerate(grid, 1):
        r, pos = sim1(ENT[en], EXIT[ex], cf, vf, tr)
        yr = (1 + r).groupby(d.year).prod() - 1
        h = pd.Series(np.where(pos, r, lr), index=d); c = pd.Series(np.where(pos, 0, lr), index=d)
        rows.append(dict(run=i, ent=en, ex=ex, conf=cf, vol=vf, trail=tr or 0, days=pos.mean() * 100, trades=int((pos & ~pos.shift(1, fill_value=False)).sum()), **stats(r),
                         IS=stats(r[:'2017'])['cagr'], OOS=stats(r['2018':])['cagr'], h_cagr=stats(h)['cagr'], h_mdd=stats(h)['mdd'], c_cagr=stats(c)['cagr'], c_mdd=stats(c)['mdd'],
                         **{f'y{y}': v * 100 for y, v in yr.items()}))
    R = pd.DataFrame(rows); R['oop'] = R.OOS.rank(pct=True) * 100; R.to_pickle('inv1x.pkl')
    pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 34)
    print('코스피200 보유', {k: round(v, 1) for k, v in hold.items()})
    print('인버스 단독 연수익 > 0:', int((R.cagr > 0).sum()), '| 앞·뒤 모두 > 0:', int(((R.IS > 0) & (R.OOS > 0)).sum()), '| 순위 상관', round(R.IS.rank().corr(R.OOS.rank()), 2))
    print('보유 + 신호 때 인버스: 낙폭 개선', int((R.h_mdd > hold['mdd']).sum()), '수익 개선', int((R.h_cagr > hold['cagr']).sum()), '| 신호 때 현금: 낙폭 개선', int((R.c_mdd > hold['mdd']).sum()))
    for col in ('ex', 'conf', 'vol', 'trail'): print('\n■', col); print(R.groupby(col)[['cagr', 'IS', 'OOS', 'mdd', 'h_mdd', 'days']].median().round(2).to_string())
    print('\n■ 판정별 (뒤 9년 순)'); print(R.groupby('ent')[['IS', 'OOS', 'mdd', 'days']].median().round(2).sort_values('OOS', ascending=False).head(8).to_string())
    top = R[R.IS > 0].sort_values('IS', ascending=False).head(12)
    print('\n앞 8년 상위 12 → 뒤 9년'); print(top[['ent', 'ex', 'conf', 'vol', 'trail', 'days', 'trades', 'IS', 'OOS', 'oop', 'mdd', 'h_cagr', 'h_mdd']].round(1).to_string(index=False))
    both = R[(R.IS > 0) & (R.OOS > 0)]; print('\n앞·뒤 모두 플러스 규칙의 공통점'); print(both.ent.value_counts().head(6).to_string()); print(both.ex.value_counts().to_string()); print('확인3일', (both.conf == 3).mean().round(2), '손절', (both.trail > 0).mean().round(2))
