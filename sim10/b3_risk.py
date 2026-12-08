"""3차 D부: 자금관리·비용·국면·꼬리 (빈스·챈·해리스·로·탈레브)
D1 켈리·최적 f (거래 단위, 혼합 계좌 단위) — 레버리지 없음 원칙 아래 '상한' 확인
D2 CPPI/TIPP 낙폭 상한 (혼합 곡선 위에서)
D3 비용 추정: 롤 스프레드 · 코윈-슐츠 고가저가 스프레드 vs 가정 슬리피지, 제곱근 시장충격(자금 규모별)
D4 알파 소멸·국면(로): 연도별 시장 대비 초과수익 추세, 변동성 국면별 성과
D5 꼬리(탈레브): 왜도, 최악 일/주/월, 1% CVaR, 기간별 플러스 확률(치과의사)"""
from b3lib import *
OUT = 'b3_risk.pkl'; R = {}
CUR = pd.read_pickle('fin_curves.pkl')
WF2 = FILT['매출 증가'] & FILT['영업흑자 (누적)']; STAGE = MK['와인스타인: 지수 30주선 위·상승']
vs = dict(base('VCP')[0]); vs['order'] = vs['order'] & WF2
STR = {'v5': base('v5'), 'VCP-WF2': (vs, 10, STAGE)}
TR = {k: go(*v, record=True) for k, v in STR.items()}
MIXC = CUR['MIX v5 70 + VCP-WF2 30']

# ---------- D1 ----------
def opt_f(r):
    """빈스: 거래 수익률 r(비율)을 최대 손실로 정규화, TWR 최대 f. 반환: 거래당 계좌 비중 = f / |최대손실|"""
    worst = -r.min(); fs = np.linspace(0.01, 0.99, 99)
    g = [np.mean(np.log1p(f * r / worst)) for f in fs]; k = int(np.argmax(g))
    return dict(f=fs[k], worst=worst, frac=fs[k] / worst, geo=g[k])
for nm, r in TR.items():
    t = r['trades']; K = STR[nm][1]; x = t.ret.values
    of = opt_f(x)
    R[f'optf_{nm}'] = dict(f=round(of['f'], 2), worst_trade=round(-of['worst'] * 100, 1), opt_frac_per_trade=round(of['frac'], 2), used_frac=round(1 / K, 2),
                          kelly_simple=round(x.mean() / x.var(), 2))
dm = dret(MIXC); R['kelly_mix'] = dict(mu=dm.mean(), var=dm.var(), kelly_lev=round(dm.mean() / dm.var(), 2), half=round(dm.mean() / dm.var() / 2, 2))
for nm, r in TR.items():
    d = dret(r['curve']); R[f'kelly_{nm}'] = round(d.mean() / d.var(), 2)
# 노출 비율별 성장(레버리지 없이 0.25~1.0)
for nm, c in (('v5', TR['v5']['curve']), ('VCP-WF2', TR['VCP-WF2']['curve']), ('혼합', MIXC)):
    d = dret(c); R[f'expo_{nm}'] = {e: dict(cagr=round(((1 + e * d).prod() ** (245 / len(d)) - 1) * 100, 2), mdd=round(mdd_of(np.cumprod(1 + e * d)) * 100, 1)) for e in (0.25, 0.5, 0.75, 1.0)}

# ---------- D2 CPPI / TIPP ----------
def cppi(d, D=0.15, m=3, tipp=True, cost=0.001):
    eq, peak, e_prev, out = 1.0, 1.0, 1.0, []
    for x in d:
        floor = (peak if tipp else 1.0) * (1 - D)
        e = min(1.0, max(0.0, m * (eq - floor) / eq))
        eq *= 1 + e * x - abs(e - e_prev) * cost; e_prev = e; peak = max(peak, eq); out.append(eq)
    return np.array(out)
