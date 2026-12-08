"""책 3차 학습(16권) — 검증 통계 도구 + 리밸런싱 포트폴리오 시뮬레이터
- 통계: 샤프, PSR·DSR·최소 기록 길이(Bailey & López de Prado), PBO(CSCV), 화이트 리얼리티 체크/한센 SPA(정상 부트스트랩),
        전략 실패 확률(López de Prado 15장), WFE(Pardo)
- 포트폴리오: 리밸런싱 날짜의 목표 비중 → 다음 날 시가 체결, 매일 종가 평가, 매도 시 세금, 상장폐지 −90%
"""
import math
from finlib import *

SQ = math.sqrt
EG = 0.5772156649015329
def ncdf(x): return 0.5 * (1 + math.erf(x / SQ(2)))
def ninv(p):  # 역정규 (Acklam)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549671010173219e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = SQ(-2 * math.log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - pl:
        q = SQ(-2 * math.log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5; r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)

def dret(curve):
    c = pd.Series(curve).astype(float); return c.pct_change().dropna().to_numpy()

def sr(r):  # 기간 단위(일간) 샤프
    r = np.asarray(r, float); s = r.std(ddof=1); return r.mean() / s if s > 0 else 0.0

def moments(r):
    r = np.asarray(r, float); m, s = r.mean(), r.std(ddof=0)
    return ((r - m) ** 3).mean() / s ** 3, ((r - m) ** 4).mean() / s ** 4

def psr(r, sr_star=0.0):
    """P[진짜 SR > sr_star] (sr_star는 일간 단위)"""
    r = np.asarray(r, float); n = len(r); s = sr(r); g3, g4 = moments(r)
    den = SQ(max(1e-12, 1 - g3 * s + (g4 - 1) / 4 * s * s))
    return ncdf((s - sr_star) * SQ(n - 1) / den)

def sr0_expected_max(var_sr, n_trials):
    """N개 무가치 시행 중 최대 SR의 기대값 (일간 단위)"""
    if n_trials <= 1: return 0.0
    return SQ(var_sr) * ((1 - EG) * ninv(1 - 1 / n_trials) + EG * ninv(1 - 1 / (n_trials * math.e)))

def dsr(r, var_sr, n_trials):
    return psr(r, sr0_expected_max(var_sr, n_trials))

def min_trl(r, sr_star=0.0, conf=0.95):
    """진짜 SR > sr_star 를 conf 로 확신하는 데 필요한 관측 수(일)"""
    s = sr(r); g3, g4 = moments(r)
    if s <= sr_star: return np.inf
    return 1 + (1 - g3 * s + (g4 - 1) / 4 * s * s) * (ninv(conf) / (s - sr_star)) ** 2

