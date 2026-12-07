"""모멘텀 단타 겹치기 탐색: 2024~2025로 고르고 2026에 확인"""
import numpy as np, pandas as pd, itertools, time
from intra import *
X = hourly(); D = X['DAYS']; i0 = int(np.searchsorted(D, pd.Timestamp('2024-01-01'))); iT = int(np.searchsorted(D, pd.Timestamp('2026-01-01')))
B = X['B']; O, pC, GAP = X['O'], X['pC'], X['GAP']
b0H, b0L, b0C = B['H'][:, :, 0], B['L'][:, :, 0], B['C'][:, :, 0]
pos0 = (b0C - b0L) / (b0H - b0L)
PER = np.array([f'{d.year}H{1 if d.month <= 6 else 2}' for d in D]); PL = ['2024H1', '2024H2', '2025H1', '2025H2', '2026H1', '2026H2']
grid = list(itertools.product((0.02, 0.03, 0.05), (0.15, 0.30), (0.5, 0.7, 0.85), ('없음', '20일선 위', '20일 고점 근처'), (0, 1.5, 2), ('10시 종가', '첫 봉 고가 돌파'), ('합계', '코스피'), ('종가', '첫 봉 저가 손절', '2% 손절')))
print('조합', len(grid)); rows = []; t0 = time.time()
for gmin, gmax, p0, tr, vr, ent, mk, ex in grid:
    ok = (GAP >= gmin) & (GAP < gmax) & (pos0 >= p0) & (b0C > O)
    if tr == '20일선 위': ok &= pC > X['MA20']
    if tr == '20일 고점 근처': ok &= pC >= X['HH20'] * 0.95
    if vr: ok &= X['pVR'] >= vr
    if mk == '코스피': ok &= ~X['ISKQ'][None, :]
    if ent == '10시 종가':
        cond = np.zeros_like(B['C'], bool); cond[:, :, 0] = ok; sg = dict(kind='bar', cond=cond, bmin=0)
    else:
        sg = dict(kind='stop', lvl=np.where(ok, b0H, np.nan), bmin=1)
    if ex == '첫 봉 저가 손절':
        r = stop_at_level(X, sg, b0L)
    else:
        r = trades(X, sg, 0.02 if ex == '2% 손절' else None, None)[1]
    for fl in ('없음', '지수 20일선 위'):
        rr = np.where(X['OWNUP'], r, np.nan) if fl != '없음' else r
        row = dict(gmin=gmin, gmax=gmax, p0=p0, tr=tr, vr=vr, ent=ent, mk=mk, ex=ex, filt=fl)
        for p in PL:
            v = rr[PER == p]; v = v[np.isfinite(v)]; row['n' + p] = len(v); row[p] = v.mean() * 100 if len(v) else np.nan
        v = rr[i0:iT]; v = v[np.isfinite(v)]; row['nIS'] = len(v); row['IS'] = v.mean() * 100 if len(v) else np.nan; row['ISwin'] = (v > 0).mean() * 100 if len(v) else np.nan
        v = rr[iT:]; v = v[np.isfinite(v)]; row['nOOS'] = len(v); row['OOS'] = v.mean() * 100 if len(v) else np.nan
        rows.append(row)
    if len(rows) % 400 == 0: print(len(rows), round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); R['ISpos'] = (R[PL[:4]] > 0).sum(1); R.to_pickle('combo_intra.pkl')
pd.set_option('display.width', 250)
q = R[(R.nIS >= 150)]
print('\n2024~25 거래 150건 이상 조합', len(q), '| 2024~25 평균 플러스', (q.IS > 0).sum(), '| 그중 2026도 플러스', ((q.IS > 0) & (q.OOS > 0)).sum())
for c in ('gmin', 'gmax', 'p0', 'tr', 'vr', 'ent', 'mk', 'ex', 'filt'): print('\n■', c); print(q.groupby(c)[['IS', 'OOS']].median().round(3).to_string())
top = q[q.ISpos == 4].sort_values('IS', ascending=False).head(15)
print('\n2024~25 반기 4개 모두 플러스 + 평균 상위 15 → 2026'); print(top[['gmin', 'gmax', 'p0', 'tr', 'vr', 'ent', 'mk', 'ex', 'filt', 'nIS', 'IS', 'ISwin', 'nOOS', 'OOS'] + PL].round(2).to_string(index=False))
print('rank corr IS vs OOS', round(q.IS.rank().corr(q.OOS.rank()), 2))
