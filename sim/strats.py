"""전략 정의. 모든 조건은 전일(shift(1)) 데이터 또는 당일 시가만 사용 (종가 진입 'close'는 당일 봉 확정 사용 = 종가베팅)."""
import numpy as np, pandas as pd
from engine import D, KI


def P(d):  # 전일 값
    return d.shift(1)


def mk(d, order, score, kind, lvl=np.nan, stop=np.nan, tgt=np.nan, hold='day'):
    s = pd.DataFrame(index=d.index)
    s['order'] = order; s['score'] = score; s['kind'] = kind
    s['lvl'] = lvl; s['stop'] = stop; s['tgt'] = tgt; s['hold'] = [hold] * len(d)
    return s


# ---------- Round 1: 책 규칙 원형 (단타화) ----------
def random_open(seed):
    rng = np.random.default_rng(seed)
    def f(code, d):
        return mk(d, pd.Series(True, index=d.index), rng.random(len(d)), 'open')
    f.__name__ = f'R무작위_시가매수종가매도_s{seed}'
    return f


def gap_go(gmin=0.02, stop=0.02, tgt=np.nan, hold='day', vol=False):
    """29PER Gap & Go: 갭상승 시가 매수, 손절 −stop, 종가 청산"""
    def f(code, d):
        p = P(d); o = d.gap >= gmin
        if vol: o &= p.Volume > 1.5 * p.vma20
        return mk(d, o, d.gap, 'open', stop=d.Open * (1 - stop), tgt=d.Open * (1 + tgt) if tgt == tgt else np.nan, hold=hold)
    f.__name__ = f'갭앤고_g{gmin}_s{stop}_t{tgt}_{hold}{"_vol" if vol else ""}'
    return f


def prev_high_break(trend=True, stop=0.02, tgt=np.nan):
    """슈웨거/갠: 전일 고가 돌파 매수(역지정가), 손절 −stop, 종가 청산"""
    def f(code, d):
        p = P(d); o = pd.Series(True, index=d.index)
        if trend: o &= (p.Close > p.ma20) & (p.ma20 > p.ma60)
        lvl = p.High
        return mk(d, o, -(lvl / p.Close - 1), 'stop', lvl=lvl, stop=lvl * (1 - stop), tgt=lvl * (1 + tgt) if tgt == tgt else np.nan)
    f.__name__ = f'전일고가돌파_trend{trend}_s{stop}_t{tgt}'
    return f


def vol_breakout(k=0.5, trend=False, hold='day', stop=np.nan):
    """파이썬책 변동성돌파: 시가 + k×전일범위 돌파 매수, 종가(또는 익일시가) 청산"""
    def f(code, d):
        p = P(d); lvl = d.Open + k * (p.High - p.Low)
        o = pd.Series(True, index=d.index)
        if trend: o &= p.Close > p.ma5
        return mk(d, o, -(k * (p.High - p.Low) / d.Open), 'stop', lvl=lvl,
                  stop=lvl * (1 - stop) if stop == stop else np.nan, hold=hold)
    f.__name__ = f'변동성돌파_k{k}_trend{trend}_{hold}_s{stop}'
    return f


def ref_candle_half(hold='day', stop_buf=0.02):
    """오명근 기준봉 1/2: 전일 대량 장대양봉 → 당일 몸통 1/2 지정가 매수, 손절 기준봉 시가 −2%"""
    def f(code, d):
        p = P(d)
        ref = (p.Volume >= 2 * p.vma20) & (p.body >= 0.05) & (p.Close >= p.hh20 * 0.99) & (p.upwick < p.body / 2)
        lvl = p.Close - (p.Close - p.Open) / 2
        return mk(d, ref, p.Volume / p.vma20, 'limit', lvl=lvl, stop=p.Open * (1 - stop_buf), hold=hold)
    f.__name__ = f'기준봉절반_{hold}'
    return f


