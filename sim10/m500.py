"""② 월별 500회: 시장 상태 필터 · 자동 중단 · 주말 보유 · 낙폭 일시정지 · K × 강도 → 120개월 평가 + 월 워크포워드"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
base = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 1.5)
STR = {'any': (vx >= 5) | (BODY >= 0.12) | (DISP20 >= 0.20) | (R5 >= 0.25), 'body12': BODY >= 0.12,
       'any2': ((vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)) >= 2}
FIL = {'없음': np.ones(T, bool), '지수>5일선': kc > KMA[5], '지수>10일선': kc > KMA[10], '지수>20일선': kc > KMA[20], '지수>60일선': kc > KMA[60], '지수>120일선': kc > KMA[120],
       '지수 20일 모멘텀>0': KMOM20 > 0, '지수 변동성 낮음': KVOL20 < KVOL_MED, '상승종목>40%': BREADTH > 0.4, '상승종목>50%': BREADTH > 0.5, '상승종목>60%': BREADTH > 0.6,
       '지수>20일선 & 상승종목>50%': (kc > KMA[20]) & (BREADTH > 0.5)}
nxtO = shift(O, -1); NET = nxtO * (1 - FEE - SLIP - TAXV[:, None]) / (Cl * (1 + FEE + SLIP)) - 1
def kill_mask(o):
    """그림자 성과: 직전 20거래일(결과가 확정된) 신호들의 평균 순수익 ≥ 0 일 때만 매매"""
    r = np.where(o & UNIV & ~BAD & ~BAD_NEXT, NET, np.nan)
    s_ = np.nansum(r, 1); c_ = np.sum(np.isfinite(r), 1)
    s_ = np.r_[0, s_[:-1]]; c_ = np.r_[0, c_[:-1]]          # t일 결정 시 t-1일 신호까지만 확정
    rs = pd.Series(s_).rolling(20, min_periods=1).sum(); rc = pd.Series(c_).rolling(20, min_periods=1).sum()
    m = (rs / rc.replace(0, np.nan)).to_numpy(); return ~(m < 0)
grid = []
for f in FIL:
    for st in STR:
        for K in (3, 5):
            for kill in (False, True):
                for wk in ('all', 'no_weekend'): grid.append((f, st, K, kill, wk, None))
for f in FIL:
    for st in STR: grid.append((f, st, 3, False, 'all', 0.10))
for f in FIL:
    for st in STR:
        for kill in (False, True):
            for wk in ('all', 'no_weekend'): grid.append((f, st, 2, kill, wk, None))
for f in FIL:
    for st in STR: grid.append((f, st, 2, False, 'all', 0.10))
grid = grid[:500]; print('runs', len(grid))
rows = []; M = {}; t0 = time.time(); KM = {}
for rid, (f, st, K, kill, wk, pdd) in enumerate(grid, 1):
    o = base & STR[st]
    if wk == 'no_weekend': o = o & (GAPDAYS < 3)[:, None]
    fm = FIL[f].copy()
    if kill:
        if st not in KM: KM[st] = kill_mask(base & STR[st])
        fm = fm & KM[st]
    sp = S(o, vx * (Cl / P(HH[20])), 'close', hold='next_open')
    r = run(sp, K, fm, pause_dd=pdd)
    m = r['monthly']; m = m[m.index >= '2017-01']; M[rid] = m
    rows.append(dict(run=rid, filt=f, strength=st, K=K, kill=kill, weekend=wk, pause=pdd or 0, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'],
                     mwin=round((m > 0).mean() * 100, 1), mflat=round((m == 0).mean() * 100, 1), mmed=round(m.median() * 100, 2), mworst=round(m.min() * 100, 1),
                     msharpe=round(m.mean() / m.std() * np.sqrt(12), 2) if m.std() > 0 else 0))
    if rid % 100 == 0: print(rid, round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); MM = pd.DataFrame(M).T
R.to_csv('m500.csv', index=False, encoding='utf-8-sig'); MM.to_pickle('m500_months.pkl')
pd.set_option('display.width', 250)
print(R.sort_values('msharpe', ascending=False).head(15)[['run', 'filt', 'strength', 'K', 'kill', 'weekend', 'pause', 'cagr', 'IS', 'OOS', 'mdd', 'mwin', 'mworst', 'msharpe']].to_string(index=False))
for c in ('filt', 'strength', 'K', 'kill', 'weekend', 'pause'):
    g = R.groupby(c).agg(cagr=('cagr', 'median'), IS=('IS', 'median'), OOS=('OOS', 'median'), mdd=('mdd', 'median'), msharpe=('msharpe', 'median')).round(2)
    print('\n■', c); print(g.sort_values('msharpe', ascending=False).to_string())
# 월 워크포워드
ms = list(MM.columns); res = []
def ann(x): return (np.prod(1 + np.array(x)) ** (12 / len(x)) - 1) * 100
WFM = {}
for lb in (12, 24, 36):
    for nm, sc in {'누적수익': lambda h: (1 + h).prod(1), '월 샤프': lambda h: h.mean(1) / h.std(1).replace(0, np.nan), '월 승률+중앙값': lambda h: (h > 0).mean(1) + h.median(1)}.items():
        out = []
        for i in range(36, len(ms)):
            h = MM[ms[i - lb:i]]; r_ = sc(h).idxmax(); out.append((ms[i], r_, MM.loc[r_, ms[i]]))
        w = pd.DataFrame(out, columns=['m', 'run', 'ret']); WFM[f'{nm}/{lb}M'] = w
        res.append(dict(method=f'{nm}/{lb}M', cagr=round(ann(w.ret), 2), mwin=round((w.ret > 0).mean() * 100, 1), worst=round(w.ret.min() * 100, 1), switches=int((w.run != w.run.shift()).sum())))
out = []
for i in range(36, len(ms)):
    h = MM[ms[i - 24:i]]; r_ = (h.mean(1) / h.std(1)).idxmin(); out.append(MM.loc[r_, ms[i]])
res.append(dict(method='반대: 직전 최악 선택/24M', cagr=round(ann(out), 2), mwin=round((np.array(out) > 0).mean() * 100, 1), worst=round(min(out) * 100, 1)))
rng = np.random.default_rng(0); rr = [ann([MM.iloc[rng.integers(len(MM)), i] for i in range(36, len(ms))]) for _ in range(50)]
res.append(dict(method='무작위 선택(50회 평균)', cagr=round(np.mean(rr), 2)))
v2id = R[(R.filt == '지수>20일선') & (R.strength == 'any') & (R.K == 3) & (~R.kill) & (R.weekend == 'all') & (R.pause == 0)].run.iloc[0]
fx = MM.loc[v2id, ms[36:]]; res.append(dict(method='고정 v2', cagr=round(ann(fx.values), 2), mwin=round((fx > 0).mean() * 100, 1), worst=round(fx.min() * 100, 1), switches=0))
W = pd.DataFrame(res); print(W.to_string(index=False)); print('WF 평균', round(W[W.method.str.contains('M$')&~W.method.str.startswith('반대')].cagr.mean(), 2))
# 달력 효과 (v2 고정)
v2m = MM.loc[v2id]; cal = pd.DataFrame(dict(m=v2m.index.str[5:7].astype(int), y=v2m.index.str[:4].astype(int), r=v2m.values * 100))
cal['half'] = np.where(cal.y < 2022, 'IS', 'OOS')
print(cal.pivot_table(index='m', columns='half', values='r', aggfunc='mean').round(2).T.to_string())
pd.to_pickle(dict(R=R, MM=MM, WFM=WFM, W=W, v2id=int(v2id), cal=cal), 'm500_all.pkl')
