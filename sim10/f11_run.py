"""F11 H(HMM 필터)·R(대형주 괴리 반전)·D(데이터 이상 제외)·K(계좌 크기). 결과 f11_res.pkl"""
import time, itertools
from f_lib import *
import f8_run as F8
from f8_run import st, run_v, adversarial, IS, OOS, V5, F20, DI, ALL, p1
t0 = time.time(); OUT = {}
# ---- H ----
pc = pd.read_pickle('hmm_pcalm.pkl').reindex(DATES)
PC = pc.to_numpy(); HAS = np.isfinite(PC)
def hf(th, basef):
    m = np.where(HAS, PC >= th, True)[:, None] & np.ones((1, N), bool)
    return basef & m if basef is not None else np.where(HAS[:, None], m, F_V5)
HV = [dict(fam='H', name='기준선 v5', base=True, sp=V5, K=3, f=F_V5),
      dict(fam='H', name='H1 P(calm)≥0.5 (대체)', sp=V5, K=3, f=hf(0.5, None) & KSM[None, :] | (F_V5 & ~KSM[None, :])),
      dict(fam='H', name='H2 v5 필터 & P(calm)≥0.5', sp=V5, K=3, f=hf(0.5, F_V5)),
      dict(fam='H', name='H3 v5 필터 & P(calm)≥0.2', sp=V5, K=3, f=hf(0.2, F_V5)),
      dict(fam='H', name='H4 20일선 & P(calm)≥0.5', sp=V5, K=3, f=hf(0.5, F20))]
# ---- R ----
MC = Cl * sh[None, :]; mcr = pd.DataFrame(np.where(UNIV & KSM[None, :], MC, np.nan)).rank(axis=1, ascending=False).to_numpy()
TOP100 = mcr <= 100
REL = (Cl / shift(Cl, 20) - 1) - (kc / p1(pd.Series(kc).shift(19).to_numpy()) - 1)[:, None]
RET1 = Cl / P(Cl) - 1
RV = []
for x, hold, g in itertools.product((0.08, 0.12), ('on', '5d'), ('없음', '20일선')):
    o = TOP100 & (REL <= -x) & (RET1 < 0)
    sp = dict(order=o, score=-REL, kind='close', hold='next_open') if hold == 'on' else dict(order=o, score=-REL, kind='close', hold='ma', maxd=5)
    RV.append(dict(fam='S', name=f'R 괴리≤−{x:.0%} {"하룻밤" if hold == "on" else "5일"} 게이트 {g}', sp=sp, K=3, f=F20 if g == '20일선' else ALL))
def judgeA(rows, curves):
    g = pd.DataFrame(rows); b0 = g[g.base].iloc[0]; cand = g[(~g.base) & (g.IS_n >= 30)]
    w = cand.sort_values('IS_sr', ascending=False).iloc[0]; nb = (g[~g.base].OOS_cagr > b0.OOS_cagr).mean()
    chk = {'뒤 연수익 > 기준선': w.OOS_cagr > b0.OOS_cagr, '뒤 샤프 ≥ 기준선': w.OOS_sr >= b0.OOS_sr, '슬리피지 2배도 > 기준선': w.OOS2_cagr > b0.OOS2_cagr, '이웃 60% 기준선 이김': nb >= 0.6}
    return dict(i=int(w.i), name=w['name'], nb=nb, chk=chk, passed=all(chk.values()))
def runfam(V):
    rows, curves = [], {}
    for i, v in enumerate(V):
        r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0)
        rows.append(dict(i=i, name=v['name'], base=v.get('base', False), **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, OOS2_cagr=b2['cagr']))
        curves[i] = r['curve']; print(v['name'], f"앞 {a['cagr']:.1f}/{a['sr']:.2f} 뒤 {b['cagr']:.1f}/{b['sr']:.2f} 낙폭 {b['mdd']:.1f} n {a['n']}/{b['n']} 2배 {b2['cagr']:.1f}", flush=True)
    return rows, curves
