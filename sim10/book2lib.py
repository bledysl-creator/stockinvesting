"""책 2차 학습(10권) — 공통 지표·기준 전략·검증 도구
기준 전략 3개(v5 · S1 · VCP)와 책에서 나온 시장 지표·상대강도·청산·자금관리 규칙을 정의한다.
모든 지표는 그날 종가까지의 정보만 사용(종가 진입 전략 기준)."""
import os; os.environ.setdefault('SIM_UNI', 'ALL')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
import engine10
BASE_SLIP = np.where(ISKQ, 0.001, 0.0005); engine10.SLIPJ = BASE_SLIP
R_ = lambda x, n, f: getattr(pd.DataFrame(x).rolling(n, min_periods=n), f)().to_numpy()
SER = lambda a: pd.Series(a)
vx = V / P(VMA20)
MA50, MA100, MA150, MA200 = (R_(Cl, n, 'mean') for n in (50, 100, 150, 200))
VMA50 = R_(V, 50, 'mean'); H250, L250 = R_(H, 250, 'max'), R_(L, 250, 'min')
LL = {n: R_(L, n, 'min') for n in (5, 10, 20)}
TRR = np.fmax(H, P(Cl)) - np.fmin(L, P(Cl)); ATR20 = R_(TRR, 20, 'mean'); ATRP = ATR20 / Cl
WEEK = (Cl > MA100) & (MA100 > shift(MA100, 5))
TT = (Cl > MA50) & (MA50 > MA150) & (MA150 > MA200) & (MA200 > shift(MA200, 20)) & (Cl >= 1.3 * L250) & (Cl >= 0.75 * H250)
KSM, KQM = ~ISKQ, ISKQ.copy()
own = lambda a, b: np.where(ISKQ[None, :], np.asarray(b)[:, None], np.asarray(a)[:, None])

# ---------- 기준 전략 ----------
R5 = Cl / shift(Cl, 5) - 1
ns = (RET >= 0.15).astype(int) + (vx >= 5) + (BODY >= 0.12) + (DISP20 >= 0.2) + (R5 >= 0.25)
SIGB = (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= 2) & (ns >= 2)      # v5 / E7 강한 돌파
SC = vx * (Cl / P(HH[20]))
ksU = (kc > KMA[20]) & (kc > KMA[60]); kqU = (kq > KQMA[20]) & (kq > KQMA[60])
F_V5 = own(ksU, kqU)
_dd = lambda a: (SER(a) / SER(a).rolling(60).max() - 1 > -0.10).to_numpy()
F_IDX = own((kc > KMA[20]) & _dd(kc), (kq > KQMA[20]) & _dd(kq))                    # 하락장 프로토콜 필터

def depth(a, b):
    return shift(R_(H, a - b + 1, 'max'), b) / shift(R_(L, a - b + 1, 'min'), b) - 1
D1, D2, D3 = depth(30, 16), depth(15, 6), depth(5, 1)
PIVOT = shift(R_(H, 5, 'max'), 1)
VDRY5 = shift(R_(V, 5, 'mean'), 1) / shift(VMA50, 1)
def vcp(fin=0.12, dry=0.9, bv=1.4, tc=None, d1max=None, half=None, xdry=False, chase=None):
    con = (D1 > D2) & (D2 > D3) & (D3 <= fin) & (D1 >= 0.10)
    if d1max: con &= D1 <= d1max
    if half: con &= (D2 <= half * D1) & (D3 <= half * D2)
    sig = shift(con.astype(float), 1).astype(bool) & (VDRY5 <= dry) & (Cl > PIVOT) & (V >= bv * P(VMA50)) & (TT if tc is None else tc) & (BODY > 0)
    if xdry: sig &= shift(R_(V, 10, 'min'), 1) <= shift(R_(V, 50, 'min'), 1) * 1.0001   # 최근 10일 안에 50일 최저 거래량(극저 하루)
    if chase: sig &= Cl <= PIVOT * (1 + chase)
    return sig
VCP_STOP = shift(R_(L, 5, 'min'), 1) * 0.99
TRAIL10 = shift(LL[10], 1)

