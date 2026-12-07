"""책 재학습: 문제점별 책의 해법을 스윙 규칙으로 검증 (약 1,100회)
진입 28 × 청산 5 × 시장 필터 2 × 시장 2 × K 2 · 종가 진입(상한가 제외) · 구조적 손절 · 2017~21 선택 → 2022~26 확인"""
import numpy as np, pandas as pd, itertools, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
R_ = lambda x, n, f: getattr(pd.DataFrame(x).rolling(n, min_periods=n), f)().to_numpy()
vx = V / P(VMA20); MA100 = R_(Cl, 100, 'mean'); LL = {n: R_(L, n, 'min') for n in (3, 5, 10, 20)}; HC = {n: R_(Cl, n, 'max') for n in (3, 5)}
up60 = (MA[60] > shift(MA[60], 5)); trend = (Cl > MA[60]) & up60
WEEK = (Cl > MA100) & (MA100 > shift(MA100, 5))                       # 다중 시간프레임: 20주선(≈100일) 위 + 상승
# 기준봉: 압도적 거래량 + 장대양봉 + 20일 고점 돌파
RB = (V >= 3 * P(VMA20)) & (BODY >= 0.05) & (Cl >= P(HH[20]))
def last_rb(k):
    """최근 k일 안의 기준봉 위치 → 그 봉의 저가·중간값·거래량"""
    lo = np.full((T, N), np.nan); mid = lo.copy(); vol = lo.copy(); age = np.full((T, N), 999)
    for a in range(1, k + 1):
        m = shift(RB.astype(float), a) > 0; new = m & (age == 999)
        lo = np.where(new, shift(L, a), lo); mid = np.where(new, (shift(O, a) + shift(Cl, a)) / 2, mid); vol = np.where(new, shift(V, a), vol); age = np.where(new, a, age)
    return lo, mid, vol
E = {}
# E1 기준봉 후 거래량 마름 눌림 (재승씨 핵심 매수점 · 황족 개미털기 · 오명근 기준봉 1/2)
for k in (5, 10):
    lo, mid, vol = last_rb(k)
    for vth in (0.5, 0.7):
        dry = (V <= vth * P(VMA20)) & (Cl >= mid) & (L > lo)
        E[f'E1 기준봉 {k}일 내 · 거래량 ≤{vth}배 마름 · 1/2 위 (마른 날 매수)'] = (dry, lo * 0.99)
        rei = shift(dry.astype(float), 1) > 0
        rei = rei & (V > P(V)) & (Cl > MA[5]) & (Cl > O) & (Cl >= mid)
        E[f'E1 기준봉 {k}일 내 · 거래량 ≤{vth}배 마름 → 다음 날 거래량 증가·5일선 위 양봉'] = (rei, lo * 0.99)
# E2 약세함정 (슈웨거 실패 신호 · 재승씨 트랩): 상승추세 중 지지 이탈 후 2~3일 내 복귀
for n in (10, 20):
    sup = shift(R_(L, n, 'min'), 1)
    for w in (2, 3):
        brk = np.zeros((T, N), bool)
        for a in range(1, w + 1): brk |= shift((Cl < sup).astype(float), a) > 0
        lvl = np.fmax.reduce([shift(sup, a) for a in range(1, w + 1)])
        sig = trend & brk & (Cl > lvl) & (Cl > O)
        E[f'E2 약세함정 · {n}일 저점 이탈 후 {w}일 내 복귀'] = (sig, LL[5] * 0.99)
# E3 근거 중첩 (29PER): 충격파 ≥24% + 거래량 감소 조정 + 피보나치 + 20일선 + 양봉
hiC = R_(Cl, 20, 'max'); loC = shift(R_(Cl, 40, 'min'), 20)
imp = (hiC / loC - 1 >= 0.24) & (R_(vx, 20, 'max') >= 2)
ret_ = (hiC - Cl) / (hiC - loC)
volfall = R_(V, 5, 'mean') < R_(V, 20, 'mean') * 0.8
for band in ((0.382, 0.5), (0.382, 0.618)):
    for ma in (True, False):
        sig = imp & (ret_ >= band[0]) & (ret_ <= band[1]) & volfall & (Cl > O) & (((np.abs(Cl / MA[20] - 1) <= 0.03)) if ma else True)
        E[f'E3 근거 중첩 · 충격파 + 되돌림 {band[0]}~{band[1]}{" + 20일선 ±3%" if ma else ""}'] = (sig, (hiC - (hiC - loC) * 0.7))
