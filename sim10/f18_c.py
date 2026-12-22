"""F18 C (fresh/F18_PREREG_FLOW_CORE_BEAR.md): N52 200일선 털림 대책(C1–C3) · 쉬는 자금 지수 단기 반등(C4). 출력 f18_c.log"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
import live_old as LO
pr = lambda *a: print(*a, flush=True)
summ = lambda s: f'{s["cagr"]:5.1f}% MDD {s["mdd"]:5.1f} 샤프 {s["sr"]:.2f} n{s["n"]} 거래당 {s["avg"]:+.2f}%'
K = pd.Series(kc); M200 = K.rolling(200).mean()
base_up = (K > M200).to_numpy()
# C1 이력 현상
c1 = np.zeros(T, bool); s = False
for t in range(T):
    if np.isfinite(M200[t]):
        if kc[t] > M200[t] * 1.02: s = True
        elif kc[t] < M200[t] * 0.98: s = False
    c1[t] = s
c2 = base_up & (M200 > M200.shift(20)).to_numpy()
c3 = (pd.Series(base_up.astype(int)).rolling(10).sum() == 10).to_numpy()
pr(f'코스피 > 200일선 비율(2017~) 기준 {base_up[DI >= "2017-01-01"].mean():.0%} · C1 {c1[DI >= "2017-01-01"].mean():.0%} · C2 {c2[DI >= "2017-01-01"].mean():.0%} · C3 {c3[DI >= "2017-01-01"].mean():.0%}')
pr(f'상태 전환 횟수(2017~): 기준 {np.sum(np.diff(base_up[DI >= "2017-01-01"].astype(int)) != 0)} · C1 {np.sum(np.diff(c1[DI >= "2017-01-01"].astype(int)) != 0)} · C2 {np.sum(np.diff(c2[DI >= "2017-01-01"].astype(int)) != 0)} · C3 {np.sum(np.diff(c3[DI >= "2017-01-01"].astype(int)) != 0)}')
vb = mk(C3, '코스피', EX['X2 20일선 이탈'], True, P(TV)); rb, bI, bO = run_v(vb); b2 = run_v(vb, slip=2.0)[2]['cagr']
pr(f'== 기준 N52 (코스피 > 200일선): 앞 {summ(bI)} | 뒤 {summ(bO)} | 2배 비용 뒤 {b2:.1f}%')
curves = {'기준': rb['curve']}; RES = {}
for nm, up in (('C1 이력 ±2%', c1), ('C2 200일선 상승', c2), ('C3 10일 연속', c3)):
    reg = own(up, UPQ); o = P((C3 & reg).astype(float)).astype(bool) & MK['코스피']; v = dict(vb, sp=dict(vb['sp'], order=o))
    r, I, O_ = run_v(v); r2 = run_v(v, slip=2.0)[2]['cagr']; A_ = st(r['curve'], r['trades'], *ALLP)
    ok = I['cagr'] > bI['cagr'] and O_['cagr'] > bO['cagr'] and O_['mdd'] >= bO['mdd'] - 3 and r2 > b2
    pr(f'  [{nm}] 앞 {summ(I)} | 뒤 {summ(O_)} | 전체 {A_["cagr"]:.1f}% | 2배 비용 뒤 {r2:.1f}% → {"통과" if ok else "탈락"}'); RES[nm] = ok; curves[nm] = r['curve']
# ---- C4 ----
pr('\n== C4 모든 필터 꺼진 날 코스피 RSI(2) < 10 → 종가 지수 매수, 종가 > 5일선 또는 10일이면 종가 매도 (왕복 0.1%)')
d = K.diff(); g = d.clip(lower=0).ewm(alpha=1/2, adjust=False).mean(); l = (-d.clip(upper=0)).ewm(alpha=1/2, adjust=False).mean(); RSI2 = (100 - 100 / (1 + g / l)).to_numpy()
M5 = K.rolling(5).mean().to_numpy(); M20 = K.rolling(20).mean().to_numpy(); M60 = K.rolling(60).mean().to_numpy()
f5 = (kc > M20) & (kc > M60)
ST = np.asarray(LO.STAGE); vcp_on = ST[:, KSM].any(1) if ST.ndim == 2 else ST.astype(bool)
off = ~f5 & ~vcp_on & ~base_up
pr(f'  모든 필터 꺼진 날 비율(2017~) {off[DI >= "2017-01-01"].mean():.0%} · VCP 필터 형태 {ST.shape}')
tr = []; t = int(np.searchsorted(DI, pd.Timestamp('2017-01-01')))
while t < T - 1:
    if off[t] and RSI2[t] < 10:
        e = t
        for k in range(1, 11):
            x = t + k
            if x >= T - 1 or kc[x] > M5[x] or k == 10: break
        tr.append((t, x, kc[x] / kc[e] - 1 - 0.001)); t = x + 1
    else: t += 1
T4 = pd.DataFrame(tr, columns=['t0', 't1', 'r']); T4['d'] = DI[T4.t0]
for lab, m in (('앞', T4.d < '2022-01-01'), ('뒤', T4.d >= '2022-01-01')):
    z = T4[m]; pr(f'  {lab}: 거래 {len(z)} · 평균 {z.r.mean()*100:+.2f}% · 승률 {(z.r > 0).mean():.0%} · 합 {z.r.sum()*100:+.1f}%p · 최악 {z.r.min()*100:+.1f}%')
dv = pd.read_pickle('f17_v6daily.pkl')['Dv']; r6 = dv @ np.array([.6, .2, .2]); idx = r6.index
kr = K.pct_change().to_numpy(); hold = np.zeros(T)
for _, x in T4.iterrows(): hold[int(x.t0) + 1:int(x.t1) + 1] = 1
cost = np.zeros(T)
for _, x in T4.iterrows(): cost[int(x.t1)] = 0.001
add = pd.Series(0.3 * (hold * kr - cost), index=DI).reindex(idx).fillna(0); r6c = r6 + add
def s2(r):
    c = (1 + r).cumprod(); y = len(r) / 252; return c.iloc[-1] ** (1 / y) - 1, (c / c.cummax() - 1).min(), r.mean() / r.std() * np.sqrt(252)
A, B = idx < '2022-01-01', idx >= '2022-01-01'
for nm, r in (('V6', r6), ('V6 + C4', r6c)):
    a, b = s2(r[A]), s2(r[B]); pr(f'  {nm:<8} 앞 CAGR {a[0]*100:+.1f}% MDD {a[1]*100:.1f}% 샤프 {a[2]:.2f} | 뒤 {b[0]*100:+.1f}% MDD {b[1]*100:.1f}% 샤프 {b[2]:.2f}')
a0, b0, a1, b1 = s2(r6[A]), s2(r6[B]), s2(r6c[A]), s2(r6c[B])
ok4 = T4[T4.d < '2022'].r.mean() > 0 and T4[T4.d >= '2022'].r.mean() > 0 and a1[0] > a0[0] and b1[0] > b0[0] and b1[1] >= b0[1] - 0.03
pr(f'  C4 판정 → {"통과" if ok4 else "탈락"}'); RES['C4'] = ok4
pd.to_pickle(dict(curves=curves, T4=T4, r6c=r6c, res=RES), 'f18_c_res.pkl'); pr('\n결과', RES)
