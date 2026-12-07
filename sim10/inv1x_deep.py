"""신저가 지속 → 일반 인버스: 이웃 조건 · 지연 · 코스닥 교차 · 구간 · v5 결합"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from inv import P, d, LONG, stats, etf
from inv1x import sim1, O1, C1
ks = P['KOSPI'].Close; K = ks.reindex(ks.index.union(d)).ffill()
def lows(C, idx, n, extra):
    c = C.reindex(idx).to_numpy(); lo = C.rolling(n).min().reindex(idx).to_numpy(); ok = c <= lo
    if extra == '60일선 아래': ok &= c < C.rolling(60).mean().reindex(idx).to_numpy()
    if extra == '고점 −10%': ok &= c / C.rolling(252).max().reindex(idx).to_numpy() - 1 <= -0.10
    return ok
out = {}
# ① 이웃 조건: 신저가 기간 × 확인 일수 × 추가 조건
nb = []
for n in (10, 20, 40, 60):
    for cf in (1, 2, 3, 4, 5):
        for ex in ('없음', '60일선 아래', '고점 −10%'):
            r, pos = sim1(lows(K, d, n, ex), None, cf, False, None)
            nb.append(dict(n=n, conf=cf, extra=ex, IS=stats(r[:'2017'])['cagr'], OOS=stats(r['2018':])['cagr'], cagr=stats(r)['cagr'], mdd=stats(r)['mdd'], days=pos.mean() * 100))
NB = pd.DataFrame(nb); out['nb'] = NB
pd.set_option('display.width', 220)
print('① 이웃 조건 60개: 앞·뒤 모두 플러스', int(((NB.IS > 0) & (NB.OOS > 0)).sum()), '/ 60')
print(NB.pivot_table(index=['extra', 'n'], columns='conf', values='OOS').round(2).to_string())
print(NB.pivot_table(index=['extra', 'n'], columns='conf', values='IS').round(2).to_string())
# 기준 규칙: 20일 신저가 3일 확인
base_sig = lows(K, d, 20, '없음')
r0, p0 = sim1(base_sig, None, 3, False, None)
# ② 지연: 같은 날 종가 진입(동시호가) / 다음 날 시가(기준) / 하루 늦게
def delayed(pos_shift):
    on = pd.Series(base_sig.astype(float)).rolling(3).sum().to_numpy() >= 3
    st = pd.Series(on, index=d).shift(pos_shift, fill_value=False).to_numpy()
    rr = pd.Series(C1).pct_change().fillna(0).to_numpy(); cost = 0.00045
    sw = np.r_[False, st[1:] != st[:-1]]
    return pd.Series(np.where(st, rr, 0) - sw * cost, index=d)
dl = {'같은 날 종가에 진입·청산 (동시호가)': delayed(1), '다음 날 시가 (기준)': r0, '하루 늦게 (다다음 날)': delayed(2), '이틀 늦게': delayed(3)}
out['delay'] = {k: dict(cagr=stats(v)['cagr'], IS=stats(v[:'2017'])['cagr'], OOS=stats(v['2018':])['cagr'], mdd=stats(v)['mdd']) for k, v in dl.items()}
print('\n② 지연'); print(pd.DataFrame(out['delay']).T.round(2).to_string())
# ③ 코스닥 교차: 코스닥 지수 신호 → KODEX 코스닥150선물인버스(251340)
q = P['251340']; dq = q.index[(q.index >= '2016-09-01') & (q.index <= '2026-12-04')]
kq = P['KOSDAQ'].Close; KQ = kq.reindex(kq.index.union(dq)).ffill()
res_q = {}
for n, cf in ((20, 3), (20, 2), (60, 3), (10, 3)):
    r, pos = sim1(lows(KQ, dq, n, '없음'), None, cf, False, None, O=q.Open.reindex(dq).ffill().to_numpy(), Cc=q.Close.reindex(dq).ffill().to_numpy(), dates=dq)
    res_q[f'{n}일 신저가 {cf}일 확인'] = dict(cagr=stats(r)['cagr'], A=stats(r[:'2021'])['cagr'], B=stats(r['2022':])['cagr'], mdd=stats(r)['mdd'], days=pos.mean() * 100)
# 같은 기간 코스피 인버스 (비교)
rk, _ = sim1(base_sig, None, 3, False, None); rk = rk['2016-09':]
res_q['(비교) 코스피 인버스 같은 기간'] = dict(cagr=stats(rk)['cagr'], A=stats(rk[:'2021'])['cagr'], B=stats(rk['2022':])['cagr'], mdd=stats(rk)['mdd'], days=np.nan)
out['kq'] = res_q; print('\n③ 코스닥 인버스 교차검증 (2016-09~)'); print(pd.DataFrame(res_q).T.round(2).to_string())
# ④ 연도 · 구간
yr = ((1 + r0).groupby(d.year).prod() - 1) * 100; out['yearly'] = yr.round(2).to_dict()
print('\n④ 연도별 (%)', ' '.join(f'{y}:{v:+.1f}' for y, v in yr.items()))
EP = {'2011 신용등급 강등': ('2011-07-01', '2011-12-31'), '2018 무역분쟁': ('2018-01-29', '2018-12-31'), '2020 코로나': ('2020-01-20', '2020-06-30'), '2021~22 약세장': ('2021-06-25', '2022-10-31'),
      '2024-08 블랙먼데이': ('2024-07-11', '2024-09-30'), '2026 하반기 급락': ('2026-06-30', '2026-12-04'), '2017 상승': ('2017-01-01', '2017-12-31'), '2025 상승': ('2025-01-01', '2025-12-31')}
lr = LONG.Close.pct_change().fillna(0)
out['ep'] = {e: dict(ks=((1 + lr[a:b]).prod() - 1) * 100, inv=((1 + r0[a:b]).prod() - 1) * 100, days=int(p0[a:b].sum())) for e, (a, b) in EP.items()}
print(pd.DataFrame(out['ep']).T.round(1).to_string())
# ⑤ v5와 결합: v5가 현금인 시간에 인버스 슬리브 30% (신호 때만)
v = pd.read_pickle('v5val.pkl')['curves']['v5 코스피 K3|균등']; rv = v.pct_change().fillna(v.iloc[0] / 1e8 - 1)
ri = r0.reindex(rv.index).fillna(0); comb = {}
for w in (0, 0.2, 0.3, 0.5):
    rc = rv + w * ri; c = (1 + rc).cumprod(); comb[f'v5 + 인버스 {int(w*100)}%'] = dict(cagr=stats(rc)['cagr'], IS=stats(rc[:'2021'])['cagr'], OOS=stats(rc['2022':])['cagr'], mdd=stats(rc)['mdd'], worst_month=float(((1 + rc).resample('ME').prod() - 1).min() * 100))
out['comb'] = comb; print('\n⑤ v5 + 인버스 슬리브 (같은 계좌, 신호 때만 계좌의 w만큼 인버스)'); print(pd.DataFrame(comb).T.round(2).to_string())
out['curve'] = pd.DataFrame({'inv': (1 + r0).cumprod(), 'ks': (1 + lr).cumprod()})
pd.to_pickle(out, 'inv1x_deep.pkl')
