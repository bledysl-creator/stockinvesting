"""현실 조건 차트 스터디 (코스피+코스닥, 상한가 마감 제외): 완화 돌파 신호의 다음 날 시가 순수익"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
SL = np.where(ISKQ, 0.001, 0.0005)[None, :]
NET = shift(O, -1) * (1 - FEE - SL - TAXV[:, None]) / (Cl * (1 + FEE + SL)) - 1
vx = V / P(VMA20)
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
OWN = np.where(ISKQ[None, :], kqU[:, None], ksU[:, None])
o = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 1.5) & UNIV & ~BAD & ~LIMUP_C; o[:S0] = False
tt, jj = np.where(o); f = lambda X: X[tt, jj]
df = pd.DataFrame(dict(r=f(NET) * 100, IS=DATES[tt] < SPLIT, kq=ISKQ[jj], own=f(OWN), ret1=f(RET) * 100, volx=f(vx), body=f(BODY) * 100, clv=f(CLV), upw=f(UPW) * 100,
                       disp=f(DISP20) * 100, ret5=f(Cl / shift(Cl, 5) - 1) * 100, gap=f(GAP) * 100, touch=f(H / prevC - 1 >= 0.295), brk60=f(Cl > P(HH[60])),
                       align=f((MA[5] > MA[20]) & (MA[20] > MA[60])), we=GAPDAYS[tt] >= 3, prevlim=f(shift(LIMUP_C.astype(float), 1) > 0),
                       tv=f(Cl * V) / 1e8))
capm = Cl * sh[None, :]; rk = np.full((T, N), np.nan)
for m_ in (ISKQ, ~ISKQ): rk[:, m_] = pd.DataFrame(np.where(UNIV[:, m_], capm[:, m_], np.nan)).rank(axis=1, ascending=False).to_numpy()
df['rank'] = f(rk); df = df.dropna(subset=['r'])
print('신호', len(df), '평균 %.3f IS %.3f OOS %.3f' % (df.r.mean(), df[df.IS].r.mean(), df[~df.IS].r.mean()))
out = {}
def tab(col, bins=None):
    key = pd.cut(df[col], bins) if bins else df[col]
    rows = []
    for mk in (False, True):
        d = df[df.kq == mk]; k = key[df.kq == mk]
        g = d.groupby(k, observed=True)
        t = pd.DataFrame(dict(n=g.r.size(), avg=g.r.mean(), avgIS=g.apply(lambda x: x[x.IS].r.mean()), avgOOS=g.apply(lambda x: x[~x.IS].r.mean()), win=g.r.apply(lambda x: (x > 0).mean() * 100)))
        t['mk'] = '코스닥' if mk else '코스피'; rows.append(t.reset_index().rename(columns={col: 'b'}))
    t = pd.concat(rows); t['b'] = t.b.astype(str); return t.round(3)
SPEC = [('당일 상승률 %', 'ret1', [0, 5, 10, 15, 20, 25, 29.5]), ('거래량 배수', 'volx', [1.5, 2, 3, 5, 10, 1e9]), ('몸통 %', 'body', [2, 4, 8, 12, 20, 31]), ('종가 위치', 'clv', [0.7, 0.85, 0.95, 1.01]),
        ('윗꼬리 %', 'upw', [-0.01, 0.5, 2, 5, 50]), ('20일 이격 %', 'disp', [-50, 5, 10, 20, 30, 200]), ('5일 상승 %', 'ret5', [-50, 5, 15, 25, 40, 300]), ('당일 시가 갭 %', 'gap', [-30, 0, 2, 5, 10, 30]),
        ('거래대금(억)', 'tv', [0, 30, 100, 300, 1000, 1e9]), ('시총 순위', 'rank', [0, 30, 100, 200])]
for nm, col, b in SPEC: out[nm] = tab(col, b)
for nm, col in [('장중 상한가 터치 후 풀림', 'touch'), ('60일 고점 돌파', 'brk60'), ('정배열', 'align'), ('자기 시장 지수 20·60일선 위', 'own'), ('주말·연휴 전', 'we'), ('전날 상한가', 'prevlim')]: out[nm] = tab(col)
pd.set_option('display.width', 220)
for k, t in out.items():
    print('\n■', k); print(t.pivot_table(index='b', columns='mk', values=['n', 'avgIS', 'avgOOS'], sort=False).round(2).to_string())
pd.to_pickle(out, 'cs2.pkl'); df.to_pickle('events2.pkl')
