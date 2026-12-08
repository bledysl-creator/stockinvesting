"""새 학습 공용: 새 모델 N1 (fresh/F1_PREREG.md 그대로) · 기존 모델 OLD · N1+ 지수 덮어쓰기 · 구간 실행기"""
import os; os.environ.setdefault('SIM_UNI', 'ALL')
from b3lib import *
SEED0 = 50_000_000

# ---------- N1 ----------
PIV50 = shift(R_(H, 50, 'max'), 1)
IDX200F = own(kc > pd.Series(kc).rolling(200).mean().to_numpy(), kq > pd.Series(kq).rolling(200).mean().to_numpy())
def n1_spec(rs=0.8, vol=1.5, chase=1.05, base=50, stop_pct=0.08, natr=2.0, be=3.0, exit_ma=None, opg=0.25, idx=None, K=10):
    piv = PIV50 if base == 50 else shift(R_(H, base, 'max'), 1)
    fin = F((nz('op_ttm') > 0) & (nz('op_g') > opg))
    o = TT & (RS_IBD >= rs) & (Cl > piv) & (V >= vol * P(VMA50)) & (Cl <= piv * chase) & fin
    stop = np.fmax(Cl * (1 - stop_pct), Cl - natr * ATR20)
    sp = dict(order=o, score=RS_IBD, kind='close', hold='ma', maxd=250, exit_ma=MA50 if exit_ma is None else exit_ma, stop=stop, be=be)
    return sp, K, (IDX200F if idx is None else idx)
N1 = n1_spec()

# ---------- OLD (저장본) ----------
WF2 = FILT['매출 증가'] & FILT['영업흑자 (누적)']; STAGE = MK['와인스타인: 지수 30주선 위·상승']
_v = dict(base('VCP')[0]); _v['order'] = _v['order'] & WF2
OLD = {'v5': (base('v5'), 0.7), 'VCP-WF2': ((_v, 10, STAGE), 0.3)}

def _go(model, seed, start=None, end=None, drop=None, slipm=1.0, delay=0, **kw):
    engine10.SEED = seed; engine10.SLIPJ = BASE_SLIP * slipm
    sp, K, f = model; sp = dict(sp)
    if delay:   # 하루 늦은 진입: 신호를 하루 뒤로 (그날 조건 재확인 없이 종가 매수)
        sp['order'] = shift(sp['order'].astype(float), delay).astype(bool)
        for k in ('stop',): sp[k] = shift(sp[k], delay)
    r = go(sp, K, f, record=True, lot=True, drop=drop, start=start, end=end, **kw)
    engine10.SEED = SEED; engine10.SLIPJ = BASE_SLIP
    return r

def run_old(seed=SEED0, **kw):
    rs = {k: _go(m, seed * w, **kw) for k, (m, w) in OLD.items()}
    c = sum(r['curve'] for r in rs.values())
    return c, rs

def run_n1(seed=SEED0, model=None, **kw):
    r = _go(model or N1, seed, **kw); return r['curve'], r

KREG = pd.Series(kc > pd.Series(kc).rolling(200).mean().to_numpy(), index=DATES)
KRET = pd.Series(kc, index=DATES).pct_change().fillna(0)
def overlay(curve, expo, cost=0.0007):
    """N1+ : 놀고 있는 현금을 코스피 1배 ETF로 (코스피 200일선 위일 때). 전일 종가 기준 결정."""
    r = curve.pct_change().fillna(0); idle = (1 - expo.clip(0, 1)).shift(1).fillna(1)
    reg = KREG.reindex(curve.index).shift(1).fillna(False).astype(float)
    w = idle * reg; tc = w.diff().abs().fillna(w.iloc[0]) * cost
    eq = (1 + r + w * KRET.reindex(curve.index).fillna(0) - tc).cumprod() * curve.iloc[0]
    eq.iloc[0] = curve.iloc[0] * (1 - tc.iloc[0]); return eq

def stats(c):
    c = pd.Series(c).dropna(); r = c.pct_change().dropna()
    return dict(ret=c.iloc[-1] / c.iloc[0] - 1 if len(c) else np.nan, mdd=mdd_of(c.values), sr=sr(r) * SQ(245) if len(r) > 2 else np.nan)
