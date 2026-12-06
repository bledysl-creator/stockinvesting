import numpy as np, pandas as pd, json, os, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
vx = V / P(VMA20); base = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7)
strong = (vx >= 5) | (BODY >= 0.12) | (DISP20 >= 0.20) | (Cl / shift(Cl, 5) - 1 >= 0.25)
o = base & (vx >= 1.5) & strong
sp = S(o, vx * (1 + (Cl / P(HH[20]) - 1)), 'close', hold='next_open')
best = run(sp, 3, 'ma20', record=True)
# 플라시보(R1)
elig = UNIV & ~BAD & ~BAD_NEXT; elig[:S0] = False
pl = []
for sd in range(50):
    rng = np.random.default_rng(sd); oo = np.zeros_like(o)
    for j in range(N):
        cnt = int((o[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt: oo[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    pl.append(run(sp, 3, 'ma20', order_override=oo)['cagr'])
print('R1 placebo mean %.2f max %.2f' % (np.mean(pl), np.max(pl)))
old = run(my(1.5, 'next_open'), 3, 'ma20', record=True)
c = best['curve']; kk = pd.Series(kc, index=DATES).reindex(c.index); kk = kk / kk.iloc[0] * SEED
oc = old['curve'].reindex(c.index)
curve = [dict(d=str(t.date()), my=round(c[t]), kospi=round(kk[t]), old=round(oc[t])) for t in c.index]
T_ = best['trades']; T_['date'] = DATES[T_.t0]; T_['xdate'] = DATES[T_.t1]
trades = [dict(no=i + 1, e=str(r.date.date()), x=str(r.xdate.date()), code=CODES[r.j], name=NAMES[CODES[r.j]], ep=round(r.entry), xp=round(r.exit), ret=round(r.ret * 100, 2), pnl=round(r.pnl),
               volx=round(float(vx[r.t0, r.j]), 1), body=round(float(BODY[r.t0, r.j]) * 100, 1), disp=round(float(DISP20[r.t0, r.j]) * 100, 1)) for i, r in enumerate(T_.itertuples())]
ky = pd.Series(kc, index=DATES); ky = ky[ky.index >= START]; kyy = ky.groupby(ky.index.year).last(); kprev = np.r_[ky.iloc[0], kyy.values[:-1]]
yearly = [dict(y=int(y), my=best['yearly'].get(y), old=old['yearly'].get(y), kospi=round((v / p - 1) * 100, 1)) for y, v, p in zip(kyy.index, kyy.values, kprev)]
R = pd.read_csv('runs500.csv')
runs = R[['run', 'fam', 'name', 'K', 'mf', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'pf']].replace({np.nan: None}).to_dict('records')
fam = R.groupby('fam').agg(n=('run', 'size'), med=('cagr', 'median'), max=('cagr', 'max'), IS=('IS', 'median'), OOS=('OOS', 'median'), pos=('cagr', lambda x: (x > 0).mean() * 100)).round(2).reset_index().to_dict('records')
v1 = pd.read_pickle('val_part1.pkl'); v2 = pd.read_pickle('val_part2.pkl'); cs = pd.read_pickle('chartstudy.pkl'); rl = pd.read_pickle('relearn.pkl')
ks = pd.Series(kc, index=DATES); a = ks[ks.index >= START].iloc[0]; b = ks.iloc[-1]; m = ks[ks.index < SPLIT].iloc[-1]
summary = dict(seed=SEED, final=best['final'], ret=best['ret'], cagr=best['cagr'], IS=best['IS'], OOS=best['OOS'], mdd=best['mdd'], n=best['n'], win=best['win'], avg=best['avg'], pf=best['pf'],
               kospi=round((b / a - 1) * 100, 1), kospiCagr=round(((b / a) ** (1 / 10) - 1) * 100, 2), kospiIS=round(((m / a) ** (1 / 5.07) - 1) * 100, 2), kospiOOS=round(((b / m) ** (1 / 4.93) - 1) * 100, 2),
               oldCagr=old['cagr'], oldMdd=old['mdd'], placeboMean=round(float(np.mean(pl)), 2), placeboMax=round(float(np.max(pl)), 2), start=str(START.date()), end=str(END.date()))
val = dict(spearman=v1['spearman_IS_OOS'], top_is=v1['top_is'], top_oos=v1['top_oos'], both=v1['both'], placebo=v2['placebo'], random=v2['random'], mirror=v2['mirror'], late1=v2['late1'],
           exits={k[5:]: v for k, v in v2.items() if k.startswith('exit_')}, neighbors=v2['neighbors'], slip={'0.10%': v2['slip0.001'], '0.20%': v2['slip0.002']}, cand=v2['base'])
def clean(x):
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)): return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, np.bool_): return bool(x)
    return x
json.dump(clean(dict(summary=summary, curve=curve, yearly=yearly, trades=trades, runs=runs, fam=fam, val=val, chart=cs, relearn=rl['table'])),
          open(os.path.join(HERE, '..', 'docs', 'data10.json'), 'w', encoding='utf-8'), ensure_ascii=False, allow_nan=False)
print(summary); print(len(trades), 'trades')
