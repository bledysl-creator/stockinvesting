"""같은 자금 이중 활용: 낮엔 코스피 추세 ETF, 신호 날엔 15:20 ETF 일부 매도→종가베팅, 다음 날 09:00 주식 매도→ETF 재매수"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from combo_helpers import cstats
o = pd.read_pickle('v5val.pkl'); v5 = o['curves']['v5 코스피 K3|균등']; tr = o['tr|v5 코스피 K3']
from engine10 import DATES, S0
d = v5.index; K = pd.read_pickle('prices10.pkl')['KOSPI']
full = K.Close; f20, f60 = full.rolling(20).mean(), full.rolling(60).mean()
C = K.Close.reindex(d).ffill(); Oo = K.Open.reindex(d).ffill()
rv5 = v5.pct_change().fillna(v5.iloc[0] / 1e8 - 1)
# 밤 사이 v5 투자 비중(신호 날 t0의 밤): 거래 수/3 (균등 1/3씩)
w = pd.Series(0.0, index=d); cnt = pd.Series(tr.t0.values).value_counts()
for t0, c in cnt.items():
    if DATES[t0] in w.index: w[DATES[t0]] = min(1.0, c / 3)
night = (Oo.shift(-1) / C - 1).fillna(0)    # t일 종가→t+1 시가 (지수)
day = (C / Oo - 1).fillna(0)                 # t일 시가→종가
cost = 0.00015 + 0.0002
res, curves = {}, {}
for nm, on_rule in (('20·60일선', (C > f20.reindex(d)) & (C > f60.reindex(d))), ('20일선', C > f20.reindex(d)), ('항상', pd.Series(True, index=d))):
    on = on_rule.astype(float)               # t일 종가 시점 판단 → t일 밤 + t+1일 낮 보유
    hold_night = on * (1 - w)                # 신호 날 밤은 그만큼 ETF를 판 상태
    hold_day = on.shift(1).fillna(0)         # 다음 날 낮
    etf = hold_night * night + hold_day.shift(0) * 0  # 밤 부분(t)
    etf_day_next = on.shift(1).fillna(0) * day        # t일 낮은 전날 판단으로 보유
    sw = on.diff().abs().fillna(0) * cost + 2 * w * on * cost   # 추세 전환 + 신호 날 ETF 매도·재매수
    # 일간 합성: t일 = (t일 낮 ETF) + (t-1일 밤 ETF) + v5(t일 손익: 전날 밤 베팅 정산)
    rt = etf_day_next + (hold_night * night).shift(1).fillna(0) + rv5 - sw
    c = (1 + rt).cumprod() * 1e8; curves[nm] = c; res[f'v5 + 추세 ETF({nm}) 이중 활용'] = cstats(c)
    e_only = (1 + etf_day_next + (on * night).shift(1).fillna(0) - on.diff().abs().fillna(0) * cost).cumprod() * 1e8; res[f'추세 ETF({nm}) 단독'] = cstats(e_only); curves['e' + nm] = e_only
res['v5 단독'] = cstats(v5); bh = C / C.iloc[0] * 1e8; res['코스피 보유'] = cstats(bh)
R = pd.DataFrame(res).T; pd.set_option('display.width', 200); print(R.round(2).to_string())
print('v5 밤 사용 일수 비율 %.1f%%, 평균 비중 %.2f' % ((w > 0).mean() * 100, w[w > 0].mean()))
pd.to_pickle(dict(R=R, curves=pd.DataFrame(curves).assign(v5=v5, bh=bh)), 'overlay2.pkl')
