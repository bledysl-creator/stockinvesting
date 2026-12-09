"""F5 1차 500회 — 책 4차 보강 후보 (fresh/F5_PREREG_BOOK4.md 그대로). 결과 b4_r1.pkl"""
import sys, time, itertools
from f_lib import *
from f_lib import _go
sys.stdout.reconfigure(encoding='utf-8')
t0 = time.time(); RES = []; CURVES = {}
IS_END = pd.Timestamp('2021-12-31')
def per(c, a, b):
    c = c[(c.index >= a) & (c.index <= b)]; return float(c.iloc[-1] / c.iloc[0] - 1) * 100 if len(c) > 1 else np.nan
def add(part, name, c, keep=False, **kw):
    s = summarize(c); row = dict(part=part, name=name, cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year'],
                                 bubble=per(c, pd.Timestamp('2023-07-01'), pd.Timestamp('2024-02-29')), y2026=s['yearly'].get(2026), **kw)
    RES.append(row)
    if keep: CURVES[f'{part}|{name}'] = c
    return row
def is_sr(c):
    r = c[c.index <= IS_END].pct_change().dropna(); return float(r.mean() / r.std() * SQ(245)) if len(r) > 2 else np.nan
def save(): pd.to_pickle(dict(res=pd.DataFrame(RES), curves=CURVES), 'b4_r1.pkl')

# ---------- 기준 ----------
co, rs = run_old(); add('0', 'OLD', co, keep=True)
for k, r in rs.items(): add('0', k, r['curve'] / (0.7 if k == 'v5' else 0.3), keep=True)
cn, rn = run_n1(); add('0', 'N1', cn, keep=True)
KS_ = pd.Series(kc, index=DATES); KR = KS_.pct_change().fillna(0)
add('0', '코스피', KS_ / KS_.iloc[S0] * SEED0, keep=True)
print('base', round(time.time() - t0), flush=True)

# ---------- A. 덮어쓰기 96 ----------
inv = sum(r['expo'].reindex(co.index).fillna(0) * r['curve'].reindex(co.index) for r in rs.values()); IDLE = (1 - inv / co).clip(0, 1)
SW, FEE_YR = 0.0007, 0.0015 / 245
def ov(c, g, frac, lag=1):
    r = c.pct_change().fillna(0); w = IDLE.shift(1).fillna(1) * frac * g.shift(lag).reindex(c.index).fillna(0)
    tc = w.diff().abs().fillna(w.iloc[0]) * SW + w * FEE_YR
    return (1 + r + w * KR.reindex(c.index).fillna(0) - tc).cumprod() * c.iloc[0], w
M = 21
SIG = {}
for m in (3, 6, 9, 12): SIG[f'모멘텀 {m}개월'] = (KS_ / KS_.shift(m * M) - 1 > 0).astype(float)
for m in (6, 8, 10, 12): SIG[f'이평 {m}개월'] = (KS_ > KS_.rolling(m * M).mean()).astype(float)
dvol = KR.ewm(span=25).std() * KS_
def ewmac(f, s):
    raw = (KS_.ewm(span=f).mean() - KS_.ewm(span=s).mean()) / dvol
    sc = 10 / raw[(raw.index <= IS_END)].abs().mean()          # 척도는 앞 5년으로만
    return (raw * sc).clip(0, 20) / 20
for f, s in ((8, 32), (16, 64), (32, 128)): SIG[f'EWMAC {f}/{s}'] = ewmac(f, s)
SIG['결합 (모멘텀12·이평10·EWMAC16)'] = (SIG['모멘텀 12개월'] + SIG['이평 10개월'] + SIG['EWMAC 16/64']) / 3
VT = {'없음': 1.0}
for v in (0.10, 0.15, 0.20): VT[f'{int(v * 100)}%'] = (v / (KR.rolling(20).std() * SQ(245))).clip(upper=1).fillna(0)
for (sn, g), (vn, vt), frac in itertools.product(SIG.items(), VT.items(), (0.5, 1.0)):
    gg = g * vt
    c1, w = ov(co, gg, frac, 1); c2, _ = ov(co, gg, frac, 2)
    s2 = summarize(c2)
    add('A', f'{sn} · 변동성 {vn} · 비율 {frac}', c1, keep=True, sig=sn, vt=vn, frac=frac, w_mean=float(w.mean()), is_sr=is_sr(c1),
        L2_cagr=s2['cagr'], L2_OOS=s2['OOS'], L2_mdd=s2['mdd'])
