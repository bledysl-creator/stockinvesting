"""F11 C2 (회전 줄인 주차): OLD + 놀고 있는 현금 → 단기자금 ETF (153130 / 130730). 10년 + 500회 × 6구간 (F1 난수 재생). 결과 f11_cash2.pkl"""
import time
from f_lib import *
t0 = time.time()
CE = pd.read_pickle('cash_etf.pkl')
def etf_ret(code):
    s = CE[code]['Close'].reindex(DATES).ffill(); r = s.pct_change().fillna(0)
    r[s.index < CE[code].index[0]] = 0; return r
ER = {'153130': etf_ret('153130'), '130730': etf_ret('130730')}
def idle_of(c, rs):
    inv = sum(r['expo'].reindex(c.index).fillna(0) * r['curve'].reindex(c.index) for r in rs.values())
    return (1 - inv / c).clip(0, 1)
FON = pd.Series(F_V5[:, np.where(KSM)[0][0]].astype(float), index=DATES)
def ov(c, idle, er, lag=1, cost=0.00035):
    r = c.pct_change().fillna(0); fo = FON.reindex(c.index).fillna(0)
    w = (idle.shift(1).fillna(1) - 0.7 * fo.shift(lag).fillna(1)).clip(0, 1)
    if lag > 1: w = (idle.shift(1).fillna(1) - 0.7 * np.maximum(fo.shift(1).fillna(1), fo.shift(lag).fillna(1))).clip(0, 1)
    tc = w.diff().abs().fillna(w.iloc[0]) * cost
    return (1 + r + w * er.reindex(c.index).fillna(0) - tc).cumprod() * c.iloc[0]
VAR = {'C2': dict(er='153130'), 'C2_lag2': dict(er='153130', lag=2), 'C2_cost3': dict(er='153130', cost=0.00105), 'C2_130730': dict(er='130730')}
OUT = {}
co, rs = run_old(); idl = idle_of(co, rs); full = {'OLD': summarize(co)}
for k, v in VAR.items():
    c = ov(co, idl, ER[v['er']], v.get('lag', 1), v.get('cost', 0.00035)); full[k] = summarize(c)
OUT['full'] = full; OUT['idle_mean'] = float(idl.mean())
for k, v in full.items(): print('FULL', k, {kk: v[kk] for kk in ('cagr', 'IS', 'OOS', 'mdd', 'sr', 'worst_year')}, flush=True)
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
        p0 = pd.Series([SEED0], index=[DATES[s - 1]]); cc = pd.concat([p0, c]); il = pd.concat([pd.Series([1.0], index=[DATES[s - 1]]), idle_of(c, rs)])
        d = dict(k=k, start=DATES[s], end=DATES[e]); d['r_OLD'], d['dd_OLD'] = wstat(c)
        for kk, v in VAR.items():
            cx = ov(cc, il, ER[v['er']], v.get('lag', 1), v.get('cost', 0.00035)); d[f'r_{kk}'], d[f'dd_{kk}'] = wstat(cx.iloc[1:])
        rows.append(d)
    df = pd.DataFrame(rows); OUT[H] = df
    print(H, round(time.time() - t0), {m: (round(df['r_' + m].median() * 100, 2), round(df['r_' + m].quantile(.05) * 100, 2), round(df['dd_' + m].quantile(.05) * 100, 2)) for m in ['OLD'] + list(VAR)}, flush=True)
    pd.to_pickle(OUT, 'f11_cash2.pkl')
print('done', round(time.time() - t0))
