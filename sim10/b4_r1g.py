"""1차 보충: 순열 18회 (v5 9 · VCP 9, 난수 9030~) → b4_r1.pkl에 추가"""
import sys
from f_lib import *
from f_lib import _go
R = pd.read_pickle('b4_r1.pkl'); res = R['res']; rows = []
for stn, (model, w) in (('v5', OLD['v5']), ('VCP-WF2', OLD['VCP-WF2'])):
    sp0, K, f = model; m = sp0['order'] & UNIV; cnt = m[S0:].sum(0)
    for sd in range(30, 39):
        rng = np.random.default_rng(9000 + sd); fm = np.zeros_like(m)
        for j in np.where(cnt > 0)[0]:
            ok = np.where(UNIV[S0:, j])[0] + S0
            if len(ok): fm[rng.choice(ok, min(int(cnt[j]), len(ok)), replace=False), j] = True
        sp = dict(sp0); sp['order'] = fm; s = summarize(_go((sp, K, f), SEED0)['curve'])
        rows.append(dict(part='G', name=f'{stn} 순열 {sd}', cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year'], strat=stn, seed=sd))
R['res'] = pd.concat([res, pd.DataFrame(rows)], ignore_index=True); pd.to_pickle(R, 'b4_r1.pkl'); print('total', len(R['res']))
