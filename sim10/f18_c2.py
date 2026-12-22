"""F18 C 후속: C3(n일 연속 200일선 위) 이웃 값 견고성 · 연도별 · V6 500회 창 재실행. 출력 f18_c2.log"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
pr = lambda *a: print(*a, flush=True)
K = pd.Series(kc); up = (K > K.rolling(200).mean()).to_numpy()
vb = mk(C3, '코스피', EX['X2 20일선 이탈'], True, P(TV))
def runn(n):
    u = (pd.Series(up.astype(int)).rolling(n).sum() == n).to_numpy() if n > 1 else up
    o = P((C3 & own(u, UPQ)).astype(float)).astype(bool) & MK['코스피']; v = dict(vb, sp=dict(vb['sp'], order=o)); r, I, O_ = run_v(v)
    return r, I, O_, run_v(v, slip=2.0)[2]['cagr']
pr('== 이웃 값 (n일 연속, n=1 이 기준)')
C = {}
for n in (1, 3, 5, 7, 10, 15, 20):
    r, I, O_, r2 = runn(n); C[n] = r['curve']
    pr(f'  n={n:>2}: 앞 {I["cagr"]:5.1f}% MDD {I["mdd"]:5.1f} | 뒤 {O_["cagr"]:5.1f}% MDD {O_["mdd"]:5.1f} | 2배 비용 뒤 {r2:5.1f}% | 거래 {I["n"] + O_["n"]}')
pr('\n== 연도별 수익 (기준 n=1 vs n=10)')
for y in range(2017, 2027):
    f = lambda c: c[str(y)].iloc[-1] / c[:str(y - 1)].iloc[-1] - 1 if y > 2017 else c['2017'].iloc[-1] / c['2017'].iloc[0] - 1
    a, b = f(C[1]), f(C[10]); pr(f'  {y}: 기준 {a*100:+6.1f}% · n10 {b*100:+6.1f}% · 차이 {(b - a)*100:+5.1f}%p')
# V6 500회 창
d = pd.read_pickle('f17_v6daily.pkl'); Dv = d['Dv'].copy(); W = np.array([.6, .2, .2]); r6 = Dv @ W
Dv2 = Dv.copy(); Dv2['n52'] = C[10].pct_change().reindex(Dv.index).fillna(0); r6c = Dv2 @ W
ks = pd.Series(kc, index=DI).reindex(Dv.index); ma200 = pd.Series(kc, index=DI).rolling(200).mean().reindex(Dv.index); idx = Dv.index
def s2(r):
    c = (1 + r).cumprod(); y = len(r) / 252; return c.iloc[-1] ** (1 / y) - 1, (c / c.cummax() - 1).min(), r.mean() / r.std() * np.sqrt(252)
for nm, r in (('V6', r6), ('V6 (N52=C3)', r6c)):
    a, b, c = s2(r[idx < '2022']), s2(r[idx >= '2022']), s2(r); pr(f'  {nm:<12} 전체 {c[0]*100:+.1f}% MDD {c[1]*100:.1f}% 샤프 {c[2]:.2f} | 앞 {a[0]*100:+.1f}% / {a[1]*100:.1f}% | 뒤 {b[0]*100:+.1f}% / {b[1]*100:.1f}%')
rng = np.random.default_rng(17); rows = []
for h, lab in ((21, '1개월'), (63, '3개월'), (126, '6개월'), (252, '1년'), (504, '2년')):
    for s0 in rng.integers(0, len(idx) - h, 100):
        w = slice(s0, s0 + h); rows.append(dict(h=lab, a=(1 + r6.iloc[w]).prod() - 1, b=(1 + r6c.iloc[w]).prod() - 1, k=ks.iloc[s0 + h - 1] / ks.iloc[s0] - 1,
                                                ab=float(np.mean((ks.iloc[w] > ma200.iloc[w]).to_numpy()))))
R = pd.DataFrame(rows)
pr('\n== 500회 창 V6 → V6(N52=C3)')
for lab, g in R.groupby('h', sort=False):
    pr(f'  {lab:>4}: 중앙 {g.a.median()*100:+.1f}% → {g.b.median()*100:+.1f}% · 하위5% {g.a.quantile(.05)*100:+.1f}% → {g.b.quantile(.05)*100:+.1f}% · 손실 확률 {np.mean(g.a < 0):.0%} → {np.mean(g.b < 0):.0%} · C3가 나은 창 {np.mean(g.b > g.a):.0%}')
G = R[R.h.isin(['3개월', '6개월', '1년'])]; G = G.assign(reg=pd.cut(G.ab, [-0.01, 0.3, 0.7, 1.01], labels=['대부분 아래', '섞임', '대부분 위']))
for k, g in G.groupby('reg', observed=True): pr(f'  200일선 {k}: n={len(g)} 중앙 {g.a.median()*100:+.1f}% → {g.b.median()*100:+.1f}% · 손실 확률 {np.mean(g.a < 0):.0%} → {np.mean(g.b < 0):.0%}')
y1 = R[R.h == '1년']; pr(f'  1년 최악: {y1.a.min()*100:+.1f}% → {y1.b.min()*100:+.1f}%')