def base(name):
    """(spec 인자 dict, K, 필터) — 이미 채택/관찰 중인 3개 전략"""
    if name == 'v5':
        return dict(order=SIGB & KSM[None, :], score=SC, kind='close', hold='next_open'), 3, F_V5
    if name == 'S1':
        return dict(order=SIGB, score=vx, kind='close', hold='ma', maxd=60, exit_ma=TRAIL10, stop=Cl * 0.93), 10, F_IDX & WEEK
    if name == 'VCP':
        return dict(order=vcp() & KSM[None, :], score=vx, kind='close', hold='ma', maxd=120, exit_ma=MA50, stop=VCP_STOP), 10, F_IDX
    raise KeyError(name)

def go(sp, K, filt, **kw):
    sp = dict(sp); o = sp.pop('order'); sc = sp.pop('score'); kind = sp.pop('kind')
    extra = {k: sp.pop(k) for k in ('be', 'oneil8') if k in sp}
    spec = S(o, sc, kind, **sp); spec.update(extra)
    kw.setdefault('max_part', 0.01)
    return run(spec, K, filt, **kw)

# ---------- 시장 지표 (책) ----------
def _mkt_breadth(mask):
    valid = np.isfinite(Cl) & np.isfinite(prevC) & mask[None, :] & (V > 0)
    up = ((Cl > prevC) & valid).sum(1); dn = ((Cl < prevC) & valid).sum(1); n = np.maximum(valid.sum(1), 1)
    nh = ((H >= shift(H250, 1)) & valid).sum(1); nl = ((L <= shift(L250, 1)) & valid).sum(1)
    return (up - dn) / n, (nh - nl) / n
ADK, NHK = _mkt_breadth(KSM); ADQ, NHQ = _mkt_breadth(KQM)
MI = lambda ad, n=200: SER(ad).rolling(n).mean().to_numpy()                       # 와인스타인 탄력지수
NHS = lambda nh, n=5: SER(nh).rolling(n).sum().to_numpy()                           # 엘더·와인스타인 신고가-신저가

def dist_state(idx_df, cnt=5, win=25, ft=0.017, dthr=0.002):
    """오닐: 25일 중 분산일(전날보다 거래량 많고 −0.2% 이상 하락) cnt일 이상 → 매수 중단.
    재개: 반등 시도(저점 대비 첫 상승일) 4일째 이후 +ft 이상 상승 + 거래량 증가(팔로 스루)."""
    c = idx_df.Close.reindex(DATES).ffill().to_numpy(float); v = idx_df.Volume.reindex(DATES).ffill().to_numpy(float)
    r = np.r_[np.nan, c[1:] / c[:-1] - 1]; vup = np.r_[False, v[1:] > v[:-1]]
    dday = (r <= -dthr) & vup
    dcount = SER(dday.astype(float)).rolling(win).sum().to_numpy()
    ok = np.ones(T, bool); state = True; low = np.inf; day1 = -1
    for t in range(1, T):
        if state:
            if dcount[t] >= cnt: state = False; low = c[t]; day1 = -1
        else:
            if c[t] < low: low = c[t]; day1 = -1
            elif day1 < 0 and r[t] > 0: day1 = t
            if day1 >= 0 and t - day1 >= 3 and r[t] >= ft and vup[t]: state = True
        ok[t] = state
    return ok

def stage_idx(c, n=150, k=20):  # 와인스타인 지수 단계: 30주선 위 + 상승
    m = SER(c).rolling(n).mean().to_numpy(); return (c > m) & (m > np.r_[np.full(k, np.nan), m[:-k]])
def mom_score(c):                # 강환국 평균 모멘텀 스코어 (1~12개월)
    s = SER(c); return np.nanmean(np.column_stack([(s / s.shift(21 * m) > 1).astype(float).where(s.shift(21 * m).notna()) for m in range(1, 13)]), axis=1)
def tharp_type(c):               # 타프 시장 유형: 13주 변화가 과거 평균 절대 변화보다 크게 하락 → 약세
    ch = SER(c) / SER(c).shift(65) - 1; thr = ch.abs().expanding(250).mean()
    return np.select([ch > thr, ch < -thr], [1, -1], 0)