rows, cv = runfam(HV); OUT['H'] = dict(rows=rows, win=judgeA(rows, cv)); print('H 판정', OUT['H']['win'], flush=True)
if OUT['H']['win']['passed']:
    OUT['H']['adv'] = adversarial(HV[OUT['H']['win']['i']], np.random.default_rng(11)); print('H 반대 논리', OUT['H']['adv'], flush=True)
pd.to_pickle(OUT, 'f11_res.pkl')
rows, cv = runfam([dict(fam='S', name='기준선 v5', base=True, sp=V5, K=3, f=F_V5)] + RV)
g = pd.DataFrame(rows[1:]); w = g[g.IS_n >= 30].sort_values('IS_sr', ascending=False).iloc[0]
cor = cv[int(w.i)].pct_change().loc[OOS[0]:].corr(cv[0].pct_change().loc[OOS[0]:])
chk = {'뒤 연수익 > 0': w.OOS_cagr > 0, '뒤 샤프 ≥ 0.5': w.OOS_sr >= 0.5, '뒤 거래당 > 0': w.OOS_avg > 0, '뒤 낙폭 ≥ −20%': w.OOS_mdd >= -20,
       '슬리피지 2배 > 0': w.OOS2_cagr > 0, '이웃 60% 플러스': (g.OOS_cagr > 0).mean() >= 0.6, 'v5 상관 < 0.5': cor < 0.5}
OUT['R'] = dict(rows=rows, win=dict(name=w['name'], chk=chk, passed=all(chk.values()), frac_pos=float((g.OOS_cagr > 0).mean()))); print('R 판정', OUT['R']['win'], flush=True)
pd.to_pickle(OUT, 'f11_res.pkl')
# ---- D ----
J = np.abs(Cl / P(Cl) - 1) > 0.31; J = J | P(J.astype(float)).astype(bool)
STALE = pd.DataFrame((Cl == P(Cl)) & (V > 0)).rolling(10).sum().to_numpy() >= 10
DQ = ~(J | STALE)
vcp_sp, vK, vf = OLD['VCP-WF2'][0]
DV = [dict(fam='D', name='v5 기준', sp=V5, K=3, f=F_V5), dict(fam='D', name='v5 + 데이터 이상 제외', sp={**V5, 'order': V5['order'] & DQ}, K=3, f=F_V5),
      dict(fam='D', name='VCP-WF2 기준', sp=vcp_sp, K=vK, f=vf), dict(fam='D', name='VCP-WF2 + 데이터 이상 제외', sp={**vcp_sp, 'order': vcp_sp['order'] & DQ}, K=vK, f=vf)]
rows, _ = runfam(DV); OUT['D'] = dict(rows=rows, n_excl=int((~DQ & UNIV).sum()))
d = pd.DataFrame(rows); OUT['D']['passed'] = bool((d.OOS_cagr[0] - d.OOS_cagr[1] <= 0.3) and (d.OOS_cagr[2] - d.OOS_cagr[3] <= 0.3)); print('D 판정', OUT['D']['passed'], flush=True)
pd.to_pickle(OUT, 'f11_res.pkl')
# ---- K ----
end_i = T - 1; Kres = {}
for seed in (10_000_000, 50_000_000, 100_000_000):
    c, _ = run_old(seed=seed); full = summarize(c); rng = np.random.default_rng(4); rr = []
    for k in range(500):
        off = int(rng.integers(0, 20)); s = end_i - 245 + 1 + off
        slipm = float(rng.uniform(0.5, 3.0)); drop = rng.random((T, N)) < 0.10
        cc, rs = run_old(seed=seed, start=DATES[s], end=DATES[end_i], drop=drop, slipm=slipm)
        rr.append((cc.iloc[-1] / seed - 1, sum(r['n'] for r in rs.values())))
    rr = np.array(rr); Kres[seed] = dict(full={k: full[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr')}, y1_med=float(np.median(rr[:, 0]) * 100), y1_p5=float(np.percentile(rr[:, 0], 5) * 100), trades=float(rr[:, 1].mean()))
    print('K', seed, Kres[seed], round(time.time() - t0), flush=True)
OUT['K'] = Kres; pd.to_pickle(OUT, 'f11_res.pkl'); print('done', round(time.time() - t0))
