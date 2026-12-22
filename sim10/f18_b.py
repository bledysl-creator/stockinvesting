"""F18 B (fresh/F18_PREREG_FLOW_CORE_BEAR.md): 지수 핵심 + V6. 출력 f18_b.log"""
import sys, itertools; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
pr = lambda *a: print(*a, flush=True)
d = pd.read_pickle('f17_v6daily.pkl'); Dv = d['Dv']; r6 = Dv @ np.array([.6, .2, .2]); idx = r6.index
ks = pd.Series(kc, index=DI); kr = ks.pct_change().reindex(idx).fillna(0)
up = (ks > ks.rolling(200).mean()).shift(1).reindex(idx).fillna(False).astype(bool)          # 전날 종가 기준 → 오늘 보유
vol = (ks.pct_change().rolling(20).std() * np.sqrt(252)).shift(1).reindex(idx)
vt = np.minimum(1, 0.15 / vol).fillna(1)
FEE = 0.0015 / 252; TC = 0.001
def mix(w, cond=None, vtar=False):
    a = np.ones(len(idx)) if cond is None else cond.to_numpy().astype(float)
    if vtar: a = a * vt.to_numpy()
    rv, ri = r6.to_numpy(), kr.to_numpy(); V, I = 1 - w, w; out = np.zeros(len(idx)); prev_e = a[0]; mon = idx.month
    for i in range(len(idx)):
        tot0 = V + I
        if i > 0 and mon[i] != mon[i - 1]:                                         # 매월 첫 거래일 재조정
            nI = tot0 * w; cost = abs(nI - I) * TC; V, I = tot0 - nI - cost, nI
        e = a[i]; cost = abs(e - prev_e) * I * TC; prev_e = e                       # 노출 변화(현금↔지수) 비용
        V *= 1 + rv[i]; I = I * (1 + e * ri[i] - e * FEE) - cost
        out[i] = (V + I) / tot0 - 1
    return pd.Series(out, idx)
M = {'V6': r6, 'B1 w0.3 고정': mix(.3), 'B2 w0.5 고정': mix(.5), 'B3 w0.3 200일선': mix(.3, up), 'B4 w0.5 200일선': mix(.5, up),
     'B5 B3+변동성목표': mix(.3, up, True), 'B6 B4+변동성목표': mix(.5, up, True), '(참고) 코스피 지수': kr}
def stats(r):
    c = (1 + r).cumprod(); y = len(r) / 252
    return dict(cagr=c.iloc[-1] ** (1 / y) - 1, mdd=(c / c.cummax() - 1).min(), sh=r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else 0)
A, B = (idx < '2022-01-01'), (idx >= '2022-01-01'); res = {}
pr(f'기간 {idx[0].date()} ~ {idx[-1].date()} · 앞 2017–2021 · 뒤 2022–2026-12-04')
for k, r in M.items():
    s, a, b = stats(r), stats(r[A]), stats(r[B]); res[k] = (s, a, b)
    pr(f'  {k:<16} 전체 CAGR {s["cagr"]*100:+5.1f}% MDD {s["mdd"]*100:5.1f}% 샤프 {s["sh"]:.2f} | 앞 {a["cagr"]*100:+5.1f}% / {a["mdd"]*100:5.1f}% / {a["sh"]:.2f} | 뒤 {b["cagr"]*100:+5.1f}% / {b["mdd"]*100:5.1f}% / {b["sh"]:.2f}')
v = res['V6']; ok = []
pr('\n== 판정 (앞·뒤 CAGR > V6 · 뒤 MDD 악화 ≤ 5%p · 앞·뒤 샤프 ≥ V6 − 0.1)')
for k in [x for x in M if x.startswith('B')]:
    s, a, b = res[k]; c1 = a['cagr'] > v[1]['cagr'] and b['cagr'] > v[2]['cagr']; c2 = b['mdd'] >= v[2]['mdd'] - 0.05; c3 = a['sh'] >= v[1]['sh'] - 0.1 and b['sh'] >= v[2]['sh'] - 0.1
    pr(f'  {k}: CAGR {"✓" if c1 else "✗"} · MDD {"✓" if c2 else "✗"} · 샤프 {"✓" if c3 else "✗"} → {"통과" if c1 and c2 and c3 else "탈락"}')
    if c1 and c2 and c3: ok.append(k)
best = max(ok, key=lambda k: res[k][0]['sh']) if ok else None; pr('  선택:', best)
# CSCV PBO (7 후보, 10 블록)
X = pd.DataFrame({k: M[k] for k in M if not k.startswith('(')}); bl = np.array_split(np.arange(len(X)), 10); lam = []
for S in itertools.combinations(range(10), 5):
    i1 = np.concatenate([bl[i] for i in S]); i2 = np.concatenate([bl[i] for i in range(10) if i not in S])
    f = lambda z: z.mean() / z.std(); s1, s2 = f(X.iloc[i1]), f(X.iloc[i2]); w = s1.idxmax(); rk = s2.rank()[w] / (len(s2) + 1); lam.append(np.log(rk / (1 - rk)))
pr(f'  CSCV PBO (7개, 252 조합): {np.mean(np.array(lam) <= 0):.0%}')
# 500 창 (F17 과 같은 시드·구조)
rng = np.random.default_rng(17); rows = []
for h, lab in ((21, '1개월'), (63, '3개월'), (126, '6개월'), (252, '1년'), (504, '2년')):
    for s0 in rng.integers(0, len(idx) - h, 100):
        w = slice(s0, s0 + h); row = dict(h=lab, kospi=(1 + kr.iloc[w]).prod() - 1)
        for k in ('V6', 'B1 w0.3 고정', 'B2 w0.5 고정', 'B3 w0.3 200일선', 'B4 w0.5 200일선', 'B5 B3+변동성목표', 'B6 B4+변동성목표'): row[k] = (1 + M[k].iloc[w]).prod() - 1
        rows.append(row)
R = pd.DataFrame(rows); G = R[R.h.isin(['3개월', '6개월', '1년'])]; U = G[G.kospi > 0.05]; Y = R[R.h == '1년']
pr(f'\n== 500회 창 (3·6·12개월 중 상승 구간 n={len(U)} · 1년 n={len(Y)})')
for k in ('V6', 'B1 w0.3 고정', 'B2 w0.5 고정', 'B3 w0.3 200일선', 'B4 w0.5 200일선', 'B5 B3+변동성목표', 'B6 B4+변동성목표'):
    pr(f'  {k:<16} 상승 구간 지수보다 낮음 {np.mean(U[k] < U.kospi):.0%} · 1년 중앙 {Y[k].median()*100:+.1f}% · 1년 하위5% {Y[k].quantile(.05)*100:+.1f}% · 1년 손실 확률 {np.mean(Y[k] < 0):.0%}')
pd.to_pickle(M, 'f18_b_series.pkl')
