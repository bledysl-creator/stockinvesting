import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
exec(open('combo.py', encoding='utf-8').read().split('rows = []; t0')[0])
C = {'통합 K3 코스피우선': (3, '코스피 우선'), '통합 K4 코스피우선': (4, '코스피 우선'), '통합 K5 코스피우선': (5, '코스피 우선'), '통합 K3 점수순': (3, '점수 순'), '통합 K5 점수순': (5, '점수 순')}
own = FILT['각자 시장 지수']; res = []; curves = {}
elig = UNIV & ~BAD; elig[:S0] = False
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o
for nm, (K, rk) in C.items():
    sp = S(V3o, RANK[rk], 'close', hold='next_open'); row = dict(cand=nm)
    for sn, (a, b) in {'base': (0.0005, 0.001), 'mid': (0.001, 0.002), 'stress': (0.0015, 0.003)}.items():
        setslip(a, b); r = run(sp, K, own, max_part=0.01, record=(sn == 'base'))
        row.update({f'{sn}_cagr': r['cagr'], f'{sn}_mdd': r['mdd']})
        if sn == 'base': row.update(IS=r['IS'], OOS=r['OOS'], yearly=r['yearly']); curves[nm] = r['curve']
    for mp in (0.005, 0.002):
        setslip(0.0005, 0.001); row[f'cap{mp}'] = run(sp, K, own, max_part=mp)['cagr']
    res.append(row); print(row, flush=True)
setslip(0.0005, 0.001)
sp = S(V3o, RANK['코스피 우선'], 'close', hold='next_open')
pl = [run(sp, 3, own, max_part=0.01, order_override=placebo(V3o, sd))['cagr'] for sd in range(30)]
print('placebo K3', np.mean(pl), np.max(pl))
# 분할 75/25 스트레스
sub = {}
for sn, (a, b) in {'base': (0.0005, 0.001), 'stress': (0.0015, 0.003)}.items():
    setslip(a, b)
    for mk, mask in (('KS', ~ISKQ), ('KQ', ISKQ)):
        sub[(sn, mk)] = run(S(V3o & mask[None, :], sc, 'close', hold='next_open'), 3, own, max_part=0.01, record=True)['curve']
exec('\n'.join(l for l in open('combo.py', encoding='utf-8').read().split('\n') if False))
import combo_helpers as H
split = {sn: H.cstats(H.comb(sub[(sn, 'KS')], sub[(sn, 'KQ')], .75, '매월')) for sn in ('base', 'stress')}
curves['분할 75/25 매월'] = H.comb(sub[('base', 'KS')], sub[('base', 'KQ')], .75, '매월')
print('split', split)
pd.to_pickle(dict(res=res, placebo=dict(mean=float(np.mean(pl)), max=float(np.max(pl))), split=split, curves=curves), 'combo_val.pkl')
