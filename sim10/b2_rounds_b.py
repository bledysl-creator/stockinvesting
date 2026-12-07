"""라운드 34~65: 와인스타인 2단계 전략 · 청산 12종 · 자금관리(타프·엘더·터틀·바소·미너비니) · 오닐 추격 제한"""
import time; t0 = time.time()
from book2lib import *
rows = []
def rec(rd, book, hyp, sysn, var, r):
    d = row(var, r, round=rd, book=book, hyp=hyp, sys=sysn); rows.append(d)
    print(rd, sysn, var[:50], d['cagr'], d['IS'], d['OOS'], d['mdd'], d['n'], flush=True)
ALLM = np.ones(N, bool)
# ── 34~41 와인스타인 2단계 돌파 전략 (새 전략 W2)
ST2 = (Cl > MA150) & (MA150 > shift(MA150, 20))
V5A = P(R_(V, 5, 'mean'))
def w2(res=250, vol='w2', rs=True, cont=False):
    hh = shift(R_(H, res, 'max'), 1); sig = ST2 & (Cl > hh) & (BODY > 0)
    sig &= (V >= 2 * V5A) if vol == 'w2' else (vx >= 2)
    if rs: sig &= MRS > 0
    if cont: sig &= (shift(MA150, 60) > shift(MA150, 80)) & (R_(L / MA150, 20, 'min') <= 1.08)   # 이미 2단계 + 최근 30주선 근처 조정
    return sig, hh
W2V = {'52주 고점 돌파 · 전주 평균 2배 · RS>0': dict(), '120일 고점 돌파': dict(res=120), '20일 평균 2배 거래량': dict(vol='v20'),
       'RS 조건 없음': dict(rs=False), '지속 매수 (2단계 중 30주선 근처 조정 후 60일 고점 돌파)': dict(res=60, cont=True)}
rd = 33
for vn, kw in W2V.items():
    rd += 1; sig, hh = w2(**kw)
    for xn, xx in (('30주선 이탈 · 돌파가 −8%', dict(hold='ma', maxd=250, exit_ma=MA150, stop=hh * 0.92)), ('10일 저점 추적 · 돌파가 −5%', dict(hold='ma', maxd=60, exit_ma=TRAIL10, stop=hh * 0.95))):
        for mk, msk in (('코스피', KSM), ('코스피+코스닥', ALLM)):
            sp = dict(order=sig & msk[None, :], score=vx, kind='close', **xx)
            rec(rd, '와인스타인', 'W2 ' + vn, 'W2', f'{xn} · {mk}', go(sp, 10, MK['와인스타인: 지수 30주선 위·상승']))
# 39~41 W2 시장 필터 / 종목 수
sig, hh = w2(); W2X = dict(hold='ma', maxd=250, exit_ma=MA150, stop=hh * 0.92)
for fn in ('기존: 지수 20일선 + 60일 고점 −10% 이내', '타프: 13주 약세 유형 제외', '필터 없음'):
    rd += 1; rec(rd, '와인스타인', 'W2 시장 필터: ' + fn, 'W2', '코스피+코스닥', go(dict(order=sig, score=vx, kind='close', **W2X), 10, MK[fn]))
rd += 1
for K in (5, 20): rec(rd, '와인스타인', 'W2 종목 수 (분산: 1~2개도 40~50개도 아님)', 'W2', f'K{K}', go(dict(order=sig, score=vx, kind='close', **W2X), K, MK['와인스타인: 지수 30주선 위·상승']))
# ── 42~53 청산 12종 (S1 진입 · VCP 진입)
ENT = {'S1': (SIGB, Cl * 0.93, F_IDX & WEEK, 10), 'VCP': (vcp() & KSM[None, :], VCP_STOP, F_IDX, 10)}
for xn in exits(None):
    rd += 1
    for sn, (sig, stp, f, K) in ENT.items():
        xx = exits(stp)[xn]
        rec(rd, '청산', '청산: ' + xn, sn, '청산 교체', go(dict(order=sig, score=vx, kind='close', **xx), K, f))
# ── 54~61 자금관리
MOMS = own(mom_score(kc), mom_score(kq))
SZ_RULES = {'거래당 위험 0.5% (타프 보수)': dict(risk=0.005), '거래당 위험 1% (타프·터틀·바소)': dict(risk=0.01), '거래당 위험 2% (엘더 상한)': dict(risk=0.02),
            '변동성 균등: 일일 ATR 0.5%/종목 (터틀 N)': dict(sizer=0.005 * 10 / ATRP), '바소 3중 한도: 위험 1% + ATR 0.5%': dict(risk=0.01, sizer=0.005 * 10 / ATRP),
            '월 손실 6%면 그 달 중단 (엘더)': dict(mloss=0.06), '3연속 손실이면 비중 절반 (미너비니)': dict(lossk=(3, 0.5)),
            '평균 모멘텀 스코어로 비중 조절 (강환국)': dict(sizer=MOMS, size_cap=1.0)}
for zn, kw in SZ_RULES.items():
    rd += 1
    for sn in ('S1', 'VCP', 'v5'):
        sp, K, f = base(sn); kw2 = dict(kw)
        if 'sizer' in kw2 and sn == 'v5' and kw2['sizer'] is not MOMS: kw2['sizer'] = kw2['sizer'] * 3 / 10
        if sn == 'v5' and 'risk' in kw2: sp = dict(sp); sp['stop'] = Cl * 0.93   # v5는 손절이 없음 → 위험 계산용 가상 손절(익일 시가 매도라 체결엔 거의 영향 없음)
        rec(rd, '자금관리', '비중: ' + zn, sn, '비중 규칙', go(sp, K, f, **kw2))
# ── 62~65 오닐 추격 제한 · 돌파 거래량 (S1)
for ext in (0.05, 0.10):
    rd += 1; sp, K, f = base('S1'); sp = dict(sp); sp['order'] = sp['order'] & (Cl <= P(HH[20]) * (1 + ext))
    rec(rd, '오닐', f'돌파가 +{int(ext*100)}% 넘게 추격 금지', 'S1', '추가', go(sp, K, f))
for vv in (1.5, 3.0):
    rd += 1; sp, K, f = base('S1'); sp = dict(sp); sp['order'] = sp['order'] & (vx >= vv)
    rec(rd, '오닐·와인스타인', f'돌파 거래량 ≥{vv}배', 'S1', '추가', go(sp, K, f))
pd.DataFrame(rows).to_pickle('b2_rb.pkl'); print('rounds to', rd, 'runs', len(rows), round(time.time() - t0), 's')
