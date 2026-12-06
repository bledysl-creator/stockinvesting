import numpy as np, pandas as pd, warnings, time; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
out = {}; t0 = time.time()
cand = closebet(20, 3, 0.02, 'next_open'); base = run(cand, 3, 'ma20', record=True)
print('후보', base['cagr'], base['IS'], base['OOS'], base['mdd'], base['n'])
elig = UNIV & ~BAD & ~BAD_NEXT; elig[:S0] = False
# 2) 플라시보: 신호 날짜를 종목별로 무작위 재배치(신호 수 보존)
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & elig[S0:, j]).sum()); pool = np.where(elig[:, j])[0]
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o
pl = []
for sd in range(100):
    r = run(cand, 3, 'ma20', order_override=placebo(cand['order'], sd)); pl.append((r['cagr'], r['IS'], r['OOS']))
pl = np.array(pl); out['placebo'] = dict(mean=pl[:, 0].mean(), p95=np.percentile(pl[:, 0], 95), max=pl[:, 0].max(), beat=int((pl[:, 0] >= base['cagr']).sum()), vals=pl[:, 0].round(2).tolist())
print('플라시보 CAGR 평균 %.2f 95%% %.2f 최대 %.2f / 후보 이상 %d/100' % (out['placebo']['mean'], out['placebo']['p95'], out['placebo']['max'], out['placebo']['beat']), round(time.time() - t0), 's')
# 3) 신호 반전(거울): 20일 신저가 하향 이탈 + 거래량 3배 + 2%↓ 음봉 + 저가 마감 → 종가 매수 익일 시가
mir = S((Cl < P(rmax(-L, 20) * -1)) & (V >= 3 * P(VMA20)) & (BODY <= -0.02) & (CLV <= 0.3), V / P(VMA20), 'close', hold='next_open')
rm = run(mir, 3, 'ma20'); out['mirror'] = {k: rm[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg')}; print('거울신호', out['mirror'])
# 4) 타이밍 이동: 신호 다음날 종가 매수(하루 늦게), 신호 전날 종가 매수(하루 빠르게: 미래정보 - 참고용)
late = dict(cand); late['order'] = shift(cand['order'], 1).astype(bool); late['score'] = shift(cand['score'], 1)
rl = run(late, 3, 'ma20'); out['late1'] = {k: rl[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'avg')}; print('하루 늦게', out['late1'])
# 4b) 청산 타이밍: 익일 종가 / 2일 / 5일 보유
for ex in ('next_close', 'nd2', 'nd5'):
    r = run(closebet(20, 3, 0.02, ex), 3, 'ma20'); out['exit_' + ex] = {k: r[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'avg')}; print('청산', ex, out['exit_' + ex])
# 5) 500개 중 최고가 운인지: 무작위 진입(종가매수→익일시가, K3, ma20) 200회의 최댓값 분포
rnd = []
for sd in range(200):
    rng = np.random.default_rng(1000 + sd); o = elig & (rng.random((T, N)) < 0.02)
    sp = S(o, rng.random((T, N)), 'close', hold='next_open'); rnd.append(run(sp, 3, 'ma20')['cagr'])
rnd = np.array(rnd); out['random'] = dict(mean=rnd.mean(), p95=np.percentile(rnd, 95), max=rnd.max(), vals=rnd.round(2).tolist())
print('무작위 200회 CAGR 평균 %.2f 95%% %.2f 최대 %.2f' % (rnd.mean(), np.percentile(rnd, 95), rnd.max()))
# 6) 파라미터 주변 안정성(이웃)
nb = []
for hh in (20, 60):
    for vx in (2, 2.5, 3, 4, 5):
        for b in (0.02, 0.03):
            r = run(closebet(hh, vx, b, 'next_open'), 3, 'ma20'); nb.append(dict(hh=hh, vx=vx, b=b, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n']))
out['neighbors'] = nb; print(pd.DataFrame(nb).to_string(index=False))
# 7) 비용 민감도
import engine10
for sl in (0.001, 0.002):
    engine10.SLIP = sl; import importlib
    r = run(cand, 3, 'ma20'); out[f'slip{sl}'] = {k: r[k] for k in ('cagr', 'IS', 'OOS', 'mdd')}; print('슬리피지', sl, out[f'slip{sl}'])
engine10.SLIP = 0.0005
out['base'] = {k: base[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'pf', 'final', 'ret', 'yearly')}
pd.to_pickle(out, 'val_part2.pkl'); print('yearly', base['yearly'])
