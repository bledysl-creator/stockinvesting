"""1년 코스피50 단타 시뮬레이터 (일봉 OHLC 기반 보수적 체결)
- 주문은 전일 종가까지의 정보(+당일 시가)로만 결정 → 상위 K개 종목에 주문, 체결 여부는 당일 가격으로 판정
- 같은 날 손절/목표 모두 닿으면 손절 우선. 지정가(눌림) 매수는 목표가 미인정(고가가 먼저였을 수 있음)
- 비용: 매수 0.015%+슬리피지0.05%, 매도 0.015%+거래세0.20%+슬리피지0.05% ≈ 왕복 0.33%
"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))

SEED = 50_000_000
START, END = pd.Timestamp('2025-12-05'), pd.Timestamp('2026-12-04')
MID = pd.Timestamp('2026-06-05')  # 전반기(학습) / 후반기(검증)
BUY_COST, SELL_COST = 0.00065, 0.00265

px = pd.read_pickle(os.path.join(HERE, 'prices.pkl'))
U = pd.read_csv(os.path.join(HERE, 'universe50.csv'), dtype={'Code': str})
NAMES = dict(zip(U.Code, U.Name))
KOSPI = px['KOSPI']


def ind(d):
    d = d.copy()
    for m in (5, 10, 20, 60, 120):
        d[f'ma{m}'] = d.Close.rolling(m).mean()
    d['vma20'] = d.Volume.rolling(20).mean()
    d['hh20'] = d.High.rolling(20).max()
    d['hh60'] = d.High.rolling(60).max()
    d['ll20'] = d.Low.rolling(20).min()
    d['body'] = (d.Close - d.Open) / d.Open
    rng = (d.High - d.Low).replace(0, np.nan)
    d['clv'] = (d.Close - d.Low) / rng
    d['upwick'] = (d.High - d[['Open', 'Close']].max(axis=1)) / d.Open
    d['ret'] = d.Close.pct_change()
    d['gap'] = d.Open / d.Close.shift(1) - 1
    d['rng'] = (d.High - d.Low) / d.Close.shift(1)
    d['atr10'] = d.rng.rolling(10).mean()
    d['disp20'] = d.Close / d.ma20 - 1
    d['rsi2'] = _rsi(d.Close, 2)
    d['ret5'] = d.Close.pct_change(5)
    d['ret20'] = d.Close.pct_change(20)
    return d


def _rsi(c, n):
    x = c.diff(); up = x.clip(lower=0).ewm(alpha=1 / n).mean(); dn = (-x.clip(upper=0)).ewm(alpha=1 / n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


D = {c: ind(px[c]) for c in U.Code}
KI = ind(KOSPI)
KI['mf'] = KI.Close > KI.ma20          # 시장필터(단기): 지수 20일선 위
KI['mf60'] = KI.Close > KI.ma60


def intraday_exit(o, h, l, c, e, stop, tgt, kind):
    """당일 청산 가격 (보수적)."""
    if stop is not None and l <= stop:
        return min(stop, o) if kind == 'open' else stop  # 시가가 이미 손절가 아래면 시가
    if tgt is not None and kind != 'limit' and h >= tgt:
        return tgt
    return c


def run(strategy, K=5, mfilter=None, label=None, start=START, end=END, record=False):
    """strategy(code, d) -> DataFrame(index=date) with columns:
       order(bool, t일 주문 여부: t-1 종가/ t 시가까지 정보), score(높을수록 우선), kind('open','stop','limit','close'),
       lvl(진입가 기준), stop, tgt (가격 or NaN), hold('day'=당일청산, 'next_open', 'next_close', or int N일 보유)
    """
    sig = []
    for code, d in D.items():
        s = strategy(code, d)
        if s is None or not len(s):
            continue
        s = s[s.order.fillna(False).astype(bool)]
        s = s[(s.index >= start) & (s.index <= end)]
        if len(s):
            s = s.copy(); s['code'] = code; sig.append(s)
    S = pd.concat(sig) if sig else pd.DataFrame()
    days = KI.index[(KI.index >= start) & (KI.index <= end)]
    eq = SEED; curve = []; trades = []; open_pos = []  # 보유(다일) 포지션
    byday = {k: g for k, g in S.groupby(level=0)} if len(S) else {}
    for t in days:
        # 1) 보유 포지션 청산 처리
        still = []
        for p in open_pos:
            d = D[p['code']]
            if t not in d.index:
                still.append(p); continue
            b = d.loc[t]; px_exit = None
            if p['hold'] == 'next_open':
                px_exit = b.Open
            elif p['hold'] == 'gap_aware' and b.Open >= p['entry']:
                px_exit = b.Open
            elif p['hold'] == 'gap_aware':
                px_exit = b.Close
            else:
                stop = p['stop']; tgt = p['tgt']
                if stop is not None and b.Low <= stop:
                    px_exit = min(stop, b.Open)
                elif tgt is not None and b.High >= tgt:
                    px_exit = max(tgt, b.Open)
                elif p['hold'] == 'next_close' or p['days'] + 1 >= p['maxd'] or (p.get('exit_fn') and p['exit_fn'](d, t)):
                    px_exit = b.Close
            p['days'] += 1
            if px_exit is None:
                still.append(p); continue
            r = px_exit * (1 - SELL_COST) / (p['entry'] * (1 + BUY_COST)) - 1
            eq += p['size'] * r
            trades.append(dict(code=p['code'], entry_date=p['date'], exit_date=t, ret=r, pnl=p['size'] * r, kind=p['kind'], entry=p['entry'], exit=px_exit, size=p['size']))
        open_pos = still
        # 2) 신규 주문
        if mfilter is not None and not mfilter(t):
            curve.append((t, eq)); continue
        slots = K - len(open_pos)
        g = byday.get(t)
        if slots > 0 and g is not None:
            held = {p['code'] for p in open_pos}
            g = g[~g.code.isin(held)].sort_values('score', ascending=False).head(slots)
            size = eq / K
            for _, o in g.iterrows():
                d = D[o.code]; b = d.loc[t]; kind = o.kind
                if kind == 'open':
                    e = b.Open
                elif kind == 'stop':
                    if b.High < o.lvl: continue
                    e = max(b.Open, o.lvl)
                elif kind == 'limit':
                    if b.Low > o.lvl: continue
                    e = min(b.Open, o.lvl)
                elif kind == 'close':
                    e = b.Close
                stop = o.stop if pd.notna(o.get('stop')) else None
                tgt = o.tgt if pd.notna(o.get('tgt')) else None
                if stop is not None and stop >= e:  # 진입가가 손절가 아래 → 비정상 주문, 스킵
                    continue
                if o.hold == 'day':
                    x = intraday_exit(b.Open, b.High, b.Low, b.Close, e, stop, tgt, kind)
                    r = x * (1 - SELL_COST) / (e * (1 + BUY_COST)) - 1
                    eq += size * r
                    trades.append(dict(code=o.code, entry_date=t, exit_date=t, ret=r, pnl=size * r, kind=kind, entry=e, exit=x, size=size))
                else:
                    # 진입 당일 손절(종가 진입 제외)
                    if kind != 'close' and stop is not None and b.Low <= stop:
                        x = stop if kind != 'open' else min(stop, b.Open)
                        r = x * (1 - SELL_COST) / (e * (1 + BUY_COST)) - 1
                        eq += size * r
                        trades.append(dict(code=o.code, entry_date=t, exit_date=t, ret=r, pnl=size * r, kind=kind, entry=e, exit=x, size=size)); continue
                    maxd = o.hold if isinstance(o.hold, (int, np.integer)) else 1
                    open_pos.append(dict(code=o.code, date=t, entry=e, size=size, stop=stop, tgt=tgt, hold=o.hold,
                                         days=0, maxd=maxd, kind=kind, exit_fn=o.get('exit_fn') if 'exit_fn' in o else None))
        # 평가금액(보유분 종가 평가)
        mtm = eq + sum(p['size'] * (D[p['code']].Close.get(t, p['entry']) / p['entry'] - 1) for p in open_pos)
        curve.append((t, mtm))
    curve = pd.Series(dict(curve))
    T = pd.DataFrame(trades)
    return report(curve, T, label or getattr(strategy, '__name__', 'strat'), record)


def report(curve, T, label, record=False):
    def seg(c):
        if len(c) < 2: return np.nan
        return (c.iloc[-1] / c.iloc[0] - 1) * 100
    c0 = pd.concat([pd.Series({curve.index[0] - pd.Timedelta(days=1): SEED}), curve])
    h1 = c0[c0.index < MID]; h2 = c0[c0.index >= h1.index[-1]]
    dd = (c0 / c0.cummax() - 1).min() * 100
    n = len(T)
    out = dict(label=label, ret=round(seg(c0), 2), H1=round(seg(h1), 2), H2=round(seg(h2), 2), mdd=round(dd, 1), n=n,
               win=round((T.ret > 0).mean() * 100, 1) if n else 0, avg=round(T.ret.mean() * 100, 3) if n else 0,
               pf=round(T[T.ret > 0].ret.sum() / -T[T.ret < 0].ret.sum(), 2) if n and (T.ret < 0).any() else np.nan,
               final=int(c0.iloc[-1]),
               avgH1=round(T[T.entry_date < MID].ret.mean() * 100, 3) if n else 0,
               avgH2=round(T[T.entry_date >= MID].ret.mean() * 100, 3) if n else 0,
               nH2=int((T.entry_date >= MID).sum()) if n else 0)
    if record:
        out['curve'] = c0; out['trades'] = T
    return out
