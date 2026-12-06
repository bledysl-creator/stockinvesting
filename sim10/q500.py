"""① 분기별 500회: v2 주변 변형을 분기(40개) 단위로 평가 + 분기 워크포워드 재학습"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
STR = {'any': (vx >= 5) | (BODY >= 0.12) | (DISP20 >= 0.20) | (R5 >= 0.25), 'vol5': vx >= 5, 'body12': BODY >= 0.12, 'disp20': DISP20 >= 0.20, 'ret25': R5 >= 0.25,
       'any2': ((vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)) >= 2}
MFS = {'ma20': MF['ma20'], 'ma60': MF['ma60'], 'ma20&60': MF['ma20'] & MF['ma60'], 'breadth50': BREADTH > 0.5}
def v2like(hh, vmin, st, clv=0.7):
    o = (Cl > P(HH[hh])) & (BODY >= 0.02) & (CLV >= clv) & (vx >= vmin) & STR[st]
    return S(o, vx * (Cl / P(HH[20])), 'close', hold='next_open', name=f'돌파{hh} 거래량≥{vmin} 강도[{st}] CLV≥{clv}')
grid = []
for hh in (20, 60):
    for vmin in (1.5, 2):
        for st in STR:
            for mf in MFS:
                for K in (2, 3, 5): grid.append(('v2', (hh, vmin, st, 0.7), mf, K))
for vmin in (1.5, 2):
    for st in STR:
        for mf in MFS:
            for K in (2, 3, 5): grid.append(('v2', (20, vmin, st, 0.9), mf, K))
for hh in (20, 60):
    for vx_ in (3, 5):
        for mf in MFS:
            for K in (2, 3, 5): grid.append(('cb', (hh, vx_), mf, K))
for en in ('S1', 'S6'):
    for mf in MFS:
        for K in (3, 5): grid.append(('sw', (en,), mf, K))
for hh in (20, 60):
    for vx_ in (3, 5): grid.append(('cb', (hh, vx_), 'ma20', 10))
grid = grid[:500]; print('runs', len(grid))
rows = []; Q = {}; cache = {}; t0 = time.time()
for rid, (typ, prm, mf, K) in enumerate(grid, 1):
    key = (typ, prm)
    if key not in cache:
        cache.clear()
        cache[key] = v2like(*prm) if typ == 'v2' else closebet(prm[0], prm[1], 0.02, 'next_open') if typ == 'cb' else swing(prm[0], 'ma60')
    sp = cache[key]; r = run(sp, K, MFS[mf])
    m = r['monthly']; mi = pd.PeriodIndex(m.index, freq='M')
    q = (1 + m).groupby(mi.asfreq('Q')).prod() - 1; q = q[q.index >= pd.Period('2017Q1')]
    Q[rid] = q
    rows.append(dict(run=rid, typ=typ, name=(sp['name'] or f'{typ}{prm}'), mf=mf, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'],
                     qwin=round((q > 0).mean() * 100, 1), qmed=round(q.median() * 100, 2), qworst=round(q.min() * 100, 1), qbest=round(q.max() * 100, 1),
                     qsharpe=round(q.mean() / q.std() * 2, 2) if q.std() > 0 else 0))
    if rid % 100 == 0: print(rid, round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); QM = pd.DataFrame(Q).T  # run × quarter
R.to_csv('q500.csv', index=False, encoding='utf-8-sig'); QM.to_pickle('q500_quarters.pkl')
pd.set_option('display.width', 250)
print(R.sort_values('qsharpe', ascending=False).head(15)[['run', 'name', 'mf', 'K', 'cagr', 'IS', 'OOS', 'mdd', 'qwin', 'qmed', 'qworst', 'qsharpe']].to_string(index=False))
# 워크포워드: 매 분기 직전 8분기 성적으로 선택
qs = list(QM.columns)
def wf(score, lookback=8, pick='best', seed=0):
    rng = np.random.default_rng(seed); out = []
    for i in range(lookback, len(qs)):
        hist = QM[qs[i - lookback:i]]
        sc = score(hist)
        if pick == 'best': r_ = sc.idxmax()
        elif pick == 'worst': r_ = sc.idxmin()
        else: r_ = rng.choice(sc.index)
        out.append((str(qs[i]), r_, QM.loc[r_, qs[i]]))
    return pd.DataFrame(out, columns=['q', 'run', 'ret'])
scores = {'누적수익': lambda h: (1 + h).prod(axis=1), '분기 샤프': lambda h: h.mean(axis=1) / h.std(axis=1), '분기 승률+중앙값': lambda h: (h > 0).mean(axis=1) + h.median(axis=1)}
WF = {}
for nm, f in scores.items():
    for lb in (4, 8, 12):
        w = wf(f, lb); WF[f'{nm}/{lb}Q'] = w
for lb in (8,):
    WF['반대: 직전 최악 선택/8Q'] = wf(scores['분기 샤프'], lb, 'worst')
    for sd in range(20): WF[f'무작위 선택#{sd}'] = wf(scores['분기 샤프'], lb, 'random', sd)
fixed = {'고정 v2(#?)': None}
v2id = R[(R.name.str.contains('돌파20 거래량≥1.5 강도[any] CLV≥0.7', regex=False)) & (R.mf == 'ma20') & (R.K == 3)].run.iloc[0]
print('v2 run id', v2id)
start_q = qs[8]
def ann(rets): g = np.prod(1 + np.array(rets)); return (g ** (4 / len(rets)) - 1) * 100
res = []
for k, w in WF.items():
    if k.startswith('무작위'): continue
    w2 = w[w.q >= str(start_q)]; res.append(dict(method=k, cagr=round(ann(w2.ret), 2), qwin=round((w2.ret > 0).mean() * 100, 1), worst=round(w2.ret.min() * 100, 1), switches=int((w2.run != w2.run.shift()).sum())))
rnd = [ann(WF[f'무작위 선택#{sd}'][WF[f'무작위 선택#{sd}'].q >= str(start_q)].ret) for sd in range(20)]
fx = QM.loc[v2id, [q for q in qs if q >= start_q]]
res.append(dict(method='고정 v2 (재학습 없음)', cagr=round(ann(fx.values), 2), qwin=round((fx > 0).mean() * 100, 1), worst=round(fx.min() * 100, 1), switches=0))
res.append(dict(method='무작위 선택(20회 평균)', cagr=round(np.mean(rnd), 2), qwin=None, worst=None, switches=None))
W = pd.DataFrame(res); print(W.to_string(index=False)); print('WF 9개 방법 평균', round(W[W.method.str.contains('/')&~W.method.str.startswith('반대')].cagr.mean(),2))
pd.to_pickle(dict(R=R, QM=QM, WF=WF, W=W, v2id=int(v2id), start_q=str(start_q)), 'q500_all.pkl')