# E4 소반발 반전 (슈웨거): 상승추세에서 N일 신저점 후 3·5일 고점 종가 돌파
for n in (10, 20):
    newlow = np.zeros((T, N), bool)
    nl = (L <= R_(L, n, "min")); newlow = nl.copy()
    for a in range(1, 5): newlow |= shift(nl.astype(float), a) > 0
    for m in (3, 5):
        sig = trend & newlow & (Cl > shift(HC[m], 1))
        E[f'E4 소반발 반전 · {n}일 신저점 후 {m}일 고점 돌파'] = (sig, LL[10] * 0.99)
# E5 기준봉 1/2 지정가 (오명근) — 스윙 버전은 종가 진입 근사: 기준봉 후 종가가 1/2~1/3 구간
lo, mid, vol = last_rb(5)
top3 = shift(Cl, 1)  # 근사
for frac, lab in ((0.5, '1/2'), (0.33, '1/3')):
    lvl = lo + 0  # placeholder
    _, mid5, _ = last_rb(5)
    body_lo = mid5  # 1/2
    sig = (Cl <= mid5 * (1 + (0.5 - frac) * 0.2)) & (Cl >= lo) & (Cl > O)
    E[f'E5 기준봉 {lab} 지점 지지 양봉 (오명근)'] = (sig, lo * 0.99)
# E6 좁은 박스 각성 (갠 · 슈웨거 규칙 50)
for n in (10, 20):
    width = shift(R_(H, n, 'max') / R_(L, n, 'min') - 1, 1)
    for wd in (0.10, 0.15):
        sig = (width <= wd) & (Cl > shift(R_(H, n, 'max'), 1)) & (vx >= 2) & (Cl > MA[60])
        E[f'E6 좁은 박스 각성 · {n}일 폭 ≤{int(wd*100)}% 돌파 + 거래량 2배'] = (sig, shift(R_(L, n, 'min'), 1) * 0.99)
# E7 비교용: 강한 돌파(v5 계열) · 기본 20일 돌파
R5 = Cl / shift(Cl, 5) - 1
ns = (RET >= 0.15).astype(int) + (vx >= 5) + (BODY >= 0.12) + (DISP20 >= 0.2) + (R5 >= 0.25)
E['E7 강한 돌파 (v5 신호)'] = ((Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2) & (ns >= 2), Cl * 0.93)
E['E7 기본 돌파 (20일 고점 + 거래량 2배)'] = ((Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2), Cl * 0.93)
X = {'추적: 10일 저점 이탈 (슈웨거)': dict(hold='ma', maxd=60, exit_ma=shift(LL[10], 1)), '5일선 이탈 (오명근)': dict(hold='ma', maxd=40, exit_ma=MA[5]),
     '20일선 이탈 (재승씨)': dict(hold='ma', maxd=120, exit_ma=MA[20]), '목표 +10% · 최대 10일 (황족)': dict(hold='nd', maxd=10, tgt=1.10), '다음 날 시가 (비교)': dict(hold='next_open')}
s = pd.Series(kc); dd = (s / s.rolling(60).max() - 1 > -0.10).to_numpy(); sq = pd.Series(kq); ddq = (sq / sq.rolling(60).max() - 1 > -0.10).to_numpy()
own = lambda a, b: np.where(ISKQ[None, :], b[:, None], a[:, None])
F = {'지수 20일선 + 고점 −10% 이내': own((kc > KMA[20]) & dd, (kq > KQMA[20]) & ddq)}
F['+ 종목 주봉(20주선 위·상승)'] = F['지수 20일선 + 고점 −10% 이내'] & WEEK
MKT = {'코스피': ~ISKQ, '코스피+코스닥': np.ones(N, bool)}
if __name__ == '__main__':
    grid = list(itertools.product(E, X, F, MKT, (5, 10)))
    print('진입', len(E), '실험', len(grid)); rows = []; t0 = time.time()
    for i, (en, ex, fl, mk, K) in enumerate(grid, 1):
        sig, stp = E[en]; xx = dict(X[ex]); tg = xx.pop('tgt', None)
        sp = S(sig & MKT[mk][None, :], vx, 'close', stop=stp if xx['hold'] != 'next_open' else None, tgt=(Cl * tg) if tg else None, **xx)
        r = run(sp, K, F[fl], max_part=0.01)
        rows.append(dict(run=i, ent=en, fam=en[:2], ex=ex, filt=fl, mkt=mk, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'],
                         **{f'y{y}': v for y, v in r['yearly'].items()}))
        if i % 100 == 0: print(i, round(time.time() - t0), 's', flush=True)
    R = pd.DataFrame(rows); R.to_pickle('booklearn.pkl')
