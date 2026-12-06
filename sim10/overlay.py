"""남는 자금 활용: 코스피 추세 ETF(지수>20·60일선이면 보유, 거래세 없음) + v5, 비중·리밸런싱"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from engine10 import DATES, S0, SPLIT
from combo_helpers import comb, cstats
o = pd.read_pickle('v5val.pkl'); v5 = o['curves']['v5 코스피 K3|균등']
ks = pd.read_pickle('prices10.pkl')['KOSPI'].Close.reindex(v5.index).ffill()
ma20, ma60 = ks.rolling(20).mean(), ks.rolling(60).mean()
full = pd.read_pickle('prices10.pkl')['KOSPI'].Close; f20, f60 = full.rolling(20).mean().reindex(v5.index), full.rolling(60).mean().reindex(v5.index)
on = ((ks > f20) & (ks > f60)).shift(1).fillna(False)   # 전날 종가로 판단 → 다음 날 보유
r = ks.pct_change().fillna(0); cost = 0.00015 + 0.0002   # ETF 수수료+스프레드(편도), 거래세 없음
sw = on.astype(int).diff().abs().fillna(0)
trend = (1 + r * on - sw * cost).cumprod() * 1e8
bh = ks / ks.iloc[0] * 1e8
res = {'코스피 보유': cstats(bh), '코스피 추세 ETF(20·60일선)': cstats(trend), 'v5 코스피 K3': cstats(v5)}
for w in (0.3, 0.5, 0.7):
    for reb in ('매월', '매년'):
        res[f'v5 {int(w*100)}% + 추세 ETF {int((1-w)*100)}% ({reb})'] = cstats(comb(v5, trend, w, reb))
        res[f'v5 {int(w*100)}% + 코스피 보유 {int((1-w)*100)}% ({reb})'] = cstats(comb(v5, bh, w, reb))
R = pd.DataFrame(res).T; pd.set_option('display.width', 200); print(R.round(2).to_string())
print('corr v5 vs 추세ETF 월', round(v5.resample('ME').last().pct_change().corr(trend.resample('ME').last().pct_change()), 2), '투자 비율 추세', round(on.mean() * 100, 1))
pd.to_pickle(dict(R=R, curves=pd.DataFrame({'v5': v5, 'trend': trend, 'bh': bh, 'mix': comb(v5, trend, 0.5, '매월')})), 'overlay.pkl')
