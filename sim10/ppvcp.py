"""인터넷 기법 검증 ①: 포켓 피벗(Morales·Kacher) · VCP(Minervini) — 약 1,000회
같은 조건: 2017~2026 일봉, 코스피·코스닥 전 종목(상장폐지 포함), 상한가 매수 불가, 비용·세금·슬리피지, 앞 5년 선택 → 뒤 5년 확인"""
import numpy as np, pandas as pd, itertools, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from booklearn import *          # 공통 배열·필터·청산 재사용 (E7 돌파 = 비교 기준)
MA50, MA150, MA200 = R_(Cl, 50, 'mean'), R_(Cl, 150, 'mean'), R_(Cl, 200, 'mean')
VMA50 = R_(V, 50, 'mean'); H250, L250 = R_(H, 250, 'max'), R_(L, 250, 'min')
up = Cl > shift(Cl, 1)
# 추세 템플릿 (미너비니): 종가 > 50 > 150 > 200일선, 200일선 1개월 상승, 52주 저점 +30% 이상, 52주 고점 −25% 이내
TT = (Cl > MA50) & (MA50 > MA150) & (MA150 > MA200) & (MA200 > shift(MA200, 20)) & (Cl >= 1.3 * L250) & (Cl >= 0.75 * H250)
TR = (Cl > MA50) & (MA50 > shift(MA50, 10))                      # 느슨한 추세
E2 = {}
# ── 포켓 피벗: 상승일 거래량 > 직전 10일 하락일 최대 거래량
dvol = np.where(shift(Cl, 1) < shift(Cl, 2), shift(V, 1), 0.0)     # 어제가 하락일이면 어제 거래량
maxdown10 = R_(dvol, 10, 'max')
PP = up & (V > maxdown10) & (maxdown10 > 0)
ctxs = {'10·50일선 위': (Cl > MA[10]) & (Cl > MA50), '50일선 위': Cl > MA50, '추세 템플릿': TT}
for cn, cx in ctxs.items():
    for ext in (0.03, 0.06):                                        # 책: 10일선에서 너무 멀면 '사지 말 것'
        for base in (False, True):
            sig = PP & cx & (Cl / MA[10] - 1 <= ext) & (Cl / MA[10] - 1 >= -0.01)
            if base: sig = sig & (Cl <= 0.97 * shift(R_(H, 60, 'max'), 1))   # 바닥 안 (돌파 전) — 60일 고점 −3% 아래
            E2[f'PP 포켓 피벗 · {cn} · 10일선 +{int(ext*100)}% 이내{" · 바닥 안(돌파 전)" if base else ""}'] = (sig, np.fmin(L, MA50) * 0.99)
# ── VCP: 연속 세 구간의 조정 폭이 줄어듦 + 거래량 마름 + 마지막 수축 고점 돌파
def depth(a, b):    # a~b일 전 구간 (고점/저점 −1)
    return shift(R_(H, a - b + 1, 'max'), b) / shift(R_(L, a - b + 1, 'min'), b) - 1
for wn, (w1, w2, w3) in {'짧게 30·15·5일': ((30, 16), (15, 6), (5, 1)), '길게 60·30·10일': ((60, 31), (30, 11), (10, 1))}.items():
    d1, d2, d3 = depth(*w1), depth(*w2), depth(*w3)
    pivot = shift(R_(H, w3[0], 'max'), 1)
    for fin in (0.08, 0.12):
        for dry in (0.7, 0.9):
            for bv in (1.4, 2.0):
                for tn, tc in (('추세 템플릿', TT), ('느슨한 추세', TR)):
                    con = (d1 > d2) & (d2 > d3) & (d3 <= fin) & (d1 >= 0.10)
                    vdry = shift(R_(V, 5, 'mean'), 1) <= dry * shift(VMA50, 1)
                    sig = shift(con.astype(float), 1).astype(bool) & vdry & (Cl > pivot) & (V >= bv * P(VMA50)) & tc & (BODY > 0)
                    E2[f'VCP · {wn} · 마지막 ≤{int(fin*100)}% · 마름 ≤{dry} · 돌파 거래량 {bv}배 · {tn}'] = (sig, shift(R_(L, w3[0], 'min'), 1) * 0.99)
E2['E7 강한 돌파 (v5 신호)'] = E['E7 강한 돌파 (v5 신호)']
X2 = {'추적: 10일 저점 이탈': X['추적: 10일 저점 이탈 (슈웨거)'], '50일선 이탈 (오닐 계열)': dict(hold='ma', maxd=120, exit_ma=MA50), '다음 날 시가 (비교)': X['다음 날 시가 (비교)']}
STOP = {'구조 손절 (책)': None, '−7% (오닐)': 0.93}
if __name__ == '__main__':
    print({k: int((v[0][S0:] & UNIV[S0:]).sum()) for k, v in list(E2.items())[:3]})
    grid = [g for g in itertools.product(E2, X2, STOP, F, MKT, (5, 10)) if not (g[1].startswith('다음') and g[2] != '구조 손절 (책)')]
    print('진입', len(E2), '실험', len(grid)); rows = []; t0 = time.time()
    for i, (en, ex, st, fl, mk, K) in enumerate(grid, 1):
        sig, stp = E2[en]; xx = dict(X2[ex])
        stop = None if xx['hold'] == 'next_open' else (Cl * STOP[st] if STOP[st] else stp)
        r = run(S(sig & MKT[mk][None, :], vx, 'close', stop=stop, **xx), K, F[fl], max_part=0.01)
        rows.append(dict(run=i, ent=en, fam=en.split(' ')[0], ex=ex, stop=st, filt=fl, mkt=mk, K=K, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'],
                         **{f'y{y}': v for y, v in r['yearly'].items() if y >= 2017}))
        if i % 100 == 0: print(i, round(time.time() - t0), 's', flush=True)
    pd.DataFrame(rows).to_pickle('ppvcp.pkl')
