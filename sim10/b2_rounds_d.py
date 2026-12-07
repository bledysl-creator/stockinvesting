"""라운드 76~100: 최종 후보 강건성 · 전략 혼합 · 다중검정 · 최근 12개월 확인"""
import time, itertools, pickle; t0 = time.time()
from book2lib import *
rows = []; out = {}
def rec(rd, hyp, sysn, var, r, **kw):
    d = row(var, r, round=rd, hyp=hyp, sys=sysn, **kw); rows.append(d)
    print(rd, sysn, var[:60], d['cagr'], d['IS'], d['OOS'], d['mdd'], d['n'], round(time.time() - t0), flush=True); return d
def stage(n=150, k=20): return own(stage_idx(kc, n, k), stage_idx(kq, n, k))
def tharp(mult=1.0, look=65):
    def f(c):
        ch = SER(c) / SER(c).shift(look) - 1; thr = ch.abs().expanding(250).mean() * mult; return (ch >= -thr).to_numpy()
    return own(f(kc), f(kq))
def nhnl(w=20): return own(NHS(NHK, w) > 0, NHS(NHQ, w) > 0)
X10 = lambda be=None: dict(hold='ma', maxd=60, exit_ma=TRAIL10, stop=Cl * 0.93, **({'be': be} if be else {}))
FIN = {
    'v5 (현행)': (dict(order=SIGB & KSM[None, :], score=SC, kind='close', hold='next_open'), 3, F_V5),
    'VCP (현행)': (dict(order=vcp() & KSM[None, :], score=vx, kind='close', hold='ma', maxd=120, exit_ma=MA50, stop=VCP_STOP), 10, F_IDX),
    'VCP* (30주선 지수 + 첫 조정 ≤35%)': (dict(order=vcp(d1max=0.35) & KSM[None, :], score=vx, kind='close', hold='ma', maxd=120, exit_ma=MA50, stop=VCP_STOP), 10, stage()),
    'S1 (현행)': (dict(order=SIGB, score=vx, kind='close', **X10()), 10, F_IDX & WEEK),
    'S1-N (신고가-신저가 20일 + 3R 본전)': (dict(order=SIGB, score=vx, kind='close', **X10(3)), 10, nhnl(20) & WEEK),
    'S1-T (타프 약세 제외 + 3R 본전)': (dict(order=SIGB, score=vx, kind='close', **X10(3)), 10, tharp() & WEEK),
}
curves = {}
# 76 기본 + R 통계 + 로버스트 척도 + 최근 12개월
L12 = pd.Timestamp('2025-12-05')
for nm, (sp, K, f) in FIN.items():
    r = go(sp, K, f, record=True); curves[nm] = r['curve']
    c = r['curve']; l12 = c.iloc[-1] / c[c.index < L12].iloc[-1] - 1
    tr = r['trades']; kqshare = tr.pnl[ISKQ[tr.j.to_numpy()]].sum() / tr.pnl.sum() * 100
    rec(76, '기본·R통계·최근12개월', nm, '기본', r, **r_stats(r, sp), **robust(c), last12=round(l12 * 100, 1), kq_pnl=round(kqshare, 0))
# 77 플라시보 (같은 청산·필터, 신호만 무작위) 10회
for nm, (sp, K, f) in FIN.items():
    pc = []
    for sd in range(10):
        sp2 = dict(sp); sp2['order'] = placebo(sp['order'], 100 + sd); pc.append(go(sp2, K, f)['cagr'])
    real = [x for x in rows if x['round'] == 76 and x['sys'] == nm][0]['cagr']
    rows.append(dict(round=77, hyp=nm, sys='플라시보', tag='무작위 10회', cagr=np.median(pc), IS=min(pc), OOS=max(pc), beat=int(sum(real > p for p in pc))))
    print(77, nm, real, np.round(pc, 1), flush=True)
# 78 비용 2배·3배, 79 하루 늦게
for nm, (sp, K, f) in FIN.items():
    for mult in (2, 3):
        engine10.SLIPJ = BASE_SLIP * mult; rec(78, nm, '비용', f'슬리피지 ×{mult}', go(sp, K, f))
    engine10.SLIPJ = BASE_SLIP
    sp2 = dict(sp); sp2['order'] = shift(sp['order'], 1); rec(79, nm, '지연', '하루 늦게 매수', go(sp2, K, f))
# 80 VCP* 이웃 조건 27개
for d1, (n, k) in itertools.product((0.30, 0.35, 0.40), ((130, 20), (150, 20), (170, 20), (150, 10), (150, 40), (130, 10), (170, 40), (130, 40), (170, 10))):
    if (n, k) not in ((130, 20), (150, 20), (170, 20), (150, 10), (150, 40)) and d1 != 0.35: continue
    sp = dict(FIN['VCP (현행)'][0]); sp['order'] = vcp(d1max=d1) & KSM[None, :]
    rec(80, 'VCP* 이웃', 'VCP*', f'첫조정≤{d1} · 지수 {n}일선 {k}일 상승', go(sp, 10, stage(n, k)))
# 81 S1 이웃: 신고가-신저가 창 × 본전 배수, 타프 배수 × 기간
for w, be in itertools.product((10, 20, 40), (2, 3, 4)):
    rec(81, 'S1-N 이웃', 'S1-N', f'NH-NL {w}일 · {be}R 본전', go(dict(order=SIGB, score=vx, kind='close', **X10(be)), 10, nhnl(w) & WEEK))
for m, lk in itertools.product((0.8, 1.0, 1.2), (50, 65, 80)):
    rec(81, 'S1-T 이웃', 'S1-T', f'타프 ×{m} · {lk}일', go(dict(order=SIGB, score=vx, kind='close', **X10(3)), 10, tharp(m, lk) & WEEK))
# 82 S1 시장별 (코스닥만 / 코스피만)
for nm in ('S1 (현행)', 'S1-N (신고가-신저가 20일 + 3R 본전)', 'S1-T (타프 약세 제외 + 3R 본전)'):
    sp, K, f = FIN[nm]
    for mk, msk in (('코스피만', KSM), ('코스닥만', KQM)):
        sp2 = dict(sp); sp2['order'] = sp['order'] & msk[None, :]; rec(82, nm, '시장별', mk, go(sp2, K, f))
# 83 E-비율 시장별
for nm, sig in (('강한 돌파 SIGB', SIGB), ('VCP', vcp()), ('VCP ≤35%', vcp(d1max=0.35))):
    for mk, msk in (('코스피', KSM), ('코스닥', KQM)):
        e, n = eratio(sig, 10, msk); rp = eratio(placebo(sig, 7), 10, msk)[0]
        rows.append(dict(round=83, hyp='E-비율 (터틀)', sys=nm, tag=mk, cagr=e, IS=rp, n=n)); print(83, nm, mk, e, rp, n, flush=True)
pd.DataFrame(rows).to_pickle('b2_rd.pkl'); pickle.dump(curves, open('b2_curves.pkl', 'wb')); print('done', round(time.time() - t0), 's')