KQDF = engine10.KQI
MK = {}
MK['기존: 지수 20일선 + 60일 고점 −10% 이내'] = own((kc > KMA[20]) & _dd(kc), (kq > KQMA[20]) & _dd(kq))
MK['와인스타인: 지수 30주선 위·상승'] = own(stage_idx(kc), stage_idx(kq))
MK['와인스타인: 탄력지수(200일 상승-하락) > 0'] = own(MI(ADK) > 0, MI(ADQ) > 0)
MK['와인스타인: 탄력지수(100일) > 0'] = own(MI(ADK, 100) > 0, MI(ADQ, 100) > 0)
MK['엘더: 신고가-신저가 5일 합 > 0'] = own(NHS(NHK) > 0, NHS(NHQ) > 0)
MK['엘더: 신고가-신저가 20일 합 > 0'] = own(NHS(NHK, 20) > 0, NHS(NHQ, 20) > 0)
MK['오닐: 분산일 25일 중 5일 미만 / 팔로 스루 재개'] = own(dist_state(KS), dist_state(KQDF))
MK['오닐: 분산일 4일 기준'] = own(dist_state(KS, 4), dist_state(KQDF, 4))
MK['오닐: 분산일 6일 기준'] = own(dist_state(KS, 6), dist_state(KQDF, 6))
MK['강환국: 평균 모멘텀 스코어 ≥ 0.5'] = own(mom_score(kc) >= 0.5, mom_score(kq) >= 0.5)
MK['강환국: 6개월 절대 모멘텀 > 0'] = own(kc / shift(kc[:, None], 126)[:, 0] > 1, kq / shift(kq[:, None], 126)[:, 0] > 1)
MK['신진오: 3개월 평균 상승'] = own(KMA[60] > shift(KMA[60][:, None], 21)[:, 0], KQMA[60] > shift(KQMA[60][:, None], 21)[:, 0])
MK['타프: 13주 약세 유형 제외'] = own(tharp_type(kc) >= 0, tharp_type(kq) >= 0)
MK['필터 없음'] = np.ones((T, N), bool)

# ---------- 상대강도 (미너비니·와인스타인·오닐·강환국) ----------
def pct_rank(x):
    a = np.where(UNIV, x, np.nan); return pd.DataFrame(a).rank(axis=1, pct=True).to_numpy()
r_ = lambda n: Cl / shift(Cl, n) - 1
RS_IBD = pct_rank(0.4 * r_(63) + 0.2 * r_(126) + 0.2 * r_(189) + 0.2 * r_(250))
RS6, RS12 = pct_rank(r_(126)), pct_rank(r_(250))
_idx = own(kc, kq).astype(float); RSL = Cl / _idx
MRS = RSL / R_(RSL, 250, 'mean') - 1                                               # 맨스필드 RS (52주)
RSF = {'IBD식 RS ≥ 70': RS_IBD >= 0.7, 'IBD식 RS ≥ 80': RS_IBD >= 0.8, 'IBD식 RS ≥ 90': RS_IBD >= 0.9,
       '6개월 RS ≥ 70': RS6 >= 0.7, '12개월 RS ≥ 70': RS12 >= 0.7, '맨스필드 RS > 0': MRS > 0,
       '맨스필드 RS > 0 + RS선 상승': (MRS > 0) & (RSL > shift(RSL, 20)), '없음': np.ones((T, N), bool)}

# ---------- 청산 (책) ----------
pen = np.where(L < P(L), P(L) - L, np.nan)
SZ = {k: R_(P(L) - k * R_(np.nan_to_num(pen), 10, 'sum') / np.maximum(R_((pen > 0).astype(float), 10, 'sum'), 1), 5, 'max') for k in (2, 3)}
CHAN = {k: R_(H, 22, 'max') - k * ATR20 for k in (3,)}
def exits(stop_struct):
    return {
        '10일 저점 추적 (현행 S1)': dict(hold='ma', maxd=60, exit_ma=TRAIL10, stop=stop_struct),
        '20일선 이탈 (미너비니 실패 신호)': dict(hold='ma', maxd=120, exit_ma=MA[20], stop=stop_struct),
        '50일선 이탈 (오닐 10주선)': dict(hold='ma', maxd=120, exit_ma=MA50, stop=stop_struct),
        '30주선 이탈 (와인스타인 투자가)': dict(hold='ma', maxd=250, exit_ma=MA150, stop=stop_struct),
        '안전지대 ×2 (엘더)': dict(hold='ma', maxd=120, exit_ma=SZ[2], stop=stop_struct),
        '안전지대 ×3 (엘더)': dict(hold='ma', maxd=120, exit_ma=SZ[3], stop=stop_struct),
        '3×ATR 추적 (타프)': dict(hold='ma', maxd=120, exit_ma=CHAN[3], stop=stop_struct),
        '−8% 손절 · +22% 익절 · 8주 규칙 (오닐)': dict(hold='ma', maxd=120, exit_ma=MA50, stop=Cl * 0.92, tgt=Cl * 1.22, oneil8=True),
        '10일 저점 + 3R 본전 (미너비니)': dict(hold='ma', maxd=60, exit_ma=TRAIL10, stop=stop_struct, be=3),
        '10일 저점 + 2R 본전': dict(hold='ma', maxd=60, exit_ma=TRAIL10, stop=stop_struct, be=2),
        '시간 청산 20일 (터틀·래리)': dict(hold='nd', maxd=20, stop=stop_struct),
        '다음 날 시가 (구제형 청산 근사)': dict(hold='next_open'),
    }