ix = MIXC.index[1:]
for nm, c in (('혼합', MIXC), ('v5', TR['v5']['curve']), ('VCP-WF2', TR['VCP-WF2']['curve'])):
    d = dret(c); idx = pd.Series(c).index[1:]; rows = {}
    for D in (0.10, 0.15, 0.20):
        for m in (2, 3, 5):
            cc = pd.Series(cppi(d, D, m), index=idx); s = summarize(cc)
            rows[f'D{int(D*100)} m{m}'] = {k: s.get(k) for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr')}
    s = summarize(pd.Series(np.cumprod(1 + d), index=idx)); rows['원본'] = {k: s.get(k) for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr')}
    R[f'cppi_{nm}'] = rows

# ---------- D3 비용 ----------
lC, lH, lL = np.log(Cl), np.log(H), np.log(L)
dP = np.diff(np.where(np.isfinite(lC), lC, np.nan), axis=0)
def roll_year(y, msk):
    rows = np.where(DATES[1:].year == y)[0]; a, b = dP[rows[1:]], dP[rows[:-1]]
    out = []
    for j in np.where(msk)[0]:
        ok = np.isfinite(a[:, j]) & np.isfinite(b[:, j])
        if ok.sum() < 100: continue
        cv = np.cov(a[ok, j], b[ok, j])[0, 1]; out.append(2 * np.sqrt(-cv) if cv < 0 else 0.0)
    return np.median(out) if out else np.nan
def cs_spread(t_rows, msk):
    """코윈-슐츠(2012) 이틀 고가/저가 추정"""
    h2 = np.fmax(H[t_rows], H[t_rows - 1]); l2 = np.fmin(L[t_rows], L[t_rows - 1])
    beta = np.log(H[t_rows] / L[t_rows]) ** 2 + np.log(H[t_rows - 1] / L[t_rows - 1]) ** 2; gamma = np.log(h2 / l2) ** 2
    k = 3 - 2 * SQ(2); alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha)); s = np.where(s < 0, 0, s)
    return np.nanmedian(np.nanmean(np.where(msk[None, :], s, np.nan), 0))
cost = {}
for y in range(2017, 2027):
    rows = np.where(DATES.year == y)[0]; rows = rows[rows > 0]
    u = UNIV[rows[0]]
    cost[y] = dict(roll_KS=round(roll_year(y, u & KSM) * 100, 3), roll_KQ=round(roll_year(y, u & KQM) * 100, 3),
                   cs_KS=round(cs_spread(rows, u & KSM) * 100, 3), cs_KQ=round(cs_spread(rows, u & KQM) * 100, 3))
R['spread'] = cost
# 실제 매매 종목에 한정한 스프레드 (진입일 기준 직전 60일 코윈-슐츠)
for nm, r in TR.items():
    t = r['trades']; ss = []
    for t0, j in zip(t.t0.values, t.j.values):
        rows = np.arange(max(1, t0 - 60), t0 + 1)
        h2 = np.fmax(H[rows, j], H[rows - 1, j]); l2 = np.fmin(L[rows, j], L[rows - 1, j])
        beta = np.log(H[rows, j] / L[rows, j]) ** 2 + np.log(H[rows - 1, j] / L[rows - 1, j]) ** 2; gamma = np.log(h2 / l2) ** 2
        k = 3 - 2 * SQ(2); al = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
        s = 2 * (np.exp(al) - 1) / (1 + np.exp(al)); ss.append(np.nanmean(np.where(s < 0, 0, s)))
    ss = np.array(ss)
    # 제곱근 충격: impact ≈ σ_d × √(주문금액 / 일 거래대금), 자금 1억·5억·20억
    sig = np.nanstd(RET[np.maximum(t.t0.values[:, None] - np.arange(20)[None, :], 0), t.j.values[:, None]], 1)
    adv = np.array([np.nanmean((Cl * V)[max(0, a - 20):a, b]) for a, b in zip(t.t0.values, t.j.values)])
    K = STR[nm][1]; imp = {}
    for cap in (1e8, 5e8, 2e9):
        q = cap / K; part = q / adv
        shs = np.array([SHARES[CODES[b]] for b in t.j.values], float); advs = adv / Cl[t.t0.values, t.j.values]; theta_v = shs / advs
        # 알름그렌 외(2005): 실현 충격 = 영구/2 + 일시, 영구 = 0.314σ(X/V)(Θ/V)^0.25, 일시 = 0.142σ|X/(V·T)|^0.6
        perm = 0.314 * sig * part * theta_v ** 0.25
        temp = {Tt: 0.142 * sig * (part / Tt) ** 0.6 for Tt in (0.05, 1.0)}
        imp[f'{int(cap/1e8)}억'] = dict(part_med=round(np.nanmedian(part) * 100, 3), sqrt_bp=round(np.nanmedian(sig * np.sqrt(part)) * 1e4, 1),
                                        almgren_auction_bp=round(np.nanmedian(perm / 2 + temp[0.05]) * 1e4, 1), almgren_1day_bp=round(np.nanmedian(perm / 2 + temp[1.0]) * 1e4, 1),
                                        almgren_auction_p90_bp=round(np.nanpercentile(perm / 2 + temp[0.05], 90) * 1e4, 1))
    KQs = np.isin(t.j.values, np.where(ISKQ)[0])
    R[f'cost_{nm}'] = dict(cs_half_spread_med=round(np.nanmedian(ss) / 2 * 100, 3), assumed_slip_KS=0.05, assumed_slip_KQ=0.1,
                          kq_share=round(KQs.mean(), 2), avg_trade=round(t.ret.mean() * 100, 3), impact=imp)
    # 비용 2배·3배 민감도
    sens = {}
    for mlt in (1, 2, 3):
        engine10.SLIPJ = BASE_SLIP * mlt; rr = go(*STR[nm]); sens[mlt] = (rr['cagr'], rr['IS'], rr['OOS'])
    engine10.SLIPJ = BASE_SLIP; R[f'costsens_{nm}'] = sens

