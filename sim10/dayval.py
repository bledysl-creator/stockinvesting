"""단타 기본 매매법 후보 검증: 포트폴리오 · 반기별 · 플라시보 · 비용 스트레스 · 이웃 조건"""
import numpy as np, pandas as pd, intra
from intra import *
X = hourly(); D = X['DAYS']; B = X['B']; O, pC, GAP = X['O'], X['pC'], X['GAP']
i0 = int(np.searchsorted(D, pd.Timestamp('2024-01-01'))); iT = int(np.searchsorted(D, pd.Timestamp('2026-01-01')))
b0H, b0L, b0C = B['H'][:, :, 0], B['L'][:, :, 0], B['C'][:, :, 0]; pos0 = (b0C - b0L) / (b0H - b0L)
PER = pd.Index([f'{d.year}H{1 if d.month <= 6 else 2}' for d in D[i0:]]); PL = list(dict.fromkeys(PER))
def cand(gmin, gmax, p0, tr, ent, ex):
    ok = (GAP >= gmin) & (GAP < gmax) & (b0C > O) & (pos0 >= p0)
    if tr: ok &= pC > X['MA20']
    if ent == 'bar': cond = np.zeros_like(B['C'], bool); cond[:, :, 0] = ok; sg = dict(kind='bar', cond=cond, bmin=0)
    else: sg = dict(kind='stop', lvl=np.where(ok, b0H, np.nan), bmin=1)
    if ex == 'low': r = stop_at_level(X, sg, b0L); eb = np.where(np.isfinite(r), 0 if ent == 'bar' else 1, -1)
    else: eb, r = trades(X, sg, ex, None)
    return eb, r
C = {'D1 큰 갭 첫 봉 확인 (10시 매수, 첫 봉 저가 손절)': (0.05, 0.15, 0.5, True, 'bar', 'low'),
     'D2 갭 3%+ 첫 봉 고가 돌파 (2% 손절)': (0.03, 0.15, 0.7, False, 'stop', 0.02)}
out = {}; res = []
for nm, a in C.items():
    eb, r = cand(*a); sc = GAP
    for fl in ('없음', '지수 20일선 위'):
        for K in (3, 5):
            d, n, rt = portfolio(X, eb, r, sc, K, X['OWNUP'] if fl != '없음' else None, i0)
            g = ((1 + d).groupby(PER).prod() - 1) * 100; c = (1 + d).cumprod()
            row = dict(cand=nm, filt=fl, K=K, n=n, avg=rt.mean() * 100, win=(rt > 0).mean() * 100, total=(c.iloc[-1] - 1) * 100, IS=((1 + d[:iT - i0]).prod() - 1) * 100, OOS=((1 + d[iT - i0:]).prod() - 1) * 100,
                       mdd=(c / c.cummax() - 1).min() * 100, days=(d != 0).mean() * 100, **{p: g[p] for p in PL})
            # 플라시보: 같은 날 같은 수, 무작위 종목을 10시에 사서 종가 매도 (첫 봉 저가 손절 대신 같은 2% 손절)
            res.append(row); out[f'{nm}|{fl}|{K}'] = d
    print(nm, flush=True)
R = pd.DataFrame(res)
# 플라시보 (D1, 지수 필터, K3): 신호 날마다 같은 수의 무작위 종목 10시 종가 매수 → 첫 봉 저가 손절
eb, r = cand(*C['D1 큰 갭 첫 봉 확인 (10시 매수, 첫 봉 저가 손절)']); f = X['OWNUP']
cond_all = np.zeros_like(B['C'], bool); cond_all[:, :, 0] = (b0C > 0); rall = stop_at_level(X, dict(kind='bar', cond=cond_all, bmin=0), b0L)
rng = np.random.default_rng(0); base_d, _, _ = portfolio(X, eb, r, GAP, 3, f, i0)
pl = []
for s in range(200):
    rr = np.full_like(r, np.nan)
    for t in range(i0, len(D)):
        k = int((np.isfinite(r[t]) & f[t]).sum())
        if k:
            pool = np.where(np.isfinite(rall[t]) & X['UNIV'][t])[0]
            if len(pool): rr[t, rng.choice(pool, min(k, len(pool)), replace=False)] = rall[t, rng.choice(pool, min(k, len(pool)), replace=False)] if False else 0
    # 위 0은 자리표시 → 실제 값 채움
    for t in range(i0, len(D)):
        idx = np.where(np.isfinite(rr[t]))[0]; rr[t, idx] = rall[t, idx]
    d, n, _ = portfolio(X, np.zeros_like(eb), rr, rng.random(r.shape), 3, None, i0); pl.append(((1 + d).prod() - 1) * 100)
pl = np.array(pl)
# 비용 스트레스: 슬리피지 2배 = 거래당 추가 0.15%(코스피)~0.2%(코스닥)
sl = np.where(X['ISKQ'], 0.002, 0.001)[None, :]; r_st = (1 + r) * (1 - sl) / (1 + sl) - 1
dst, _, _ = portfolio(X, eb, r_st, GAP, 3, f, i0)
print(R.round(2).to_string(index=False))
print('\n플라시보(같은 날 무작위 종목) 3년: 평균 %.1f%%, 상위 5%% %.1f%%, 최고 %.1f%% ↔ D1 %.1f%%' % (pl.mean(), np.percentile(pl, 95), pl.max(), ((1 + base_d).prod() - 1) * 100))
print('비용 스트레스(슬리피지 2배) D1 지수필터 K3: 3년 %.1f%%' % (((1 + dst).prod() - 1) * 100))
pd.to_pickle(dict(R=R, curves=pd.DataFrame(out), placebo=pl, stress=float(((1 + dst).prod() - 1) * 100), PL=PL), 'dayval.pkl')
