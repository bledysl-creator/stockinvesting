"""F5 2차 약 500회 — 반대 논리로 OLD의 약점·위협 찾기 (fresh/F5_PREREG_BOOK4.md §2). 결과 b4_r2.pkl
R1(종가 소스)은 SIM_ALTSRC=1 별도 프로세스(b4_r1src.py)에서 계산해 합친다."""
import sys, time, itertools
from f_lib import *
from f_lib import _go
sys.stdout.reconfigure(encoding='utf-8')
t0 = time.time(); RES = []; EXTRA = {}
def add(part, name, c, **kw):
    s = summarize(c); RES.append(dict(part=part, name=name, cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year'], **kw))
def save(): pd.to_pickle(dict(res=pd.DataFrame(RES), extra=EXTRA), 'b4_r2.pkl')
co, rs = run_old(); add('0', 'OLD', co)
base = {k: r for k, r in rs.items()}

# ---------- R2. 체결 실패 × 추가 슬리피지 × 난수 10 = 160 ----------
def old_with(drop_p, extra, seed):
    curves = []
    for k, (m, w) in OLD.items():
        rng = np.random.default_rng(seed * 7 + (1 if k == 'v5' else 2))
        drop = rng.random((T, N)) < drop_p if drop_p > 0 else None
        engine10.SEED = SEED0 * w; engine10.SLIPJ = BASE_SLIP + extra
        r = go(m[0], m[1], m[2], record=True, lot=True, drop=drop)
        engine10.SEED = SEED; engine10.SLIPJ = BASE_SLIP; curves.append(r['curve'])
    return sum(curves)
for p, x, sd in itertools.product((0, 0.1, 0.2, 0.3), (0, 0.002, 0.005, 0.01), range(10)):
    if p == 0 and sd > 0: continue          # 체결 실패 0%는 난수 무관 → 1회
    add('R2', f'체결 실패 {p:.0%} · 추가 슬리피지 {x:.1%} · 난수 {sd}', old_with(p, x, sd), p=p, x=x, seed=sd)
# 난수 무관 칸을 160회 맞추기 위해 실패 0%는 v5만 슬리피지 추가 변형으로 보충
for x, sd in itertools.product((0.001, 0.003, 0.004, 0.006, 0.008, 0.012), range(6)):
    if len([r for r in RES if r['part'] == 'R2']) >= 160: break
    add('R2', f'체결 실패 0% · 추가 슬리피지 {x:.1%} · 보충 {sd}', old_with(0.05 * (sd % 3), x, 100 + sd), p=0.05 * (sd % 3), x=x, seed=100 + sd)
save(); print('R2', len(RES), round(time.time() - t0), flush=True)

# ---------- R3. 블록 부트스트랩 3년 230경로 ----------
r_d = co.pct_change().dropna(); r_d = r_d[r_d.index >= DATES[S0]]
mon = r_d.groupby(r_d.index.to_period('M')); blocks = [g.values for _, g in mon]
kret = pd.Series(kc, index=DATES).pct_change().reindex(r_d.index).fillna(0)
kvol = kret.groupby(kret.index.to_period('M')).std().values
hv = kvol >= np.quantile(kvol, 0.75)              # 고변동 달 (상위 25%)
paths = []
for i in range(230):
    rng = np.random.default_rng(3000 + i)
    if i < 115: pick = rng.integers(0, len(blocks), 36)
    else:                                          # 고변동 달을 3배 가중 (2026 같은 장세가 더 자주 온다는 가정)
        w = np.where(hv, 3.0, 1.0); w /= w.sum(); pick = rng.choice(len(blocks), 36, p=w)
    rr = np.concatenate([blocks[k] for k in pick]); eq = np.cumprod(1 + rr)
    paths.append(dict(kind='균등' if i < 115 else '고변동 3배', ret=eq[-1] - 1, mdd=float((eq / np.maximum.accumulate(eq) - 1).min()), worst12=float(min(eq[j + 245] / eq[j] - 1 for j in range(0, len(eq) - 245, 21)))))
P3 = pd.DataFrame(paths); EXTRA['R3'] = P3
for k, g in P3.groupby('kind'):
    RES.append(dict(part='R3', name=f'3년 부트스트랩 {k}', cagr=round(((1 + g.ret.median()) ** (1 / 3) - 1) * 100, 2), loss_p=round((g.ret < 0).mean() * 100, 1),
                    p5=round(g.ret.quantile(0.05) * 100, 1), med=round(g.ret.median() * 100, 1), mdd_p5=round(g.mdd.quantile(0.05) * 100, 1), worst12_p5=round(g.worst12.quantile(0.05) * 100, 1), n=len(g)))
save(); print('R3', round(time.time() - t0), flush=True)

# ---------- R4. 꼬리 충격 60 ----------
def trades_of(r): return pd.DataFrame(r['trades'], columns=['t0', 't1', 'j', 'r', 'pnl', 'e', 'x'])
TV5, TVC = trades_of(base['v5']), trades_of(base['VCP-WF2'])
def shocked(r, tr, prob, shock_fn, seed):
    rng = np.random.default_rng(seed); hit = rng.random(len(tr)) < prob
    c = r['curve'].copy(); d = pd.Series(0.0, index=c.index)
    for _, x in tr[hit].iterrows():
        size = x.pnl / x.r if abs(x.r) > 1e-9 else 0
        newr = shock_fn(x); d.iloc[int(x.t1) - S0] += size * (newr - x.r)
    return c + d.cumsum()
for prob, sd in itertools.product((0.001, 0.005, 0.01), range(20)):
    cv5 = shocked(base['v5'], TV5, prob, lambda x: -0.30 - 0.003, 500 + sd)                     # 하룻밤 하한가 (팔 수 있다고 가정해도 −30%)
    cvc = shocked(base['VCP-WF2'], TVC, prob, lambda x: min(x.r, -0.15), 900 + sd)                # 손절 갭 통과 (최소 −15%)
    c = cv5 + cvc
    a = np.r_[c.values]; RES.append(dict(part='R4', name=f'꼬리 확률 {prob:.1%} · 난수 {sd}', prob=prob, seed=sd, **{k: v for k, v in summarize(c).items() if k in ('cagr', 'IS', 'OOS', 'mdd', 'sr', 'worst_year')}))
save(); print('R4', round(time.time() - t0), flush=True)

# ---------- R5. 시장 필터 이웃 20 ----------
def mafilt(a, b):
    def one(x):
        s = pd.Series(x); m = np.ones(len(x), bool)
        if a: m &= (s > s.rolling(a).mean()).to_numpy()
        if b: m &= (s > s.rolling(b).mean()).to_numpy()
        return m
    return own(one(kc), one(kq))
sp5, K5, f5 = OLD['v5'][0]
for a, b in ((20, 60), (10, 40), (10, 60), (5, 20), (20, 120), (30, 90), (40, 120), (60, 200), (20, None), (None, None)):
    r = _go((sp5, K5, mafilt(a, b)), SEED0); add('R5', f'v5 지수 필터 {a}·{b}일선', r['curve'], strat='v5', a=a, b=b)
spv, Kv, fv = OLD['VCP-WF2'][0]
def stage(w, slope):
    def one(x):
        s = pd.Series(x); ma = s.rolling(w * 5).mean(); return ((s > ma) & (ma > ma.shift(slope))).to_numpy()
    return own(one(kc), one(kq))
for w, sl in ((30, 5), (20, 5), (40, 5), (30, 1), (30, 20), (26, 5), (34, 5), (30, 10), (50, 5), (10, 5)):
    r = _go((spv, Kv, stage(w, sl)), SEED0); add('R5', f'VCP 지수 {w}주선 위·{sl}일 상승', r['curve'], strat='VCP', w=w, sl=sl)
save(); print('R5', round(time.time() - t0), flush=True)

# ---------- R6. 세금·수수료 6 ----------
TAX0 = dict(engine10.TAX); FEE0 = engine10.FEE
for tx, fm in ((0.0005, 1), (0.001, 1), (0, 2), (0.0005, 2), (0.001, 2), (0.002, 1)):
    engine10.TAX = {y: v + tx for y, v in TAX0.items()}; engine10.TAXV = np.array([engine10.TAX[y] for y in pd.DatetimeIndex(DATES).year]); engine10.FEE = FEE0 * fm
    c, rr = run_old(); add('R6', f'거래세 +{tx:.2%} · 수수료 ×{fm}', c, v5=summarize(rr['v5']['curve'])['cagr'])
engine10.TAX = TAX0; engine10.TAXV = np.array([TAX0[y] for y in pd.DatetimeIndex(DATES).year]); engine10.FEE = FEE0
save(); print('R6', round(time.time() - t0), flush=True)

# ---------- R7. 우위 소멸 ----------
yr = pd.DataFrame({k: summarize(r['curve'])['yearly'] for k, r in base.items()} | {'OLD': summarize(co)['yearly'], '코스피': summarize(pd.Series(kc, index=DATES))['yearly']})
EXTRA['R7_yearly'] = yr
for k, tr in (('v5', TV5), ('VCP-WF2', TVC)):
    tr = tr.assign(y=DATES[tr.t0.astype(int)].year); g = tr.groupby('y').r.agg(['mean', 'count']); EXTRA[f'R7_trade_{k}'] = g
    yy = g.index.values.astype(float); m = g['mean'].values * 100
    slope = np.polyfit(yy, m, 1)[0]; resid = m - np.polyval(np.polyfit(yy, m, 1), yy); se = np.sqrt((resid ** 2).sum() / (len(yy) - 2) / ((yy - yy.mean()) ** 2).sum())
    RES.append(dict(part='R7', name=f'{k} 거래당 평균 수익 추세 (%p/년)', slope=round(slope, 3), t=round(slope / se, 2), last2=round(tr[tr.y >= 2025].r.mean() * 100, 3), first5=round(tr[tr.y <= 2021].r.mean() * 100, 3)))
for k, r in list(base.items()) + [('OLD', dict(curve=co))]:
    rd = r['curve'].pct_change().dropna()
    for mths in (12, 24):
        x = rd[rd.index > rd.index[-1] - pd.DateOffset(months=mths)]
        RES.append(dict(part='R7', name=f'{k} 최근 {mths}개월 샤프', sr=round(float(x.mean() / x.std() * SQ(245)), 2), ret=round(float((1 + x).prod() - 1) * 100, 1)))
save(); print('R7', round(time.time() - t0), flush=True)

# ---------- R8. 유니버스 분리 4 + R10 실행 지연 4 ----------
TOP400 = np.isin(CODES, list(pd.read_pickle(os.path.join(engine10.HERE, 'prices10.pkl')).keys()))
for stn, (m, w) in OLD.items():
    for un, msk in (('현재 코스피 상위 400', TOP400), ('그 밖 (나머지·상장폐지)', ~TOP400)):
        sp = dict(m[0]); sp['order'] = sp['order'] & msk[None, :]
        r = _go((sp, m[1], m[2]), SEED0); add('R8', f'{stn} · {un}', r['curve'], strat=stn, n=r['n'])
sp5x = dict(sp5)
for nm, kw in (('다음 날 시가 청산 (기준)', dict(hold='next_open')), ('시가 놓침 → 시가·종가 평균', dict(hold='nx', xmode='half', xp=0)),
               ('시가 놓침 → 다음 날 종가', dict(hold='next_close'))):
    sp = dict(sp5x); sp.update(kw); r = _go((sp, K5, f5), SEED0); add('R10', f'v5 {nm}', r['curve'], n=r['n'])
sp = dict(sp5x, order=P(sp5x['order'].astype(float)).astype(bool), score=P(sp5x['score']), kind='open', hold='day')
r = _go((sp, K5, f5), SEED0); add('R10', 'v5 종가 동시호가 놓침 → 다음 날 시가 매수·당일 종가 매도', r['curve'], n=r['n'])
save(); print('done', len(RES), round(time.time() - t0), flush=True)
