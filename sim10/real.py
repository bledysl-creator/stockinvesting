"""실전 대비 학습 (v4 기준: 코스피+코스닥, 각자 지수 필터, K5, 코스피 우선, 거래대금 1% 한도)
A 15:20 판단 근사(신호 버퍼) · B 다음 날 청산 변형 · C 투자금 배분 · D 업종 쏠림 제한"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
OWN = np.where(ISKQ[None, :], kqU[:, None], ksU[:, None])
RANKB = np.where(ISKQ[None, :], 0, 1e6)
def sig(pb=0.0, vb=1.0):
    """pb: 가격 여유(+면 더 엄격), vb: 15:20 시점 거래량 비율(1=종가 기준)"""
    v_ = vx * vb
    ns = (v_ >= 5).astype(int) + (BODY >= 0.12 + pb) + (DISP20 >= 0.20 + pb) + (R5 >= 0.25 + pb)
    return (Cl > P(HH[20]) * (1 + pb)) & (BODY >= 0.02 + pb) & (CLV >= 0.7) & (v_ >= 2) & (ns >= 2)
SC = vx * (Cl / P(HH[20]))
def go(o, K=5, **kw):
    hold = kw.pop('hold', dict(hold='next_open'))
    return run(S(o, SC + RANKB, 'close', **hold), K, OWN, max_part=0.01, record=kw.pop('record', False), **kw)
def st(r): return {k: r[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg')}
rows = []; t0 = time.time()
# A. 신호 버퍼
for pb in (-0.01, -0.005, 0, 0.005, 0.01, 0.02):
    for vb in (1.1, 1.0, 0.9, 0.8):
        for K in (3, 5):
            rows.append(dict(part='A', pb=pb, vb=vb, K=K, **st(go(sig(pb, vb), K))))
print('A', round(time.time() - t0), flush=True)
base = sig()
# B. 청산 변형
EX = [('next_open', None)] + [('gapup_hold', x) for x in (0.02, 0.05, 0.10)] + [('gapdn_hold', x) for x in (0.02, 0.05)] + [('tgt', x) for x in (0.01, 0.02, 0.03, 0.05)] + \
     [('stop', x) for x in (0.02, 0.03, 0.05)] + [('half', 0)] + [('gapup_tgt', x) for x in (0.02, 0.03)]
for xm, xp in EX:
    hold = dict(hold='next_open') if xm == 'next_open' else dict(hold='nx')
    for K in (3, 5):
        for sl in ('base', 'stress'):
            engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005) if sl == 'base' else np.where(ISKQ, 0.003, 0.0015)
            sp = S(base, SC + RANKB, 'close', **hold)
            if xm != 'next_open': sp['xmode'], sp['xp'] = xm, xp
            rows.append(dict(part='B', exit=xm, xp=xp, K=K, slip=sl, **st(run(sp, K, OWN, max_part=0.01))))
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
print('B', round(time.time() - t0), flush=True)
# C. 투자금 배분
vol20 = pd.DataFrame(RET).rolling(20).std().to_numpy()
rk = SC / np.nanmedian(np.where(base, SC, np.nan))
SZ = {'균등': None, '신호강도 비례': rk, '신호강도 √비례': np.sqrt(rk), '변동성 역비례(목표 3%)': 0.03 / vol20, '변동성 역비례(목표 4%)': 0.04 / vol20,
      '코스피 1.5배·코스닥 0.75배': np.where(ISKQ[None, :], 0.75, 1.5) * np.ones((T, N))}
for nm, sz in SZ.items():
    for K in (3, 5):
        for cap in (1.5, 2.0):
            if sz is None and cap == 2.0: continue
            rows.append(dict(part='C', sizer=nm, cap=cap, K=K, **st(go(base, K, sizer=sz, size_cap=cap))))
print('C', round(time.time() - t0), flush=True)
# D. 업종 쏠림
desc = pd.read_csv('krx_desc.csv', dtype={'Code': str}); dl = pd.read_csv('delisted.csv', dtype={'Symbol': str})
ind = dict(zip(desc.Code, desc.Industry)); ind.update({k: v for k, v in zip(dl.Symbol, dl.Industry) if k not in ind and isinstance(v, str)})
grp = np.array([ind.get(c) if isinstance(ind.get(c), str) else c for c in CODES])
print('업종 수', len(set(grp)), '미분류', sum(ind.get(c) is None for c in CODES))
for mpg in (None, 1, 2):
    for K in (3, 5):
        rows.append(dict(part='D', mpg=mpg if mpg else 0, K=K, **st(go(base, K, group=grp, max_per_group=mpg))))
R = pd.DataFrame(rows); R.to_csv('real.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250)
for p_ in 'ABCD': print('\n■', p_); print(R[R.part == p_].dropna(axis=1, how='all').drop(columns='part').to_string(index=False))
np.save('grp.npy', grp)
