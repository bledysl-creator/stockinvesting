"""F15 (fresh/F15_PREREG_52W_REGIME.md) — 52주 신고가 근접 × 200일선 국면, 코스닥 검증. 출력 f15_run.log"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
from f8_run import st, run_v, IS, OOS
import engine10
kq = engine10.kq; ma = lambda x: pd.Series(x).rolling(200).mean().to_numpy()
UPK, UPQ = kc > ma(kc), kq > ma(kq)
REG = own(UPK, UPQ)                       # 종목별: 자기 시장 지수 > 200일선 (t일 종가)
MA20 = R_(Cl, 20, 'mean'); TV = Cl * V
C3 = np.nan_to_num(Cl >= 0.98 * H250, nan=0).astype(bool)
EX = {'X1 10일': dict(hold='nd', maxd=10), 'X2 20일선 이탈': dict(hold='ma', maxd=60, exit_ma=MA20)}
MK = {'코스피': KSM[None, :], '코스닥': KQM[None, :]}
ALLP = ('2017-01-01', '2026-12-31')
def mk(sig, mkt, x, filt, score):
    o = P(((sig & REG) if filt else sig).astype(float)).astype(bool) & MK[mkt]
    return dict(fam='F15', name='', sp=dict(order=o, score=score, kind='open', **x), K=10, f='none')
R = {}
for mkt in MK:
    for xn, x in EX.items():
        for filt in (True, False):
            v = mk(C3, mkt, x, filt, P(TV)); r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0); f_ = st(r['curve'], r['trades'], *ALLP)
            mon = []
            rng = np.random.default_rng(15)
            for i in range(20):
                vm = mk(np.ones((T, N), bool), mkt, x, filt, rng.random((T, N))); rm, am, bm = run_v(vm)
                mon.append((am['cagr'], bm['cagr'], st(rm['curve'], rm['trades'], *ALLP)['cagr']))
            mon = np.array(mon)
            R[(mkt, xn, filt)] = dict(IS=a['cagr'], OOS=b['cagr'], OOS_sr=b['sr'], mdd=b['mdd'], n=b['n'], avg=b['avg'], OOS2=b2['cagr'], ALL=f_['cagr'],
                                      m_IS=mon[:, 0].mean(), m_OOS=mon[:, 1].mean(), m_OOSmax=mon[:, 1].max(), m_ALL=mon[:, 2].mean(), m_ALLmax=mon[:, 2].max())
            z = R[(mkt, xn, filt)]
            print(f"{mkt} {xn} {'200일선 필터' if filt else '필터 없음':<7} | 앞 {z['IS']:5.1f}% 뒤 {z['OOS']:5.1f}%/{z['OOS_sr']:.2f} 낙폭 {z['mdd']:.0f} n{z['n']} 거래당 {z['avg']:+.2f}% 2배 {z['OOS2']:5.1f} | 전체 {z['ALL']:5.1f}% || 원숭이 앞 {z['m_IS']:5.1f} 뒤 {z['m_OOS']:5.1f}(최대 {z['m_OOSmax']:.1f}) 전체 {z['m_ALL']:5.1f}(최대 {z['m_ALLmax']:.1f})", flush=True)
p = R[('코스피', 'X2 20일선 이탈', True)]; q = R[('코스닥', 'X2 20일선 이탈', True)]
chk = {'1 코스피 앞·뒤 > 0': p['IS'] > 0 and p['OOS'] > 0, '2 코스피 뒤 > 원숭이 최대': p['OOS'] > p['m_OOSmax'], '3 슬리피지 2배 > 0': p['OOS2'] > 0,
       '4 코스닥 전체 > 0 & > 원숭이 최대': q['ALL'] > 0 and q['ALL'] > q['m_ALLmax'],
       '5 필터 효과(두 시장)': p['ALL'] > R[('코스피', 'X2 20일선 이탈', False)]['ALL'] and q['ALL'] > R[('코스닥', 'X2 20일선 이탈', False)]['ALL']}
for k, ok in chk.items(): print(('  ✓ ' if ok else '  ✗ ') + k)
print('판정:', '통과(그림자 후보, 승인 필요)' if all(chk.values()) else '탈락')
