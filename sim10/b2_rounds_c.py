"""라운드 67~100: 조합 · 래리 구제형 청산 · 강환국 대형주 모멘텀 · 강건성(플라시보·비용·지연·이웃·부트스트랩) · 전략 혼합 · 다중검정"""
import time, itertools; t0 = time.time()
from book2lib import *
rows = []; extra = {}
def rec(rd, book, hyp, sysn, var, r, **kw):
    d = row(var, r, round=rd, book=book, hyp=hyp, sys=sysn, **kw); rows.append(d)
    print(rd, sysn, var[:60], d['cagr'], d['IS'], d['OOS'], d['mdd'], d['n'], flush=True); return d
# 67 탄력지수 한국형 변형
MIk, MIq = MI(ADK), MI(ADQ)
MK['와인스타인 변형: 탄력지수 20일 전보다 상승'] = own(MIk > shift(MIk[:, None], 20)[:, 0], MIq > shift(MIq[:, None], 20)[:, 0])
MK['와인스타인 변형: 탄력지수 > 과거 1년 중앙값'] = own(MIk > SER(MIk).rolling(250).median().to_numpy(), MIq > SER(MIq).rolling(250).median().to_numpy())
for i, nm in enumerate(('와인스타인 변형: 탄력지수 20일 전보다 상승', '와인스타인 변형: 탄력지수 > 과거 1년 중앙값')):
    for s in ('v5', 'S1', 'VCP'):
        sp, K, f = base(s); rec(67 + i, '와인스타인', nm, s, '교체', go(sp, K, MK[nm] & (WEEK if s == 'S1' else True)))
# 69~72 S1 조합 격자 (시장 5 × 청산 4)
S1M = ['기존: 지수 20일선 + 60일 고점 −10% 이내', '타프: 13주 약세 유형 제외', '신진오: 3개월 평균 상승', '엘더: 신고가-신저가 20일 합 > 0', '필터 없음']
EX = exits(Cl * 0.93); S1X = ['10일 저점 추적 (현행 S1)', '50일선 이탈 (오닐 10주선)', '3×ATR 추적 (타프)', '10일 저점 + 3R 본전 (미너비니)']
g1 = []
for mn, xn in itertools.product(S1M, S1X):
    sp = dict(order=SIGB, score=vx, kind='close', **EX[xn])
    g1.append(rec(69, '조합', 'S1 조합: 시장 × 청산', 'S1', f'{mn} | {xn}', go(sp, 10, MK[mn] & WEEK), mkt=mn, ex=xn))
# 70 같은 조합 코스피만
for mn, xn in itertools.product(S1M, S1X):
    sp = dict(order=SIGB & KSM[None, :], score=vx, kind='close', **EX[xn])
    rec(70, '조합', 'S1 조합 코스피만', 'S1k', f'{mn} | {xn}', go(sp, 10, MK[mn] & WEEK), mkt=mn, ex=xn)
# 71~72 VCP 조합 격자 (시장 4 × 첫 조정 2 × 청산 3)
VM = ['기존: 지수 20일선 + 60일 고점 −10% 이내', '와인스타인: 지수 30주선 위·상승', '강환국: 평균 모멘텀 스코어 ≥ 0.5', '신진오: 3개월 평균 상승']
VX = {'50일선 이탈 (현행)': dict(hold='ma', maxd=120, exit_ma=MA50, stop=VCP_STOP), '50일선 + 3R 본전': dict(hold='ma', maxd=120, exit_ma=MA50, stop=VCP_STOP, be=3),
      '오닐 −8%·+22%·8주': EX['−8% 손절 · +22% 익절 · 8주 규칙 (오닐)']}
g2 = []
for mn, d1, xn in itertools.product(VM, (None, 0.35), VX):
    sp = dict(order=vcp(d1max=d1) & KSM[None, :], score=vx, kind='close', **VX[xn])
    g2.append(rec(71, '조합', 'VCP 조합: 시장 × 첫 조정 × 청산', 'VCP', f'{mn} | ≤{d1} | {xn}', go(sp, 10, MK[mn]), mkt=mn, d1=d1, ex=xn))
# 73 v5 래리 구제형 청산 (첫 이익 시가, 최대 n일)
for n in (1, 2, 3, 5):
    sp, K, f = base('v5'); sp = dict(sp); sp.update(hold='nd', maxd=n, tgt=Cl * 1.004)
    rec(73, '래리 윌리엄스', 'v5 구제형 청산: 첫 이익(+0.4%) 지점, 없으면 n일째 종가', 'v5', f'최대 {n}일', go(sp, K, f))
# 74 v5 거래당 위험 금액 상한 대신 엘더 월 6% + 3연속 손실 축소
sp, K, f = base('v5'); rec(74, '엘더·미너비니', 'v5 월 6% + 3연속 손실 절반', 'v5', '조합', go(sp, K, f, mloss=0.06, lossk=(3, 0.5)))
# 75 강환국 한국 대형주 모멘텀 (코스피 상위200, 12개월 수익 상위 40, 월 리밸런싱) — 엔진 밖 단순 계산
me = np.array([i for i in range(S0, T - 1) if DATES[i + 1].month != DATES[i].month])
def mom_port(look=250, top=40, skip=0, mask=KSM):
    eqv = [1.0]; hold = np.array([], int); dts = []
    for a, b in zip(me[:-1], me[1:]):
        sc = Cl[a - skip] / Cl[a - look] - 1; ok = UNIV[a] & mask & np.isfinite(sc) & ~BAD[a]
        new = np.where(ok)[0][np.argsort(-sc[ok])][:top]
        turn = len(np.setdiff1d(new, hold)) / top if len(hold) else 1.0
        cb = np.where(np.isfinite(Cl[b, new]), Cl[b, new], np.where(LASTV[new] < b, Cl[a, new] * 0.1, Cl[a, new]))
        rr = np.nanmean(cb / Cl[a, new] - 1) - turn * 2 * (FEE + 0.0005) - turn * TAXV[b]
        eqv.append(eqv[-1] * (1 + rr)); hold = new; dts.append(DATES[b])
    ser = pd.Series(eqv[1:], index=dts); return ser
for look, top in ((250, 40), (126, 40), (250, 20)):
    ser = mom_port(look, top); yrs = len(ser) / 12
    si = ser.index < SPLIT; isr = ser[si].iloc[-1] ** (12 / si.sum()) - 1; oos = (ser.iloc[-1] / ser[si].iloc[-1]) ** (12 / (~si).sum()) - 1
    mdd = (ser / ser.cummax() - 1).min()
    rows.append(dict(round=75, book='강환국', hyp='대형주 모멘텀 (월 리밸런싱)', sys='MOM', tag=f'{look}일 상위 {top}', cagr=round((ser.iloc[-1] ** (1 / yrs) - 1) * 100, 2), IS=round(isr * 100, 2), OOS=round(oos * 100, 2), mdd=round(mdd * 100, 1), n=len(ser)))
    print(rows[-1], flush=True); extra[f'mom{look}_{top}'] = ser
kser = pd.Series(kc[S0:], index=DATES[S0:]); km = kser.resample('ME').last()
rows.append(dict(round=75, book='-', hyp='코스피 지수 보유(비교)', sys='IDX', tag='코스피', cagr=round(((km.iloc[-1] / km.iloc[0]) ** (12 / len(km)) - 1) * 100, 2), mdd=round((km / km.cummax() - 1).min() * 100, 1)))
pd.DataFrame(rows).to_pickle('b2_rc1.pkl'); import pickle; pickle.dump(extra, open('b2_extra.pkl', 'wb'))
print('part1', round(time.time() - t0), 's')
