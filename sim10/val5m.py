"""근사 검증: 같은 기법·같은 날을 5분봉(실제 경로) / 60분봉 / 일봉(불리하게)으로 계산해 비교 (최근 약 60일)"""
import numpy as np, pandas as pd, intra
from intra import *
X = hourly(); M = pd.read_pickle('pricesM5.pkl')
d5 = sorted(set(pd.concat([pd.Series(M[c].index.normalize()) for c in list(M)[:30]]).unique())); d5 = [d for d in d5 if d in set(X['DAYS'])][1:]
di = np.array([X['DAYS'].get_loc(d) for d in d5]); codes = X['CODES']; N = len(codes)
nb5 = 75; B5 = {k: np.full((len(di), N, nb5), np.nan) for k in 'OHLC'}
pos = {d: i for i, d in enumerate(d5)}
for j, c in enumerate(codes):
    if c not in M: continue
    h = M[c]; dd = h.index.normalize(); k = ((h.index.hour - 9) * 60 + h.index.minute) // 5; ok = dd.isin(d5) & (k >= 0) & (k < nb5)
    ii = np.array([pos[d] for d in dd[ok]])
    for kk, col in zip('OHLC', ('Open', 'High', 'Low', 'Close')): B5[kk][ii, j, k[ok]] = h[col].to_numpy(float)[ok]
B5['O'][:, :, 0] = X['O'][di]
def sub(Xs, Bs, nb):
    Y = {k: (v[di] if isinstance(v, np.ndarray) and v.ndim == 2 and v.shape[0] == len(X['DAYS']) else v) for k, v in Xs.items()}
    Y['B'] = Bs; Y['nb'] = nb; Y['DAYS'] = X['DAYS'][di]; Y['UNIV'] = X['UNIV'][di] & np.isfinite(Bs['O'][:, :, min(1, nb - 1)]); return Y
Y5 = sub(X, B5, nb5); Y60 = sub(X, {k: v[di] for k, v in X['B'].items()}, 6)
Y60['UNIV'] = Y5['UNIV']
Yd = sub(X, {k: X[k][di][:, :, None] for k in 'OHLC'}, 1); Yd['B'] = {k: X[kk][di][:, :, None] for k, kk in zip('OHLC', ('O', 'H', 'L', 'C'))}; Yd['UNIV'] = Y5['UNIV']
S = [s for s in signals(X) if not s['bars']]
rows = []
for sg in S:
    s2 = {k: (v[di] if isinstance(v, np.ndarray) and v.ndim == 2 else v) for k, v in sg.items()}
    for sp, tp in ((None, None), (0.02, None), (0.03, None), (0.02, 0.04), (0.03, 0.06)):
        row = dict(fam=sg['fam'], name=sg['name'], stop=sp or 0, tgt=tp or 0)
        for lab, Y, amb in (('5분봉(실제)', Y5, 'opt'), ('60분봉', Y60, 'opt'), ('일봉 불리', Yd, 'pess'), ('일봉 유리', Yd, 'opt')):
            r = trades(Y, s2, sp, tp, amb)[1]; v = r[np.isfinite(r)]; row[lab] = v.mean() * 100 if len(v) else np.nan; row['n'] = len(v)
        rows.append(row)
R = pd.DataFrame(rows); pd.set_option('display.width', 220)
print('기간', d5[0].date(), '~', d5[-1].date(), len(d5), '일')
g = R.groupby(['stop', 'tgt'])[['5분봉(실제)', '60분봉', '일봉 불리', '일봉 유리']].mean(); print(g.round(3).to_string())
for c in ('60분봉', '일봉 불리', '일봉 유리'):
    e = (R[c] - R['5분봉(실제)']); print(c, '평균 차이 %.3f%%p, 절대 %.3f%%p, 상관 %.2f' % (e.mean(), e.abs().mean(), R[c].corr(R['5분봉(실제)'])))
R.to_pickle('val5m.pkl')
