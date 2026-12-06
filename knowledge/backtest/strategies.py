"""Codified buy rules from the books. Each returns (sig_idx, extra dict) given indicator frame d."""
import numpy as np, pandas as pd


def _idx(mask):
    return np.where(np.asarray(mask.fillna(False), dtype=bool))[0]


# ---------- BUY RULES ----------
def s1_breakout_closebet(d):
    """황족: 60일 저항 돌파 + 대량거래 장대양봉 → 종가베팅"""
    m = (d.Close > d.hh60) & (d.Volume > 2 * d.vma20) & (d.body >= 0.03) & (d.clv >= 0.7)
    return _idx(m), {}


def s2_hwangbong(d):
    """황족 황봉: 20일 저점봉 → 반등 양봉 → 연속 양봉(3번째 봉) 매수. 고점권 제외"""
    low20 = d.Low.rolling(20).min()
    bull = (d.Close > d.Open) & (d.Close > d.Close.shift(1))
    m = (d.Low.shift(2) <= low20.shift(2)) & bull.shift(1).fillna(False).astype(bool) & bull & (d.Close < d.ma60 * 1.05)
    stop = d.Low.rolling(3).min() * 0.99
    return _idx(m), {'stop_px': stop}


def s3_volume_dry_pullback(d):
    """재승씨: 최근 20일 내 폭발(거래량3배+8%↑) → 거래량 마르며 눌림(폭발봉 저가 유지) → 거래량 증가 + 5일선 위 양봉"""
    surge = (d.Volume >= 3 * d.vma20) & (d.ret >= 0.08)
    last_surge_low = d.Low.where(surge).ffill(limit=20)
    last_surge_vol = d.Volume.where(surge).ffill(limit=20)
    dry = d.Volume.shift(1).rolling(3).max() < 0.5 * last_surge_vol
    m = (~surge) & surge.shift(1).rolling(19).max().astype(bool) & dry & \
        (d.Low.rolling(5).min() > last_surge_low) & (d.Close > d.ma5) & \
        (d.Volume > d.Volume.shift(1)) & (d.Close > d.Open)
    return _idx(m), {'stop_px': last_surge_low * 0.99}


def s4_reference_candle_half(d):
    """오명근 기준봉: 120일 최대거래량 + 60일 고점돌파 장대양봉(7%+), 윗꼬리 짧음 → 이후 10일 내 몸통 1/2 지정가 매수"""
    ref = (d.Volume >= 3 * d.vma20) & (d.Volume > d.vmax120) & (d.body >= 0.07) & \
          (d.Close > d.hh60) & (d.upwick < d.body / 2)
    mid = ((d.Open + d.Close) / 2).where(ref).ffill(limit=10)
    ropen = d.Open.where(ref).ffill(limit=10)
    recent = ref.shift(1).rolling(10).max().fillna(0).astype(bool)
    m = recent & (d.Low <= mid) & (d.Close > ropen)  # touched mid, didn't close below ref open
    # avoid repeated signals for the same reference candle: first touch only
    first = m & ~(m.shift(1).rolling(10).max().fillna(0).astype(bool))
    entry = np.minimum(d.Open, mid)
    return _idx(first), {'entry_px': entry, 'stop_px': ropen * 0.98}


def s5_ma240_break(d):
    """240일선 돌파(그랜빌 매수①/오명근/황족 매집선): 240선 하락 멈춤 + 거래량 동반 상향돌파"""
    flat = d.ma240 >= d.ma240.shift(20) * 0.995
    m = (d.Close > d.ma240) & (d.Close.shift(1) <= d.ma240.shift(1)) & flat & (d.Volume > 1.5 * d.vma20)
    return _idx(m), {}


def s6_gc_5_60(d):
    """오명근 역배열 바닥: 5일선이 60일선 상향돌파 + 60일선 하락 둔화, 주가 60일선 위"""
    m = (d.ma5 > d.ma60) & (d.ma5.shift(1) <= d.ma60.shift(1)) & (d.Close > d.ma60) & \
        (d.ma60 >= d.ma60.shift(5) * 0.995)
    return _idx(m), {}


def s6b_gc_5_20(d):
    """비교용: 5일선 20일선 골든크로스 (책들: 신뢰도 낮다)"""
    m = (d.ma5 > d.ma20) & (d.ma5.shift(1) <= d.ma20.shift(1))
    return _idx(m), {}


def s7_ma20_pullback(d):
    """정배열 20일선 눌림(재승씨/그랜빌③/29PER): 20>60>120, 20선 상승, 20선 터치 후 지지 양봉, 거래량 평균 이하"""
    m = (d.ma20 > d.ma60) & (d.ma60 > d.ma120) & (d.ma20 > d.ma20.shift(5)) & \
        (d.Low <= d.ma20 * 1.01) & (d.Close >= d.ma20) & (d.Close > d.Open) & (d.Volume < d.vma20)
    return _idx(m), {}


def s8_bear_trap(d):
    """슈웨거 약세함정: 최근 5일 내 60일 박스 하단 종가 이탈 → 다시 박스 안으로 종가 복귀"""
    boxlow = d.ll60
    broke = (d.Close < boxlow)
    m = broke.shift(1).rolling(5).max().fillna(0).astype(bool) & (d.Close > boxlow.shift(5)) & \
        ~broke & (d.Close > d.Open)
    stop = d.Low.rolling(6).min() * 0.99
    return _idx(m), {'stop_px': stop}


def s9_box_break_pullback(d):
    """돌파 후 눌림(황족 스윙/오명근 지지가): 20일 내 60일 고점 돌파(대량) → 돌파 저항선까지 눌림(거래량 감소) 후 양봉"""
    br = (d.Close > d.hh60) & (d.Volume > 2 * d.vma20)
    lvl = d.hh60.where(br).ffill(limit=20)
    recent = br.shift(3).rolling(17).max().fillna(0).astype(bool)
    m = recent & (d.Low <= lvl * 1.02) & (d.Close >= lvl) & (d.Close > d.Open) & (d.Volume < d.vma20)
    first = m & ~(m.shift(1).rolling(10).max().fillna(0).astype(bool))
    return _idx(first), {'stop_px': lvl * 0.97}


def s10_multi_bottom(d):
    """갠/황족 다중바닥: 직전 60일 저점 ±3% 이내 재테스트, 저점 미이탈, 양봉 반등 (상승 확인)"""
    ll = d.Low.rolling(60).min().shift(10)
    m = (d.Low <= ll * 1.03) & (d.Low >= ll * 0.98) & (d.Close > d.Open) & (d.Close > d.Close.shift(1))
    first = m & ~(m.shift(1).rolling(10).max().fillna(0).astype(bool))
    return _idx(first), {'stop_px': ll * 0.97}


BUY = dict(S1_돌파종가베팅=s1_breakout_closebet, S2_황봉=s2_hwangbong, S3_거래량마름눌림=s3_volume_dry_pullback,
           S4_기준봉절반매수=s4_reference_candle_half, S5_240선돌파=s5_ma240_break, S6_5x60골든=s6_gc_5_60,
           S6b_5x20골든=s6b_gc_5_20, S7_20선눌림=s7_ma20_pullback, S8_약세함정=s8_bear_trap,
           S9_돌파후눌림=s9_box_break_pullback, S10_다중바닥=s10_multi_bottom)
