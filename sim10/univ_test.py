"""시장/생존편향 교차 검증: SIM_UNI, SIM_STRICT 환경변수로 유니버스 선택 → 결과를 univ_<tag>.pkl 저장"""
import os, sys, time, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
tag = sys.argv[1]; full = len(sys.argv) > 2
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
base = lambda vmin: (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin)
F = {'ma20': MF['ma20'], 'ma60': MF['ma60'], 'ma20&60': MF['ma20'] & MF['ma60']}
sc = vx * (Cl / P(HH[20]))
mk = lambda o: S(o, sc, 'close', hold='next_open')
RULES = {'MY v3': (mk(base(2) & (NS >= 2)), F['ma20&60']), 'MY v2': (mk(base(1.5) & (NS >= 1)), F['ma20']),
         '종가베팅 3배(후보)': (closebet(20, 3, 0.02, 'next_open'), F['ma20']), 'MY v1': (my(1.5, 'next_open'), F['ma20'])}
out = dict(tag=tag, N=N, univ=int(UNIV.any(0).sum()), strict=engine10.STRICT)
kc0 = kc[S0]; out['index_cagr'] = round(((kc[-1] / kc0) ** (245 / (T - S0)) - 1) * 100, 2)
si = np.searchsorted(DATES, SPLIT); out['index_IS'] = round(((kc[si - 1] / kc0) ** (245 / (si - S0)) - 1) * 100, 2); out['index_OOS'] = round(((kc[-1] / kc[si - 1]) ** (245 / (T - si)) - 1) * 100, 2)
res = {}
for nm, (sp, fm) in RULES.items():
    r = run(sp, 3, fm, record=True)
    res[nm] = {k: r[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'pf', 'final', 'yearly')}; res[nm]['curve'] = r['curve']
    print(tag, nm, res[nm]['cagr'], res[nm]['IS'], res[nm]['OOS'], res[nm]['mdd'], res[nm]['n'], flush=True)
out['rules'] = res
# 상장폐지 종목이 거래된 횟수
if engine10.STRICT:
    dl = set(pd.read_csv('metaDL.csv', dtype={'Code': str}).Code)
    tr = run(RULES['MY v3'][0], 3, RULES['MY v3'][1], record=True)['trades']
    out['v3_dl_trades'] = int(sum(CODES[j] in dl for j in tr.j)); out['v3_dl_pnl'] = float(sum(p for j, p in zip(tr.j, tr.pnl) if CODES[j] in dl))
    tr2 = run(RULES['MY v2'][0], 3, RULES['MY v2'][1], record=True)['trades']; out['v2_dl_trades'] = int(sum(CODES[j] in dl for j in tr2.j))
# v3 주변 54개
nb = []
for vmin in (1.5, 2, 3):
    for need in (2, 3):
        for f in F:
            for K in (2, 3, 4):
                r = run(mk(base(vmin) & (NS >= need)), K, F[f]); nb.append(dict(vmin=vmin, need=need, filt=f, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n']))
out['neighbors'] = pd.DataFrame(nb); print(tag, 'neighbors', out['neighbors'].cagr.describe()[['min', '50%', 'max']].round(1).tolist(), flush=True)
# 비용
sl = {}
for s_ in (0.0015, 0.003):
    engine10.SLIP = s_; sl[f'{s_*100:.2f}%'] = {nm: run(sp, 3, fm)['cagr'] for nm, (sp, fm) in list(RULES.items())[:2]}
engine10.SLIP = 0.0005; out['slip'] = sl
# 플라시보 30
elig = UNIV & ~BAD; elig[:S0] = False
sp3, fm3 = RULES['MY v3']
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o
pl = [run(sp3, 3, fm3, order_override=placebo(sp3['order'], sd))['cagr'] for sd in range(30)]
out['placebo'] = dict(mean=float(np.mean(pl)), max=float(np.max(pl))); print(tag, 'placebo', out['placebo'], flush=True)
# 책 기법 500회 전체 (선택)
if full:
    specs, runs = grid(); rows = []; cache = {}
    for rid, (i, K, mf) in enumerate(runs, 1):
        if i not in cache: cache.clear(); cache[i] = specs[i]()
        sp = cache[i]; r = run(sp, K, mf); rows.append(dict(run=rid, fam=sp['fam'], name=sp['name'], K=K, mf=mf, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n']))
    out['runs'] = pd.DataFrame(rows); print(tag, 'families'); print(out['runs'].groupby('fam').cagr.median().sort_values(ascending=False).round(1).to_string(), flush=True)
pd.to_pickle(out, f'univ_{tag}.pkl')
