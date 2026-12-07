"""책 재학습 후보 검증: 강한 돌파 + 추적 손절(슈웨거) + 주봉 필터 → 비용 스트레스 · 플라시보 · 매매 중단 규칙 · 연도"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from booklearn import *
sig, stp = E['E7 강한 돌파 (v5 신호)']
BS = np.where(ISKQ, 0.001, 0.0005); ST = np.where(ISKQ, 0.003, 0.0015)
elig = UNIV & ~BAD & ~LIMUP_C; elig[:S0] = False
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        c = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if c and len(pool): o[rng.choice(pool, min(c, len(pool)), replace=False), j] = True
    return o
rows = []; curves = {}
for mk in MKT:
    for ex in ('추적: 10일 저점 이탈 (슈웨거)', '20일선 이탈 (재승씨)', '다음 날 시가 (비교)'):
        for K in (5, 10):
            for pz in (None, 0.10, 0.15):
                o = sig & MKT[mk][None, :]; xx = dict(X[ex])
                sp = S(o, vx, 'close', stop=stp if xx['hold'] != 'next_open' else None, **xx)
                engine10.SLIPJ = BS; r = run(sp, K, F['+ 종목 주봉(20주선 위·상승)'], max_part=0.01, pause_dd=pz, pause_days=20, record=True)
                engine10.SLIPJ = ST; rs = run(sp, K, F['+ 종목 주봉(20주선 위·상승)'], max_part=0.01, pause_dd=pz, pause_days=20)
                row = dict(mkt=mk, ex=ex, K=K, pause=pz or 0, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'], stress=rs['cagr'], stress_mdd=rs['mdd'],
                           **{f'y{y}': v for y, v in r['yearly'].items() if y >= 2017})
                if pz is None and ex.startswith('추적'):
                    engine10.SLIPJ = BS; pl = [run(sp, K, F['+ 종목 주봉(20주선 위·상승)'], max_part=0.01, order_override=placebo(o, s))['cagr'] for s in range(20)]
                    row.update(pl_mean=np.mean(pl), pl_max=np.max(pl))
                    tr = r['trades']; row.update(hold_med=float((tr.t1 - tr.t0).median()) if 't1' in tr else np.nan)
                rows.append(row); curves[f'{mk}|{ex}|{K}|{pz}'] = r['curve']
                print(mk, ex[:10], K, pz, r['cagr'], r['IS'], r['OOS'], r['mdd'], '| 스트레스', rs['cagr'], rs['mdd'], row.get('pl_max', ''), flush=True)
engine10.SLIPJ = BS
pd.to_pickle(dict(R=pd.DataFrame(rows), curves=curves), 'bookval.pkl')