# ---------- 분석 도구 ----------
def r_stats(r, sp):
    """타프 R 배수·SQN, 상위 10건 이익 비중(문제 A)"""
    tr = r['trades']
    if not len(tr): return {}
    st = sp.get('stop')
    risk = np.array([(1 - st[a, b] / e) if st is not None and np.isfinite(st[a, b]) else np.nan for a, b, e in zip(tr.t0, tr.j, tr.entry)])
    risk = np.where(np.isfinite(risk) & (risk > 0.005), risk, np.nanmedian(risk) if np.isfinite(risk).any() else 0.07)
    R = tr.ret.to_numpy() / risk
    pnl = tr.pnl.to_numpy(); top = np.sort(pnl)[::-1][:10].sum() / pnl.sum() if pnl.sum() > 0 else np.nan
    return dict(expR=round(R.mean(), 3), sdR=round(R.std(), 2), q=round(R.mean() / R.std(), 3), sqn=round(R.mean() / R.std() * np.sqrt(min(len(R), 100)), 2),
                maxR=round(R.max(), 1), lossgt1R=round((R < -1.2).mean() * 100, 1), top10=round(top * 100, 0))

def robust(curve):
    """터틀: 회귀 연수익(RAR%)과 R-큐브드 근사(상위 5개 낙폭 평균)"""
    y = np.log(curve.values); x = np.arange(len(y)); b = np.polyfit(x, y, 1)[0]
    rar = (np.exp(b * 245) - 1) * 100
    c = curve.values; peak = np.maximum.accumulate(c); dd = c / peak - 1
    eps, cur = [], 0.0
    for v in dd:
        if v < 0: cur = min(cur, v)
        elif cur < 0: eps.append(cur); cur = 0.0
    if cur < 0: eps.append(cur)
    top5 = np.sort(eps)[:5]; avgdd = -np.mean(top5) * 100 if len(top5) else np.nan
    return dict(rar=round(rar, 2), r3=round(rar / avgdd, 2) if avgdd else np.nan)

def eratio(order, n=10, mask=None):
    """터틀 E-비율: 신호 뒤 n일 (MFE/ATR)/(MAE/ATR) 평균비 — 진입 자체의 우위"""
    t_, j_ = np.where(order[S0:T - n] & UNIV[S0:T - n] & ~BAD[S0:T - n]); t_ = t_ + S0
    if mask is not None: keep = mask[j_]; t_, j_ = t_[keep], j_[keep]
    e = Cl[t_, j_]; a = ATR20[t_, j_]
    hi = np.max(np.stack([H[t_ + k, j_] for k in range(1, n + 1)]), 0); lo = np.min(np.stack([L[t_ + k, j_] for k in range(1, n + 1)]), 0)
    ok = np.isfinite(hi) & np.isfinite(lo) & (a > 0)
    return round(np.nanmean((hi[ok] - e[ok]) / a[ok]) / np.nanmean((e[ok] - lo[ok]) / a[ok]), 3), int(ok.sum())

ELIG = UNIV & ~BAD & ~LIMUP_C
def placebo(order, seed):
    rng = np.random.default_rng(seed); o = np.zeros_like(order)
    for j in range(N):
        cnt = int((order[S0:, j] & ELIG[S0:, j]).sum()); pool = np.where(ELIG[S0:, j])[0] + S0
        if cnt and len(pool): o[rng.choice(pool, min(cnt, len(pool)), replace=False), j] = True
    return o

def row(tag, r, **kw):
    d = dict(tag=tag, cagr=r['cagr'], IS=r.get('IS'), OOS=r.get('OOS'), mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'], pf=r['pf'])
    d.update(kw); d.update({f'y{y}': v for y, v in r['yearly'].items() if y >= 2017}); return d