save(); print('A', round(time.time() - t0), flush=True)

# ---------- B. 과열 제외 54 ----------
R60 = Cl / shift(Cl, 60) - 1; EXT = Cl / MA200; VAL = Cl * V
VR = R_(VAL, 20, 'mean') / R_(VAL, 120, 'mean')
for (stn, model), X, Y, Z in itertools.product((('VCP-WF2', OLD['VCP-WF2'][0]), ('N1', N1)), (0.5, 1.0, None), (1.5, 2.0, None), (3, 5, None)):
    ex = np.zeros((T, N), bool)
    if X is not None: ex |= np.nan_to_num(R60) > X
    if Y is not None: ex |= np.nan_to_num(EXT) > Y
    if Z is not None: ex |= np.nan_to_num(VR) > Z
    sp, K, f = model; sp = dict(sp); sp['order'] = sp['order'] & ~ex
    r = _go((sp, K, f), SEED0)
    add('B', f'{stn} · 60일 > {X} · 200일선 배율 > {Y} · 거래대금 > {Z}', r['curve'], keep=(X is None and Y is None and Z is None) or stn == 'VCP-WF2',
        strat=stn, X=X, Y=Y, Z=Z, n=r['n'], win=r['win'], is_sr=is_sr(r['curve']))
save(); print('B', round(time.time() - t0), flush=True)

