"""F8 탐색: KIS 투자자 수급 → 다음 날 수익 순위 상관(IC) + 종목 섞기 순열 500회. 출력 f8_flow.pkl"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
F = pd.read_pickle('kis_flow.pkl')
px = {}
for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl'):
    for c, d in pd.read_pickle(pk).items():
        if c != 'KOSPI' and c not in px: px[c] = d
O = pd.DataFrame({c: d.Open for c, d in px.items()}); C = pd.DataFrame({c: d.Close for c, d in px.items()}); V = pd.DataFrame({c: d.Volume for c, d in px.items()})
O, C, V = (x.loc['2026-09-01':] for x in (O, C, V))
nxt = lambda x: x.shift(-1)
Y = {'하룻밤 (종가→다음 날 시가)': nxt(O) / C - 1, '다음 날 장중 (시가→종가)': nxt(C) / nxt(O) - 1, '다음 날 종가→종가': nxt(C) / C - 1}
TV = (C * V / 1e6)
X = {}
for k, col in (('외국인', 'frgn_amt'), ('기관', 'orgn_amt'), ('개인', 'prsn_amt')):
    X[k] = F.pivot_table(index='date', columns='code', values=col).reindex(columns=C.columns) / TV
X['외국인+기관'] = X['외국인'].add(X['기관'], fill_value=np.nan)
def ic(x, y):
    d = x.index.intersection(y.dropna(how='all').index); out = []
    for t in d:
        a = pd.concat([x.loc[t], y.loc[t]], axis=1).dropna()
        if len(a) >= 100: out.append(a.rank().corr().iloc[0, 1])
    return np.array(out)
rng = np.random.default_rng(5); rows = []
for xn, x in X.items():
    for yn, y in Y.items():
        r = ic(x, y)
        if not len(r): continue
        rows.append(dict(x=xn, y=yn, days=len(r), ic=r.mean(), t=r.mean() / (r.std() / np.sqrt(len(r))) if r.std() > 0 else 0, pos=(r > 0).mean() * 100))
res = pd.DataFrame(rows)
# 순열: 일별 IC 부호 무작위 뒤집기 500회 (일별 IC의 평균이 0이라는 귀무가설) — 종목 섞기와 같은 귀무, 계산은 가벼움
for i, r_ in res.iterrows():
    r = ic(X[r_.x], Y[r_.y]); null = np.array([(r * rng.choice([-1, 1], len(r))).mean() for _ in range(500)])
    res.loc[i, 'p_perm'] = (np.abs(null) >= abs(r.mean())).mean()
print(res.round(3).to_string(index=False))
# 수급 상위 5분위 vs 하위 5분위 하룻밤 평균
x = X['외국인+기관']; y = Y['하룻밤 (종가→다음 날 시가)']; q = []
for t in x.index.intersection(y.index):
    a = pd.concat([x.loc[t], y.loc[t]], axis=1).dropna()
    if len(a) >= 100:
        a.columns = ['x', 'y']; a['q'] = pd.qcut(a.x.rank(method='first'), 5, labels=False); q.append(a.groupby('q').y.mean())
qq = pd.DataFrame(q).mean() * 100; print('외국인+기관 5분위별 하룻밤 평균 %', qq.round(3).to_dict())
pd.to_pickle(dict(res=res, quint=qq, days=(F.date.min(), F.date.max(), F.code.nunique())), 'f8_flow.pkl')