def ma5_pullback(hold='day', stop=0.02):
    """황족/재승씨: 정배열 종목 5일선 지정가 눌림 매수"""
    def f(code, d):
        p = P(d)
        o = (p.ma5 > p.ma20) & (p.ma20 > p.ma60) & (p.Close > p.ma5)
        lvl = p.ma5
        return mk(d, o, p.ret20, 'limit', lvl=lvl, stop=lvl * (1 - stop), hold=hold)
    f.__name__ = f'5일선눌림_{hold}'
    return f


def gap_down_trap(gmin=0.02, stop=0.03, trend=True):
    """재승씨 약세함정: 상승추세 중 갭하락 시가 매수, 종가 청산"""
    def f(code, d):
        p = P(d); o = d.gap <= -gmin
        if trend: o &= p.Close > p.ma60
        return mk(d, o, -d.gap, 'open', stop=d.Open * (1 - stop))
    f.__name__ = f'갭하락반등_g{gmin}_trend{trend}'
    return f


def close_bet(hold='next_open', stop=np.nan, tgt=np.nan, volx=2.0, body=0.03):
    """룰북 B1 돌파 종가베팅 → 익일 매도"""
    def f(code, d):
        o = (d.Close > P(d).hh60) & (d.Volume >= volx * P(d).vma20) & (d.body >= body) & (d.clv >= 0.7)
        return mk(d, o, d.Volume / P(d).vma20, 'close', stop=d.Close * (1 - stop) if stop == stop else np.nan,
                  tgt=d.Close * (1 + tgt) if tgt == tgt else np.nan, hold=hold)
    f.__name__ = f'돌파종가베팅_{hold}_s{stop}_t{tgt}_v{volx}'
    return f


def vol_surge_next_open():
    """재승씨: 거래량 급증 양봉 다음날 시가 매수 → 종가"""
    def f(code, d):
        p = P(d); o = (p.Volume >= 3 * p.vma20) & (p.body >= 0.03)
        return mk(d, o, p.Volume / p.vma20, 'open', stop=d.Open * 0.97)
    f.__name__ = '거래량급증익일시가'
    return f


def disparity_rebound(th=-0.05, hold='day'):
    """재승씨 이격도: 20일 이격 −5% 이하 과매도 → 다음날 시가 매수"""
    def f(code, d):
        p = P(d); o = (p.disp20 <= th) & (p.Close > p.ma120)
        return mk(d, o, -p.disp20, 'open', stop=d.Open * 0.97, hold=hold)
    f.__name__ = f'이격과매도반등_{th}_{hold}'
    return f


def hwangbong():
    """황족 황봉(3연속 양봉 중 3번째) 다음날 시가 매수"""
    def f(code, d):
        p = P(d); bull = (d.Close > d.Open)
        o = bull.shift(1) & bull.shift(2) & bull.shift(3).eq(False) & (p.Volume > p.vma20)
        return mk(d, o.fillna(False), p.ret5, 'open', stop=d.Open * 0.97)
    f.__name__ = '황봉익일시가'
    return f


def rulebook_swing(entry='B1'):
    """룰북 스윙(비교용): 종가 진입, −10% 손절, 60일선 종가 이탈 or 60일"""
    def f(code, d):
        if entry == 'B1':
            o = (d.Close > P(d).hh60) & (d.Volume >= 2 * P(d).vma20) & (d.body >= 0.03) & (d.clv >= 0.7)
        else:
            o = (d.ma5 > d.ma60) & (P(d).ma5 <= P(d).ma60) & (d.ma60 >= d.ma60.shift(5) * 0.995) & (d.Close > d.ma60)
        s = mk(d, o, d.Volume / P(d).vma20, 'close', stop=d.Close * 0.9, hold=60)
        s['exit_fn'] = [lambda dd, t: dd.Close[t] < dd.ma60[t]] * len(d)
        return s
    f.__name__ = f'룰북스윙_{entry}_60선청산'
    return f


# ---------- Round 2: 재학습 (야간 수익 구조 반영) ----------
def random_close(seed):
    rng = np.random.default_rng(seed)
    def f(code, d):
        return mk(d, pd.Series(True, index=d.index), rng.random(len(d)), 'close', hold='next_open')
    f.__name__ = f'R무작위_종가매수익일시가_s{seed}'
    return f


