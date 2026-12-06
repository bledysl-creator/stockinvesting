"""코스피+코스닥 통합 포트폴리오: (A) 한 계좌 통합 순위 (B) 시장별 분할 계좌 + 리밸런싱"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
V3o = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2) & (NS >= 2)
sc = vx * (Cl / P(HH[20]))
KQ_ = ISKQ[None, :]
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
FILT = {'각자 시장 지수': np.where(KQ_, kqU[:, None], ksU[:, None]), '두 지수 모두 상승': np.repeat((ksU & kqU)[:, None], N, 1),
        '코스피 지수만': np.repeat(ksU[:, None], N, 1), '둘 중 하나 상승': np.where(KQ_, kqU[:, None], ksU[:, None]) & np.repeat((ksU | kqU)[:, None], N, 1)}
RANK = {'점수 순': sc, '코스피 우선': sc + np.where(KQ_, 0, 1e6), '코스닥 우선': sc + np.where(KQ_, 1e6, 0)}
SLIPS = {'기본(코스피0.05·코스닥0.10)': (0.0005, 0.001), '스트레스(0.15·0.30)': (0.0015, 0.003)}
def setslip(a, b): engine10.SLIPJ = np.where(ISKQ, b, a)
def stats(r):
    m = r['monthly']; m = m[m.index >= '2017-01']; y = {k: v for k, v in r['yearly'].items() if k >= 2017}
    return dict(cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], final=r['final'],
                worstY=min(y.values()), lossY=sum(v < 0 for v in y.values()), msh=round(m.mean() / m.std() * np.sqrt(12), 2))
rows = []; t0 = time.time()
setslip(*SLIPS['기본(코스피0.05·코스닥0.10)'])
for f in FILT:
    for rk in RANK:
        for K in (3, 4, 5, 6):
            r = run(S(V3o, RANK[rk], 'close', hold='next_open'), K, FILT[f], max_part=0.01, record=True)
            tr = r['trades']; kqs = ISKQ[tr.j.values].mean() * 100
            rows.append(dict(mode='통합', filt=f, rank=rk, K=K, kqshare=round(kqs, 1), **stats(r)))
print('A done', round(time.time() - t0)); A = pd.DataFrame(rows)
pd.set_option('display.width', 250); print(A.sort_values('msh', ascending=False).head(15).to_string(index=False))
# (B) 분할 계좌
own = FILT['각자 시장 지수']; sub = {}
for K in (2, 3):
    for mk, mask in (('KS', ~ISKQ), ('KQ', ISKQ)):
        r = run(S(V3o & mask[None, :], sc, 'close', hold='next_open'), K, own, max_part=0.01, record=True); sub[(mk, K)] = r['curve']
        print(mk, K, r['cagr'], r['mdd'])
B = []
def comb(cs, cq, w, reb):
    rs, rq = cs.pct_change().fillna(cs.iloc[0] / 1e8 - 1), cq.pct_change().fillna(cq.iloc[0] / 1e8 - 1)
    if reb == '없음': return w * cs + (1 - w) * cq
    key = {'매월': cs.index.to_period('M'), '매년': cs.index.year}[reb]
    eq, a, b, out, last = 1e8, w * 1e8, (1 - w) * 1e8, [], None
    for d, x, y, k in zip(cs.index, rs, rq, key):
        if last is not None and k != last: tot = a + b; a, b = w * tot, (1 - w) * tot
        a *= 1 + x; b *= 1 + y; out.append(a + b); last = k
    return pd.Series(out, cs.index)
def cstats(c):
    c0 = np.r_[1e8, c.values]; yrs = len(c) / 245; si = (c.index < SPLIT).sum()
    y = c.groupby(c.index.year).last(); yy = (y / np.r_[1e8, y.values[:-1]] - 1) * 100; yy = yy[yy.index >= 2017]
    m = c.groupby(c.index.to_period('M')).last(); mr = m.pct_change().dropna()
    return dict(cagr=round(((c.iloc[-1] / 1e8) ** (1 / yrs) - 1) * 100, 2), IS=round(((c.iloc[si - 1] / 1e8) ** (245 / si) - 1) * 100, 2),
                OOS=round(((c.iloc[-1] / c.iloc[si - 1]) ** (245 / (len(c) - si)) - 1) * 100, 2), mdd=round((c0 / np.maximum.accumulate(c0) - 1).min() * 100, 1),
                final=int(c.iloc[-1]), worstY=round(yy.min(), 1), lossY=int((yy < 0).sum()), msh=round(mr.mean() / mr.std() * np.sqrt(12), 2))
for K in (2, 3):
    for w in (1, .75, .67, .5, .33, .25, 0):
        for reb in ('없음', '매년', '매월'):
            if w in (0, 1) and reb != '없음': continue
            B.append(dict(mode='분할', K=K, w_kospi=w, reb=reb, **cstats(comb(sub[('KS', K)], sub[('KQ', K)], w, reb))))
B = pd.DataFrame(B); print(B.sort_values('msh', ascending=False).head(15).to_string(index=False))
print('corr monthly KS/KQ', round(sub[('KS', 3)].groupby(sub[('KS', 3)].index.to_period('M')).last().pct_change().corr(sub[('KQ', 3)].groupby(sub[('KQ', 3)].index.to_period('M')).last().pct_change()), 2))
pd.to_pickle(dict(A=A, B=B, sub={f'{k[0]}{k[1]}': v for k, v in sub.items()}), 'combo.pkl')