# ---------- C. RSI(2) 48 ----------
d = pd.DataFrame(Cl).diff(); up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
RSI2 = (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy(); MA5 = R_(Cl, 5, 'mean')
KIDX200 = own(kc > pd.Series(kc).rolling(200).mean().to_numpy(), kc > pd.Series(kc).rolling(200).mean().to_numpy())
ALLF = np.ones((T, N), bool)
for x, ent, mx, K, idx in itertools.product((2, 5, 10), ('close', 'open'), (5, 10), (5, 10), ('없음', '코스피 200일선')):
    base_m = KSM[None, :] & (Cl > MA200) & (np.nan_to_num(RSI2, nan=50) < x)
    fm = ALLF if idx == '없음' else KIDX200
    if ent == 'close': sp = dict(order=base_m, score=-np.nan_to_num(RSI2, nan=99), kind='close', hold='nd', maxd=mx, tgt=MA5)
    else: sp = dict(order=P(base_m.astype(float)).astype(bool), score=-np.nan_to_num(P(RSI2), nan=99), kind='open', hold='nd', maxd=mx, tgt=P(MA5))
    r = _go((sp, K, fm), SEED0)
    add('C', f'RSI2 < {x} · {ent} 진입 · 최대 {mx}일 · {K}종목 · 지수 {idx}', r['curve'], keep=True, x=x, ent=ent, mx=mx, K=K, idx=idx, n=r['n'], win=r['win'], pf=r.get('pf'), is_sr=is_sr(r['curve']))
save(); print('C', round(time.time() - t0), flush=True)

# ---------- D. 소형주·가치 144 ----------
FRp = pd.read_pickle(os.path.join(engine10.HERE, 'fin_reports.pkl'))
EQ = np.full((T, N), np.nan); idx_c = {c: j for j, c in enumerate(CODES)}
for c, g in FRp.groupby('code'):
    j = idx_c.get(c)
    if j is None: continue
    g = g.sort_values('avail').drop_duplicates('avail', keep='last')
    pos = np.searchsorted(g.avail.values.astype('datetime64[ns]'), DATES.values.astype('datetime64[ns]'), side='right') - 1
    ok = pos >= 0; EQ[ok, j] = g.eq_c.to_numpy(float)[pos[ok]]
SH = np.array([float(SHARES.get(c) or np.nan) for c in CODES]); MCAP = Cl * SH[None, :]
BP = np.where(EQ > 0, EQ / MCAP, np.nan)
LIVE = np.isfinite(Cl) & (R_(np.nan_to_num(V), 20, 'mean') > 0) & np.isfinite(SH)[None, :] & (Cl >= 1000)
BASEM = KSM[None, :] & LIVE & ~BAD
def pctile(x, m):
    a = np.where(m & np.isfinite(x), x, np.nan); return pd.DataFrame(a).rank(axis=1, pct=True).to_numpy()
SIZEP = pctile(MCAP, BASEM)
VALS = {'없음': np.zeros((T, N)), '저PBR': pctile(BP, BASEM), '저PER': pctile(EP, BASEM), '저PBR + 고ROE': (pctile(BP, BASEM) + pctile(FA['roe'], BASEM)) / 2}
MONTHLY = rebal_days('M')
TIMING = (KS_ > KS_.rolling(210).mean()).to_numpy()
SMALL_SLIP = np.where(ISKQ, 0.003, 0.003)
for sz, vn, fr, k, tm in itertools.product((0.10, 0.20, 0.30), VALS, ('연 1회', '반기', '분기'), (20, 50), ('없음', '코스피 10개월선')):
    rb = rebal_days('M', months={'연 1회': [4], '반기': [4, 10], '분기': [3, 6, 9, 12]}[fr])
    mask = BASEM & (SIZEP <= sz)
    sel = topk_weights(-MCAP, mask, rb, k) if vn == '없음' else topk_weights(VALS[vn], mask, rb, k)   # 크기만: 시총이 가장 작은 k개
    W = np.zeros((T, N)); cur = np.zeros(N); flag = MONTHLY | rb
    for t in np.where(flag)[0]:
        if rb[t]: cur = sel[t]
        W[t] = cur if (tm == '없음' or TIMING[t]) else 0
    r = port_sim(W, flag, cost_slip=SMALL_SLIP, name='')
    add('D', f'시총 하위 {int(sz * 100)}% · {vn} · {fr} · {k}종목 · 타이밍 {tm}', r['curve'], keep=True, sz=sz, val=vn, freq=fr, k=k, timing=tm, turnover=r['turnover_y'], is_sr=is_sr(r['curve']))
save(); print('D', round(time.time() - t0), flush=True)

# ---------- E. 결합 60 ----------
v5c = CURVES['0|v5']; vcc = CURVES['0|VCP-WF2']
R1 = pd.DataFrame(RES)
def best_is(part, cond=None):
    x = R1[R1.part == part]
    if cond is not None: x = x[cond(x)]
    return x.sort_values('is_sr', ascending=False).iloc[0]['name']
_dd = R1[(R1.part == 'D') & (R1.mdd > -40)]
third = {'C 최선': CURVES['C|' + best_is('C')], 'D 최선': CURVES['D|' + (best_is('D', lambda x: x.mdd > -40) if len(_dd) else best_is('D'))]}
def mix(cs, ws, vol=False):
    rets = pd.concat([c.pct_change() for c in cs], axis=1).fillna(0); mon = rets.index.to_period('M')
    out = [1.0]; w = np.array(ws, float)
    for i in range(1, len(rets)):
        if mon[i] != mon[i - 1]:
            if vol:
                sd = rets.iloc[max(0, i - 120):i].std().replace(0, np.nan).to_numpy(); iw = np.nan_to_num(1 / sd); w = iw / iw.sum() if iw.sum() > 0 else np.array(ws)
            cur = w.copy()
        elif i == 1: cur = w.copy()
        g = (cur * (1 + rets.iloc[i].to_numpy())); out.append(out[-1] * g.sum() / cur.sum()); cur = g
    return pd.Series(out, index=rets.index) * SEED0
for a in (0.5, 0.6, 0.7, 0.8):
    for tn, tc in [('없음', None)] + list(third.items()):
        for tw in ((0,) if tc is None else (0.1, 0.2, 0.3)):
            cs = [v5c, vcc] + ([tc] if tc is not None else []); ws = [a * (1 - tw), (1 - a) * (1 - tw)] + ([tw] if tc is not None else [])
            add('E', f'v5 {a:.0%} / VCP {1 - a:.0%} · 셋째 {tn} {tw:.0%}', mix(cs, ws), keep=False, a=a, third=tn, tw=tw)
for tn, tc in [('없음', None)] + list(third.items()):
    for tw in ((0,) if tc is None else (0.1, 0.2, 0.3)):
        cs = [v5c, vcc] + ([tc] if tc is not None else [])
        add('E', f'역변동성(120일) · 셋째 {tn} {tw:.0%}', mix(cs, [1] * len(cs), vol=True), keep=False, a=-1, third=tn, tw=tw)
save(); print('E', round(time.time() - t0), flush=True)

# ---------- F. 비용·용량 40 ----------
SIGD = R_(np.nan_to_num(Cl / prevC - 1), 60, 'std'); ADV = R_(np.nan_to_num(Cl * V), 60, 'mean')
sigj = np.nanmedian(SIGD[S0:], 0); advj = np.nanmedian(ADV[S0:], 0)
for stn, (model, w) in (('v5', OLD['v5']), ('VCP-WF2', OLD['VCP-WF2'])):
    K = model[1]
    for cap, sm, imp in itertools.product((5e7, 1e8, 3e8, 5e8, 10e8), (1, 2), (False, True)):
        slip = BASE_SLIP * sm
        if imp: slip = slip + 0.5 * np.nan_to_num(sigj, nan=0.03) * np.sqrt(np.clip((cap / K) / np.nan_to_num(advj, nan=1e12), 0, 1))
        engine10.SEED = cap; engine10.SLIPJ = slip
        r = go(model[0], K, model[2], record=True, lot=True)
        engine10.SEED = SEED; engine10.SLIPJ = BASE_SLIP
        tr = pd.DataFrame(r['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
        gross = (tr.x / tr.e - 1).mean(); cost = gross - tr.r.mean()
        add('F', f'{stn} · 자금 {cap / 1e8:g}억 · 슬리피지 ×{sm} · 충격 {"제곱근" if imp else "없음"}', r['curve'], keep=False, strat=stn, cap=cap, sm=sm, imp=imp,
            gross_bp=round(gross * 1e4, 1), cost_bp=round(cost * 1e4, 1), cost_share=round(cost / gross, 3) if gross > 0 else np.nan)
save(); print('F', round(time.time() - t0), flush=True)

# ---------- G. 순열 60 + 거짓 전략 정리 ----------
for stn, (model, w) in (('v5', OLD['v5']), ('VCP-WF2', OLD['VCP-WF2'])):
    sp0, K, f = model; m = sp0['order'] & UNIV; cnt = m[S0:].sum(0)
    for sd in range(30):
        rng = np.random.default_rng(9000 + sd); fm = np.zeros_like(m)
        for j in np.where(cnt > 0)[0]:
            ok = np.where(UNIV[S0:, j])[0] + S0
            if len(ok): fm[rng.choice(ok, min(int(cnt[j]), len(ok)), replace=False), j] = True
        sp = dict(sp0); sp['order'] = fm
        r = _go((sp, K, f), SEED0)
        add('G', f'{stn} 순열 {sd}', r['curve'], keep=False, strat=stn, seed=sd)
save()
print('done', len(RES), round(time.time() - t0), flush=True)