# ---------- D4 알파 소멸·국면 ----------
kser = pd.Series(kc, index=DATES); qser = pd.Series(kq, index=DATES)
for nm, c in (('v5', TR['v5']['curve']), ('VCP-WF2', TR['VCP-WF2']['curve']), ('혼합', MIXC)):
    c = pd.Series(c); y = c.resample('YE').last(); yr = (y / y.shift(1) - 1).dropna()
    ky = kser.resample('YE').last(); kr = (ky / ky.shift(1) - 1).reindex(yr.index)
    ex = (yr - kr) * 100; slope = np.polyfit(np.arange(len(ex)), ex.values, 1)[0]
    resid = ex.values - np.polyval(np.polyfit(np.arange(len(ex)), ex.values, 1), np.arange(len(ex)))
    se = np.sqrt((resid ** 2).sum() / (len(ex) - 2) / ((np.arange(len(ex)) - np.arange(len(ex)).mean()) ** 2).sum())
    d = c.pct_change().dropna(); kd = kser.pct_change().reindex(d.index)
    vol = kd.rolling(20).std(); hi = vol > vol.expanding(250).median()
    roll = d.rolling(245).apply(lambda x: x.mean() / x.std() * SQ(245), raw=True)
    R[f'decay_{nm}'] = dict(excess_by_year=ex.round(1).to_dict(), slope_pp_per_year=round(slope, 2), t=round(slope / se, 2),
                           sr_hi_vol=round(d[hi].mean() / d[hi].std() * SQ(245), 2), sr_lo_vol=round(d[~hi].mean() / d[~hi].std() * SQ(245), 2),
                           roll_sr_min=round(roll.min(), 2), roll_sr_last=round(roll.dropna().iloc[-1], 2),
                           frac_roll_sr_neg=round((roll.dropna() < 0).mean(), 2),
                           beta=round(np.cov(d, kd.fillna(0))[0, 1] / kd.var(), 2))

# ---------- D5 꼬리 ----------
for nm, c in (('v5', TR['v5']['curve']), ('VCP-WF2', TR['VCP-WF2']['curve']), ('혼합', MIXC)):
    c = pd.Series(c); d = c.pct_change().dropna(); w = c.resample('W-FRI').last().pct_change().dropna(); m = c.resample('ME').last().pct_change().dropna()
    y = c.resample('YE').last().pct_change().dropna(); g3, g4 = moments(d.values)
    r12 = c.pct_change(245).dropna()
    R[f'tail_{nm}'] = dict(skew_d=round(g3, 2), kurt_d=round(g4, 1), worst_day=round(d.min() * 100, 2), worst_week=round(w.min() * 100, 2), worst_month=round(m.min() * 100, 2),
                          cvar1_d=round(d[d <= d.quantile(0.01)].mean() * 100, 2), p_pos_day=round((d > 0).mean(), 3), p_pos_week=round((w > 0).mean(), 3),
                          p_pos_month=round((m > 0).mean(), 3), p_pos_12m=round((r12 > 0).mean(), 3), p_pos_year=round((y > 0).mean(), 3),
                          worst_12m=round(r12.min() * 100, 1))
    if nm in TR:
        t = TR[nm]['trades']; x = t.ret.values; g3t, _ = moments(x)
        R[f'tail_{nm}'].update(trade_skew=round(g3t, 2), worst_trade=round(x.min() * 100, 1), p99_trade=round(np.percentile(x, 99) * 100, 1),
                               win=round((x > 0).mean(), 3), payoff=round(x[x > 0].mean() / -x[x <= 0].mean(), 2))
pd.to_pickle(R, OUT)
import json
print(json.dumps(R, ensure_ascii=False, default=str, indent=0)[:12000])
