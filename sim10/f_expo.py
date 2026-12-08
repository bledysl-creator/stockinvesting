"""F4 사전 등록 실행: OLD + 지수 덮어쓰기 X1~X4, 결정 시점 lag 1·2. 결과 f_expo.pkl"""
import sys, time
from f_lib import *
t0 = time.time()
KS_ = pd.Series(kc, index=DATES); KR = KS_.pct_change().fillna(0)
REG = (KS_ > KS_.rolling(200).mean()).astype(float)
VT = (0.15 / (KR.rolling(20).std() * SQ(245))).clip(upper=1).fillna(0)
MOM = (KS_ / KS_.shift(250) - 1 > 0).astype(float)
G = {'X1': REG, 'X2': REG * VT, 'X3': REG * VT * MOM, 'X4': REG * VT * MOM * 0.5}
FEE_YR = 0.0015 / 245; SW = 0.0007
def idle_of(c, rs):
    inv = sum(r['expo'].reindex(c.index).fillna(0) * r['curve'].reindex(c.index) for r in rs.values())
    return (1 - inv / c).clip(0, 1)
def ov(c, idle, g, lag):
    r = c.pct_change().fillna(0); w = idle.shift(1).fillna(1) * g.shift(lag).reindex(c.index).fillna(0)
    tc = w.diff().abs().fillna(w.iloc[0]) * SW + w * FEE_YR
    return (1 + r + w * KR.reindex(c.index).fillna(0) - tc).cumprod() * c.iloc[0], w
OUT = {}
# 1) 10년
co, rs = run_old(); idl = idle_of(co, rs)
OUT['idle_mean'] = float(idl.mean()); full = {'OLD': summarize(co)}; curves = {'OLD': co}
for lag in (1, 2):
    for x, g in G.items():
        c, w = ov(co, idl, g, lag); full[f'{x}L{lag}'] = summarize(c) | {'w_mean': float(w.mean())}; curves[f'{x}L{lag}'] = c
OUT['full'] = full; OUT['curves'] = curves
for k, v in full.items(): print('FULL', k, {kk: v[kk] for kk in ('cagr', 'IS', 'OOS', 'mdd', 'sr', 'worst_year') if kk in v}, v.get('w_mean'), flush=True)
# 2) 500회 × 6 — f_sim500과 같은 난수 재생
def wstat(c):
    a = np.r_[SEED0, c.values]; return a[-1] / SEED0 - 1, (a / np.maximum.accumulate(a) - 1).min()
WD = DATES.weekday.to_numpy(); end_i = T - 1
for H in ['W', 'M', 'Q', 'Y1', 'Y3', 'Y5']:
    LEN = {'W': 5, 'M': 21, 'Q': 63, 'Y1': 245, 'Y3': 735, 'Y5': 1225}[H]
    rng = np.random.default_rng({'W': 1, 'M': 2, 'Q': 3, 'Y1': 4, 'Y3': 5, 'Y5': 6}[H])
    if H == 'W':
        mons = np.where((WD == 0) & (np.arange(T) >= S0 + 1) & (np.arange(T) <= end_i - 5))[0]; starts = rng.choice(mons, 500, replace=len(mons) < 500)
    elif H in ('M', 'Q'): starts = rng.integers(S0 + 1, end_i - LEN, 500)
    rows = []
    for k in range(500):
        if H in ('W', 'M', 'Q'):
            s = int(starts[k]); e = s + LEN - 1
            if H == 'W': e = s + int(np.searchsorted(DATES[s:s + 7], DATES[s] + pd.Timedelta(days=5))) - 1
            slipm, drop = 1.0, None
        else:
            off = int(rng.integers(0, 20)); s = end_i - LEN + 1 + off; e = end_i
            slipm = float(rng.uniform(0.5, 3.0)); drop = rng.random((T, N)) < 0.10
        c, rs = run_old(start=DATES[s], end=DATES[e], drop=drop, slipm=slipm)
        p0 = pd.Series([SEED0], index=[DATES[s - 1]])
        cc = pd.concat([p0, c]); il = pd.concat([pd.Series([1.0], index=[DATES[s - 1]]), idle_of(c, rs)])
        d = dict(k=k, start=DATES[s], end=DATES[e], idx=kc[e] / kc[s - 1] - 1)
        d['r_OLD'], d['dd_OLD'] = wstat(c)
        for lag in (1, 2):
            for x, g in G.items():
                cx, _ = ov(cc, il, g, lag); d[f'r_{x}L{lag}'], d[f'dd_{x}L{lag}'] = wstat(cx.iloc[1:])
        rows.append(d)
    df = pd.DataFrame(rows); OUT[H] = df
    print(H, round(time.time() - t0), {m: (round(df['r_' + m].median() * 100, 1), round(df['r_' + m].quantile(.05) * 100, 1), round(df['dd_' + m].quantile(.05) * 100, 1)) for m in ['OLD'] + [f'{x}L1' for x in G] + ['X3L2', 'X4L2']}, flush=True)
    pd.to_pickle(OUT, 'f_expo.pkl')
print('done', round(time.time() - t0))
