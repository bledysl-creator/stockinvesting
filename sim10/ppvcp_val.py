"""VCP 후보 검증: 플라시보 · 비용 2배 · 연도 · 상위 거래 의존 · 코스닥 교차 · 매수 하루 늦춤"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from ppvcp import *
from bookval import placebo, BS, ST
NM = 'VCP · 짧게 30·15·5일 · 마지막 ≤12% · 마름 ≤0.9 · 돌파 거래량 1.4배 · 추세 템플릿'
sig, stp = E2[NM]; xx = X2['50일선 이탈 (오닐 계열)']; flt = F['지수 20일선 + 고점 −10% 이내']
rows = []; curves = {}
for mk, mm in (('코스피', ~ISKQ), ('코스닥', ISKQ), ('코스피+코스닥', np.ones(N, bool))):
    for K in (5, 10):
        for lag in (0, 1):
            o = sig & mm[None, :]
            if lag: o = shift(o.astype(float), 1).astype(bool) & (Cl > shift(Cl, 1) * 0.97) & (Cl < shift(Cl, 1) * 1.1)   # 하루 늦게(다음 날 종가)
            sp = S(o, vx, 'close', stop=stp, **xx)
            engine10.SLIPJ = BS; r = run(sp, K, flt, max_part=0.01, record=True)
            engine10.SLIPJ = ST; rs = run(sp, K, flt, max_part=0.01); engine10.SLIPJ = BS
            tr = r['trades']; top = tr.pnl.sort_values(ascending=False)
            row = dict(mkt=mk, K=K, lag=lag, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], stress=rs['cagr'],
                       top10=float(top.head(10).sum() / tr.pnl.sum()), hold=float((tr.t1 - tr.t0).median()), **{f'y{y}': v for y, v in r['yearly'].items() if y >= 2017})
            if lag == 0 and mk != '코스피+코스닥':
                pl = [run(sp, K, flt, max_part=0.01, order_override=placebo(o, s))['cagr'] for s in range(20)]
                row.update(pl_mean=float(np.mean(pl)), pl_max=float(np.max(pl)))
            rows.append(row); curves[f'{mk}|{K}|{lag}'] = r['curve']
            print(mk, K, lag, r['cagr'], r['IS'], r['OOS'], r['mdd'], '| 2배', rs['cagr'], '| 플라시보', row.get('pl_mean', ''), row.get('pl_max', ''), '| top10', round(row['top10'], 2), flush=True)
pd.to_pickle(dict(R=pd.DataFrame(rows), curves=curves), 'ppvcp_val.pkl')
