"""차트 조건별 이벤트 스터디: 종가베팅(완화: 20일 고점 돌파·거래량1.5배·2%양봉·고가권) 모든 신호의 익일 시가 순수익"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
base = (Cl > P(HH[20])) & (V >= 1.5 * P(VMA20)) & (BODY >= 0.02) & (CLV >= 0.7) & UNIV & ~BAD & ~BAD_NEXT
base[:S0] = False
nxtO = shift(O, -1)
net = nxtO * (1 - FEE - SLIP - TAXV[:, None]) / (Cl * (1 + FEE + SLIP)) - 1
ti, ji = np.where(base)
df = pd.DataFrame(dict(t=ti, j=ji, r=net[ti, ji] * 100, gross=(nxtO[ti, ji] / Cl[ti, ji] - 1) * 100))
df['date'] = DATES[ti]; df['IS'] = df.date < SPLIT
f = lambda X: X[ti, ji]
df['volx'] = f(V / P(VMA20)); df['body'] = f(BODY) * 100; df['clv'] = f(CLV); df['upw'] = f(UPW) * 100
df['disp20'] = f(DISP20) * 100; df['ret5'] = f(Cl / shift(Cl, 5) - 1) * 100; df['ret1'] = f(RET) * 100
df['above60'] = f(Cl > MA[60]); df['align'] = f((MA[5] > MA[20]) & (MA[20] > MA[60]))
df['brk60'] = f(Cl > P(HH[60])); df['mkt20'] = MF['ma20'][ti]; df['mkt60'] = MF['ma60'][ti]
kr = pd.Series(kc).pct_change().to_numpy() * 100; df['mktday'] = kr[ti]
df['cap'] = pd.Series(ji).map(lambda j: 0).values
# 시총 순위(유니버스 내) 근사: 당일 종가×주식수 순위
capm = Cl * sh[None, :]
rank = pd.DataFrame(np.where(UNIV, capm, np.nan)).rank(axis=1, ascending=False).to_numpy(); df['caprank'] = rank[ti, ji]
def tab(col, bins, labels=None):
    g = df.groupby(pd.cut(df[col], bins, labels=labels), observed=True)
    t = g.agg(n=('r', 'size'), avg=('r', 'mean'), win=('r', lambda x: (x > 0).mean() * 100))
    t['avgIS'] = g.apply(lambda x: x[x.IS].r.mean()); t['avgOOS'] = g.apply(lambda x: x[~x.IS].r.mean())
    return t.round(3)
def tabb(col):
    g = df.groupby(col); t = g.agg(n=('r', 'size'), avg=('r', 'mean'), win=('r', lambda x: (x > 0).mean() * 100))
    t['avgIS'] = g.apply(lambda x: x[x.IS].r.mean()); t['avgOOS'] = g.apply(lambda x: x[~x.IS].r.mean()); return t.round(3)
res = {}
print('전체', len(df), '평균 %.3f%% (비용 전 %.3f%%) IS %.3f OOS %.3f' % (df.r.mean(), df.gross.mean(), df[df.IS].r.mean(), df[~df.IS].r.mean()))
for name, col, bins in [('거래량 배수', 'volx', [1.5, 2, 3, 5, 10, 1e9]), ('양봉 몸통 %', 'body', [2, 3, 5, 8, 12, 31]), ('종가 위치(CLV)', 'clv', [0.7, 0.8, 0.9, 0.97, 1.01]),
                        ('윗꼬리 %', 'upw', [-0.01, 0.3, 1, 2, 50]), ('20일 이격 %', 'disp20', [-50, 5, 10, 15, 20, 100]), ('직전 5일 수익 %', 'ret5', [-50, 3, 8, 15, 25, 200]),
                        ('당일 코스피 등락 %', 'mktday', [-20, -1, 0, 1, 20]), ('시총 순위', 'caprank', [0, 30, 100, 200])]:
    t = tab(col, bins); res[name] = t.reset_index().astype({col: str}).to_dict('records'); print('\n■', name); print(t.to_string())
for name, col in [('60일 고점도 돌파', 'brk60'), ('정배열(5>20>60)', 'align'), ('코스피>20일선', 'mkt20'), ('코스피>60일선', 'mkt60')]:
    t = tabb(col); res[name] = t.reset_index().astype({col: str}).to_dict('records'); print('\n■', name); print(t.to_string())
pd.to_pickle(res, 'chartstudy.pkl'); df.to_pickle('events.pkl')
