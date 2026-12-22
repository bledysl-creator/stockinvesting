"""F17 (fresh/F17_PREREG_BOOK8.md) — 8차 책 검증: 진단 D1~D3 + 채택 후보 H1~H7. 출력 f17_run.log, f17_res.pkl"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
from f8_run import st, run_v, IS, OOS
import engine10, live_old as LO
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])     # N52 정의 (mk, C3, EX, TV, REG, UPK, UPQ)
ALLP = ('2017-01-01', '2026-12-31')
COST = 0.0033
SLIPJ0 = engine10.SLIPJ
pr = lambda *a: print(*a, flush=True)

# ---------- 공통 ----------
NXO = np.vstack([O[1:], np.full((1, N), np.nan)])                      # 다음 날 시가
RON = NXO / Cl - 1 - COST                                               # 종가 매수 → 다음 날 시가 (비용 후)
LIM = np.nan_to_num(RET) >= 0.295
V5S = SIGB & KSM[None, :] & F_V5 & ~LIM & np.isfinite(RON)              # v5 신호 (필터 켜진 날, 상한가 제외)
SP5, K5, F5_ = base('v5'); v5 = dict(sp=SP5, K=K5, f=F5_)
def clus(y, x, d, w=None):
    """y = Xβ (X는 [1, x...]), 날짜 묶음 표준오차 → β, t"""
    X = np.c_[np.ones(len(y)), x]; W = np.ones(len(y)) if w is None else w
    XtWX = np.linalg.pinv((X * W[:, None]).T @ X); b = XtWX @ (X * W[:, None]).T @ y; e = (y - X @ b) * W
    S = np.zeros((X.shape[1],) * 2)
    for g in np.unique(d):
        m = d == g; s = X[m].T @ e[m]; S += np.outer(s, s)
    V = XtWX @ S @ XtWX; return b, b / np.sqrt(np.diag(V))
from statistics import NormalDist
pval1 = lambda t: 1 - NormalDist().cdf(t)                                  # 단측
def evts(mask):
    t, j = np.where(mask); return t, j, RON[t, j], DI[t].strftime('%Y%m%d').to_numpy()
def summ(r):
    return f"{r['cagr']:5.1f}%/{r['sr']:.2f} 낙폭 {r['mdd']:.0f} n{r['n']}"
RES = {}

# ---------- 기준 ----------
b0, bI, bO = run_v(v5); b2 = run_v(v5, slip=2.0); bA = st(b0['curve'], b0['trades'], *ALLP)
pr(f'[기준 v5] 앞 {summ(bI)} | 뒤 {summ(bO)} | 전체 {bA["cagr"]:.1f}% | 2배 비용 뒤 {b2[2]["cagr"]:.1f}%')

# ---------- D1 회귀불연속 ----------
pr('\n== D1 회귀불연속: v5 거래량 배수 문턱 (다른 조건 모두 만족, 코스피, 필터 켜진 날)')
base_m = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & KSM[None, :] & F_V5 & ~LIM & np.isfinite(RON) & np.isfinite(vx)
ns_novx = (RET >= 0.15).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.2) + (R5 >= 0.25)
rows = []
for c0 in (2.0, 1.5, 2.5, 3.0):
    for h in (0.5, 0.75, 1.0):
        m = base_m & (np.abs(vx - c0) <= h) & ((ns_novx + (vx >= 5)) >= 2)
        t_, j_ = np.where(m); x = vx[t_, j_] - c0; y = RON[t_, j_]; D = (x >= 0).astype(float); w = np.maximum(0, 1 - np.abs(x) / h)
        if len(y) < 50: continue
        b, tt = clus(y, np.c_[x, D, D * x], DI[t_].strftime('%Y%m%d').to_numpy(), w)
        rows.append((c0, h, len(y), b[2] * 100, tt[2])); pr(f'  문턱 {c0}{" (실제)" if c0 == 2 else " (위약)"} 대역폭 {h}: n={len(y)} 점프 {b[2]*100:+.2f}%p t={tt[2]:+.2f}')
m = base_m & ((ns_novx + (vx >= 5)) >= 2)
for lo, hi in ((1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.0), (3.0, 5.0), (5.0, 99)):
    mm = m & (vx >= lo) & (vx < hi); t_, j_, r, d = evts(mm)
    if len(r): b, tt = clus(r, np.zeros((len(r), 0)), d); pr(f'  vx {lo}~{hi}: n={len(r)} 평균 {r.mean()*100:+.2f}% (t={tt[0]:+.2f})')
RES['D1'] = rows

# ---------- D2 하룻밤 구조 변화 ----------
pr('\n== D2 하룻밤 구조 변화 (NXT 2025-03-04, KRX 애프터마켓 2026-09-14)')
tr = b0['trades']; td = DI[tr.t0.astype(int)]
cuts = [('~2025-03-03', td < '2025-03-04'), ('NXT 출범~2026-09-11', (td >= '2025-03-04') & (td < '2026-09-14')), ('2026-09-14~', td >= '2026-09-14')]
for nm, m in cuts:
    x = tr[m]
    if len(x): b, tt = clus(x.ret.to_numpy(), np.zeros((len(x), 0)), DI[x.t0.astype(int)].strftime('%Y%m%d').to_numpy()); pr(f'  v5 거래 {nm}: n={len(x)} 거래당 {x.ret.mean()*100:+.2f}% (t={tt[0]:+.2f}) 승률 {np.mean(x.ret > 0):.0%}')
a_, b_ = tr[td < '2025-03-04'], tr[td >= '2025-03-04']
if len(b_):
    y = np.r_[a_.ret.to_numpy(), b_.ret.to_numpy()]; xx = np.r_[np.zeros(len(a_)), np.ones(len(b_))]; dd = np.r_[DI[a_.t0.astype(int)].strftime('%Y%m%d'), DI[b_.t0.astype(int)].strftime('%Y%m%d')]
    b, tt = clus(y, xx[:, None], dd); pr(f'  NXT 이후 − 이전: {b[1]*100:+.2f}%p (t={tt[1]:+.2f})')
uk = UNIV & KSM[None, :] & np.isfinite(NXO / Cl); onr = NXO / Cl - 1; strong = uk & (CLV >= 0.7) & (BODY >= 0.02) & (RET > 0)
pr('  연도별 코스피 유니버스 하룻밤(종가→다음 시가, 비용 전) 평균 · 강한 마감 종목 평균:')
for y in range(2017, 2027):
    tm = (DI.year == y)
    pr(f'    {y}: 전체 {np.nanmean(np.where(uk[tm], onr[tm], np.nan))*100:+.3f}% · 강한 마감 {np.nanmean(np.where(strong[tm], onr[tm], np.nan))*100:+.3f}% · v5 신호 {np.nanmean(np.where(V5S[tm], RON[tm] + COST, np.nan))*100:+.3f}%')

# ---------- D3 체결 비용·용량 (Kissell I-Star) ----------
pr('\n== D3 Kissell I-Star 체결 비용 (F16 A1 v5 신호의 종가 동시호가 거래량)')
try:
    a1 = pd.read_csv('f16/a1_result.csv', dtype={'code': str, 'd': str}); a1 = a1[a1.s_close & (a1.auc_v > 0)]
    LR = np.log(Cl / prevC); SIG60 = pd.DataFrame(LR).rolling(60).std().to_numpy() * np.sqrt(252); ci = {c: k for k, c in enumerate(CODES)}
    tt_ = a1.t.astype(int).to_numpy(); jj = a1.code.map(ci).to_numpy()
    sg = SIG60[tt_, jj]; adv = VMA20[tt_ - 1, jj] if 'VMA20' in dir() else R_(V, 20, 'mean')[tt_ - 1, jj]; px = a1.cl.to_numpy(); auc = a1.auc_v.to_numpy()
    n_tr = len(tr[(td >= '2022-01-01')]) / 5
    for acct in (1e7, 5e7, 1e8, 5e8, 1e9, 3e9):
        q = acct * 0.6 / 3 / px; size = q / adv; pov = np.minimum(q / auc, 1)
        istar = 708 * size ** 0.55 * sg ** 0.71; mi = 0.98 * istar * pov ** 0.5 + 0.02 * istar
        rt = np.nanmedian(mi) * 2 / 1e4; hair = rt * n_tr * 0.6 / 3 * 100
        pr(f'  계좌 {acct/1e8:g}억: 주문/동시호가 거래량 중앙 {np.nanmedian(pov)*100:.2f}% · 충격 중앙 {np.nanmedian(mi):.1f}bp (90% {np.nanpercentile(mi, 90):.1f}bp) · 왕복 {rt*1e4:.0f}bp → V6 연 수익 감소 약 {hair:.2f}%p (v5 연 {n_tr:.0f}건 기준)')
except Exception as e: pr('  D3 실패', repr(e))

# ---------- 채택 후보 ----------
def monkey(order_full, frac, n=20, seed=17):
    rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        drop = rng.random((T, N)) < frac; r, _, _ = run_v(v5, order=order_full & ~drop); out.append(st(r['curve'], r['trades'], *ALLP)['cagr'])
    return np.array(out)
def judge(name, r, I, O_, r2O, extra_ok=True, extra=''):
    A = st(r['curve'], r['trades'], *ALLP)
    ok = I['cagr'] > bI['cagr'] and O_['cagr'] > bO['cagr'] and O_['mdd'] >= bO['mdd'] - 3 and r2O > b2[2]['cagr'] and extra_ok
    pr(f'  [{name}] 앞 {summ(I)} | 뒤 {summ(O_)} | 전체 {A["cagr"]:.1f}% | 2배 비용 뒤 {r2O:.1f}% {extra} → {"통과 후보" if ok else "탈락"}')
    RES[name] = dict(IS=I, OOS=O_, ALL=A, OOS2=r2O, ok=ok); return ok
PV = {}
ORD5 = SP5['order']
# H1 윗그림자
pr('\n== H1 윗그림자 (니슨·김영석·Brooks)')
UWR = np.where(H > L, (H - np.fmax(O, Cl)) / np.where(H > L, H - L, 1), 0)
cut = np.nanquantile(UWR[V5S], 2 / 3); hi = V5S & (UWR > cut)
t_, j_, r, d = evts(V5S); g = hi[t_, j_].astype(float); b, tt = clus(r, g[:, None], d)
PV['H1'] = pval1(-tt[1]); pr(f'  윗그림자 상위 1/3 (> {cut:.2f}) − 나머지: {b[1]*100:+.2f}%p (t={tt[1]:+.2f}, 단측 p={PV["H1"]:.3f}) · n={int(g.sum())}/{len(g)}')
o1 = ORD5 & ~(UWR > cut); r1, I1, O1 = run_v(v5, order=o1); r1b = run_v(v5, slip=2.0, order=o1)[2]['cagr']
mk1 = monkey(ORD5, float(np.mean(hi[V5S]) if V5S.any() else 0.33)); judge('H1 윗그림자 상위 1/3 제외', r1, I1, O1, r1b, st(r1['curve'], r1['trades'], *ALLP)['cagr'] > mk1.max(), f'| 원숭이 최대 {mk1.max():.1f}%')
# H2 변동성 수축
pr('\n== H2 변동성 수축 (Grimes)')
INS = (H <= P(H)) & (L >= P(L)); ins5 = P(pd.DataFrame(INS.astype(float)).rolling(5).sum().to_numpy()) >= 1
TR_ = TRR; A5 = R_(TR_, 5, 'mean'); A20 = R_(TR_, 20, 'mean'); AR = P(A5 / A20)
acut = np.nanquantile(AR[V5S], 1 / 3); COMP = np.nan_to_num(ins5, nan=0).astype(bool) | (np.nan_to_num(AR, nan=9) <= acut)
g = COMP[t_, j_].astype(float); b, tt = clus(r, g[:, None], d)
PV['H2'] = pval1(tt[1]); pr(f'  수축 있음 − 없음: {b[1]*100:+.2f}%p (t={tt[1]:+.2f}, 단측 p={PV["H2"]:.3f}) · 수축 있음 {int(g.sum())}/{len(g)}')
o2 = ORD5 & COMP; r2_, I2, O2 = run_v(v5, order=o2); r2b = run_v(v5, slip=2.0, order=o2)[2]['cagr']
mk2 = monkey(ORD5, 1 - float(np.mean(COMP[V5S]))); judge('H2 수축 없음 제외', r2_, I2, O2, r2b, st(r2_['curve'], r2_['trades'], *ALLP)['cagr'] > mk2.max(), f'| 원숭이 최대 {mk2.max():.1f}%')
# 등락주선
ksv = KSM[None, :] & np.isfinite(Cl) & np.isfinite(prevC)
adv_, dec_ = np.sum(ksv & (Cl > prevC), 1), np.sum(ksv & (Cl < prevC), 1)
AD = np.cumsum(adv_ - dec_).astype(float); ADUP = AD > pd.Series(AD).rolling(160).mean().to_numpy()
pr(f'\n등락주선 > 160일 이평인 날 비율 {np.mean(ADUP[DI >= "2017-01-01"]):.0%} · 코스피 > 200일선 비율 {np.mean(UPK[DI >= "2017-01-01"]):.0%} · 두 조건 일치 {np.mean((ADUP == UPK)[DI >= "2017-01-01"]):.0%}')
# H3 N52 시장 폭
pr('== H3 N52 시장 조건: 코스피 200일선 → 등락주선 160일 이평 (Kirkpatrick)')
vb = mk(C3, '코스피', EX['X2 20일선 이탈'], True, P(TV)); nb, nI, nO = run_v(vb); nb2 = run_v(vb, slip=2.0)[2]['cagr']
pr(f'  [기준 N52] 앞 {summ(nI)} | 뒤 {summ(nO)} | 2배 비용 뒤 {nb2:.1f}%')
REG3 = own(ADUP, UPQ)
o3 = P((C3 & REG3).astype(float)).astype(bool) & MK['코스피']; v3 = dict(vb, sp=dict(vb['sp'], order=o3))
r3, I3, O3 = run_v(v3); r3b = run_v(v3, slip=2.0)[2]['cagr']
A3 = st(r3['curve'], r3['trades'], *ALLP)
ok3 = I3['cagr'] > nI['cagr'] and O3['cagr'] > nO['cagr'] and O3['mdd'] >= nO['mdd'] - 3 and r3b > nb2
pr(f'  [H3] 앞 {summ(I3)} | 뒤 {summ(O3)} | 전체 {A3["cagr"]:.1f}% | 2배 비용 뒤 {r3b:.1f}% → {"통과 후보" if ok3 else "탈락"}'); RES['H3'] = dict(IS=I3, OOS=O3, ok=ok3)
# H4 v5 + 시장 폭
pr('== H4 v5 필터 + 등락주선 160일 이평 (Kirkpatrick)')
F4 = F5_ & own(ADUP, np.ones(T, bool)); v4 = dict(v5, f=F4)
r4, I4, O4 = run_v(v4); r4b = run_v(v4, slip=2.0)[2]['cagr']; judge('H4 v5+시장 폭', r4, I4, O4, r4b)
# H5 종베 청산
pr('== H5 황족 종베 청산: 목표 +3% · 손절 −3% · 최대 3일')
sp5 = dict(order=ORD5, score=SP5['score'], kind='close', hold='ma', maxd=3, stop=Cl * 0.97, tgt=Cl * 1.03, exit_ma=None)
v5j = dict(v5, sp=sp5); r5, I5, O5 = run_v(v5j); r5b = run_v(v5j, slip=2.0)[2]['cagr']; judge('H5 종베 청산', r5, I5, O5, r5b)
# H6 머신러닝 순위
pr('== H6 릿지 순위 (Jansen) — v5 후보 안에서 순위만 교체, 연 단위 전진 학습')
LV = np.log(np.where(Cl * V > 0, Cl * V, np.nan)); KR = np.repeat((kc / np.r_[np.nan, kc[:-1]] - 1)[:, None], N, 1)
FE = [vx, BODY, CLV, RET, DISP20, R5, UWR, ATRP, LV, KR, SC]
CAND = SIGB & KSM[None, :] & F_V5 & ~LIM & np.isfinite(RON)
t_, j_ = np.where(CAND); Xf = np.column_stack([f[t_, j_] for f in FE]); yv = RON[t_, j_]; yr = DI[t_].year.to_numpy()
ok_ = np.isfinite(Xf).all(1); t_, j_, Xf, yv, yr = t_[ok_], j_[ok_], Xf[ok_], yv[ok_], yr[ok_]
pred = np.full(len(yv), np.nan)
for y in range(2019, 2027):
    trn, tst = yr < y, yr == y
    if trn.sum() < 50 or not tst.any(): continue
    mu, sd = Xf[trn].mean(0), Xf[trn].std(0) + 1e-12; Z = (Xf[trn] - mu) / sd
    w = np.linalg.solve(Z.T @ Z + 1.0 * np.eye(Z.shape[1]), Z.T @ (yv[trn] - yv[trn].mean())); pred[tst] = ((Xf[tst] - mu) / sd) @ w
scv = Xf[:, -1]; out = []
for y in range(2019, 2027):
    m = yr == y
    if not m.any(): continue
    dfy = pd.DataFrame(dict(t=t_[m], p=pred[m], s=scv[m], r=yv[m]))
    pm = dfy.groupby('t').apply(lambda g: g.nlargest(3, 'p').r.sum() / 3).to_numpy(); ps = dfy.groupby('t').apply(lambda g: g.nlargest(3, 's').r.sum() / 3).to_numpy()
    ic = pd.Series(dfy.p).rank().corr(pd.Series(dfy.r).rank()); ics = pd.Series(dfy.s).rank().corr(pd.Series(dfy.r).rank())
    out.append((y, np.prod(1 + pm) - 1, np.prod(1 + ps) - 1, ic, ics)); pr(f'  {y}: 릿지 상위3 {out[-1][1]*100:+6.1f}% · 점수 SC 상위3 {out[-1][2]*100:+6.1f}% · IC 릿지 {ic:+.3f} / SC {ics:+.3f} · 후보 {m.sum()}')
oo = [o for o in out if o[0] >= 2022]; wins = sum(o[1] > o[2] for o in oo); totm = np.prod([1 + o[1] for o in oo]) - 1; tots = np.prod([1 + o[2] for o in oo]) - 1
ok6 = wins >= 4 and totm > tots; pr(f'  뒤 구간: 릿지가 이긴 해 {wins}/{len(oo)} · 합계 릿지 {totm*100:+.1f}% vs SC {tots*100:+.1f}% → {"통과 후보" if ok6 else "탈락"}'); RES['H6'] = dict(out=out, ok=ok6)
# H7 자산 곡선 비중 축소 (V6 합성)
pr('== H7 자산 곡선 비중 축소 (슈웨거): 낙폭 −8% 넘으면 50%, −4% 이내 회복 시 100%')
def v6_daily(slip=1.0):
    engine10.SLIPJ = BASE_SLIP * slip
    try:
        a = LO.go(LO.SP_V5, 3, LO.F5, record=True, start='2016-12-01', lot=True)['curve'].pct_change()
        c = LO.go(LO.SP_VCP, 10, LO.STAGE, record=True, start='2016-12-01', lot=True)['curve'].pct_change()
    finally: engine10.SLIPJ = BASE_SLIP
    n = run_v(vb, slip=slip)[0]['curve'].pct_change()
    return pd.DataFrame(dict(v5=a, vcp=c, n52=n)).loc['2017':].fillna(0)
def dd_rule(r):
    eq, pk, w, out = 1.0, 1.0, 1.0, []
    for x in r:
        out.append(w * x); eq *= 1 + w * x; pk = max(pk, eq); dd = eq / pk - 1
        w = 0.5 if dd < -0.08 else (1.0 if dd > -0.04 else w)
    return pd.Series(out, index=r.index)
def cs(r, a, b):
    x = r.loc[a:b]; c = (1 + x).cumprod(); yrs = len(x) / 252; cg = c.iloc[-1] ** (1 / yrs) - 1; md = (c / c.cummax() - 1).min()
    return cg * 100, md * 100, (cg / abs(md) if md < 0 else np.nan)
Dv = v6_daily(); Dv2 = v6_daily(2.0); W6 = np.array([.6, .2, .2]); r6 = Dv @ W6; r62 = Dv2 @ W6; rr = dd_rule(r6); rr2 = dd_rule(r62)
ok7 = True
for nm, (a, b) in (('앞', IS), ('뒤', OOS)):
    x0, x1 = cs(r6, a, b), cs(rr, a, b); y0, y1 = cs(r62, a, b), cs(rr2, a, b)
    ok7 &= x1[2] > x0[2] and x1[0] >= x0[0] - 1 and y1[2] > y0[2]
    pr(f'  {nm}: V6 {x0[0]:.1f}%/낙폭 {x0[1]:.1f}/Calmar {x0[2]:.2f} → 규칙 {x1[0]:.1f}%/{x1[1]:.1f}/{x1[2]:.2f} | 2배 비용 Calmar {y0[2]:.2f} → {y1[2]:.2f}')
pr(f'  → {"통과 후보" if ok7 else "탈락"}'); RES['H7'] = dict(ok=ok7)
pd.to_pickle(dict(r6=r6, r62=r62, Dv=Dv, Dv2=Dv2), 'f17_v6daily.pkl')
# Holm (거래 단위 p가 있는 것)
pr('\n== Holm 보정 (거래 단위 단측 p)')
ps = sorted(PV.items(), key=lambda x: x[1]); m = len(ps)
for i, (k, p) in enumerate(ps): pr(f'  {k}: p={p:.4f} 기준 {0.05/(m-i):.4f} → {"유의" if p < 0.05/(m-i) else "유의 아님"}')
pd.to_pickle(RES, 'f17_res.pkl'); pr('\n완료')
