"""라운드 84~100: 전략 혼합(바소·타프) · 몬테카를로 · 다중검정 · 최종 판정 자료"""
import numpy as np, pandas as pd, pickle
def spearmanr(a, b):
    class _R: pass
    r = _R(); r.correlation = pd.Series(list(a)).rank().corr(pd.Series(list(b)).rank()); return r
C = pickle.load(open('b2_curves.pkl', 'rb')); SPLIT = pd.Timestamp('2022-01-01'); L12 = pd.Timestamp('2025-12-05')
R = pd.DataFrame({k: v.pct_change().fillna(v.iloc[0] / 1e8 - 1) for k, v in C.items()})
out = []
def stats(ret, tag, rd):
    eq = (1 + ret).cumprod(); yrs = len(ret) / 245; si = ret.index < SPLIT
    isc = eq[si].iloc[-1] ** (245 / si.sum()) - 1; oos = (eq.iloc[-1] / eq[si].iloc[-1]) ** (245 / (~si).sum()) - 1
    l12 = eq.iloc[-1] / eq[eq.index < L12].iloc[-1] - 1
    d = dict(round=rd, tag=tag, cagr=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 2), IS=round(isc * 100, 2), OOS=round(oos * 100, 2), mdd=round((eq / eq.cummax() - 1).min() * 100, 1), last12=round(l12 * 100, 1))
    d['ratio'] = round(d['cagr'] / -d['mdd'], 2); out.append(d); print(d); return d
def mix(w):  # 월초 재조정
    w = pd.Series(w); m = R.index.to_period('M'); res = []
    for _, g in R[w.index].groupby(m):
        eq = (1 + g).cumprod() * w; res.append(eq.sum(1) / pd.concat([pd.Series(1.0, index=[g.index[0]]), eq.sum(1).shift(1).dropna()]).values - 1)
    return pd.concat(res)
print(R.corr().round(2)); out.append(dict(round=84, tag='일간 수익 상관', note=R.corr().round(2).to_dict()))
for k in R: stats(R[k], k, 84)
V5, VC, VS, S1N, S1T = 'v5 (현행)', 'VCP (현행)', 'VCP* (30주선 지수 + 첫 조정 ≤35%)', 'S1-N (신고가-신저가 20일 + 3R 본전)', 'S1-T (타프 약세 제외 + 3R 본전)'
stats(mix({V5: .7, VC: .3}), '현행 계획: v5 70 + VCP 30', 85)
stats(mix({V5: .7, VS: .3}), 'v5 70 + VCP* 30', 85)
stats(mix({V5: .5, VS: .5}), 'v5 50 + VCP* 50', 86)
stats(mix({V5: 1/3, VS: 1/3, S1N: 1/3}), 'v5·VCP*·S1-N 1/3씩', 86)
isv = R[R.index < SPLIT].std(); iv = (1 / isv[[V5, VS]]); iv /= iv.sum()
stats(mix(iv.to_dict()), f'앞 5년 변동성 역비례 v5 {iv[V5]:.2f} / VCP* {iv[VS]:.2f}', 87)
iv3 = (1 / isv[[V5, VS, S1N]]); iv3 /= iv3.sum()
stats(mix(iv3.to_dict()), 'v5·VCP*·S1-N 변동성 역비례 ' + '/'.join(f'{x:.2f}' for x in iv3), 88)
# 89 몬테카를로 블록 부트스트랩 (20일 블록, 1년·10년)
rng = np.random.default_rng(1)
for tag, ret in (('v5', R[V5]), ('VCP*', R[VS]), ('v5 70 + VCP* 30', mix({V5: .7, VS: .3})), ('S1-N', R[S1N])):
    a = ret.to_numpy(); nb = len(a) // 20; y1, mdds = [], []
    for _ in range(2000):
        idx = np.concatenate([np.arange(s, s + 20) for s in rng.integers(0, len(a) - 20, 13)])[:245]; y1.append(np.prod(1 + a[idx]) - 1)
    for _ in range(500):
        idx = np.concatenate([np.arange(s, s + 20) for s in rng.integers(0, len(a) - 20, nb)]); eq = np.cumprod(1 + a[idx]); mdds.append((eq / np.maximum.accumulate(eq) - 1).min())
    y1 = np.array(y1); d = dict(round=89, tag='몬테카를로 ' + tag, p_loss1y=round((y1 < 0).mean() * 100, 1), med1y=round(np.median(y1) * 100, 1), p5_1y=round(np.percentile(y1, 5) * 100, 1), mdd_p95=round(np.percentile(mdds, 5) * 100, 1))
    out.append(d); print(d)
# 90~95 다중검정
A = pd.concat([pd.read_pickle(f) for f in ('b2_ra.pkl', 'b2_rb.pkl', 'b2_rc1.pkl')], ignore_index=True)
A = A[A.IS.notna() & A.OOS.notna()]
rho = spearmanr(A.IS, A.OOS).correlation; print('전체 실험', len(A), 'IS-OOS 순위상관', round(rho, 2)); out.append(dict(round=90, tag='전체 IS-OOS 순위상관', n=len(A), rho=round(rho, 2)))
base = A[A['round'] == 0].set_index('sys')
B = A[(A['round'].between(1, 66)) & A.sys.isin(['v5', 'S1', 'VCP'])].copy()
B['dIS'] = B.IS - B.sys.map(base.IS); B['dOOS'] = B.OOS - B.sys.map(base.OOS); B['dMDD'] = B.mdd - B.sys.map(base.mdd)
both = ((B.dIS > 0) & (B.dOOS > 0)); good = both & (B.dMDD > -3)
out.append(dict(round=91, tag='책 규칙 → 기준 대비', n=len(B), IS_up=int((B.dIS > 0).sum()), OOS_up=int((B.dOOS > 0).sum()), both=int(both.sum()), both_mdd_ok=int(good.sum())))
print(out[-1]); print(B[good][['round', 'hyp', 'sys', 'tag', 'IS', 'OOS', 'mdd', 'dIS', 'dOOS', 'dMDD']].round(2).to_string())
pIS = (B.dIS > 0).mean(); exp_both = pIS * (B.dOOS > 0).mean()
out.append(dict(round=92, tag='우연 기대치(독립 가정)', both_expected=round(exp_both * len(B), 1), both_actual=int(both.sum())))
for g, nm in ((69, 'S1 조합 20개'), (70, 'S1 코스피만 20개'), (71, 'VCP 조합 24개')):
    G = A[A['round'] == g]; best = G.loc[G.IS.idxmax()]; pct = (G.OOS < best.OOS).mean() * 100
    rr = spearmanr(G.IS, G.OOS).correlation
    out.append(dict(round=93, tag=f'{nm}: 앞 5년 1등만 보고 골랐다면', pick=best.tag, IS=best.IS, OOS=best.OOS, oos_pct=round(pct), rho=round(rr, 2))); print(out[-1])
pd.DataFrame(out).to_pickle('b2_re.pkl')