def cscv_pbo(M, S=16, metric=None):
    """M: T×N 수익 행렬(열=시행). 반반 조합마다 앞에서 1등 → 뒤에서 상대 순위. PBO = 로짓<0 비율"""
    import itertools
    M = np.asarray(M, float); T_, N_ = M.shape; blk = np.array_split(np.arange(T_), S)
    met = metric or (lambda x: x.mean(0) / np.maximum(x.std(0, ddof=1), 1e-12))
    # 블록별 합/제곱합으로 빠르게
    sums = np.array([M[b].sum(0) for b in blk]); sq = np.array([(M[b] ** 2).sum(0) for b in blk]); cnt = np.array([len(b) for b in blk])
    lam, deg, best_oos, rank_corr = [], [], [], []
    for comb in itertools.combinations(range(S), S // 2):
        tr = np.zeros(S, bool); tr[list(comb)] = True
        def stat(mask):
            n = cnt[mask].sum(); mu = sums[mask].sum(0) / n; var = sq[mask].sum(0) / n - mu ** 2
            return mu / np.sqrt(np.maximum(var, 1e-18))
        a, b = stat(tr), stat(~tr)
        k = int(np.argmax(a)); w = (b < b[k]).sum() / (N_ - 1) if N_ > 1 else 0.5
        w = min(max(w, 1e-6), 1 - 1e-6); lam.append(math.log(w / (1 - w))); best_oos.append(b[k]); deg.append((a[k], b[k]))
    lam = np.array(lam)
    return dict(pbo=float((lam <= 0).mean()), lam_med=float(np.median(lam)), n_comb=len(lam),
                oos_best_sr_med=float(np.median(best_oos)), deg=np.array(deg))

def stationary_boot_idx(T_, B, mean_block=20, seed=0):
    rng = np.random.default_rng(seed); p = 1 / mean_block
    idx = np.empty((B, T_), int)
    for b in range(B):
        i = rng.integers(T_)
        for t in range(T_):
            if t > 0 and rng.random() > p: i = (i + 1) % T_
            elif t > 0: i = rng.integers(T_)
            idx[b, t] = i
    return idx

def reality_check(M, B=1000, mean_block=20, seed=0):
    """M: T×N 초과수익(기준 대비). H0: 모든 시행의 기대 초과수익 ≤ 0.
    WRC(화이트) p값과 SPA(한센, 표준화·하한 보정) p값."""
    M = np.asarray(M, float); T_, N_ = M.shape
    mu = M.mean(0); sd = M.std(0, ddof=1) * SQ(1 / T_) + 1e-18
    stat_w = SQ(T_) * mu.max(); stat_s = max(0.0, (mu / sd).max())
    idx = stationary_boot_idx(T_, B, mean_block, seed)
    # 한센 하한 보정: 많이 나쁜 시행은 0으로 중심화하지 않음
    thr = -sd * SQ(2 * math.log(math.log(T_)))
    cen = np.where(mu >= thr, mu, 0.0)
    bw, bs = np.empty(B), np.empty(B)
    for b in range(B):
        mb = M[idx[b]].mean(0)
        bw[b] = SQ(T_) * (mb - mu).max()
        bs[b] = max(0.0, ((mb - cen) / sd).max())
    return dict(p_wrc=float((bw >= stat_w).mean()), p_spa=float((bs >= stat_s).mean()), best=int(np.argmax(mu)))

def strategy_fail_prob(trades_ret, years, sr_target_ann=0.5, k_years=2, B=5000, seed=0):
    """López de Prado 15장: 이익 거래 비율 p 를 부트스트랩 → 연 SR 목표 미달 확률.
    대칭 아닌 손익 π+, π−, 연간 거래 수 n."""
    r = np.asarray(trades_ret, float); n_y = len(r) / years
    pp, pm = r[r > 0].mean(), r[r <= 0].mean()
    def ann_sr(p):
        mu = (pp - pm) * p + pm; var = (pp - pm) ** 2 * p * (1 - p)
        return mu / SQ(var) * SQ(n_y) if var > 0 else 0
    # p* : ann_sr(p*) = target (이분법)
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ann_sr(mid) < sr_target_ann: lo = mid
        else: hi = mid
    rng = np.random.default_rng(seed); m = max(1, int(n_y * k_years))
    ps = (rng.choice(r, (B, m)) > 0).mean(1)
    return dict(p=float((r > 0).mean()), p_star=hi, pi_plus=float(pp), pi_minus=float(pm), n_per_year=n_y, fail=float((ps < hi).mean()))

def cagr_of(curve):
    c = pd.Series(curve); yrs = (c.index[-1] - c.index[0]).days / 365.25 if isinstance(c.index, pd.DatetimeIndex) else len(c) / 245
    return (c.iloc[-1] / c.iloc[0]) ** (1 / yrs) - 1

def mdd_of(curve):
    c = np.asarray(curve, float); return (c / np.maximum.accumulate(c) - 1).min()

def summarize(curve, name=''):
    c = pd.Series(curve).dropna(); r = c.pct_change().dropna()
    isv = c[c.index < engine10.SPLIT]; oos = c[c.index >= engine10.SPLIT]
    out = dict(name=name, cagr=round(cagr_of(c) * 100, 2), mdd=round(mdd_of(c) * 100, 1), sr=round(sr(r) * SQ(245), 2))
    if len(isv) > 50 and len(oos) > 50:
        out['IS'] = round(cagr_of(isv) * 100, 2); out['OOS'] = round(cagr_of(pd.concat([isv.iloc[-1:], oos])) * 100, 2)
    yr = c.resample('YE').last(); yv = np.r_[yr.iloc[0] / c.iloc[0], (yr / yr.shift(1)).iloc[1:].values] - 1
    out['worst_year'] = round(yv.min() * 100, 1); out['yearly'] = dict(zip(yr.index.year, np.round(yv * 100, 1)))
    return out

# ---------- 리밸런싱 포트폴리오 시뮬레이터 ----------
OPX = np.where(np.isfinite(O) & (O > 0), O, np.nan)
CLX = pd.DataFrame(np.where(np.isfinite(Cl) & (Cl > 0), Cl, np.nan)).ffill().to_numpy()

def port_sim(W, rebal, start=None, end=None, cost_slip=None, delist=True, name=''):
    """W: T×N 목표 비중(리밸런싱 날짜 행만 사용, 합 ≤ 1, 나머지 현금). rebal: bool[T] — 그날 종가로 결정, 다음 날 시가 체결.
    매수·매도 모두 수수료+슬리피지, 매도는 거래세. 체결가 없음(정지)이면 그 종목은 이전 보유 유지."""
    s = S0 if start is None else int(np.searchsorted(DATES, start)); e = T - 1 if end is None else int(np.searchsorted(DATES, end, side='right')) - 1
    slip = engine10.SLIPJ if cost_slip is None else cost_slip
    sh = np.zeros(N); cash = float(SEED); curve = np.empty(e - s + 1); turn = 0.0; pending = None
    for t in range(s, e + 1):
        if pending is not None:   # 시가 체결
            px = OPX[t]; val = cash + np.nansum(sh * np.where(np.isfinite(px), px, CLX[t - 1]))
            tgt = pending * val; okp = np.isfinite(px)
            cur = sh * np.where(okp, px, 0)
            dv = np.where(okp, tgt - cur, 0.0)
            sell = np.where(dv < 0, -dv, 0); buy = np.where(dv > 0, dv, 0)
            cash += (sell * (1 - FEE - slip - TAXV[t])).sum()
            bcost = buy * (1 + FEE + slip); scale = min(1.0, cash / bcost.sum()) if bcost.sum() > 0 else 1.0
            cash -= (bcost * scale).sum()
            sh = np.where(okp, sh + (-sell + buy * scale) / np.where(okp, px, 1), sh)
            turn += (sell.sum() + buy.sum() * scale) / max(val, 1); pending = None
        if delist:   # 상장폐지: 마지막 거래일 다음 날 −90% 정산
            gone = (sh > 0) & (t > LASTV)
            if gone.any():
                cash += (sh[gone] * CLX[t, gone] * 0.1).sum(); sh[gone] = 0
        curve[t - s] = cash + np.nansum(sh * CLX[t])
        if rebal[t] and t < e:
            w = np.nan_to_num(W[t]); pending = w
    c = pd.Series(curve, index=DATES[s:e + 1]); out = summarize(c, name); out['turnover_y'] = round(turn / ((e - s + 1) / 245), 2); out['curve'] = c
    return out

def rebal_days(freq='M', months=None, weekday=None):
    d = pd.Series(DATES)
    if freq == 'W':
        wk = d.dt.to_period('W-FRI'); last = wk != wk.shift(-1)
        return last.to_numpy() if weekday is None else (d.dt.weekday == weekday).to_numpy()
    m = d.dt.to_period("M"); last = (m != m.shift(-1)).to_numpy().copy()
    if months is not None: last &= d.dt.month.isin(months).to_numpy()
    return last

def topk_weights(score, mask, rebal, k, weight=None):
    W = np.zeros((T, N))
    for t in np.where(rebal)[0]:
        sc = np.where(mask[t] & np.isfinite(score[t]), score[t], -np.inf)
        idx = np.argsort(-sc)[:k]; idx = idx[np.isfinite(sc[idx])]
        if not len(idx): continue
        if weight is None: W[t, idx] = 1.0 / k
        else:
            w = np.nan_to_num(weight[t, idx]); w = np.where(w > 0, w, 0)
            if w.sum() > 0: W[t, idx] = np.minimum(w, 1.0 / k * 2) if False else w
    return W
