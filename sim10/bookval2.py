"""후보 견고성: 이웃 파라미터(추적 기간·손절폭) + 상위 거래 의존도 + 연도별"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from booklearn import *
sig, _ = E['E7 강한 돌파 (v5 신호)']; flt = F['+ 종목 주봉(20주선 위·상승)']
rows = []
for n in (5, 10, 20):
    for sl in (0.90, 0.93, 0.95):
        for K in (5, 10):
            for mk in MKT:
                sp = S(sig & MKT[mk][None, :], vx, 'close', stop=Cl * sl, hold='ma', maxd=60, exit_ma=shift(LL[n], 1))
                r = run(sp, K, flt, max_part=0.01, record=True); tr = r['trades']
                rc = tr.columns[[c in ('ret', 'r', 'pnl') for c in tr.columns]][0] if any(c in ('ret', 'r', 'pnl') for c in tr.columns) else None
                top = tr[rc].sort_values(ascending=False) if rc else None
                rows.append(dict(trail=n, stop=sl, K=K, mkt=mk, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], avg=r['avg'], win=r['win'],
                                 top10_share=float(top.head(10).sum() / tr[rc].sum()) if rc else np.nan, med=float(tr[rc].median()) * 100 if rc else np.nan,
                                 **{f'y{y}': v for y, v in r['yearly'].items() if y >= 2017}))
                print(n, sl, K, mk, r['cagr'], r['IS'], r['OOS'], r['mdd'], flush=True)
R = pd.DataFrame(rows); R.to_pickle('bookval2.pkl'); print(list(tr.columns))