def close_bet2(hh=60, volx=1.5, body=0.02, clv=0.7, hold='next_open', trend=False, tgt=np.nan, stop=np.nan, maxdisp=None):
    def f(code, d):
        p = P(d); hcol = {20: p.hh20, 60: p.hh60}[hh]
        o = (d.Close > hcol) & (d.Volume >= volx * p.vma20) & (d.body >= body) & (d.clv >= clv)
        if trend: o &= d.ma20 > d.ma60
        if maxdisp is not None: o &= d.disp20 <= maxdisp
        return mk(d, o, d.Volume / p.vma20, 'close', tgt=d.Close * (1 + tgt) if tgt == tgt else np.nan,
                  stop=d.Close * (1 - stop) if stop == stop else np.nan, hold=hold)
    f.__name__ = f'종가베팅_hh{hh}_v{volx}_b{body}_c{clv}_{hold}_tr{trend}_d{maxdisp}'
    return f


def strong_close(ret=0.02, clv=0.9, trend=True, hold='next_open'):
    """캔들: 고가 마감(윗꼬리 없는 양봉) → 익일 갭상승 기대"""
    def f(code, d):
        o = (d.ret >= ret) & (d.clv >= clv) & (d.body > 0)
        if trend: o &= (d.Close > d.ma20)
        return mk(d, o, d.ret, 'close', hold=hold)
    f.__name__ = f'고가마감종가매수_r{ret}_c{clv}_tr{trend}_{hold}'
    return f


def weak_close_rebound(hold='next_open'):
    """역발상: 상승추세 중 저가 마감 음봉 → 익일 시가 반등?"""
    def f(code, d):
        o = (d.ret <= -0.03) & (d.clv <= 0.2) & (d.Close > d.ma60)
        return mk(d, o, -d.ret, 'close', hold=hold)
    f.__name__ = f'저가마감종가매수_{hold}'
    return f


def trend_close_hold(hold='next_open'):
    """정배열(5>20>60) 종목 종가매수 → 익일 시가 (야간 드리프트 + 추세)"""
    def f(code, d):
        o = (d.ma5 > d.ma20) & (d.ma20 > d.ma60) & (d.Close > d.ma5)
        return mk(d, o, d.ret20, 'close', hold=hold)
    f.__name__ = f'정배열종가매수_{hold}'
    return f


# ---------- Round 3: 조합/청산 개선 (나만의 매매법 후보) ----------
def combo(parts, name):
    """여러 신호 합집합. score = 우선순위(앞 전략 우선) + 원 점수 순위"""
    def f(code, d):
        out = None
        for pri, (st, w) in enumerate(parts):
            s = st(code, d)
            s = s[s.order.fillna(False).astype(bool)].copy()
            s['score'] = (len(parts) - pri) * 1000 + s.score.rank(pct=True).fillna(0)
            out = s if out is None else pd.concat([out, s[~s.index.isin(out.index)]])
        return out.sort_index().reindex(d.index).assign(order=lambda x: x.order.fillna(False)) if out is not None else None
    f.__name__ = name
    return f


def gap_aware_exit(st):
    """익일: 갭상승이면 시가 매도, 갭하락이면 종가까지 보유 (시가에 결정 가능)"""
    def f(code, d):
        s = st(code, d)
        s['hold'] = ['gap_aware'] * len(s)
        return s
    f.__name__ = st.__name__ + '_갭인지청산'
    return f


def vb_close(k=0.5):
    """변동성돌파 '신호'를 장중 진입 대신 종가 확인 후 종가 매수 (돌파 성공 + 종가가 돌파가 위)"""
    def f(code, d):
        p = P(d); lvl = d.Open + k * (p.High - p.Low)
        o = (d.Close > lvl) & (d.Close > d.ma5) & (p.Close > p.ma5)
        return mk(d, o, (d.Close / lvl - 1), 'close', hold='next_open')
    f.__name__ = f'변동성돌파확정_종가매수_k{k}'
    return f
