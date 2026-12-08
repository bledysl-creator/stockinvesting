"""새 학습 500회 × 구간 (시드 5천만, 정수 주식). 사용: python f_sim500.py W|M|Q|Y1|Y3|Y5
W/M/Q: 무작위 시작 구간 500개(현금 시작). Y1/Y3/Y5: 끝 2026-12-04 고정, 시작 지연 0~19일 · 슬리피지 0.5~3배 · 신호 10% 체결 실패 몬테카를로.
같은 난수를 OLD·N1에 공통 적용. 결과: f500_<H>.pkl"""
import sys, time
from f_lib import *
H = sys.argv[1]; LEN = {'W': 5, 'M': 21, 'Q': 63, 'Y1': 245, 'Y3': 735, 'Y5': 1225}[H]
rng = np.random.default_rng({'W': 1, 'M': 2, 'Q': 3, 'Y1': 4, 'Y3': 5, 'Y5': 6}[H])
t0 = time.time(); rows = []
end_i = T - 1
WD = DATES.weekday.to_numpy()
if H == 'W':
    mons = np.where((WD == 0) & (np.arange(T) >= S0 + 1) & (np.arange(T) <= end_i - 5))[0]
    starts = rng.choice(mons, 500, replace=len(mons) < 500)
elif H in ('M', 'Q'):
    starts = rng.integers(S0 + 1, end_i - LEN, 500)
def wstat(c, seed):
    a = np.r_[seed, c.values]; return a[-1] / seed - 1, (a / np.maximum.accumulate(a) - 1).min()
for k in range(500):
    if H in ('W', 'M', 'Q'):
        s = int(starts[k]); e = s + LEN - 1
        if H == 'W': e = s + int(np.searchsorted(DATES[s:s + 7], DATES[s] + pd.Timedelta(days=5))) - 1
        slipm, drop, off = 1.0, None, 0
    else:
        off = int(rng.integers(0, 20)); s = end_i - LEN + 1 + off; e = end_i
        slipm = float(rng.uniform(0.5, 3.0)); drop = rng.random((T, N)) < 0.10
    st, en = DATES[s], DATES[e]
    co, rs = run_old(start=st, end=en, drop=drop, slipm=slipm)
    cn, rn = run_n1(start=st, end=en, drop=drop, slipm=slipm)
    cp = overlay(pd.concat([pd.Series([SEED0], index=[DATES[s - 1]]), cn]), pd.concat([pd.Series([0.0], index=[DATES[s - 1]]), rn['expo']])).iloc[1:]
    cm = (co + cn) / 2
    d = dict(H=H, k=k, start=st, end=en, off=off, slipm=round(slipm, 2), idx=kc[e] / kc[s - 1] - 1,
             idx_reg=bool(KREG.iloc[s - 1]), idx_vol=float(KVOL20[s - 1]), kq_idx=kq[e] / kq[s - 1] - 1,
             n_old=sum(r['n'] for r in rs.values()), n_v5=rs['v5']['n'], n_vcp=rs['VCP-WF2']['n'], n_new=rn['n'],
             expo_new=float(rn['expo'].mean()), expo_old=float((rs['v5']['expo'] * 0.7 + rs['VCP-WF2']['expo'] * 0.3).mean()))
    for nm, c in (('OLD', co), ('N1', cn), ('N1p', cp), ('MIX', cm), ('v5', rs['v5']['curve'] / 0.7), ('VCP', rs['VCP-WF2']['curve'] / 0.3)):
        r_, m_ = wstat(c, SEED0); d[f'r_{nm}'] = r_; d[f'dd_{nm}'] = m_
    rows.append(d)
    if k % 50 == 49:
        pd.to_pickle(pd.DataFrame(rows), f'f500_{H}.pkl'); print(H, k + 1, round(time.time() - t0), flush=True)
pd.to_pickle(pd.DataFrame(rows), f'f500_{H}.pkl'); print('done', H, round(time.time() - t0))
